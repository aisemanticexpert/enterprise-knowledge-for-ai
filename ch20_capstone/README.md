# Chapter 20 - Capstone: The Kestrelford Enterprise Knowledge Platform

The package `ch20_capstone/platform` assembles the whole book: validated and
rule-enriched graph, evidence graph from documents, hybrid retrieval (BM25 +
vector + graph, plain weighted RRF), SPARQL templates, grounded answers with
citation checks, a front door, and evaluation on the Chapter 19 golden set.

| File | What it does | API key? |
|---|---|---|
| `platform/ingest.py` | Validate, apply rules, chunk docs, evidence graph, embeddings, N-Quads | Only with `--api-embeddings` |
| `platform/retrieve.py` | BM25, vector and graph retrieval; weighted RRF | No |
| `platform/answer.py` | Grounded answers, citation and quote checks, refusals | Only with `--llm` |
| `platform/frontdoor.py` | Routing: concept, SPARQL template or documents | Only with `--llm` |
| `platform/evaluate.py` | Golden-set metrics for the platform | No |
| `platform/__main__.py` | Command line: `ingest`, `ask`, `eval` | - |
| `Dockerfile`, `docker-compose.yml` | Container build; platform + Oxigraph server | - |

Run from the repository root:

```bash
python -m ch20_capstone.platform ingest
python -m ch20_capstone.platform ask "How soon must a cyber incident be notified?"
python -m ch20_capstone.platform ask "Which policies does Brambleway Retail hold?"
python -m ch20_capstone.platform eval
python -m ch20_capstone.platform ask "What is the cyber extortion sublimit?" --llm
```

Everything runs offline; `--llm` also runs against the offline mock (start
`python dev/mock_openai_server.py`, set `OPENAI_API_KEY=sk-test` and
`OPENAI_BASE_URL=http://127.0.0.1:8765/v1`). For Neptune, bulk load
`ch20_capstone/out/platform.nq` with `ch18_neptune/neptune_bulk_load.py --file ...`
and run with `EKAI_STORE=neptune`. Generated files go to `ch20_capstone/out/`.
