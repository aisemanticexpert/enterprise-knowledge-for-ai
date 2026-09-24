# file: ch19_evaluation/ontology_quality.py
"""Ontology and data quality metrics that can run in CI on every change."""
import re

from rdflib import URIRef
from rdflib.namespace import OWL, RDF, RDFS, SH, SKOS

from ekai.kit import (ALL_LAYERS, load_instances, load_knowledge_graph,
                      load_ontology, load_vocabularies, validate)
from ekai.ns import PREFIX_MAP, PREFIXES

OURS = "https://ontology.example.com/"

# Competency questions agreed with SMEs (Chapter 6), each with its SPARQL.
COMPETENCY = {
    "Which policies does a party hold?":
        "SELECT ?party ?policy WHERE { ?policy ins:hasPolicyHolder ?party }",
    "What coverages and limits does a policy grant?":
        "SELECT ?p ?c ?amt WHERE { ?p ins:hasCoverage ?c . "
        "?c ins:hasLimit/ent:amount ?amt }",
    "Which claims were made against a policy, and for how much?":
        "SELECT ?c ?a WHERE { ?c ins:claimAgainst ?p ; ins:claimAmount ?a }",
    "Which portfolios are exposed to an instrument's issuer?":
        "SELECT ?pf ?i WHERE { ?pf fin:holdsPosition/fin:positionIn/fin:issuedBy ?i }",
    "Which chunk of which document supports a fact?":
        "SELECT ?f ?c WHERE { ?f ev:supportedBy ?c . ?c ev:inDocument ?d }",
    "Who underwrote a policy, and in which jurisdiction?":
        "SELECT ?p ?u ?j WHERE { ?p ins:underwrittenBy ?u ; ent:jurisdiction ?j }",
}


def term_completeness(onto) -> dict:
    kinds = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty)
    terms = {t for k in kinds for t in onto.subjects(RDF.type, k)
             if isinstance(t, URIRef) and str(t).startswith(OURS)}
    labelled = [t for t in terms if onto.value(t, RDFS.label)]
    defined = [t for t in terms if onto.value(t, SKOS.definition)]
    return {"terms": len(terms), "label_completeness": len(labelled) / len(terms),
            "definition_completeness": len(defined) / len(terms)}


def cq_coverage(onto, kg) -> dict:
    """A CQ is covered if every ontology term it uses is declared and the
    query returns at least one row on today's data."""
    declared = set(onto.subjects())
    answered, failures = 0, []
    for question, body in COMPETENCY.items():
        used = {PREFIX_MAP[p][local] for p, local in
                re.findall(r"\b(ent|ins|fin|com|ev):([A-Za-z]\w*)", body)}
        missing = used - declared
        rows = list(kg.query(PREFIXES + body)) if not missing else []
        if rows:
            answered += 1
        else:
            failures.append(f"{question} ({'undeclared' if missing else 'no rows'})")
    return {"cq_coverage": answered / len(COMPETENCY), "cq_failures": failures}


def undeclared_terms(onto, data) -> list[str]:
    """Predicates and classes used in the data that the ontology never declares."""
    declared = set(onto.subjects()) | set(load_vocabularies().subjects())
    used = set(data.predicates()) | set(data.objects(None, RDF.type))
    return sorted(str(t) for t in used
                  if str(t).startswith(OURS) and t not in declared)


def shacl_conformance(data) -> float:
    """Share of typed resources with no sh:Violation in the SHACL report."""
    _, report, _ = validate(data)
    nodes = set(data.subjects(RDF.type, None))
    bad = {report.value(r, SH.focusNode)
           for r in report.subjects(RDF.type, SH.ValidationResult)
           if report.value(r, SH.resultSeverity) == SH.Violation}
    return 1 - len(bad & nodes) / len(nodes)


def ontology_report() -> dict:
    onto, kg = load_ontology(ALL_LAYERS), load_knowledge_graph()
    report = {**term_completeness(onto), **cq_coverage(onto, kg)}
    report["undeclared_terms"] = undeclared_terms(onto, load_instances())
    report["shacl_conformance"] = shacl_conformance(load_instances())
    report["shacl_conformance_bad_claims"] = shacl_conformance(
        load_instances(claims_file="claims_with_errors.csv"))
    return report


if __name__ == "__main__":
    for key, value in ontology_report().items():
        if isinstance(value, list):  # one failure per line
            value = "\n  ".join(["", *value]) if value else "[]"
        print(f"{key:<30} {value:.3f}" if isinstance(value, float)
              else f"{key:<30} {value}")
