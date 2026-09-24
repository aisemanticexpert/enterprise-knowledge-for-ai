# file: ch10_govern/ontology_lint.py
"""An OOPS!-style pitfall scanner for our own ontology terms.

Usage:  python ch10_govern/ontology_lint.py [file.ttl ...]
With no files it checks every kit layer. Exit code 1 if any ERROR is found,
so the script can gate a pull request in CI.
"""
import re
import sys
from dataclasses import dataclass

import networkx as nx
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

from ekai.kit import ALL_LAYERS, load_ontology

OURS = "https://ontology.example.com/"
PROPERTY_TYPES = (OWL.ObjectProperty, OWL.DatatypeProperty,
                  OWL.AnnotationProperty, RDF.Property)
CLASS_REFS = (RDFS.domain, RDFS.range, RDFS.subClassOf, OWL.someValuesFrom,
              OWL.allValuesFrom, OWL.disjointWith, OWL.equivalentClass)


@dataclass
class Finding:
    level: str  # ERROR fails the build; WARN is reported for review
    check: str
    term: str
    message: str


def ours(term) -> bool:
    return isinstance(term, URIRef) and str(term).startswith(OURS)


def declared(g: Graph, *types) -> set:
    return {s for t in types for s in g.subjects(RDF.type, t) if ours(s)}


def short(g: Graph, term) -> str:
    return term.n3(g.namespace_manager)


def lint(g: Graph) -> list[Finding]:
    found = []

    def report(level, check, term, message):
        found.append(Finding(level, check, short(g, term), message))

    classes = declared(g, OWL.Class, RDFS.Class)
    props = declared(g, *PROPERTY_TYPES)
    for term in sorted(classes | props):  # 1. documentation
        if g.value(term, RDFS.label) is None:
            report("ERROR", "label", term, "no rdfs:label")
        if g.value(term, SKOS.definition) is None:
            report("ERROR", "definition", term, "no skos:definition")
    used = {p for p in g.predicates() if ours(p)}  # 2. undeclared terms
    used |= {p for p in g.objects(None, OWL.onProperty) if ours(p)}
    for term in sorted(used - props):
        report("ERROR", "undeclared", term, "property used but not declared")
    referenced = {o for p in CLASS_REFS for o in g.objects(None, p) if ours(o)}
    for term in sorted(referenced - classes - props):
        report("ERROR", "undeclared", term, "class used but not declared")
    for prop in sorted(props):  # 3. domain and range sanity
        ranges = list(g.objects(prop, RDFS.range))
        is_data = (prop, RDF.type, OWL.DatatypeProperty) in g
        for rng in ranges:
            literal_range = str(rng).startswith(str(XSD)) or rng == RDFS.Literal
            if is_data != literal_range:
                report("ERROR", "range", prop,
                       f"{'datatype' if is_data else 'object'} property "
                       f"with range {short(g, rng)}")
        for axis in (RDFS.domain, RDFS.range):
            if len(list(g.objects(prop, axis))) > 1:
                report("WARN", "multiple", prop,
                       f"several {short(g, axis)} axioms = intersection")
    tree = nx.DiGraph((s, o) for s, o in g.subject_objects(RDFS.subClassOf)
                      if ours(s) and ours(o))
    for cycle in nx.simple_cycles(tree):  # 4. cycles in the hierarchy
        report("ERROR", "cycle", cycle[0], "cycle " +
               " -> ".join(c.split("/")[-1] for c in cycle + cycle[:1]))
    children = set(g.objects(None, RDFS.subClassOf))
    parents = set(g.subjects(RDFS.subClassOf, None))
    for cls in sorted(classes - children - parents - referenced):  # 5. orphans
        report("WARN", "orphan", cls, "no parent, no children, never used")
    for term in sorted(classes):  # 6. naming conventions
        if not re.fullmatch(r"[A-Z][A-Za-z0-9]*", term.split("/")[-1]):
            report("WARN", "naming", term, "class names are UpperCamelCase")
    for term in sorted(props):
        if not re.fullmatch(r"[a-z][A-Za-z0-9]*", term.split("/")[-1]):
            report("WARN", "naming", term, "property names are lowerCamelCase")
    for term in sorted(g.subjects(OWL.deprecated, None)):  # 7. deprecation
        if ours(term) and g.value(term, DCTERMS.isReplacedBy) is None:
            report("WARN", "deprecated", term,
                   "deprecated, no dcterms:isReplacedBy")
    return found


if __name__ == "__main__":
    if len(sys.argv) > 1:
        graph = Graph()
        for path in sys.argv[1:]:
            graph.parse(path, format="turtle")
    else:
        graph = load_ontology(ALL_LAYERS)
    findings = lint(graph)
    for f in findings:
        print(f"{f.level:<5} {f.check:<10} {f.term:<22} {f.message}")
    errors = sum(f.level == "ERROR" for f in findings)
    print(f"{len(findings)} finding(s), {errors} error(s)")
    sys.exit(1 if errors else 0)
