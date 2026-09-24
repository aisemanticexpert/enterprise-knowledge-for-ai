# file: ch09_mapping/rml/run_rml.py
"""Run the RML mapping with morph-kgc. Use ONLY inside .venv-rml: morph-kgc
pins older rdflib and pyoxigraph versions than the rest of the book."""
from pathlib import Path

import morph_kgc

HERE = Path(__file__).parent
graph = morph_kgc.materialize(str(HERE / "morph_config.ini"))
graph.serialize(HERE / "policies.nt", format="nt", encoding="utf-8")
print(len(graph), "triples written to", (HERE / "policies.nt").name)
