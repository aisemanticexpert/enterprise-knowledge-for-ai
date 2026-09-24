# Chapter 3 - RDFS and OWL: Modelling Meaning and Inference

| File | What it does | Needs API key? |
|---|---|---|
| `subclass_inference.py` | RDFS inference with owlrl on a tiny graph: subclasses (CommercialPolicy, EquityOption), domain and range | No |
| `kit_closure.py` | OWL 2 RL closure of the kit ontology + data: subclass types, the `fin:hasExposureTo` property chain, inverses, a disjointness inconsistency and an open-world non-error | No |
| `hermit_aside.py` | owlready2 + HermiT (OWL 2 DL): a defined class and a covering axiom that OWL 2 RL cannot use | No (needs Java) |

Run from the repository root:

```bash
python ch03_owl/subclass_inference.py
python ch03_owl/kit_closure.py
python ch03_owl/hermit_aside.py      # requires a Java runtime on the PATH
```

All programs are fully offline (no LLM calls), so they need neither an API key nor the mock server.
