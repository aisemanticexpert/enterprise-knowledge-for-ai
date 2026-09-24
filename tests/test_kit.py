"""Tests for the shared ekai kit. Run from the repository root with:  pytest

Everything runs offline. The SPARQL-over-HTTP store is tested against a tiny
in-process endpoint backed by pyoxigraph; Neptune request signing is tested
with dummy AWS credentials (no request leaves the machine).
"""
import http.server
import importlib
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

import pytest
from pyoxigraph import QueryResultsFormat, QueryTriples, RdfFormat
from pyoxigraph import Store as OxStore
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, PROV, RDF, RDFS, SKOS, XSD
from rdflib.plugins.sparql import prepareQuery

from ekai.kit import (
    ALL_LAYERS,
    apply_rules,
    data_iri,
    load_instances,
    load_knowledge_graph,
    load_ontology,
    load_query,
    load_rules,
    load_shapes,
    load_vocabularies,
    reason,
    validate,
)
from ekai.ns import COM, DATA, ENT, FIN, INS, PREFIXES
from ekai.paths import ONTOLOGY_DIR, QUERIES_DIR, ROOT
from ekai.store import LocalStore, NeptuneStore, SparqlHttpStore, get_store


@pytest.fixture(scope="module")
def instances():
    return load_instances()


@pytest.fixture(scope="module")
def kg():
    return load_knowledge_graph(with_rules=True)


# ------------------------------------------------------------------ ontology


@pytest.mark.parametrize("path", sorted(ONTOLOGY_DIR.glob("*.ttl")),
                         ids=lambda p: p.name)
def test_ontology_file_parses_with_version(path):
    g = Graph().parse(path)
    ontologies = list(g.subjects(RDF.type, OWL.Ontology))
    assert len(ontologies) == 1
    assert (ontologies[0], OWL.versionInfo, Literal("1.0.0")) in g
    assert g.value(ontologies[0], OWL.versionIRI).endswith("/releases/1.0.0")


def test_every_term_has_label_and_definition():
    g = load_ontology(ALL_LAYERS)
    kinds = (OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty)
    terms = {t for k in kinds for t in g.subjects(RDF.type, k)
             if isinstance(t, URIRef)}
    assert len(terms) > 80
    missing = [t for t in terms
               if g.value(t, RDFS.label) is None or g.value(t, SKOS.definition) is None]
    assert missing == []


def test_core_axioms_present():
    g = load_ontology()
    assert (ENT.Person, OWL.disjointWith, ENT.Organization) in g
    assert (INS.policyNumber, RDF.type, OWL.FunctionalProperty) in g
    assert (INS.InsurancePolicy, RDFS.subClassOf, ENT.Agreement) in g
    assert (COM.CyberPolicy, RDFS.subClassOf, COM.CommercialPolicy) in g


def test_vocabularies_have_schemes():
    g = load_vocabularies()
    assert len(set(g.subjects(RDF.type, SKOS.ConceptScheme))) == 5
    assert (None, SKOS.notation, Literal("USD")) in g


# ----------------------------------------------------------------- instances


def test_instances_load(instances):
    def count(cls):
        return len(set(instances.subjects(RDF.type, cls)))

    assert count(ENT.Person) + count(ENT.Organization) == 15
    assert len(set(instances.subjects(INS.policyNumber, None))) == 12
    assert count(INS.Claim) == 10
    assert count(FIN.Portfolio) == 3
    assert count(FIN.Position) == 13
    assert count(FIN.Equity) + count(FIN.Bond) + count(FIN.EquityOption) == 10


def test_every_typed_resource_has_provenance(instances):
    for subject in set(instances.subjects(RDF.type, None)):
        if subject.startswith(str(DATA["source/"])):
            continue  # the source files themselves
        assert instances.value(subject, PROV.wasDerivedFrom) is not None, subject


# ---------------------------------------------------------------- validation


def test_valid_data_conforms(instances):
    conforms, _, text = validate(instances)
    assert conforms, text


def test_claims_with_errors_fail_with_expected_messages():
    bad = load_instances(claims_file="claims_with_errors.csv")
    conforms, _, text = validate(bad)
    assert not conforms
    assert "Claim amount must be one positive decimal." in text
    assert "Claim currency must be an approved ISO 4217 code." in text
    assert "A claim must refer to a policy that exists in the policy register." in text
    assert "Loss date 2025-06-01 is outside the policy period" in text
    assert "Severity: sh:Warning" in text


def test_effective_after_expiry_is_reported(instances):
    g = Graph() + instances
    policy = data_iri("policy", "POL-1001")
    g.set((policy, ENT.expiryDate, Literal("2025-12-31", datatype=XSD.date)))
    conforms, _, text = validate(g)
    assert not conforms and "is after expiry date" in text


def test_evidence_shapes_reject_chunk_without_text():
    ttl = """
    @prefix ev: <https://ontology.example.com/evidence/> .
    @prefix dcterms: <http://purl.org/dc/terms/> .
    <https://data.example.com/document/d1> a ev:SourceDocument ;
        dcterms:title "Cyber wording" ; ev:documentVersion "KF-CY-02 (02/26)" .
    <https://data.example.com/chunk/d1-0> a ev:Chunk ;
        ev:inDocument <https://data.example.com/document/d1> ; ev:chunkIndex 0 .
    """
    conforms, _, text = validate(Graph().parse(data=ttl, format="turtle"))
    assert not conforms
    assert "A chunk must have exactly one non-empty text." in text


# ------------------------------------------------------ rules and reasoning


def test_rules_derive_high_value_claims_and_concentrated_positions(instances):
    derived = apply_rules(instances)
    high_value = set(derived.subjects(RDF.type, INS.HighValueClaim))
    assert high_value == {data_iri("claim", "CLM-2001"), data_iri("claim", "CLM-2005")}
    concentrated = set(derived.subjects(RDF.type, FIN.ConcentratedPosition))
    assert concentrated == {data_iri("position", "POS-001")}
    # The TripleRule materialises the inverse of ins:hasPolicyHolder.
    holder_of = data_iri("party", "P003"), INS.policyHolderOf, data_iri(
        "policy", "POL-1001")
    assert holder_of in derived
    assert holder_of not in instances  # the input graph is not changed
    assert len(derived) - len(instances) == 2 + 1 + 12  # nothing else leaks in
    assert len(load_rules()) > 0


def test_owlrl_reasoning_uses_chains_and_inverses(instances):
    closure = reason(load_ontology() + instances, "owlrl")
    portfolio = data_iri("portfolio", "PF-01")
    assert (portfolio, FIN.hasExposureTo, data_iri("instrument", "INST-001")) in closure
    assert (data_iri("policy", "POL-1003"), RDF.type, ENT.Agreement) in closure
    party = data_iri("party", "P007")
    assert (party, INS.policyHolderOf, data_iri("policy", "POL-1003")) in closure


# -------------------------------------------------------------------- stores


def test_local_store_query_count_and_forms(instances):
    store = LocalStore()
    store.load_graph(instances)
    store.load_turtle(ONTOLOGY_DIR / "enterprise.ttl", graph="urn:g:ontology")
    assert store.count() == len(instances) + len(load_ontology(["enterprise"]))
    rows = store.query(PREFIXES + """
        SELECT ?n WHERE { ?p a ent:Person ; ent:name ?n } ORDER BY ?n""")
    assert rows[0] == {"n": "Amelia Thornbury"} and len(rows) == 6
    assert store.query(PREFIXES + "ASK { ent:Person rdfs:subClassOf ent:Party }")
    built = store.query(PREFIXES + """
        CONSTRUCT { ?c rdfs:label ?l } WHERE { ?c a ins:Claim ; rdfs:label ?l }""")
    assert isinstance(built, Graph) and len(built) == 10
    store.update(PREFIXES + "INSERT DATA { data:x rdfs:label 'x' }")
    assert store.count() == len(instances) + len(load_ontology(["enterprise"])) + 1


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class _SparqlHandler(http.server.BaseHTTPRequestHandler):
    """A minimal SPARQL 1.1 Protocol endpoint over a pyoxigraph store."""

    store = OxStore()

    def do_POST(self):  # noqa: N802 (name required by BaseHTTPRequestHandler)
        length = int(self.headers["Content-Length"])
        form = urllib.parse.parse_qs(self.rfile.read(length).decode())
        if "update" in form:
            self.store.update(form["update"][0])
            body, ctype = b"", "text/plain"
        else:
            result = self.store.query(form["query"][0],
                                      use_default_graph_as_union=True)
            if isinstance(result, QueryTriples):
                body = result.serialize(format=RdfFormat.N_TRIPLES)
                ctype = "application/n-triples"
            else:
                body = result.serialize(format=QueryResultsFormat.JSON)
                ctype = "application/sparql-results+json"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):  # keep test output quiet
        pass


def test_sparql_http_store_round_trip(instances):
    server = http.server.ThreadingHTTPServer(("127.0.0.1", _free_port()),
                                             _SparqlHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/sparql"
        store = SparqlHttpStore(url)
        store.BATCH = 500  # exercise batching
        store.load_graph(instances, graph="https://data.example.com/graph/core")
        assert store.count() == len(instances)
        rows = store.query(load_query("high_value_claims"))
        assert rows == []  # rules not applied in this store
        rows = store.query(load_query("policies_with_holders"))
        assert len(rows) == 0  # labels live in the ontology, not yet loaded
        store.load_graph(load_ontology() + load_vocabularies())
        assert len(store.query(load_query("policies_with_holders"))) == 12
        assert store.query(PREFIXES + "ASK { ?c a ins:Claim }") is True
        built = store.query(PREFIXES + "CONSTRUCT { ?p a fin:Position } "
                                       "WHERE { ?p a fin:Position }")
        assert len(built) == 13
    finally:
        server.shutdown()


def test_neptune_store_signs_requests(monkeypatch):
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKIDEXAMPLE")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "example-secret-key")
    store = NeptuneStore("db.cluster-abc.us-east-1.neptune.amazonaws.com",
                         region="us-east-1")
    assert store.query_url.endswith(".amazonaws.com:8182/sparql")
    headers = store._sign(store.query_url, "query=ASK%7B%7D",
                          {"Content-Type": "application/x-www-form-urlencoded"})
    assert "/us-east-1/neptune-db/aws4_request" in headers["Authorization"]
    assert "X-Amz-Date" in headers


def test_get_store_reads_environment(monkeypatch):
    monkeypatch.setenv("EKAI_STORE", "local")
    assert isinstance(get_store(), LocalStore)
    monkeypatch.setenv("EKAI_STORE", "http")
    monkeypatch.setenv("EKAI_SPARQL_QUERY_URL", "http://localhost:7878/query")
    assert isinstance(get_store(), SparqlHttpStore)
    monkeypatch.setenv("EKAI_STORE", "neptune")
    monkeypatch.setenv("NEPTUNE_ENDPOINT", "db.example.com")
    assert isinstance(get_store(), NeptuneStore)


# ------------------------------------------------------------------- queries


@pytest.mark.parametrize("path", sorted(QUERIES_DIR.glob("*.rq")),
                         ids=lambda p: p.name)
def test_query_parses_and_returns_rows(path, kg):
    text = path.read_text()
    prepareQuery(text)  # valid SPARQL 1.1
    rdflib_rows = list(kg.query(text))
    assert rdflib_rows, f"{path.name} returned no rows"
    store = LocalStore()
    store.load_graph(kg)
    assert len(store.query(text)) == len(rdflib_rows)


def test_shapes_and_rules_parse():
    assert len(load_shapes()) > 100
    assert len(load_rules()) > 10


# --------------------------------------------------------- LLM helper (mock)


def test_llm_helper_against_mock_server(monkeypatch):
    pytest.importorskip("fastapi")
    pytest.importorskip("uvicorn")
    port = _free_port()
    env = dict(os.environ, MOCKOAI_PORT=str(port))
    server = subprocess.Popen(
        [sys.executable, str(ROOT / "dev" / "mock_openai_server.py")], env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):  # wait up to 10 s for the server to listen
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    break
            time.sleep(0.2)
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
        monkeypatch.setenv("OPENAI_BASE_URL", f"http://127.0.0.1:{port}/v1")
        import ekai.llm
        llm = importlib.reload(ekai.llm)
        assert llm.STRONG_MODEL == os.getenv("OPENAI_STRONG_MODEL", "gpt-6-sol")
        assert isinstance(llm.chat("What does a flood sublimit do?"), str)
        vectors = llm.embed(["policy", "claim"])
        assert len(vectors) == 2 and len(vectors[0]) == 1536
    finally:
        server.terminate()
        server.wait(timeout=10)
