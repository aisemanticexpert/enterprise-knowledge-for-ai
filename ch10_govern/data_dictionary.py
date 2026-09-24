# file: ch10_govern/data_dictionary.py
"""Generate a Markdown data dictionary from the ontology layers.

One section per layer with its version, a table of classes and a table of
properties. Business readers get the same definitions the machines use.
Writes ch10_govern/out/data-dictionary.md
"""
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

from ekai.kit import ALL_LAYERS
from ekai.ns import bind_all
from ekai.paths import ONTOLOGY_DIR
from ontology_lint import PROPERTY_TYPES, declared

OUT = Path(__file__).parent / "out" / "data-dictionary.md"


def text(g: Graph, term, prop) -> str:
    value = g.value(term, prop)
    return str(value).replace("|", "/") if value is not None else ""


def names(g: Graph, term, prop) -> str:
    """Named classes only; restrictions (blank nodes) are left out."""
    return ", ".join(sorted(g.namespace_manager.qname(o)
                            for o in g.objects(term, prop)
                            if isinstance(o, URIRef)))


def layer_section(layer: str) -> list[str]:
    g = bind_all(Graph()).parse(ONTOLOGY_DIR / f"{layer}.ttl")
    onto = g.value(None, RDF.type, OWL.Ontology)
    qn = g.namespace_manager.qname

    def status(term) -> str:
        return " (deprecated)" if g.value(term, OWL.deprecated) else ""

    lines = [f"## {text(g, onto, DCTERMS.title)}", "",
             f"Version {text(g, onto, OWL.versionInfo)}. "
             f"{text(g, onto, DCTERMS.description)}", ""]
    classes = sorted(declared(g, OWL.Class))
    if classes:
        lines += ["| Class | Definition | Parent |", "|---|---|---|"]
        lines += [f"| {qn(c)}{status(c)} | {text(g, c, SKOS.definition)} | "
                  f"{names(g, c, RDFS.subClassOf)} |" for c in classes]
        lines.append("")
    props = sorted(declared(g, *PROPERTY_TYPES))
    if props:
        lines += ["| Property | Domain -> range | Definition |", "|---|---|---|"]
        lines += [f"| {qn(p)}{status(p)} | {names(g, p, RDFS.domain) or 'any'}"
                  f" -> {names(g, p, RDFS.range) or 'any'} | "
                  f"{text(g, p, SKOS.definition)} |" for p in props]
        lines.append("")
    return lines


if __name__ == "__main__":
    lines = ["# Kestrelford ontology data dictionary", "",
             "Generated from the ontology files. Do not edit by hand.", ""]
    for layer in ALL_LAYERS:
        if layer != "alignment":  # mappings, not business terms
            lines += layer_section(layer)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"Wrote {OUT.name}: {len(lines)} lines")
    for line in lines[4:12]:
        print(line if len(line) < 80 else line[:76] + " ...")
