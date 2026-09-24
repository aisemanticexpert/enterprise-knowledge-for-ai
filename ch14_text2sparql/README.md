# Chapter 14 - Ontology-Grounded Text2SPARQL

| File | What it does | API key? |
|---|---|---|
| `templates.py` | Library of reviewed SPARQL templates and a router that fills their slots with IRIs from entity linking | No |
| `text2sparql.py` | Schema digest from the ontology, few-shot generation with structured output, validation (parse, read-only, vocabulary allow-list, LIMIT injection), execution, bounded self-correction, router | Optional (generation) |
| `evaluate.py` | Gold question set; compares result sets (precision/recall per question) | Optional (generation) |

Run from the repository root:

```bash
python ch14_text2sparql/text2sparql.py
python ch14_text2sparql/evaluate.py
```

Without `OPENAI_API_KEY` only the template route is used; questions outside the template
library get no answer plus a suggestion. Against the offline mock
(`python dev/mock_openai_server.py`, `OPENAI_API_KEY=sk-test OPENAI_BASE_URL=http://127.0.0.1:8765/v1`)
the generated queries are junk, every attempt is rejected by validation, and the programs
degrade gracefully to the same result.
