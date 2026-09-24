# file: ch12_documents/vector_index.py
"""A small vector index whose ids are the chunk IRIs used in the graph.

Embeddings come from ekai.llm.embed when OPENAI_API_KEY is set (the real
API or the offline mock server). Without a key, a hashing embedder is used:
deterministic and free, good at word overlap, blind to synonyms.
"""
import hashlib
import json
import os
import re
from pathlib import Path

import numpy as np

HASH_DIMS = 512
STOP = set("a an and any are at be by do does for from if in is it of on or "
           "our the this to we will with you your".split())


def hashing_embed(texts: list[str], dims: int = HASH_DIMS) -> np.ndarray:
    """Feature hashing of words and word pairs into a signed vector."""
    vectors = np.zeros((len(texts), dims), dtype=np.float32)
    for row, text in enumerate(texts):
        words = [w for w in re.findall(r"[a-z0-9]+", text.lower())
                 if w not in STOP]
        for feature in words + [f"{a} {b}" for a, b in zip(words, words[1:])]:
            digest = int(hashlib.md5(feature.encode()).hexdigest(), 16)
            vectors[row, digest % dims] += 1.0 if digest >> 127 else -1.0
    return vectors


def embed_texts(texts: list[str], model: str | None = None):
    """Return (unit-length vectors, model name). Same model for queries!"""
    if model is None:
        model = "openai" if os.getenv("OPENAI_API_KEY") else f"hashing-{HASH_DIMS}"
    if model.startswith("hashing"):
        vectors = hashing_embed(texts)
    else:
        from ekai.llm import EMBED_MODEL, embed  # needs an API key or the mock
        model = EMBED_MODEL if model == "openai" else model
        vectors = np.array(embed(texts, model=model), dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms), model


class VectorIndex:
    def __init__(self, ids: list[str], vectors: np.ndarray, model: str):
        self.ids, self.vectors, self.model = ids, vectors, model

    @classmethod
    def build(cls, ids: list[str], texts: list[str]) -> "VectorIndex":
        vectors, model = embed_texts(texts)
        return cls(ids, vectors, model)

    def search(self, query: str, k: int = 3, allowed=None) -> list[tuple]:
        """Top-k (id, cosine score); `allowed` restricts the candidate ids."""
        q, _ = embed_texts([query], self.model)
        scores = self.vectors @ q[0]
        order = [i for i in np.argsort(-scores)
                 if allowed is None or self.ids[i] in allowed]
        return [(self.ids[i], float(scores[i])) for i in order[:k]]

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "chunk_vectors.npy", self.vectors)
        (folder / "chunk_ids.json").write_text(json.dumps(
            {"model": self.model, "ids": self.ids}, indent=1))

    @classmethod
    def load(cls, folder: Path) -> "VectorIndex":
        meta = json.loads((folder / "chunk_ids.json").read_text())
        return cls(meta["ids"], np.load(folder / "chunk_vectors.npy"),
                   meta["model"])
