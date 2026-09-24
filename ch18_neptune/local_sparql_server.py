# file: ch18_neptune/local_sparql_server.py
"""A local stand-in for a remote triple store: a SPARQL 1.1 Protocol endpoint
(POST /sparql with query= or update=) over pyoxigraph, like Neptune's.

Run:  python ch18_neptune/local_sparql_server.py [--port 7878] [--load file.nq]
For real work use the Oxigraph server image instead (see the chapter).
"""
import argparse
import http.server
import urllib.parse

from pyoxigraph import QueryResultsFormat, QueryTriples, RdfFormat, Store

STORE = Store()  # in memory; pass a directory path to persist


class SparqlHandler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802 (method name fixed by http.server)
        if self.path.rstrip("/") != "/sparql":
            return self.reply(404, b"use /sparql", "text/plain")
        length = int(self.headers.get("Content-Length", 0))
        form = urllib.parse.parse_qs(self.rfile.read(length).decode("utf-8"))
        try:
            if "update" in form:
                STORE.update(form["update"][0])
                return self.reply(200, b"", "text/plain")
            result = STORE.query(form["query"][0],
                                 use_default_graph_as_union=True)
        except (KeyError, SyntaxError, OSError, ValueError) as exc:
            return self.reply(400, str(exc).encode(), "text/plain")
        if isinstance(result, QueryTriples):  # CONSTRUCT / DESCRIBE
            body = result.serialize(format=RdfFormat.N_TRIPLES)
            return self.reply(200, body, "application/n-triples")
        body = result.serialize(format=QueryResultsFormat.JSON)
        self.reply(200, body, "application/sparql-results+json")

    def reply(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # one short line per request
        print("request:", self.command, self.path, args[1] if len(args) > 1 else "")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=7878)
    parser.add_argument("--load", help="an N-Quads file to bulk load first")
    args = parser.parse_args()
    if args.load:
        STORE.bulk_load(path=args.load, format=RdfFormat.N_QUADS)
        print(f"loaded {len(STORE):,} quads from {args.load}")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", args.port),
                                             SparqlHandler)
    print(f"SPARQL endpoint: http://127.0.0.1:{args.port}/sparql")
    server.serve_forever()


if __name__ == "__main__":
    main()
