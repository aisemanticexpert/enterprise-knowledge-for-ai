"""ekai - the shared companion-code kit for "Enterprise Knowledge for AI".

The package is deliberately small. Each module has one job:

    ekai.paths   where the shared assets live (ontology/, shapes/, data/ ...)
    ekai.ns      the namespaces used by the Kestrelford ontology layers
    ekai.kit     load the ontology, shapes, rules and CSV data; validate; reason
    ekai.store   one small interface over pyoxigraph, SPARQL endpoints and Neptune
    ekai.llm     the OpenAI client and model names (same helper as book one)

`ekai.llm` is not imported here on purpose: it creates an API client, and the
offline chapters should work without an OPENAI_API_KEY.

Install once from the repository root with:  pip install -e .
"""

__version__ = "1.0.0"
