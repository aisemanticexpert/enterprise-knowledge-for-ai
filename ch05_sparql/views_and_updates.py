# file: ch05_sparql/views_and_updates.py
"""CONSTRUCT a view into its own named graph, DESCRIBE a resource, then
change data with SPARQL Update and see what the change does (and does not) do.
"""
from pathlib import Path

from ekai.ns import DATA
from kg_store import build_store, show

QUERIES = Path(__file__).parent / "queries"
VIEW = str(DATA["graph/views/exposure"])
PREFIXES = """PREFIX ent: <https://ontology.example.com/enterprise/>
PREFIX ins: <https://ontology.example.com/insurance/>
PREFIX fin: <https://ontology.example.com/finance/>
"""
STATE = PREFIXES + """SELECT ?graph ?type ?amount WHERE {
  ?c ent:identifier "CLM-2001" ; ins:claimAmount ?amount .
  GRAPH ?graph { ?c a ?type } } ORDER BY ?graph"""


def main() -> None:
    store = build_store()

    # 1. CONSTRUCT returns a graph; we keep it as a named-graph "view".
    view = store.query((QUERIES / "exposure_view.rq").read_text())
    print(f"CONSTRUCT produced {len(view)} triples; loading them into the view")
    store.load_graph(view, VIEW)
    rows = store.query(PREFIXES + f"""
        SELECT ?portfolio (COUNT(DISTINCT ?policy) AS ?issuerPolicies)
        WHERE {{ GRAPH <{VIEW}> {{
            ?p fin:hasExposureTo/fin:issuedBy/ins:policyHolderOf ?policy }}
          ?p ent:name ?portfolio }}
        GROUP BY ?portfolio ORDER BY ?portfolio""")
    show(rows)

    # 2. DESCRIBE: "tell me everything about this resource".
    described = store.query("DESCRIBE <https://data.example.com/claim/CLM-2001>")
    print(f"\nDESCRIBE CLM-2001 returned {len(described)} triples")

    # 3. SPARQL Update: revise the claim amount, then look at both graphs.
    print("\nBefore the update:")
    show(store.query(STATE))
    store.update((QUERIES / "revise_claim.ru").read_text())
    print("After the update:")
    show(store.query(STATE))
    print("Stale! The derived graph still says HighValueClaim for a 95,000")
    print("claim: rule output must be recomputed whenever its inputs change.")

    # 4. Refresh a view with Update alone: drop it and rebuild it in place.
    # Updates do not see the union of graphs, so name the source graph.
    store.update(f"DROP SILENT GRAPH <{VIEW}>")
    store.update(PREFIXES + f"""INSERT {{ GRAPH <{VIEW}> {{
        ?p fin:hasExposureTo ?i }} }}
        WHERE {{ GRAPH <{DATA["graph/instances"]}> {{
            ?p fin:holdsPosition/fin:positionIn ?i }} }}""")
    count = store.query(f"SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH <{VIEW}> "
                        "{ ?s ?p ?o } }")
    print(f"\nView rebuilt with INSERT ... WHERE: {count[0]['n']} triples")


if __name__ == "__main__":
    main()
