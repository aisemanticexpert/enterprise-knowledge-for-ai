# Chapter 1 - Why Enterprise AI Needs Enterprise Knowledge

| File | What it does | Needs API key? |
|---|---|---|
| `three_answers.py` | Answers "What is our exposure to Brambleway Retail?" from three inconsistent department extracts (exact and fuzzy name lookup), then from one rdflib graph built from the kit's ontology and data | No |

Run from the repository root:

```bash
python ch01_why/three_answers.py
```

The program is fully offline (no LLM calls), so it needs neither an API key nor the mock server.
