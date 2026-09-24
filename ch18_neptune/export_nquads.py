# file: ch18_neptune/export_nquads.py
"""Export the Kestrelford knowledge graph as N-Quads, one named graph per
source, ready for the Neptune bulk loader (or any quad store).

Run:  python ch18_neptune/export_nquads.py   ->  ch18_neptune/out/kestrelford.nq
"""
from pathlib import Path

from pyoxigraph import NamedNode, RdfFormat, Store
from rdflib import Graph

from ekai.kit import (ALL_LAYERS, apply_rules, load_instances, load_ontology,
                      load_shapes, load_vocabularies)

GRAPH = "https://data.example.com/graph/"  # named-graph IRIs live here
OUT = Path(__file__).parent / "out" / "kestrelford.nq"


def named_graphs() -> dict[str, Graph]:
    """Split the knowledge graph by origin: who owns it, how it changes."""
    graphs = {f"ontology/{layer}": load_ontology([layer]) for layer in ALL_LAYERS}
    graphs["vocabularies"] = load_vocabularies()
    graphs["shapes"] = load_shapes()
    instances = load_instances()
    graphs["instances"] = instances
    graphs["derived/rules"] = apply_rules(instances) - instances  # only new
    return graphs


def main() -> None:
    store = Store()  # an in-memory pyoxigraph dataset, used to write N-Quads
    for name, graph in named_graphs().items():
        target = NamedNode(GRAPH + name)
        store.load(graph.serialize(format="nt").encode(),
                   format=RdfFormat.N_TRIPLES, to_graph=target)
        print(f"{GRAPH + name:<55} {len(graph):>5} triples")
    OUT.parent.mkdir(exist_ok=True)
    store.dump(str(OUT), format=RdfFormat.N_QUADS)
    lines = OUT.read_text(encoding="utf-8").splitlines()
    print(f"wrote {OUT.name}: {len(lines)} quads, {OUT.stat().st_size:,} bytes")
    print("first quad:", lines[0][:66], "...")


if __name__ == "__main__":
    main()
