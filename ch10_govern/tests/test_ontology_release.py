# file: ch10_govern/tests/test_ontology_release.py
"""Release gate for the Kestrelford ontology. Run:  pytest ch10_govern/tests -q

Four kinds of test: the linter finds no errors, versions are consistent,
good data conforms to the shapes and bad data does not, and every
competency question returns the answer the business agreed."""
import sys
from pathlib import Path

import pytest
from rdflib import Graph
from rdflib.namespace import OWL, RDF

from ekai.kit import (ALL_LAYERS, load_instances, load_knowledge_graph,
                      load_ontology, validate)
from ekai.ns import PREFIXES
from ekai.paths import ONTOLOGY_DIR

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # ch10_govern
from ontology_lint import lint  # noqa: E402

# (question from the requirements workshop, SPARQL, agreed answer)
COMPETENCY_QUESTIONS = [
    ("Which policies does Brambleway Retail hold?",
     """SELECT ?n WHERE { ?p ins:hasPolicyHolder/ent:name
            "Brambleway Retail Inc" ; ins:policyNumber ?n }""",
     {"POL-1001", "POL-1002"}),
    ("Which POL-1001 coverages have a deductible above 20,000?",
     """SELECT ?name WHERE { ?p ins:policyNumber "POL-1001" ;
            ins:hasCoverage ?c . ?c ent:name ?name ;
            ins:hasDeductible/ent:amount ?d . FILTER (?d > 20000) }""",
     {"Buildings"}),
    ("Which exclusions apply to cyber policies?",
     """SELECT DISTINCT ?name WHERE { ?p a com:CyberPolicy ;
            ins:hasExclusion/ent:name ?name }""",
     {"Failure of public infrastructure",
      "Payments made without prior consent"}),
    ("Which claims are high-value claims?",
     """SELECT ?id WHERE { ?c a ins:HighValueClaim ; ent:identifier ?id }""",
     {"CLM-2001", "CLM-2005"}),
]


@pytest.fixture(scope="module")
def kg() -> Graph:
    return load_knowledge_graph(with_rules=True)


def test_linter_finds_no_errors():
    errors = [f for f in lint(load_ontology(ALL_LAYERS)) if f.level == "ERROR"]
    assert errors == []


@pytest.mark.parametrize("path", sorted(ONTOLOGY_DIR.glob("*.ttl")),
                         ids=lambda p: p.stem)
def test_version_iri_matches_version_info(path):
    g = Graph().parse(path)
    onto = g.value(None, RDF.type, OWL.Ontology)
    info = str(g.value(onto, OWL.versionInfo))
    assert str(g.value(onto, OWL.versionIRI)).endswith(f"/releases/{info}")


def test_reference_data_conforms():
    conforms, _, text = validate(load_instances(), allow_warnings=True)
    assert conforms, text


def test_known_bad_claims_are_rejected():
    bad = load_instances(claims_file="claims_with_errors.csv")
    conforms, _, text = validate(bad, allow_warnings=True)
    assert not conforms
    assert "positive decimal" in text and "approved ISO 4217" in text


@pytest.mark.parametrize("question,sparql,expected", COMPETENCY_QUESTIONS,
                         ids=[q for q, _, _ in COMPETENCY_QUESTIONS])
def test_competency_question(kg, question, sparql, expected):
    answer = {str(row[0]) for row in kg.query(PREFIXES + sparql)}
    assert answer == expected, question
