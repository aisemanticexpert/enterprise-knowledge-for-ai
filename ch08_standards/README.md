# Chapter 8 - Standing on Standards: FIBO, gist, SKOS, PROV-O, schema.org and More

| File | What it does | API key? |
|---|---|---|
| `alignment_patterns.py` | Five ways to align `ent:Person` with FIBO's Person and what OWL 2 RL infers from each | No |
| `kestrelford_catalogue.ttl` | W3C ORG + DCAT 3 + Dublin Core + PROV-O working together | - |
| `check_external_iris.py` | Checks every external IRI in an alignment file against pinned releases (FIBO master_2026Q2, gist 14.1.0, schema.org 30.1; W3C terms via rdflib) | No (needs internet on first run) |

Run from the repository root:

```bash
python ch08_standards/alignment_patterns.py
python ch08_standards/check_external_iris.py [alignment.ttl]   # default ontology/alignment.ttl
```

`check_external_iris.py` downloads the release files once into `ch08_standards/out/cache/`.
Offline it reports the affected IRIs as UNCHECKED instead of failing.
No LLM is called in this chapter (so there is nothing to point at the mock server).
