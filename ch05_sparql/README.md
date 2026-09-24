# Chapter 5 - SPARQL: Asking the Graph Questions

| File | What it does | API key? |
|---|---|---|
| `kg_store.py` | Loads ontology, vocabularies, instances and rule output into four named graphs (pyoxigraph); table printer | No |
| `explore.py` | Runs the teaching queries `queries/q1..q6` (FILTER, OPTIONAL, property paths, aggregates, ASK, GRAPH) | No |
| `cross_domain.py` | Commercial policyholders exposed to volatile instruments (`queries/volatile_exposure.rq`), threshold as argument | No |
| `views_and_updates.py` | CONSTRUCT view into a named graph, DESCRIBE, SPARQL Update (`queries/revise_claim.ru`), view rebuild | No |
| `benchmark.py` | Same queries in rdflib and pyoxigraph over a scaled-up graph | No |
| `queries/*.rq`, `queries/*.ru` | The SPARQL shown in the chapter | - |

Run from the repository root:

```bash
python ch05_sparql/explore.py
python ch05_sparql/cross_domain.py          # threshold 0.80 (no rows in the kit)
python ch05_sparql/cross_domain.py 0.55
python ch05_sparql/views_and_updates.py
python ch05_sparql/benchmark.py [copies]    # default 20
```

Everything here is offline; no LLM is called (so there is nothing to point at the mock server).
