# file: ch05_sparql/benchmark.py
"""Time the same SPARQL queries in rdflib (pure Python) and pyoxigraph (Rust).

Usage:  python ch05_sparql/benchmark.py [copies]   (default 20)
The instance data is copied `copies` times with fresh IRIs to get a bigger
graph. Timings depend on your machine; compare the ratios, not the numbers.
"""
import statistics
import sys
import time
from pathlib import Path

from rdflib import Graph, URIRef

from ekai.kit import ALL_LAYERS, load_instances, load_ontology, load_query
from ekai.kit import load_vocabularies
from ekai.ns import DATA
from ekai.store import LocalStore

QUERIES = {
    "q3_agreements_by_type (path)": (Path(__file__).parent / "queries"
                                     / "q3_agreements_by_type.rq").read_text(),
    "claims_per_policy (aggregate)": load_query("claims_per_policy"),
    "policyholder_exposures (joins)": load_query("policyholder_exposures"),
}


def scaled_graph(copies: int) -> Graph:
    """Ontology + vocabularies + `copies` renamed copies of the instances."""
    g = load_ontology(ALL_LAYERS) + load_vocabularies()
    instances = load_instances()
    for n in range(copies):
        def rename(term):
            if isinstance(term, URIRef) and term.startswith(str(DATA)):
                return URIRef(f"{term}-c{n}")
            return term
        for s, p, o in instances:
            g.add((rename(s), p, rename(o)))
    return g


def timed(fn, repeat: int = 3) -> tuple[float, object]:
    """Median wall-clock milliseconds of `repeat` calls, and the last result."""
    times, result = [], None
    for _ in range(repeat):
        start = time.perf_counter()
        result = fn()
        times.append((time.perf_counter() - start) * 1000)
    return statistics.median(times), result


def main() -> None:
    copies = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    graph = scaled_graph(copies)
    print(f"Graph: {len(graph):,} triples ({copies} copies of the instances)\n")

    load_ms, store = timed(lambda: _oxigraph_store(graph), repeat=1)
    print(f"pyoxigraph load (via N-Triples): {load_ms:8.1f} ms")
    print(f"{'query':32} {'rdflib ms':>10} {'oxigraph ms':>12} {'rows':>6}")
    for name, sparql in QUERIES.items():
        rdf_ms, rdf_rows = timed(lambda: list(graph.query(sparql)))
        ox_ms, ox_rows = timed(lambda: store.query(sparql))
        same = "" if len(rdf_rows) == len(ox_rows) else "  MISMATCH"
        print(f"{name:32} {rdf_ms:10.1f} {ox_ms:12.1f} {len(ox_rows):6}{same}")


def _oxigraph_store(graph: Graph) -> LocalStore:
    store = LocalStore()
    store.load_graph(graph)
    return store


if __name__ == "__main__":
    main()
