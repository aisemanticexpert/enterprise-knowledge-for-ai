# Chapter 2 - RDF: Turning Business Facts into Graphs

| File | What it does | Needs API key? |
|---|---|---|
| `policy.ttl` | Hand-written Turtle for cyber policy POL-1005 (prefixes, literals, language tags, blank nodes) | No |
| `first_graph.py` | Builds triples in code, shows datatype pitfalls, parses and queries `policy.ttl`, exports JSON-LD | No |
| `named_graphs.py` | Named graphs in an rdflib `Dataset`, the whole kit in a pyoxigraph `LocalStore`, and an RDF 1.2 statement annotation with pyoxigraph | No |

Run from the repository root:

```bash
python ch02_rdf/first_graph.py
python ch02_rdf/named_graphs.py
```

Both programs are fully offline (no LLM calls), so they need neither an API key nor the mock server. Blank-node labels in the output change on every run.
