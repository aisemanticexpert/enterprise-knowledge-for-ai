# file: ch08_standards/check_external_iris.py
"""Check that every external IRI in an alignment file really exists in the
release of the standard we align to. A mistyped or retired IRI raises no
error anywhere else: it just silently links to nothing.

Usage:  python ch08_standards/check_external_iris.py [alignment.ttl]
Downloads are cached in ch08_standards/out/cache/. W3C vocabularies (PROV-O,
SKOS, Dublin Core) are checked offline against rdflib's built-in term lists.
"""
import sys
import urllib.request
from pathlib import Path

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, PROV, SKOS

from ekai.paths import ONTOLOGY_DIR

CACHE = Path(__file__).parent / "out" / "cache"
FIBO = "https://spec.edmcouncil.org/fibo/ontology/"
FIBO_RAW = "https://raw.githubusercontent.com/edmcouncil/fibo/master_2026Q2/"
GIST = "https://w3id.org/semanticarts/ns/ontology/gist/"
GIST_RAW = ("https://raw.githubusercontent.com/semanticarts/gist/v14.1.0/"
            "ontologies/gistCore.ttl")
SCHEMA = "https://schema.org/"
SCHEMA_RAW = ("https://raw.githubusercontent.com/schemaorg/schemaorg/main/data/"
              "releases/30.1/schemaorg-current-https.ttl")
BUILT_IN = [PROV, SKOS, DCTERMS]  # rdflib DefinedNamespaces: closed term lists
OURS = ("https://ontology.example.com/", "http://www.w3.org/2002/07/owl#",
        "http://www.w3.org/2000/01/rdf-schema#",
        "http://www.w3.org/1999/02/22-rdf-syntax-ns#")


def source_for(iri: str) -> tuple[str, str, str] | None:
    """(label, download URL, rdflib format) of the release defining an IRI."""
    if iri.startswith(FIBO):
        module = iri[len(FIBO):].rsplit("/", 1)[0]  # e.g. FND/Agreements/Agreements
        label = f"FIBO 2026Q2 {module.rsplit('/', 1)[-1]}"
        return label, f"{FIBO_RAW}{module}.rdf", "xml"
    if iri.startswith(GIST):
        return "gist 14.1.0", GIST_RAW, "turtle"
    if iri.startswith(SCHEMA):
        return "schema.org 30.1", SCHEMA_RAW, "turtle"
    return None


def load(url: str, fmt: str) -> Graph:
    """Download once into the cache, then parse from disk."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / url.split("://", 1)[1].replace("/", "_")
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            path.write_bytes(response.read())
    return Graph().parse(path, format=fmt)


def main() -> None:
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ONTOLOGY_DIR / "alignment.ttl"
    g = Graph().parse(target)
    external = sorted({str(t) for triple in g for t in triple
                       if isinstance(t, URIRef) and not str(t).startswith(OURS)})
    releases: dict[str, Graph | None] = {}
    problems = unchecked = 0
    for iri in external:
        built_in = next((ns for ns in BUILT_IN if iri.startswith(str(ns._NS))), None)
        if built_in is not None:
            ok, where = URIRef(iri) in built_in, "rdflib term list"
        elif (source := source_for(iri)) is None:
            print(f"SKIP     {iri}  (no known source; licence or other link)")
            continue
        else:
            label, url, fmt = source
            if url not in releases:
                try:
                    releases[url] = load(url, fmt)
                except OSError as err:
                    releases[url] = None
                    print(f"         could not download {label}: {err}")
            release = releases[url]
            if release is None:
                print(f"UNCHECKED {g.qname(iri)}")
                unchecked += 1
                continue
            ok, where = (URIRef(iri), None, None) in release, label
        problems += not ok
        print(f"{'OK' if ok else 'MISSING':8} {g.qname(iri):36} {where}")
    print(f"\n{len(external)} external IRIs, {problems} missing, "
          f"{unchecked} unchecked")


if __name__ == "__main__":
    main()
