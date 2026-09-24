# Chapter 19 - Evaluating Knowledge-Grounded AI

| File | What it does | API key? |
|---|---|---|
| `golden_questions.json` | 19 golden questions: document, SPARQL and abstain items | - |
| `baseline.py` | System under test: router, BM25, SPARQL templates, answerer | Only with `--llm` |
| `metrics.py` | recall@k, MRR, result-set match, citations, faithfulness | No |
| `ontology_quality.py` | Completeness, competency questions, undeclared terms, SHACL | No |
| `run_eval.py` | Runs the golden set, writes `out/report.md` and `out/results.json` | Only with `--llm` |
| `test_regression.py` | pytest quality gates for CI | No |

Run from the repository root:

```bash
python ch19_evaluation/ontology_quality.py
python ch19_evaluation/run_eval.py          # deterministic, offline
python ch19_evaluation/run_eval.py --llm    # LLM answers
pytest ch19_evaluation -q
```

`--llm` also runs against the offline mock: start `python dev/mock_openai_server.py`
and set `OPENAI_API_KEY=sk-test` and `OPENAI_BASE_URL=http://127.0.0.1:8765/v1`.
Set `EKAI_PRICE_IN_PER_M` and `EKAI_PRICE_OUT_PER_M` to report cost.
