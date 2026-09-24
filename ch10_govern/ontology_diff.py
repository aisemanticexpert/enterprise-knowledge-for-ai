# file: ch10_govern/ontology_diff.py
"""Compare two versions of an ontology and recommend the next version number.

Usage:  python ch10_govern/ontology_diff.py OLD.ttl NEW.ttl
        python ch10_govern/ontology_diff.py      (demo: insurance.ttl + CR-042)
Rules:  removing a term or changing its logical axioms  -> MAJOR
        adding or deprecating a term                     -> MINOR
        changing only labels or definitions              -> PATCH
Exit code 1 if NEW declares a different owl:versionInfo than recommended.
"""
import sys
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

from ekai.ns import bind_all
from ekai.paths import ONTOLOGY_DIR
from ontology_lint import PROPERTY_TYPES, declared

HERE = Path(__file__).parent
LEVELS = ["NONE", "PATCH", "MINOR", "MAJOR"]
LOGICAL = (RDF.type, RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain,
           RDFS.range, OWL.inverseOf, OWL.disjointWith, OWL.equivalentClass)
TEXTUAL = (RDFS.label, SKOS.definition)


def version(g: Graph) -> str:
    return str(g.value(g.value(None, RDF.type, OWL.Ontology), OWL.versionInfo))


def named(g: Graph, term, prop) -> set:
    """IRI values only; blank-node axioms need a canonical diff (ROBOT)."""
    return {o for o in g.objects(term, prop) if isinstance(o, URIRef)}


def compare(old: Graph, new: Graph) -> list[tuple[str, str, str]]:
    kinds = (OWL.Class, RDFS.Class, *PROPERTY_TYPES)
    before, after = declared(old, *kinds), declared(new, *kinds)
    qn = new.namespace_manager.qname
    out = [("MAJOR", qn(t), "removed") for t in sorted(before - after)]
    out += [("MINOR", qn(t), "added") for t in sorted(after - before)]
    for t in sorted(before & after):
        if new.value(t, OWL.deprecated) and not old.value(t, OWL.deprecated):
            repl = new.value(t, DCTERMS.isReplacedBy)
            out.append(("MINOR", qn(t), "deprecated" +
                        (f", replaced by {qn(repl)}" if repl else "")))
        for p in LOGICAL:
            if named(old, t, p) != named(new, t, p):
                out.append(("MAJOR", qn(t), f"{qn(p)} changed"))
        for p in TEXTUAL:
            if set(old.objects(t, p)) != set(new.objects(t, p)):
                out.append(("PATCH", qn(t), f"{qn(p)} changed"))
    return out


def bump(current: str, level: str) -> str:
    major, minor, patch = map(int, current.split("."))
    if level == "MAJOR":
        return f"{major + 1}.0.0"
    if level == "MINOR":
        return f"{major}.{minor + 1}.0"
    return f"{major}.{minor}.{patch + 1}" if level == "PATCH" else current


def demo_candidate() -> tuple[Graph, Graph]:
    """Apply change request CR-042 to a copy of the released layer."""
    old = bind_all(Graph()).parse(ONTOLOGY_DIR / "insurance.ttl")
    new = bind_all(Graph())
    new += old
    new.update((HERE / "examples" / "cr-042-sublimits.ru").read_text())
    out_dir = HERE / "out"
    out_dir.mkdir(exist_ok=True)
    path = out_dir / f"insurance-{version(new)}.ttl"
    new.serialize(path, format="turtle")
    print(f"Wrote {path.relative_to(HERE.parent)}")
    return old, new


if __name__ == "__main__":
    if len(sys.argv) == 3:
        old = bind_all(Graph()).parse(sys.argv[1], format="turtle")
        new = bind_all(Graph()).parse(sys.argv[2], format="turtle")
    else:
        old, new = demo_candidate()
    changes = compare(old, new)
    for level, term, what in changes:
        print(f"{level:<6} {term:<24} {what}")
    level = max((c[0] for c in changes), key=LEVELS.index, default="NONE")
    expected, declared_version = bump(version(old), level), version(new)
    ok = expected == declared_version
    print(f"{version(old)} -> {level} change -> {expected}; declared "
          f"{declared_version}: {'OK' if ok else 'VERSION MISMATCH'}")
    sys.exit(0 if ok else 1)
