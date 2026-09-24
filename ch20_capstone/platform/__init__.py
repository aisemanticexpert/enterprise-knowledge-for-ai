# file: ch20_capstone/platform/__init__.py
"""The Kestrelford Enterprise Knowledge Platform (Chapter 20 capstone).

ingest     ontology + shapes + data -> validated, rule-enriched graph;
           documents -> chunks -> evidence graph; embeddings
retrieve   BM25 + vector + graph retrieval, fused with plain RRF
frontdoor  routes a question to SPARQL templates, the ontology or documents
answer     evidence-grounded answers with citation checks
evaluate   golden questions -> metrics

Command line:
  python -m ch20_capstone.platform ask "What is the cyber extortion sublimit?"
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "out"  # generated files
__version__ = "1.0.0"
