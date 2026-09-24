# Chapter 11 - LLMs as Ontology Engineers: Ontology-Constrained Extraction

| File | What it does | API key? |
|---|---|---|
| `ontology_models.py` | Schema digest (with SHACL rules) and Pydantic models generated from the ontology | No |
| `fact_mapper.py` | Section chunks, entity linking to kit IRIs, triples and `ev:ExtractedFact` records with PROV-O | No |
| `extract_policy_facts.py` | Full pipeline: structured output, SHACL validation, bounded retry, review queue, LocalStore | Yes (or mock) |

Run from the repository root:

```bash
python ch11_extraction/ontology_models.py
python ch11_extraction/extract_policy_facts.py
python ch11_extraction/extract_policy_facts.py docs/kestrelford-cyber-policy.md
```

Offline: start the mock server (`source dev/run_mock.sh`, or
`python dev/mock_openai_server.py` with `OPENAI_API_KEY=sk-test` and
`OPENAI_BASE_URL=http://127.0.0.1:8765/v1`). The pipeline runs end to end against
the mock; because the mock returns placeholder values, items end up in the review
queue rather than in the graph. The review queue is written to
`ch11_extraction/review_queue.jsonl`.
