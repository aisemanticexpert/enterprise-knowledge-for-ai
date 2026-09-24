# Chapter 9 - Populating the Graph from Enterprise Data

| File | What it does | API key? |
|---|---|---|
| `build_source_db.py` | Builds `kestrelford_ops.db` (SQLite) from the kit CSVs, plus a CRM table and one bad row | No |
| `sql_to_rdf.py` | Mapping-table driven SQL-to-RDF mapper: IRI minting, datatypes, SKOS lookups, quarantine, SHACL | No |
| `incremental_load.py` | Batch loads into LocalStore, one named graph per source and batch, PROV-O load records, diffs | No |
| `resolve_parties.py` | Entity resolution between policy parties and CRM clients; `skos:exactMatch` linkset; `owl:sameAs` demo | No |
| `rml/policies.rml.ttl` | RML mapping (new `http://w3id.org/rml/` namespace) for `data/policies.csv` | No |
| `rml/morph_config.ini`, `rml/run_rml.py` | Run the RML mapping with morph-kgc - **separate virtual environment only** | No |

Run from the repository root:

```bash
python ch09_mapping/build_source_db.py
python ch09_mapping/sql_to_rdf.py
python ch09_mapping/incremental_load.py
python ch09_mapping/resolve_parties.py
```

Optional RML step (morph-kgc pins older rdflib/pyoxigraph, so never install it in the main environment):

```bash
python -m venv .venv-rml
.venv-rml/bin/pip install morph-kgc
.venv-rml/bin/python ch09_mapping/rml/run_rml.py
```

The programs write `kestrelford_ops.db`, `match_review.csv` and `rml/policies.nt` into this folder. None of them calls an LLM, so they run fully offline (and, trivially, with the offline mock server as well).
