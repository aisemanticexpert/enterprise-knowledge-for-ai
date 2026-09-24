# Chapter 13 - GraphRAG Fundamentals

Local and global GraphRAG over the Kestrelford knowledge graph and policy wordings.

| File | What it does | API key? |
|---|---|---|
| `evidence_index.py` | Shared helper for Chapters 13-16: chunks `docs/*.md` (chunk id = content hash), offline hashing embedder (or OpenAI embeddings), vector index, loads graph + chunks + `ev:supportedBy` links into a `LocalStore`, entity linking, triple-to-sentence serialisation | No |
| `local_search.py` | Vector-only baseline, entity linking, k-hop neighbourhood expansion with SPARQL, subgraph to LLM context, optional answer | Optional (answer step) |
| `global_search.py` | Entity graph in networkx, Louvain communities, community reports, map-reduce global answer | Optional (LLM reports and answer) |

Run from the repository root:

```bash
python ch13_graphrag/local_search.py
python ch13_graphrag/global_search.py
```

Without `OPENAI_API_KEY` both programs run fully offline (hashing embedder, extractive
community reports) and skip only the LLM steps. They also run against the offline mock:
`python dev/mock_openai_server.py` and `OPENAI_API_KEY=sk-test OPENAI_BASE_URL=http://127.0.0.1:8765/v1`.
Set `EKAI_EMBEDDER=hash` to keep the offline embedder even when a key is set.
