# Chapter 15 - Hybrid Retrieval and Rank Fusion

| File | What it does | API key? |
|---|---|---|
| `hybrid_retrieval.py` | Dense vector search, a small BM25, graph retrieval (SPARQL over facts linked to chunks), weighted Reciprocal Rank Fusion (k=60), PageRank centrality as one extra ranked list, de-duplication by chunk id | No (optional OpenAI embeddings) |
| `eval_retrieval.py` | 18 labelled questions; recall@5 and MRR for vector, BM25, graph and hybrid retrieval | No |

Run from the repository root:

```bash
python ch15_hybrid/hybrid_retrieval.py
python ch15_hybrid/eval_retrieval.py
```

The numbers printed in the book come from the offline hashing embedder (no key set).
With `OPENAI_API_KEY` set the vector retriever uses real embeddings and the numbers change;
`EKAI_EMBEDDER=hash` forces the offline embedder. Both programs also run against the
offline mock (`OPENAI_API_KEY=sk-test OPENAI_BASE_URL=http://127.0.0.1:8765/v1`).
