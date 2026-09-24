# file: ch07_layers/export_jsonld.py
"""Serialise one ontology layer as JSON-LD, prove the round trip is lossless,
and print the first term so you can see what a web developer would receive.

Usage:  python ch07_layers/export_jsonld.py [layer]   (default: commercial)
"""
import json
import sys
from pathlib import Path

from rdflib import Graph
from rdflib.compare import isomorphic

from ekai.paths import ONTOLOGY_DIR

CONTEXT = {  # short names for the JSON; the IRIs stay exactly the same
    "ent": "https://ontology.example.com/enterprise/",
    "ins": "https://ontology.example.com/insurance/",
    "com": "https://ontology.example.com/commercial/",
    "owl": "http://www.w3.org/2002/07/owl#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dcterms": "http://purl.org/dc/terms/",
}


def main() -> None:
    layer = sys.argv[1] if len(sys.argv) > 1 else "commercial"
    turtle = Graph().parse(ONTOLOGY_DIR / f"{layer}.ttl")
    text = turtle.serialize(format="json-ld", context=CONTEXT, indent=2)

    out = Path(__file__).parent / "out"
    out.mkdir(exist_ok=True)
    (out / f"{layer}.jsonld").write_text(text, encoding="utf-8")

    back = Graph().parse(data=text, format="json-ld")
    print(f"{layer}: {len(turtle)} triples; JSON-LD {len(text):,} characters; "
          f"round trip isomorphic: {isomorphic(turtle, back)}")

    nodes = json.loads(text)["@graph"]
    first = next(n for n in nodes if n.get("@id") == "com:CyberPolicy")
    definition = first["skos:definition"]["@value"]
    first["skos:definition"]["@value"] = definition[:45] + "..."  # for display
    print(json.dumps(first, indent=2))


if __name__ == "__main__":
    main()
