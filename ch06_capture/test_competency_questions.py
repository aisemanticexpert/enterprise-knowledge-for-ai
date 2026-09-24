# file: ch06_capture/test_competency_questions.py
"""Kestrelford competency questions (CQs) as executable SPARQL tests.

    pytest ch06_capture/                        run the tests
    python ch06_capture/test_competency_questions.py   print the CQ report
"""
import pytest

from ekai.kit import load_knowledge_graph
from ekai.ns import PREFIXES
from ekai.store import LocalStore

# id: (stakeholder, question, SPARQL or None, expected answers or None)
CQS = {
    "CQ01": ("Claims", "Which open or in-review claims are high value?", """
        SELECT ?a WHERE { ?c a ins:HighValueClaim ; ent:identifier ?a ;
            ins:claimStatus ?s . FILTER (?s IN (voc:ClaimOpen, voc:ClaimInReview)) }
        """, {"CLM-2001", "CLM-2005"}),
    "CQ02": ("Underwriting", "Which Brambleway policies are in force on "
             "30 June 2026?", """
        SELECT ?a WHERE { ?p ins:policyNumber ?a ; ins:hasPolicyHolder/ent:name
            "Brambleway Retail Inc" ; ent:effectiveDate ?from ; ent:expiryDate ?to .
          FILTER (?from <= "2026-06-30"^^xsd:date && "2026-06-30"^^xsd:date <= ?to) }
        """, {"POL-1001", "POL-1002"}),
    "CQ03": ("Underwriting", "What coverages does POL-1001 grant?", """
        SELECT ?a WHERE { ?p ins:policyNumber "POL-1001" ;
            ins:hasCoverage/ent:name ?a }
        """, {"Buildings", "Stock and contents", "Business interruption"}),
    "CQ04": ("Claims", "Which exclusions apply to Buildings cover on POL-1001?",
             """
        SELECT ?a WHERE { ?p ins:policyNumber "POL-1001" ; ins:hasCoverage ?c ;
            ins:hasExclusion ?e . ?c ent:name "Buildings" . ?e ent:identifier ?a .
          FILTER NOT EXISTS { ?e ins:appliesToCoverage ?o FILTER (?o != ?c) } }
        """, {"EXC-1001-01", "EXC-1001-02", "EXC-1001-03"}),
    "CQ05": ("Group risk", "Which commercial policyholders issue instruments "
             "clients hold?", """
        SELECT DISTINCT ?a WHERE { ?pol a/rdfs:subClassOf* com:CommercialPolicy ;
            ins:hasPolicyHolder ?h . ?h ent:name ?a .
          ?pf fin:holdsPosition/fin:positionIn/fin:issuedBy ?h }
        """, {"Brambleway Retail Inc", "Wrenfield Air Ltd",
              "Quillmarsh Logistik GmbH", "Saffronreach Software Pvt Ltd"}),
    "CQ06": ("Wealth", "Which positions breach the 20% concentration limit?", """
        SELECT ?a WHERE { ?p a fin:ConcentratedPosition ; ent:identifier ?a }
        """, {"POS-001"}),
    "CQ07": ("Compliance", "Is any commercial policy held by a person?", """
        ASK { ?pol a/rdfs:subClassOf* com:CommercialPolicy ;
            ins:hasPolicyHolder ?h . ?h a ent:Person }
        """, False),
    "CQ08": ("Finance", "What cyber premium was written, per currency?", """
        SELECT ?a WHERE { { SELECT ?lob ?cur (SUM(?prem) AS ?t) WHERE {
            ?p ins:lineOfBusiness/skos:notation ?lob ; ins:premium ?prem ;
               ent:currency ?cur } GROUP BY ?lob ?cur }
          BIND (CONCAT(?lob, " ", ?cur, " ", STR(?t)) AS ?a)
          FILTER (?lob = "CY") }
        """, {"CY INR 1850000", "CY GBP 61000"}),
    "CQ09": ("Claims", "Which endorsements does a given policy have?", """
        SELECT ?a WHERE { ?p ins:policyNumber "POL-1001" ;
            ins:hasEndorsement/ent:identifier ?a }
        """, {"END-1001-01"}),
    "CQ10": ("Distribution", "Which broker placed each commercial policy?",
             None, None),
}
TESTABLE = [cq for cq, (_, _, sparql, _) in CQS.items() if sparql]


@pytest.fixture(scope="module")
def store() -> LocalStore:
    s = LocalStore()
    s.load_graph(load_knowledge_graph(with_rules=True))
    return s


def answer(store: LocalStore, sparql: str):
    result = store.query(PREFIXES + sparql)
    return result if isinstance(result, bool) else {r["a"] for r in result}


@pytest.mark.parametrize("cq", TESTABLE)
def test_competency_question(store, cq):
    _, question, sparql, expected = CQS[cq]
    assert answer(store, sparql) == expected, question


def test_gaps_are_recorded():
    """Unanswerable CQs stay visible: they are the modelling backlog."""
    gaps = [cq for cq in CQS if cq not in TESTABLE]
    assert gaps == ["CQ10"]


if __name__ == "__main__":
    kg_store = LocalStore()
    kg_store.load_graph(load_knowledge_graph(with_rules=True))
    for cq, (who, question, sparql, expected) in CQS.items():
        if sparql is None:
            print(f"{cq} GAP   {who:12} {question}")
            continue
        ok = answer(kg_store, sparql) == expected
        print(f"{cq} {'PASS' if ok else 'FAIL'}  {who:12} {question}")
