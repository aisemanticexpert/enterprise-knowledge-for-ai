"""ekai.store - one small interface over three kinds of triple store.

    LocalStore       pyoxigraph, in memory or on disk (no server needed)
    SparqlHttpStore  any SPARQL 1.1 Protocol endpoint (Oxigraph server,
                     Apache Jena Fuseki, GraphDB ...)
    NeptuneStore     Amazon Neptune Database, with IAM (SigV4) request signing

All three offer the same methods, so chapter code does not change when the
store does:

    store.load_turtle(text_or_path, graph=None)   add Turtle data
    store.load_graph(rdflib_graph, graph=None)    add an rdflib Graph
    store.query(sparql)    SELECT -> list of {variable: value string}
                           ASK -> bool; CONSTRUCT/DESCRIBE -> rdflib Graph
    store.update(sparql)   run SPARQL Update
    store.count()          number of triples visible to queries

`get_store()` picks the store from the EKAI_STORE environment variable.
The query default graph is the union of all named graphs in every store
(this matches Neptune's behaviour), so `graph=` only affects where data goes.
"""
import os
import urllib.parse
from pathlib import Path

import requests
from pyoxigraph import (
    DefaultGraph,
    NamedNode,
    QueryBoolean,
    QuerySolutions,
    RdfFormat,
)
from pyoxigraph import Store as OxStore
from rdflib import Graph

COUNT_QUERY = "SELECT (COUNT(*) AS ?n) WHERE { ?s ?p ?o }"


def _turtle_text(text_or_path) -> str:
    """Accept Turtle text, or a path to a .ttl file, and return the text."""
    if isinstance(text_or_path, Path):
        return text_or_path.read_text(encoding="utf-8")
    looks_like_path = "\n" not in text_or_path and text_or_path.endswith(".ttl")
    if looks_like_path and Path(text_or_path).exists():
        return Path(text_or_path).read_text(encoding="utf-8")
    return text_or_path


class TripleStore:
    """Shared behaviour. Subclasses implement load_ntriples, query and update."""

    def load_ntriples(self, ntriples: str, graph: str | None = None) -> None:
        raise NotImplementedError

    def query(self, sparql: str):
        raise NotImplementedError

    def update(self, sparql: str) -> None:
        raise NotImplementedError

    def load_turtle(self, text_or_path, graph: str | None = None) -> None:
        """Parse Turtle with rdflib and load it (into the named graph, if given)."""
        data = Graph().parse(data=_turtle_text(text_or_path), format="turtle")
        self.load_graph(data, graph)

    def load_graph(self, rdflib_graph: Graph, graph: str | None = None) -> None:
        """Load an rdflib Graph (into the named graph `graph`, if given)."""
        self.load_ntriples(rdflib_graph.serialize(format="nt"), graph)

    def count(self) -> int:
        """Number of triples visible in the (union) default graph."""
        return int(self.query(COUNT_QUERY)[0]["n"])


class LocalStore(TripleStore):
    """An embedded pyoxigraph store: Store() in memory, or Store(path) on disk."""

    def __init__(self, path: str | None = None):
        self.ox = OxStore(path) if path else OxStore()

    def load_turtle(self, text_or_path, graph: str | None = None) -> None:
        # pyoxigraph parses Turtle itself (faster than going through rdflib).
        self.ox.load(_turtle_text(text_or_path).encode("utf-8"),
                     format=RdfFormat.TURTLE, to_graph=self._graph(graph))

    def load_ntriples(self, ntriples: str, graph: str | None = None) -> None:
        self.ox.load(ntriples.encode("utf-8"), format=RdfFormat.N_TRIPLES,
                     to_graph=self._graph(graph))

    def query(self, sparql: str):
        result = self.ox.query(sparql, use_default_graph_as_union=True)
        if isinstance(result, QueryBoolean):  # ASK
            return bool(result)
        if isinstance(result, QuerySolutions):  # SELECT
            names = [v.value for v in result.variables]
            rows = []
            for solution in result:
                row = {}
                for name in names:
                    term = solution[name]
                    if term is not None:  # leave unbound variables out
                        row[name] = term.value
                rows.append(row)
            return rows
        # CONSTRUCT or DESCRIBE: QueryTriples -> rdflib Graph via N-Triples
        ntriples = result.serialize(format=RdfFormat.N_TRIPLES).decode("utf-8")
        return Graph().parse(data=ntriples, format="nt")

    def update(self, sparql: str) -> None:
        self.ox.update(sparql)

    @staticmethod
    def _graph(graph: str | None):
        return NamedNode(graph) if graph else DefaultGraph()


class SparqlHttpStore(TripleStore):
    """A remote store reached over the SPARQL 1.1 Protocol (HTTP POST).

    query_url   e.g. http://localhost:7878/query (Oxigraph server) or
                http://localhost:3030/ds/sparql (Fuseki)
    update_url  e.g. http://localhost:7878/update; defaults to query_url
    auth        anything requests accepts, e.g. ("admin", "secret")
    """

    ACCEPT = ("application/sparql-results+json, "
              "application/n-triples;q=0.9, text/turtle;q=0.8")
    BATCH = 5000  # triples per INSERT DATA request

    def __init__(self, query_url: str, update_url: str | None = None,
                 auth=None, timeout: int = 60):
        self.query_url = query_url
        self.update_url = update_url or query_url
        self.auth = auth
        self.timeout = timeout

    def _post(self, url: str, form: dict, accept: str) -> requests.Response:
        """POST an url-encoded form. NeptuneStore overrides this to sign it."""
        body = urllib.parse.urlencode(form)
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Accept": accept}
        response = requests.post(url, data=body, headers=headers,
                                 auth=self.auth, timeout=self.timeout)
        response.raise_for_status()
        return response

    def query(self, sparql: str):
        response = self._post(self.query_url, {"query": sparql}, self.ACCEPT)
        content_type = response.headers.get("Content-Type", "").split(";")[0]
        if "json" in content_type:  # SELECT or ASK results
            data = response.json()
            if "boolean" in data:
                return bool(data["boolean"])
            return [{name: binding["value"] for name, binding in row.items()}
                    for row in data["results"]["bindings"]]
        # CONSTRUCT or DESCRIBE: RDF in the body
        rdf_format = "nt" if "n-triples" in content_type else "turtle"
        return Graph().parse(data=response.text, format=rdf_format)

    def update(self, sparql: str) -> None:
        self._post(self.update_url, {"update": sparql}, "*/*")

    def load_ntriples(self, ntriples: str, graph: str | None = None) -> None:
        """Send the triples as INSERT DATA requests, BATCH triples at a time."""
        lines = [line for line in ntriples.splitlines() if line.strip()]
        for start in range(0, len(lines), self.BATCH):
            block = "\n".join(lines[start:start + self.BATCH])
            if graph:
                block = f"GRAPH <{graph}> {{\n{block}\n}}"
            self.update(f"INSERT DATA {{\n{block}\n}}")


class NeptuneStore(SparqlHttpStore):
    """Amazon Neptune Database (RDF/SPARQL) with IAM authentication.

    endpoint  the cluster endpoint host name, without https:// or port
    region    the AWS region, e.g. "us-east-1" (default: AWS_REGION)
    Credentials come from the usual AWS chain: environment variables,
    ~/.aws profile, instance or task role. If IAM auth is disabled on the
    cluster, a plain SparqlHttpStore works as well.
    """

    SERVICE = "neptune-db"  # the SigV4 service name for Neptune data access

    def __init__(self, endpoint: str, region: str | None = None,
                 port: int = 8182, timeout: int = 60):
        host = endpoint.removeprefix("https://").split("/")[0]
        url = host if ":" in host else f"{host}:{port}"
        super().__init__(f"https://{url}/sparql", timeout=timeout)
        self.region = region or os.getenv("AWS_REGION", "us-east-1")

    def _sign(self, url: str, body: str, headers: dict) -> dict:
        """Return headers with SigV4 signature added (Authorization, X-Amz-*)."""
        # Imported here so that botocore is only needed if you use Neptune.
        import botocore.session
        from botocore.auth import SigV4Auth
        from botocore.awsrequest import AWSRequest

        credentials = botocore.session.get_session().get_credentials()
        if credentials is None:
            raise RuntimeError("No AWS credentials found for Neptune IAM auth.")
        request = AWSRequest(method="POST", url=url, data=body, headers=headers)
        SigV4Auth(credentials.get_frozen_credentials(), self.SERVICE,
                  self.region).add_auth(request)
        return dict(request.prepare().headers)

    def _post(self, url: str, form: dict, accept: str) -> requests.Response:
        # Sign exactly the bytes we send, so signature and payload always match.
        body = urllib.parse.urlencode(form)
        headers = {"Content-Type": "application/x-www-form-urlencoded",
                   "Accept": accept}
        signed = self._sign(url, body, headers)
        response = requests.post(url, data=body, headers=signed,
                                 timeout=self.timeout)
        response.raise_for_status()
        return response


def get_store() -> TripleStore:
    """Create the store named by EKAI_STORE: local (default), http or neptune.

    local    EKAI_LOCAL_PATH (optional; in memory when unset)
    http     EKAI_SPARQL_QUERY_URL, EKAI_SPARQL_UPDATE_URL (optional),
             EKAI_SPARQL_USER and EKAI_SPARQL_PASSWORD (optional)
    neptune  NEPTUNE_ENDPOINT, AWS_REGION
    """
    kind = os.getenv("EKAI_STORE", "local").strip().lower()
    if kind == "local":
        return LocalStore(os.getenv("EKAI_LOCAL_PATH") or None)
    if kind == "http":
        user = os.getenv("EKAI_SPARQL_USER")
        auth = (user, os.getenv("EKAI_SPARQL_PASSWORD", "")) if user else None
        return SparqlHttpStore(os.environ["EKAI_SPARQL_QUERY_URL"],
                               os.getenv("EKAI_SPARQL_UPDATE_URL"), auth=auth)
    if kind == "neptune":
        return NeptuneStore(os.environ["NEPTUNE_ENDPOINT"],
                            os.getenv("AWS_REGION"))
    raise ValueError(f"EKAI_STORE must be local, http or neptune, not {kind!r}")
