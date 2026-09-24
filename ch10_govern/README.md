# Chapter 10 - Governance, Versioning and Ontology DevOps

| File | What it does | API key? |
|---|---|---|
| `ontology_lint.py` | OOPS!-style pitfall scanner (labels, definitions, undeclared terms, ranges, cycles, orphans, naming, deprecation) | No |
| `ontology_diff.py` | Diffs two ontology versions, classifies MAJOR/MINOR/PATCH, checks `owl:versionInfo` | No |
| `data_dictionary.py` | Generates `out/data-dictionary.md` from the ontology layers | No |
| `tests/test_ontology_release.py` | pytest release gate: linter, version IRIs, SHACL conformance, competency questions | No |
| `examples/cr-042-sublimits.ru` | Change request CR-042 as SPARQL Update (insurance 1.0.0 -> 1.1.0) | No |
| `examples/broken.ttl` | A deliberately broken fragment for the linter | No |
| `ontology-ci.yml` | GitHub Actions workflow; copy to `.github/workflows/` | No |

Run from the repository root:

```bash
python ch10_govern/ontology_lint.py
python ch10_govern/ontology_lint.py ch10_govern/examples/broken.ttl
python ch10_govern/ontology_diff.py
python ch10_govern/ontology_diff.py OLD.ttl NEW.ttl
python ch10_govern/data_dictionary.py
pytest ch10_govern/tests -q
```

Generated files go to `ch10_govern/out/`. Nothing here calls an LLM, so everything runs offline (and, trivially, with the offline mock server as well).
