# file: ch20_capstone/platform/retrieve.py
"""Hybrid retrieval: BM25 + vector + graph, fused with plain Reciprocal Rank
Fusion (Cormack et al., 2009). Every evidence item has a stable id."""
import hashlib
import json
import math
import re
from collections import Counter
from functools import lru_cache

import numpy as np
from pyoxigraph import RdfFormat

from ekai.ns import DATA, PREFIXES
from ekai.store import LocalStore, get_store

from . import OUT

STOP = set("a an and any are as at be by for from in is it of on or the to "
           "what when which who with does do how our we you your".split())
WEIGHTS = {"bm25": 1.0, "vector": 1.0, "graph": 2.0}  # simple per-source weights
ID_PATTERN = r"\b(?:POL|CLM|END|PF|POS|INST|COV|EXC|ACC)-[A-Z0-9-]*\d\b"


def core(name: str) -> str:
    """'Brambleway Retail Inc' -> 'brambleway retail' for name matching."""
    return re.sub(r"\s+(inc|ltd|plc|llc|gmbh|ag)\.?$", "", name.lower().strip())


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


def embed_texts(texts: list[str], use_api: bool = False):
    """Real embeddings through ekai.llm, or an offline hashing stand-in."""
    if use_api:
        from ekai.llm import EMBED_MODEL, embed
        vectors = [v for i in range(0, len(texts), 100)
                   for v in embed(texts[i:i + 100])]
        m, name = np.array(vectors, dtype=np.float32), EMBED_MODEL
    else:  # signed feature hashing of words and word pairs, 512 dims
        m, name = np.zeros((len(texts), 512), dtype=np.float32), "hashing-512"
        for row, text in enumerate(texts):
            words = tokens(text)
            for w in words + [a + "_" + b for a, b in zip(words, words[1:])]:
                h = int(hashlib.md5(w.encode()).hexdigest(), 16)
                m[row, h % 512] += 1.0 if (h >> 64) & 1 else -1.0
    norms = np.linalg.norm(m, axis=1, keepdims=True)
    return m / np.where(norms == 0, 1, norms), name


class Retriever:
    def __init__(self):
        if not (OUT / "platform.nq").exists():
            raise SystemExit("Run `python -m ch20_capstone.platform ingest` first.")
        self.chunks = json.loads((OUT / "chunks.json").read_text("utf-8"))
        self.by_id = {c["chunk_id"]: c for c in self.chunks}
        self.vectors = np.load(OUT / "embeddings.npy")
        self.embedder = json.loads((OUT / "manifest.json").read_text())["embedder"]
        self.docs = [Counter(tokens(c["text"])) for c in self.chunks]
        self.avg = sum(sum(d.values()) for d in self.docs) / len(self.docs)
        self.df = Counter(t for d in self.docs for t in d)
        self.store = get_store()
        if self.store.count() == 0:  # a remote store is loaded by its own tools
            if not isinstance(self.store, LocalStore):
                raise SystemExit("The store is empty: bulk load out/platform.nq.")
            self.store.ox.bulk_load(path=str(OUT / "platform.nq"),
                                    format=RdfFormat.N_QUADS)

    def bm25(self, question: str, k: int) -> list[str]:
        n, scores = len(self.docs), []
        for d, chunk in zip(self.docs, self.chunks):
            norm, s = 1.5 * (0.25 + 0.75 * sum(d.values()) / self.avg), 0.0
            for t in set(tokens(question)):
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                s += idf * d[t] * 2.5 / (d[t] + norm)
            scores.append((s, chunk["chunk_id"]))
        return [cid for s, cid in sorted(scores, reverse=True)[:k] if s > 0]

    def vector(self, question: str, k: int) -> list[str]:
        q, _ = embed_texts([question], self.embedder != "hashing-512")
        sims = self.vectors @ q[0]
        return [self.chunks[i]["chunk_id"] for i in np.argsort(-sims)[:k]]

    def graph(self, question: str, k: int) -> list[str]:
        """Link identifiers and party names in the question to graph nodes,
        then return their one-hop facts and chunks of their documents."""
        ids = set(re.findall(ID_PATTERN, question.upper()))
        rows = self.store.query(PREFIXES + """
            SELECT ?s ?key WHERE {
              { ?s ins:policyNumber|ent:identifier ?key }
              UNION { ?s a/rdfs:subClassOf* ent:Party ; ent:name ?key } }""")
        text = question.lower()
        linked = [r["s"] for r in rows if r["key"].upper() in ids
                  or (len(core(r["key"])) > 6 and core(r["key"]) in text)]
        hits = [f"graph:{iri.removeprefix(str(DATA))}" for iri in linked]
        for iri in linked:  # documents whose subject is the entity's type
            docs = self.store.query(PREFIXES + f"""
                SELECT DISTINCT ?id WHERE {{ <{iri}> a/rdfs:subClassOf* ?t .
                  ?d dcterms:subject ?t . ?c ev:inDocument ?d ;
                  dcterms:identifier ?id }}""")
            doc_ids = {r["id"] for r in docs}
            hits += [c for c in self.bm25(question, 50) if c in doc_ids][:3]
        return list(dict.fromkeys(hits))[:k]

    def facts(self, iri: str) -> str:
        rows = self.store.query(PREFIXES + f"""
            SELECT ?p ?o ?label WHERE {{ <{iri}> ?p ?o .
              OPTIONAL {{ ?o rdfs:label|skos:prefLabel|ent:name ?label }}
              FILTER (?p NOT IN (prov:wasDerivedFrom, rdfs:seeAlso)) }}
            ORDER BY ?p LIMIT 40""")
        parts = [f"{r['p'].rsplit('/', 1)[-1].rsplit('#', 1)[-1]}: "
                 f"{r.get('label', r['o'].rsplit('/', 1)[-1])}" for r in rows]
        return f"Graph facts for {iri.rsplit('/', 1)[-1]}: " + "; ".join(parts)

    def retrieve(self, question: str, k: int = 6, depth: int = 20) -> list[dict]:
        """Weighted RRF over three ranked lists: sum of weight / (60 + rank)."""
        lists = {"bm25": self.bm25(question, depth),
                 "vector": self.vector(question, depth),
                 "graph": self.graph(question, depth)}
        fused: dict[str, float] = {}
        for name, ranked in lists.items():
            for rank, item in enumerate(ranked, start=1):
                fused[item] = fused.get(item, 0.0) + WEIGHTS[name] / (60 + rank)
        best = sorted(fused, key=fused.get, reverse=True)[:k]
        return [{"id": i, "score": round(fused[i], 4),
                 "sources": [n for n, r in lists.items() if i in r],
                 "text": self.facts(str(DATA) + i[6:]) if i.startswith("graph:")
                 else self.by_id[i]["text"]} for i in best]


@lru_cache(maxsize=1)
def retriever() -> Retriever:
    return Retriever()
