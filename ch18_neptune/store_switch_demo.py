# file: ch18_neptune/store_switch_demo.py
"""Same program, any store. Choose with EKAI_STORE=local | http | neptune.

local    in-process pyoxigraph (loads the named graphs itself)
http     EKAI_SPARQL_QUERY_URL, e.g. http://127.0.0.1:7878/sparql
neptune  NEPTUNE_ENDPOINT + AWS_REGION (data loaded by the bulk loader)
"""
import time

from export_nquads import GRAPH, named_graphs

from ekai.kit import load_query
from ekai.ns import PREFIX_MAP, PREFIXES
from ekai.store import get_store

GRAPH_SIZES = """
SELECT ?g (COUNT(*) AS ?triples) WHERE { GRAPH ?g { ?s ?p ?o } }
GROUP BY ?g ORDER BY DESC(?triples) LIMIT 4"""

ONE_GRAPH_ONLY = PREFIXES + """
SELECT ?cls (COUNT(?x) AS ?n)
WHERE { GRAPH <https://data.example.com/graph/instances> { ?x a ?cls } }
GROUP BY ?cls ORDER BY DESC(?n) LIMIT 3"""


def short(value: str) -> str:
    for prefix, ns in PREFIX_MAP.items():
        value = value.replace(str(ns), prefix + ":")
    return value


def timed(store, sparql: str):
    start = time.perf_counter()
    rows = store.query(sparql)
    return rows, (time.perf_counter() - start) * 1000


def main() -> None:
    store = get_store()
    print("store:", type(store).__name__)
    if store.count() == 0:  # empty: load each named graph (slow path)
        for name, graph in named_graphs().items():
            store.load_graph(graph, graph=GRAPH + name)
    print(f"triples visible: {store.count():,}")
    for title, sparql in [("largest named graphs", GRAPH_SIZES),
                          ("types in the instances graph", ONE_GRAPH_ONLY),
                          ("high-value claims", load_query("high_value_claims"))]:
        rows, ms = timed(store, sparql)
        print(f"-- {title} ({len(rows)} rows, {ms:.1f} ms)")
        for row in rows[:4]:
            print("  ", {k: short(v) for k, v in row.items()
                         if k in ("g", "triples", "cls", "n", "claimId", "amount")})


if __name__ == "__main__":
    main()
