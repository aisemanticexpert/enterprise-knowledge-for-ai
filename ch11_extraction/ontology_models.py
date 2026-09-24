# file: ch11_extraction/ontology_models.py
"""Generate the extractor's contract from the ontology.

schema_digest()  a compact text description of the allowed classes and
                 properties, with the SHACL rules that apply to them
build_models()   Pydantic models for structured outputs, one per class
The ontology stays the single source of truth: edit a definition or a
shape and the prompt and the JSON schema follow on the next run.
"""
from typing import Literal, Optional

from pydantic import BaseModel, Field, create_model
from rdflib import Graph
from rdflib.namespace import RDFS, SKOS, XSD

from ekai.kit import load_ontology, load_shapes, load_vocabularies
from ekai.ns import ENT, INS, SH, VOC

# Classes the extractor may fill and the properties it may use, in
# dependency order (a class must appear before the classes that nest it).
PROFILE = {
    INS.Limit: [ENT.name, ENT.amount, ENT.currency],
    INS.Deductible: [ENT.amount, ENT.currency],
    INS.Coverage: [ENT.name, INS.hasLimit, INS.hasDeductible],
    INS.Exclusion: [ENT.name, INS.clauseReference],
}
XSD_TO_PYTHON = {XSD.string: str, XSD.decimal: float, XSD.integer: int,
                 XSD.date: str}


def local(iri) -> str:
    return str(iri).split("/")[-1]


def schema_digest(onto: Graph, shapes: Graph) -> str:
    qn = onto.namespace_manager.qname
    lines = []
    for cls, props in PROFILE.items():
        lines.append(f"{qn(cls)}: {onto.value(cls, SKOS.definition)}")
        for prop in props:
            rng = onto.value(prop, RDFS.range)
            lines.append(f"  - {local(prop)} ({qn(rng)}): "
                         f"{onto.value(prop, SKOS.definition)}")
        for target in onto.transitive_objects(cls, RDFS.subClassOf):
            for shape in shapes.subjects(SH.targetClass, target):  # rules
                for prop_shape in shapes.objects(shape, SH.property):
                    message = shapes.value(prop_shape, SH.message)
                    if message is not None:
                        lines.append(f"  rule: {message}")
    return "\n".join(lines)


def build_models(onto: Graph, vocab: Graph) -> type[BaseModel]:
    """Return the top-level extraction model built from PROFILE."""
    currencies = tuple(sorted(str(code) for c in vocab.subjects(
        SKOS.inScheme, VOC.Currencies) for code in vocab.objects(c, SKOS.notation)))
    models, nested = {}, set()
    for cls, props in PROFILE.items():
        fields = {}
        for prop in props:
            rng = onto.value(prop, RDFS.range)
            if prop == ENT.currency:  # reference data becomes an enum
                kind = Literal[currencies]
            elif rng in models:  # an object property to a profiled class
                kind = Optional[models[rng]]
                nested.add(rng)
            else:
                kind = Optional[XSD_TO_PYTHON.get(rng, str)]
            fields[local(prop)] = (kind, Field(
                description=str(onto.value(prop, SKOS.definition))))
        fields["quote"] = (str, Field(description=(
            "The sentence from the text that states this item, copied "
            "exactly, character for character.")))
        fields["confidence"] = (float, Field(
            description="How sure you are that the text states this, 0 to 1."))
        models[cls] = create_model(local(cls), __doc__=str(
            onto.value(cls, SKOS.definition)), **fields)
    top = {f"{local(c).lower()}s": (list[m], Field(description=(
        f"Every {onto.value(c, RDFS.label)} stated in the text.")))
        for c, m in models.items() if c not in nested}
    top["policyNumber"] = (Optional[str], Field(
        description=str(onto.value(INS.policyNumber, SKOS.definition))))
    return create_model("PolicyExtraction", __doc__=(
        "Facts stated in one insurance document."), **top)


if __name__ == "__main__":
    onto = load_ontology()
    for line in schema_digest(onto, load_shapes()).splitlines():
        print(line if len(line) <= 84 else line[:80] + " ...")
    Extraction = build_models(onto, load_vocabularies())
    schema = Extraction.model_json_schema()
    print("\nTop-level fields:", ", ".join(schema["properties"]))
    for name, definition in schema["$defs"].items():
        print(f"  {name}: {', '.join(definition['properties'])}")
