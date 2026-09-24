# Chapter 12 - From Documents to Evidence Graphs

| File | What it does | API key? |
|---|---|---|
| `chunker.py` | Structure-aware chunking (headings, page markers, paragraphs), versions, content-hash ids | No |
| `vector_index.py` | Vector index whose ids are chunk IRIs; `ekai.llm.embed` or an offline hashing embedder | Optional |
| `build_evidence_graph.py` | Evidence graph with PROV-O, clause linking, SHACL, LocalStore, citation and vector queries | Optional |
| `evidence-extra-shapes.ttl` | Extra SHACL evidence rules (id pattern, version, page, clause-in-chunk, exclusion support) | No |
| `clause_for_exclusion.rq` | SPARQL: which clause supports this exclusion? | No |

Run from the repository root:

```bash
python ch12_documents/chunker.py
python ch12_documents/build_evidence_graph.py
```

Without `OPENAI_API_KEY` the hashing embedder is used (fully offline). With a key, or with
the offline mock server (`source dev/run_mock.sh`), chunks are embedded with
`text-embedding-3-small`. Vectors and ids are saved to `ch12_documents/out/`.
