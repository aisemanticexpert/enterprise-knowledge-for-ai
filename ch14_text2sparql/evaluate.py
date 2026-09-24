# file: ch14_text2sparql/evaluate.py
"""Evaluate the Text2SPARQL router against a small gold set.

A prediction is compared with the gold query's result set, not its text:
two different queries that return the same answers are both right.
Run from the repository root:  python ch14_text2sparql/evaluate.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import label_index  # noqa: E402
from ch14_text2sparql.text2sparql import answer, schema_digest  # noqa: E402
from ch14_text2sparql.text2sparql import validate  # noqa: E402
from ekai.kit import load_knowledge_graph  # noqa: E402
from ekai.store import LocalStore  # noqa: E402

GOLD = [
    ("Which claims have been made against POL-1001?",
     "SELECT ?id WHERE { ?c ins:claimAgainst/ins:policyNumber 'POL-1001' ; "
     "ent:identifier ?id }"),
    ("What coverages and limits does POL-1005 have?",
     "SELECT ?name ?amt WHERE { ?p ins:policyNumber 'POL-1005' ; "
     "ins:hasCoverage ?c . ?c ent:name ?name ; ins:hasLimit/ent:amount ?amt }"),
    ("Which policies does Brambleway Retail hold?",
     "SELECT ?n WHERE { ?p ins:hasPolicyHolder/ent:name 'Brambleway Retail Inc' ;"
     " ins:policyNumber ?n }"),
    ("Which claims are still open?",
     "SELECT ?id WHERE { ?c ins:claimStatus voc:ClaimOpen ; ent:identifier ?id }"),
    ("What does the Thornbury Growth Portfolio hold?",
     "SELECT ?i WHERE { ?pf ent:name 'Thornbury Growth Portfolio' ; "
     "fin:holdsPosition/fin:positionIn/ent:name ?i }"),
    ("Which portfolios hold instruments issued by Wrenfield Air?",
     "SELECT DISTINCT ?pf WHERE { ?p fin:holdsPosition/fin:positionIn/fin:issuedBy"
     "/ent:name 'Wrenfield Air Ltd' ; ent:name ?pf }"),
    ("How many claims are there per line of business?",
     "SELECT ?lob (COUNT(?c) AS ?n) WHERE { ?c ins:claimAgainst/ins:lineOfBusiness"
     " ?l . ?l skos:prefLabel ?lob } GROUP BY ?lob"),
    ("Which claims are high-value claims?",
     "SELECT ?id WHERE { ?c a ins:HighValueClaim ; ent:identifier ?id }"),
]


def score(predicted: list[dict], gold: list[dict]) -> tuple[float, float]:
    """Row-level precision and recall. A predicted row matches a gold row
    when it contains all of the gold row's values (extra columns are fine)."""
    pred = [set(r.values()) for r in predicted]
    true = [set(r.values()) for r in gold]
    if not pred:
        return 0.0, 0.0
    precision = sum(any(g <= p for g in true) for p in pred) / len(pred)
    recall = sum(any(g <= p for p in pred) for g in true) / len(true)
    return precision, recall


def main() -> None:
    store = LocalStore()
    store.load_graph(load_knowledge_graph(with_rules=True))
    index, (digest, allowed) = label_index(store), schema_digest()
    answered = correct = 0
    print(f"{'#':>2}  {'route':9} {'prec':>5} {'rec':>5}  question")
    for n, (question, gold_sparql) in enumerate(GOLD, start=1):
        gold = store.query(validate(gold_sparql, allowed))  # gold passes too
        how, _, rows, _ = answer(question, store, index, digest, allowed)
        rows = rows if isinstance(rows, list) else []
        precision, recall = score(rows, gold)
        answered += how != "none"
        correct += precision == recall == 1.0
        print(f"{n:>2}  {how:9} {precision:5.2f} {recall:5.2f}  {question[:52]}")
    print(f"\nAnswered {answered}/{len(GOLD)}; exactly right {correct}/{len(GOLD)}; "
          f"wrong answers {answered - correct}")


if __name__ == "__main__":
    main()
