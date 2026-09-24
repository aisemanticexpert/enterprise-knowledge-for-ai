# file: ch13_graphrag/evidence_index.py
"""Shared evidence helpers for Chapters 13-16: chunks, embeddings, one store.

    load_chunks()         cut docs/*.md into chunks (id = content hash)
    embed_texts(texts)    OpenAI embeddings, or an offline hashing embedder
    VectorIndex           cosine search over chunk embeddings
    build_evidence()      LocalStore with the knowledge graph, the chunks and
                          ev:supportedBy / rdfs:seeAlso links between them
    label_index(), link_entities()   names in a question -> graph IRIs
"""
import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, RDF, RDFS, XSD

from ekai.kit import document_iri, load_knowledge_graph
from ekai.ns import COM, DATA, ENT, EV, FIN, INS, PREFIXES, bind_all
from ekai.paths import DOCS_DIR
from ekai.store import LocalStore

MAX_WORDS = 80  # a chunk grows paragraph by paragraph up to about this size
STOP = set("a an and any are as at be by for from in is it of on or our the "
           "to we what which who with you your does do has have how this".split())


@dataclass
class Chunk:
    id: str        # content hash: the same id in the vector index and graph
    doc: str       # document file stem, e.g. kestrelford-cyber-policy
    title: str     # document title
    section: str   # heading of the section the chunk belongs to
    page: int      # page on which the chunk starts
    index: int     # position in the document, from 0
    text: str


def chunk_document(path: Path) -> list[Chunk]:
    """Split one Markdown wording by section, then by paragraphs."""
    lines = Path(path).read_text(encoding="utf-8").splitlines()
    title = lines[0].lstrip("# ").strip()
    section, page, chunks, buf, buf_page = "Preamble", 1, [], [], 1

    def flush():
        if buf:
            text = "\n".join(buf).replace("**", "")
            digest = hashlib.sha256(f"{path.stem}\n{text}".encode()).hexdigest()
            chunks.append(Chunk("ck-" + digest[:12], path.stem, title, section,
                                buf_page, len(chunks), text))
            buf.clear()

    for para in "\n".join(lines[1:]).split("\n\n"):
        para = para.strip()
        if m := re.fullmatch(r"<!-- page: (\d+) -->", para):
            page = int(m.group(1))
        elif para.startswith("## "):
            flush()
            section = para[3:].strip()
        elif para:
            words = sum(len(p.split()) for p in buf)
            if buf and words + len(para.split()) > MAX_WORDS:
                flush()
            if not buf:
                buf_page = page
            buf.append(para)
    flush()
    return chunks


def load_chunks(docs_dir: Path = DOCS_DIR) -> list[Chunk]:
    return [c for p in sorted(Path(docs_dir).glob("*.md")) for c in chunk_document(p)]


def tokenize(text: str) -> list[str]:
    """Lower-case words; keeps ids such as pol-1001 and clause numbers 4.5."""
    words = re.findall(r"[a-z0-9]+(?:[.\-][a-z0-9]+)*", text.lower())
    return [w for w in words if w not in STOP]


class HashEmbedder:
    """Offline stand-in for an embedding model: hashed words and character
    trigrams, log-scaled and normalised. Deterministic, but not semantic."""

    def __init__(self, dims: int = 1024):
        self.dims = dims

    def _features(self, text: str):
        for word in tokenize(text):
            yield word, 1.0
            padded = f"#{word}#"
            for i in range(len(padded) - 2):
                yield padded[i:i + 3], 0.3

    def encode(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), self.dims))
        for row, text in enumerate(texts):
            for feature, weight in self._features(text):
                h = int(hashlib.md5(feature.encode()).hexdigest(), 16)
                out[row, h % self.dims] += weight * (1 if h & 1 << 64 else -1)
        out = np.sign(out) * np.log1p(np.abs(out))
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def embed_texts(texts: list[str]) -> np.ndarray:
    """EKAI_EMBEDDER=openai|hash (default: openai when a key is set)."""
    default = "openai" if os.getenv("OPENAI_API_KEY") else "hash"
    if os.getenv("EKAI_EMBEDDER", default) == "openai":
        from ekai.llm import embed
        vectors = np.array(embed(texts), dtype=float)
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
    return HashEmbedder().encode(texts)


class VectorIndex:
    """Exact cosine search. Swap for a vector database in production."""

    def __init__(self, chunks: list[Chunk]):
        self.ids = [c.id for c in chunks]
        self.matrix = embed_texts([f"{c.section}\n{c.text}" for c in chunks])

    def search(self, query: str, k: int = 5) -> list[tuple[str, float]]:
        scores = self.matrix @ embed_texts([query])[0]
        top = np.argsort(-scores)[:k]
        return [(self.ids[i], round(float(scores[i]), 3)) for i in top]


# Which wording each kind of agreement is issued on (the policy "form").
WORDINGS = {COM.CommercialPropertyPolicy: "kestrelford-commercial-property-policy",
            COM.CyberPolicy: "kestrelford-cyber-policy",
            INS.HomeownersPolicy: "kestrelford-homeowners-policy",
            FIN.Portfolio: "kestrelford-wealth-investment-policy-statement"}


def chunk_graph(chunks: list[Chunk]) -> Graph:
    """Documents and chunks as RDF, using the ev: evidence ontology."""
    g = bind_all(Graph())
    for c in chunks:
        doc, node = document_iri(c.doc + ".md"), DATA[f"chunk/{c.id}"]
        g.add((doc, RDF.type, EV.SourceDocument))
        g.add((doc, DCTERMS.title, Literal(c.title)))
        form = re.search(r"(?:END|KF|KW)-[\w-]+(?: \(\d\d/\d\d\))?", c.title + c.text)
        if c.index == 0 and form:
            g.add((doc, EV.documentVersion, Literal(form.group(0))))
        g.add((node, RDF.type, EV.Chunk))
        g.add((node, EV.inDocument, doc))
        g.add((node, EV.text, Literal(c.text)))
        g.add((node, EV.sectionTitle, Literal(c.section)))
        g.add((node, EV.pageNumber, Literal(c.page, datatype=XSD.integer)))
        g.add((node, EV.chunkIndex, Literal(c.index, datatype=XSD.integer)))
    return g


def link_evidence(kg: Graph, chunks: list[Chunk]) -> Graph:
    """Deterministic stand-in for Chapter 12's extraction links:
    policy -> wording (rdfs:seeAlso); resource -> chunk (ev:supportedBy)
    when a chunk quotes its identifier, clause number or coverage heading."""
    g = bind_all(Graph())
    wording = {}
    for cls, stem in WORDINGS.items():
        for s in kg.subjects(RDF.type, cls):
            wording[s] = stem
            g.add((s, RDFS.seeAlso, document_iri(stem + ".md")))
    for s, doc in kg.subject_objects(RDFS.seeAlso):  # endorsements
        wording[s] = Path(str(doc)).name
    for c in chunks:
        node = DATA[f"chunk/{c.id}"]
        for p in (INS.policyNumber, ENT.identifier):
            for s, ident in kg.subject_objects(p):
                if re.search(rf"\b{re.escape(str(ident))}\b", c.text):
                    g.add((s, EV.supportedBy, node))
        for pol, exc in kg.subject_objects(INS.hasExclusion):
            clause = str(kg.value(exc, INS.clauseReference)).split()[-1]
            if wording.get(pol) == c.doc and re.search(rf"^{clause} ", c.text, re.M):
                g.add((exc, EV.supportedBy, node))
        for pol, cov in kg.subject_objects(INS.hasCoverage):
            name = re.escape(str(kg.value(cov, ENT.name)))
            if wording.get(pol) == c.doc and re.search(rf"\d {name}\.", c.text):
                g.add((cov, EV.supportedBy, node))
    return g


def build_evidence():
    """Return (store, chunks by id, knowledge graph) ready for retrieval."""
    kg, chunks = load_knowledge_graph(with_rules=True), load_chunks()
    store = LocalStore()
    for graph in (kg, chunk_graph(chunks), link_evidence(kg, chunks)):
        store.load_graph(graph)
    return store, {c.id: c for c in chunks}, kg


LINKABLE = ("party", "policy", "claim", "endorsement", "portfolio", "instrument")
SUFFIX = re.compile(r"\s+(inc|ltd|plc|llc|gmbh|pvt ltd)$")


def label_index(store) -> dict[str, str]:
    """Lower-case name or identifier -> IRI, for the kinds worth linking."""
    rows = store.query(PREFIXES + """SELECT ?s ?name WHERE {
        { ?s rdfs:label ?name } UNION { ?s ent:name ?name }
        UNION { ?s ent:identifier ?name } }""")
    index = {}
    for row in rows:
        kind = row["s"].removeprefix(str(DATA)).split("/")[0]
        if kind in LINKABLE:
            name = row["name"].lower()
            index[name] = index[SUFFIX.sub("", name)] = row["s"]
    return index


def link_entities(question: str, index: dict[str, str]) -> dict[str, str]:
    """Longest names first; a matched span cannot be matched again."""
    text, found = question.lower(), {}
    for name in sorted(index, key=len, reverse=True):
        m = re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text)
        if m:
            found[question[m.start():m.end()]] = index[name]
            text = text[:m.start()] + "#" * len(name) + text[m.end():]
    return found


def labels_for(store, iris) -> dict[str, str]:
    """IRI -> readable label (rdfs:label, skos:prefLabel or ent:name)."""
    if not iris:
        return {}
    values = " ".join(f"<{i}>" for i in iris)
    rows = store.query(PREFIXES + f"""SELECT ?x ?l WHERE {{ VALUES ?x {{ {values} }}
        ?x rdfs:label|skos:prefLabel|ent:name ?l .
        FILTER (lang(?l) = "" || langMatches(lang(?l), "en")) }}""")
    labels = {row["x"]: row["l"] for row in rows}
    return {i: labels.get(i, i.rstrip("/").split("/")[-1]) for i in iris}


def verbalise(triples, labels: dict[str, str]) -> list[str]:
    """(s, p, o, o_is_iri) -> one plain sentence per triple."""
    out = []
    for s, p, o, o_is_iri in triples:
        subject = labels.get(s, s)
        if p == str(RDF.type):
            out.append(f"{subject} has type {labels.get(o, o)}.")
        elif o_is_iri:
            out.append(f"{subject} {labels.get(p, p)} {labels.get(o, o)}.")
        else:
            out.append(f"{subject} {labels.get(p, p)}: {o}.")
    return out
