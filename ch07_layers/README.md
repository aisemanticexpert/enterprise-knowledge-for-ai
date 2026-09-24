# Chapter 7 - The Layered Enterprise Ontology

| File | What it does | API key? |
|---|---|---|
| `layer_report.py` | Classes/properties per layer, cross-layer references, owl:imports closure, layering checks | No |
| `export_jsonld.py` | Serialises a layer as JSON-LD (`out/<layer>.jsonld`) and checks the round trip | No |
| `onboarding.ttl` | A departmental model (Kestrelford Wealth onboarding), in the team's own words | - |
| `onboarding_data.ttl` | Three investment mandates from the onboarding system | - |
| `onboarding_alignment.ttl` | Two-axiom alignment module bridging onboarding to the enterprise layer | - |
| `alignment_demo.py` | Runs an enterprise-level query with and without the alignment module | No |

Run from the repository root:

```bash
python ch07_layers/layer_report.py
python ch07_layers/export_jsonld.py [layer]   # default commercial
python ch07_layers/alignment_demo.py
```

Everything here is offline; no LLM is called (so there is nothing to point at the mock server).
