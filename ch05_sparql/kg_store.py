# file: ch05_sparql/kg_store.py
"""Build a pyoxigraph store holding the Kestrelford graph in named graphs.

Every Chapter 5 program imports build_store() and show() from here.
"""
from ekai.kit import (ALL_LAYERS, apply_rules, load_instances, load_ontology,
                      load_vocabularies)
from ekai.ns import DATA
from ekai.store import LocalStore

# One named graph per kind of knowledge, so we can ask "where did this come from?"
GRAPHS = {
    "ontology": str(DATA["graph/ontology"]),    # classes and properties
    "vocab": str(DATA["graph/vocab"]),          # SKOS reference data
    "instances": str(DATA["graph/instances"]),  # facts mapped from the CSVs
    "derived": str(DATA["graph/derived"]),      # triples added by SHACL rules
}


def build_store() -> LocalStore:
    """Load ontology, vocabularies, instances and rule output into a store."""
    store = LocalStore()
    instances = load_instances()
    derived = apply_rules(instances) - instances  # only the new triples
    store.load_graph(load_ontology(ALL_LAYERS), GRAPHS["ontology"])
    store.load_graph(load_vocabularies(), GRAPHS["vocab"])
    store.load_graph(instances, GRAPHS["instances"])
    store.load_graph(derived, GRAPHS["derived"])
    return store


def short(value: str, width: int = 44) -> str:
    """Shorten for printing: IRIs to their last segment, long text to width."""
    if value.startswith("http"):
        value = value.rstrip("/").rsplit("/", 1)[-1].rsplit("#", 1)[-1]
    return value if len(value) <= width else value[:width - 3] + "..."


def show(rows: list[dict], columns: list[str] | None = None) -> None:
    """Print SELECT results as a simple fixed-width table."""
    if not rows:
        print("(no rows)")
        return
    columns = columns or list(rows[0])
    cells = [[short(row.get(c, "")) for c in columns] for row in rows]
    widths = [max(len(c), *(len(r[i]) for r in cells))
              for i, c in enumerate(columns)]
    for line in [columns, *cells]:
        print("  ".join(v.ljust(w) for v, w in zip(line, widths)).rstrip())
