# file: ch20_capstone/platform/ingest.py
"""Build everything the platform serves from: one N-Quads file, one chunk
table and one embedding matrix, all under ch20_capstone/out/."""
import json
import re

import numpy as np
from pyoxigraph import NamedNode, RdfFormat, Store
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from ekai.kit import (ALL_LAYERS, apply_rules, document_iri, load_instances,
                      load_ontology, load_shapes, load_vocabularies, validate)
from ekai.ns import COM, DATA, EV, FIN, INS, bind_all
from ekai.paths import DOCS_DIR

from . import OUT
from .retrieve import embed_texts

GRAPH = "https://data.example.com/graph/"
DOC_SUBJECT = {  # which product or concept each document is the wording for
    "commercial-property-policy": COM.CommercialPropertyPolicy,
    "cp-endorsement-flood": INS.Endorsement, "cyber-policy": COM.CyberPolicy,
    "homeowners-policy": INS.HomeownersPolicy,
    "wealth-investment-policy-statement": FIN.Portfolio}


def chunk_document(path) -> tuple[dict, list[dict]]:
    """Clause-level chunks with page and section (same ids as Chapters 17, 19)."""
    doc = path.stem.removeprefix("kestrelford-")
    meta = {"doc": doc, "file": path.name, "title": "", "version": ""}
    chunks, section, page = [], "", 1
    for n, block in enumerate(re.split(r"\n\s*\n", path.read_text("utf-8"))):
        block = block.strip()
        if found := re.match(r"<!-- page: (\d+) -->", block):
            page = int(found.group(1))
        elif block.startswith("# "):
            meta["title"] = block[2:]
        elif block.startswith("## "):
            section = block[3:]
        elif block:
            if not meta["version"]:
                found = re.match(r"(?:Form|Document|Endorsement) (.+?)\.\s", block)
                meta["version"] = found.group(1) if found else "unknown"
            clause = re.match(r"(\d+\.\d+)\s", block)
            ref = clause.group(1) if clause else f"p{n}"
            chunks.append({"chunk_id": f"{doc}:{ref}", "doc": doc, "page": page,
                           "section": section, "text": block})
    return meta, chunks


def evidence_graph(docs: list[tuple[dict, list[dict]]]) -> Graph:
    g = bind_all(Graph())
    run = DATA["activity/chunking-run-1"]
    g.add((run, RDF.type, EV.ExtractionActivity))
    for meta, chunks in docs:
        d = document_iri(meta["file"])
        g.add((d, RDF.type, EV.SourceDocument))
        g.add((d, DCTERMS.title, Literal(meta["title"])))
        g.add((d, EV.documentVersion, Literal(meta["version"])))
        g.add((d, DCTERMS.subject, DOC_SUBJECT[meta["doc"]]))
        for i, c in enumerate(chunks):
            node = DATA["chunk/" + c["chunk_id"].replace(":", "/")]
            for p, o in [(RDF.type, EV.Chunk), (EV.inDocument, d),
                         (EV.text, Literal(c["text"])),
                         (EV.chunkIndex, Literal(i, datatype=XSD.integer)),
                         (EV.pageNumber, Literal(c["page"], datatype=XSD.integer)),
                         (EV.sectionTitle, Literal(c["section"])),
                         (DCTERMS.identifier, Literal(c["chunk_id"])),
                         (PROV.wasGeneratedBy, run)]:
                g.add((node, p, o))
    return g


def ingest(use_api_embeddings: bool = False) -> dict:
    """Validate, enrich and export. Stops if the data breaks a SHACL shape."""
    instances = load_instances()
    conforms, _, report = validate(instances)
    if not conforms:
        raise SystemExit("Instance data fails SHACL validation:\n" + report)
    enriched = apply_rules(instances)
    docs = [chunk_document(p) for p in sorted(DOCS_DIR.glob("*.md"))]
    evidence = evidence_graph(docs)
    ok, _, report = validate(evidence, allow_warnings=True)
    if not ok:
        raise SystemExit("Evidence graph fails SHACL validation:\n" + report)
    graphs = {"ontology": load_ontology(ALL_LAYERS), "shapes": load_shapes(),
              "vocabularies": load_vocabularies(), "instances": instances,
              "derived/rules": enriched - instances, "evidence": evidence}
    store = Store()
    for name, g in graphs.items():
        store.load(g.serialize(format="nt").encode(), format=RdfFormat.N_TRIPLES,
                   to_graph=NamedNode(GRAPH + name))
    OUT.mkdir(exist_ok=True)
    store.dump(str(OUT / "platform.nq"), format=RdfFormat.N_QUADS)
    chunks = [c for _, cs in docs for c in cs]
    (OUT / "chunks.json").write_text(json.dumps(chunks, indent=1), "utf-8")
    vectors, embedder = embed_texts([c["text"] for c in chunks], use_api_embeddings)
    np.save(OUT / "embeddings.npy", vectors)
    stats = {name: len(g) for name, g in graphs.items()}
    stats.update(chunks=len(chunks), embedder=embedder, quads=len(store))
    (OUT / "manifest.json").write_text(json.dumps(stats, indent=1), "utf-8")
    return stats
