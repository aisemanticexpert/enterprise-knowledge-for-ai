# file: ch15_hybrid/hybrid_retrieval.py
"""Hybrid retrieval: dense vectors + BM25 + graph, fused with RRF.

Every retriever returns chunk ids, the same content-hash ids that the
graph uses, so fusion and de-duplication are simple dictionary work.
Run from the repository root:  python ch15_hybrid/hybrid_retrieval.py
"""
import math
import sys
from collections import Counter
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import (VectorIndex, build_evidence,  # noqa: E402
                                          label_index, link_entities, tokenize)
from ekai.ns import PREFIXES  # noqa: E402

DEPTH = 20     # candidates taken from each retriever
RRF_K = 60     # the constant from Cormack, Clarke and Buettcher (2009)
WEIGHTS = {"vector": 1.0, "bm25": 1.0, "graph": 1.0, "centrality": 0.3}
# Relationships the graph retriever may follow, in either direction.
RELATIONS = ("ins:hasPolicyHolder|^ins:hasPolicyHolder|ins:claimAgainst|"
             "^ins:claimAgainst|ins:hasCoverage|ins:hasExclusion|"
             "fin:ownedBy|^fin:ownedBy|fin:issuedBy|^fin:issuedBy")
GRAPH_QUERY = PREFIXES + """
SELECT ?chunk ?w WHERE {{
  VALUES ?seed {{ {seeds} }}
  ?seed ({relations})?/({relations})? ?node .  # up to two hops
  {{ ?node ev:supportedBy ?chunk . BIND(2 AS ?w) }}
  UNION {{ ?node rdfs:seeAlso/^ev:inDocument ?chunk . BIND(1 AS ?w) }}
}}"""


class BM25:
    """Okapi BM25 over pre-tokenised documents (k1=1.5, b=0.75)."""

    def __init__(self, docs: dict[str, list[str]], k1=1.5, b=0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.tf = {i: Counter(tokens) for i, tokens in docs.items()}
        self.avgdl = sum(map(len, docs.values())) / len(docs)
        df = Counter(t for tokens in docs.values() for t in set(tokens))
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query: str, k: int = DEPTH) -> list[tuple[str, float]]:
        scores = {}
        for i, tf in self.tf.items():
            norm = self.k1 * (1 - self.b + self.b * len(self.docs[i]) / self.avgdl)
            s = sum(self.idf[t] * tf[t] * (self.k1 + 1) / (tf[t] + norm)
                    for t in set(tokenize(query)) if t in tf)
            if s > 0:
                scores[i] = s
        return sorted(scores.items(), key=lambda x: (-x[1], x[0]))[:k]


def dedup(ids: list[str]) -> list[str]:
    """Keep the first (best) occurrence of every chunk id."""
    return list(dict.fromkeys(ids))


def ranks(scored: list[tuple[str, float]]) -> dict[str, int]:
    """Rank from 1; equal scores share a rank ("1224" competition ranking)."""
    out, previous, rank = {}, None, 0
    for position, (chunk_id, score) in enumerate(scored, start=1):
        if score != previous:
            rank, previous = position, score
        out.setdefault(chunk_id, rank)  # a repeated id keeps its best rank
    return out


def rrf(results: dict[str, list[tuple[str, float]]], weights: dict[str, float],
        k: int = RRF_K) -> list[tuple[str, float]]:
    """Weighted Reciprocal Rank Fusion: sum of w / (k + rank) per list."""
    fused: dict[str, float] = {}
    for source, scored in results.items():
        for chunk_id, rank in ranks(scored).items():
            fused[chunk_id] = fused.get(chunk_id, 0.0) + weights[source] / (k + rank)
    return sorted(fused.items(), key=lambda x: (-x[1], x[0]))


class HybridRetriever:
    def __init__(self):
        self.store, self.chunks, _ = build_evidence()
        chunks = list(self.chunks.values())
        self.vectors = VectorIndex(chunks)
        self.bm25 = BM25({c.id: tokenize(f"{c.section} {c.text}") for c in chunks})
        self.names = label_index(self.store)
        self.centrality = self._pagerank()

    def _pagerank(self) -> dict[str, float]:
        """PageRank over resources, chunks and documents (a generic prior)."""
        rows = self.store.query(PREFIXES + f"""SELECT ?a ?b WHERE {{
            {{ ?a ev:supportedBy ?b }} UNION {{ ?a ev:inDocument ?b }}
            UNION {{ ?a rdfs:seeAlso ?b }} UNION {{ ?a {RELATIONS} ?b }} }}""")
        graph = nx.Graph(sorted((r["a"], r["b"]) for r in rows))
        rank = nx.pagerank(graph)
        return {c: rank.get(f"https://data.example.com/chunk/{c}", 0.0)
                for c in self.chunks}

    def vector(self, question: str) -> list[tuple[str, float]]:
        return self.vectors.search(question, DEPTH)

    def lexical(self, question: str) -> list[tuple[str, float]]:
        return self.bm25.search(question, DEPTH)

    def graph(self, question: str) -> list[tuple[str, float]]:
        seeds = link_entities(question, self.names).values()
        if not seeds:
            return []  # no entity in the question: this retriever abstains
        query = GRAPH_QUERY.format(seeds=" ".join(f"<{s}>" for s in seeds),
                                   relations=RELATIONS)
        score = Counter()
        for row in self.store.query(query):  # one row per path: many dups
            score[row["chunk"].rsplit("/", 1)[-1]] += int(row["w"])
        return sorted(score.items(), key=lambda x: (-x[1], x[0]))[:DEPTH]

    def search(self, question: str, k: int = 5, centrality: bool = False):
        results = {"vector": self.vector(question),
                   "bm25": self.lexical(question), "graph": self.graph(question)}
        if centrality:  # one more ranked list: the candidates by PageRank
            pool = dedup([i for scored in results.values() for i, _ in scored])
            results["centrality"] = sorted(
                ((i, self.centrality[i]) for i in pool), key=lambda x: -x[1])
        return rrf(results, WEIGHTS)[:k]


if __name__ == "__main__":
    retriever = HybridRetriever()
    question = "What if Wrenfield Air pays a ransom without asking us first?"
    print(f"Q: {question}")
    for name in ("vector", "lexical", "graph"):
        top = getattr(retriever, name)(question)[:3]
        print(f"  {name:8}", " ".join(f"{i}({s:.2f})" for i, s in top))
    for chunk_id, score in retriever.search(question, k=3):
        c = retriever.chunks[chunk_id]
        print(f"  {score:.4f} {chunk_id} {c.doc[12:]} | {c.section}")
