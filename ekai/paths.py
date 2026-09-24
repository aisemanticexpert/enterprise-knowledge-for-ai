"""ekai.paths - where the shared assets of the companion repository live.

All paths are absolute and computed from this file's location, so programs
work no matter which chapter folder you run them from.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # the repository root

ONTOLOGY_DIR = ROOT / "ontology"  # OWL layers + SKOS vocabularies (Turtle)
SHAPES_DIR = ROOT / "shapes"  # SHACL shapes (validation)
RULES_DIR = ROOT / "rules"  # SHACL-AF rules (derivation)
DATA_DIR = ROOT / "data"  # Kestrelford Group CSV extracts
DOCS_DIR = ROOT / "docs"  # policy wordings and product guides (Markdown)
QUERIES_DIR = ROOT / "queries"  # reusable SPARQL queries (.rq)
