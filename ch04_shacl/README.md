# Chapter 4 - SHACL: Validating and Enriching Enterprise Data

| File | What it does | Needs API key? |
|---|---|---|
| `intake_shapes.ttl` | Claim-intake shapes: violations, a warning, an info and a SPARQL constraint | No |
| `first_shapes.py` | Validates three claims against `intake_shapes.ttl`, reads the report graph, shows severity handling | No |
| `validate_kit.py` | Validates `data/claims.csv` and `data/claims_with_errors.csv` with the kit shapes, with and without RDFS inference (the CLM-9003 / POL-12 range-inference lesson) | No |
| `rules_demo.py` | Runs the kit's SHACL-AF rules three ways (`advanced=True`, `inplace=True`, `shacl_rules()`) and shows the subclass-target trap | No |
| `pipeline.py` | Validate, quarantine, derive, reason, re-validate | No |

Run from the repository root:

```bash
python ch04_shacl/first_shapes.py
python ch04_shacl/validate_kit.py
python ch04_shacl/rules_demo.py
python ch04_shacl/pipeline.py
```

All programs are fully offline (no LLM calls), so they need neither an API key nor the mock server. Nothing is written to disk.
