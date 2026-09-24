# Chapter 6 - Capturing Business Knowledge: From Conversations to Concepts

| File | What it does | API key? |
|---|---|---|
| `test_competency_questions.py` | Ten Kestrelford competency questions; eight as SPARQL tests, two recorded as gaps | No |
| `claims_glossary.csv` | The claims team's business glossary (sample input) | - |
| `glossary_to_skos.py` | Glossary CSV -> SKOS Turtle (`out/claims_glossary.ttl`) plus review checks | No |
| `extract_glossary.py` | LLM drafts glossary candidates from a policy wording's Definitions section (Pydantic structured output), checks quotes, looks up existing terms, writes `out/review_<doc>.csv` | Yes (or mock) |

Run from the repository root:

```bash
pytest -q ch06_capture/
python ch06_capture/test_competency_questions.py
python ch06_capture/glossary_to_skos.py
python ch06_capture/extract_glossary.py [doc-name]   # default kestrelford-cyber-policy
```

`extract_glossary.py` also runs against the offline mock server:

```bash
python dev/mock_openai_server.py &
OPENAI_API_KEY=sk-test OPENAI_BASE_URL=http://127.0.0.1:8765/v1 \
  python ch06_capture/extract_glossary.py
```

With the mock the terms are placeholders (`mock term 1`), but every step runs.
Generated files go to `ch06_capture/out/`.
