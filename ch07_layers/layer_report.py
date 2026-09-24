# file: ch07_layers/layer_report.py
"""Modularity report for the ontology layers: size, imports and every
reference a layer makes to another layer's namespace.

Checks two layering rules:
  1. a layer may use another Kestrelford namespace only if it imports that
     layer, directly or through another import (owl:imports closure);
  2. dependencies point downwards: the enterprise layer depends on nothing.
"""
from collections import Counter

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF

from ekai.ns import ALN, COM, ENT, EV, FIN, INS, VOC
from ekai.paths import ONTOLOGY_DIR

LAYERS = {  # file stem -> the namespace the layer owns
    "enterprise": ENT, "insurance": INS, "finance": FIN, "commercial": COM,
    "evidence": EV, "alignment": ALN, "vocabularies": VOC,
}
KINDS = {"classes": OWL.Class, "object": OWL.ObjectProperty,
         "datatype": OWL.DatatypeProperty}


def owner(term) -> str | None:
    """The layer whose namespace contains this IRI, if any."""
    for layer, ns in LAYERS.items():
        if isinstance(term, URIRef) and term.startswith(str(ns)):
            return layer
    return None


def load_layers() -> dict[str, Graph]:
    return {name: Graph().parse(ONTOLOGY_DIR / f"{name}.ttl") for name in LAYERS}


def import_closure(graphs: dict[str, Graph]) -> dict[str, set[str]]:
    """Layer -> every layer it imports, directly or transitively."""
    by_iri = {str(g.value(predicate=RDF.type, object=OWL.Ontology)): name
              for name, g in graphs.items()}
    direct = {name: {by_iri[str(o)] for o in g.objects(None, OWL.imports)}
              for name, g in graphs.items()}
    closure = {}
    for name in graphs:
        seen, todo = set(), list(direct[name])
        while todo:
            layer = todo.pop()
            if layer not in seen:
                seen.add(layer)
                todo.extend(direct[layer])
        closure[name] = seen
    return closure


def main() -> None:
    graphs = load_layers()
    closure = import_closure(graphs)
    print(f"{'layer':13}{'classes':>8}{'object':>7}{'data':>6}{'triples':>8}"
          "  references to other layers")
    problems = []
    for name, g in graphs.items():
        sizes = [len(set(g.subjects(RDF.type, k))) for k in KINDS.values()]
        refs = Counter(owner(t) for triple in g for t in triple
                       if owner(t) not in (None, name))
        used = ", ".join(f"{layer} {n}" for layer, n in sorted(refs.items()))
        print(f"{name:13}{sizes[0]:8}{sizes[1]:7}{sizes[2]:6}{len(g):8}"
              f"  {used or '-'}")
        for layer in refs:
            if layer not in closure[name]:
                problems.append(f"{name} uses {layer} terms but does not "
                                f"import it")
    if closure["enterprise"]:
        problems.append("enterprise layer must not import other layers")
    print("\nImport closure:")
    for name, layers in closure.items():
        print(f"  {name:13} -> {', '.join(sorted(layers)) or '(none)'}")
    print("\nLayering problems:", *(problems or ["none"]), sep="\n  ")


if __name__ == "__main__":
    main()
