# file: ch07_layers/alignment_demo.py
"""Show that an enterprise-level question depends on the alignment module:
"Which agreements is each client party to?" is asked only in enterprise
terms (ent:Agreement, ent:hasParty), yet must find insurance policies AND
the onboarding team's investment mandates.
"""
from pathlib import Path

from rdflib import Graph

from ekai.kit import load_instances, load_ontology
from ekai.store import LocalStore

HERE = Path(__file__).parent
ENTERPRISE_QUESTION = """
PREFIX ent:  <https://ontology.example.com/enterprise/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?client (GROUP_CONCAT(?kind; separator=", ") AS ?agreements)
WHERE {
  ?agreement a/rdfs:subClassOf* ent:Agreement ;
             ?link ?party .
  ?link rdfs:subPropertyOf* ent:hasParty .
  ?party a ent:Person ; ent:name ?client .
  ?agreement a ?type . ?type rdfs:label ?kind .
}
GROUP BY ?client ORDER BY ?client
"""


def ask(with_alignment: bool) -> list[dict]:
    graph = load_ontology() + load_instances()
    for name in ("onboarding.ttl", "onboarding_data.ttl"):
        graph += Graph().parse(HERE / name)
    if with_alignment:
        graph += Graph().parse(HERE / "onboarding_alignment.ttl")
    store = LocalStore()
    store.load_graph(graph)
    return store.query(ENTERPRISE_QUESTION)


def main() -> None:
    for with_alignment in (True, False):
        print("WITH" if with_alignment else "WITHOUT", "onboarding_alignment.ttl")
        for row in ask(with_alignment):
            kinds = sorted(row["agreements"].split(", "))
            print(f"  {row['client']:18} {', '.join(kinds)}")
        print()


if __name__ == "__main__":
    main()
