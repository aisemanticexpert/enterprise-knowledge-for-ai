# Chapter 16 - Evidence-Grounded Answers and Citation Checks

| File | What it does | API key? |
|---|---|---|
| `grounded_answer.py` | Packs evidence as `[E1]..` and graph facts as `[F1]..`, asks for a structured answer (answer, citations with quotes, graph facts used, abstain), verifies ids, quotes and facts (SPARQL ASK), abstains or refuses, renders sources from chunk metadata | Optional (without a key it verifies two hand-written drafts) |
| `faithfulness.py` | Answer-level faithfulness: offline lexical check and optional LLM judge | Optional (judge) |

Run from the repository root:

```bash
python ch16_grounded/grounded_answer.py
python ch16_grounded/faithfulness.py
```

Both run offline, and against the offline mock
(`python dev/mock_openai_server.py`, `OPENAI_API_KEY=sk-test OPENAI_BASE_URL=http://127.0.0.1:8765/v1`),
where the mock's invented fact labels are rejected by verification.
