# file: ch17_agents/kg_tools.py
"""Four read-only tools that let an agent use the Kestrelford knowledge graph.

describe_concept   what a term means: label, definition, parents, properties
run_sparql         a guarded, read-only SPARQL SELECT/ASK over the graph
validate_record    SHACL-check a proposed record (Turtle) before anyone saves it
search_documents   BM25 search over document chunks (see doc_search.py)
"""
import json
import re
from functools import lru_cache

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SH, SKOS
from rdflib.plugins.sparql import prepareQuery

from ekai.kit import (ALL_LAYERS, load_instances, load_knowledge_graph,
                      load_ontology, load_vocabularies, validate)
from ekai.ns import PREFIX_MAP, PREFIXES, bind_all
from ekai.store import LocalStore, get_store

from doc_search import search_documents

MAX_ROWS, MAX_LIMIT, MAX_CHARS = 25, 100, 6000  # guardrails on result size
ALLOWED_NS = {str(ns) for ns in PREFIX_MAP.values()}


@lru_cache(maxsize=1)
def ontology() -> Graph:
    return bind_all(load_ontology(ALL_LAYERS) + load_vocabularies())


@lru_cache(maxsize=1)
def store():
    """EKAI_STORE=local builds an in-memory store; http/neptune are pre-loaded."""
    s = get_store()
    if isinstance(s, LocalStore) and s.count() == 0:
        s.load_graph(load_knowledge_graph(with_rules=True))
    return s


def curie(term) -> str:
    """ins:Claim for ontology terms, the plain IRI for data, '' for blanks."""
    if not isinstance(term, URIRef):
        return ""
    short = ontology().namespace_manager.normalizeUri(term)
    return short.strip("<>")


def resolve(term: str) -> URIRef | None:
    """Accept 'ins:Claim', a full IRI, or a label such as 'high-value claim'."""
    g, term = ontology(), term.strip()
    prefix, _, local = term.partition(":")
    if prefix in PREFIX_MAP and local and not local.startswith("//"):
        iri = PREFIX_MAP[prefix][local]
        return iri if (iri, None, None) in g else None
    if term.startswith("http") and (URIRef(term), None, None) in g:
        return URIRef(term)
    wanted = term.lower().replace("-", " ")
    for s, label in g.subject_objects(RDFS.label | SKOS.prefLabel):
        if str(label).lower().replace("-", " ") == wanted:
            return s
    return None


def describe_concept(term: str) -> dict:
    g, iri = ontology(), resolve(term)
    if iri is None:
        return {"error": f"Unknown term {term!r}. Try a prefixed name such as "
                         "ins:Claim or an exact label."}
    info = {"iri": str(iri), "curie": curie(iri),
            "types": sorted(curie(t) for t in g.objects(iri, RDF.type)),
            "label": str(g.value(iri, RDFS.label) or g.value(iri, SKOS.prefLabel)),
            "definition": str(g.value(iri, SKOS.definition) or "")}
    if (iri, RDF.type, OWL.Class) in g:
        ancestors = set(g.transitive_objects(iri, RDFS.subClassOf)) - {iri}
        info["superclasses"] = sorted(curie(c) for c in ancestors
                                      if isinstance(c, URIRef))
        info["subclasses"] = sorted(curie(c) for c in g.subjects(RDFS.subClassOf, iri))
        info["properties"] = sorted(curie(p) for c in ancestors | {iri}
                                    for p in g.subjects(RDFS.domain, c))
    else:
        for key, pred in (("domain", RDFS.domain), ("range", RDFS.range)):
            info[key] = [curie(x) for x in g.objects(iri, pred)]
    return info


def guard_sparql(query: str) -> str:
    """Return a safe query text or raise ValueError with a helpful message."""
    for prefix, ns in re.findall(r"PREFIX\s+(\w*):\s*<([^>]*)>", query, re.I):
        if ns not in ALLOWED_NS:
            raise ValueError(f"Prefix {prefix}: <{ns}> is not on the allow-list.")
    if re.search(r"\bSERVICE\b", query, re.I):
        raise ValueError("Federated SERVICE calls are not allowed.")
    text = PREFIXES + query  # kit prefixes first; the query may repeat them
    parsed = prepareQuery(text)  # raises on syntax errors and on any UPDATE
    if parsed.algebra.name not in ("SelectQuery", "AskQuery"):
        raise ValueError("Only SELECT and ASK queries are allowed.")
    if parsed.algebra.name == "SelectQuery":
        limit = re.search(r"\bLIMIT\s+(\d+)", query, re.I)
        if limit is None:
            text += f"\nLIMIT {MAX_LIMIT}"
        elif int(limit.group(1)) > MAX_LIMIT:
            text = PREFIXES + query[:limit.start()] + f"LIMIT {MAX_LIMIT}" \
                + query[limit.end():]
    return text


def run_sparql(query: str) -> dict:
    try:
        rows = store().query(guard_sparql(query))
    except Exception as exc:  # parse errors, guard errors, store errors
        return {"error": f"{type(exc).__name__}: {exc}"[:500]}
    if isinstance(rows, bool):
        return {"boolean": rows}
    return {"row_count": len(rows), "rows": rows[:MAX_ROWS],
            "truncated": len(rows) > MAX_ROWS}


def validate_record(turtle: str) -> dict:
    """SHACL-validate a proposed record against the shapes and existing data."""
    if len(turtle) > 20000:
        return {"error": "Record too large (max 20,000 characters)."}
    try:
        record = Graph().parse(data=turtle, format="turtle")
    except Exception as exc:
        return {"error": f"Turtle syntax error: {exc}"[:500]}
    subjects = set(record.subjects())
    _, report, _ = validate(load_instances() + record)
    problems = []
    for result in report.subjects(RDF.type, SH.ValidationResult):
        if report.value(result, SH.focusNode) not in subjects:
            continue  # only report problems with the proposed record
        problems.append({
            "focus": curie(report.value(result, SH.focusNode)),
            "path": curie(report.value(result, SH.resultPath)),
            "severity": curie(report.value(result, SH.resultSeverity)),
            "message": str(report.value(result, SH.resultMessage))})
    return {"conforms": not problems, "problems": problems}


TOOLS_BY_NAME = {f.__name__: f for f in
                 (describe_concept, run_sparql, validate_record, search_documents)}


def call_tool(name: str, args: dict) -> str:
    """Run one tool by name and return compact JSON (errors included)."""
    if name not in TOOLS_BY_NAME:
        return json.dumps({"error": f"No tool named {name!r}."})
    try:
        result = TOOLS_BY_NAME[name](**args)
    except TypeError as exc:  # wrong or missing arguments from the model
        result = {"error": f"Bad arguments: {exc}"}
    text = json.dumps(result, ensure_ascii=False)
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS] + " ...[truncated]"
