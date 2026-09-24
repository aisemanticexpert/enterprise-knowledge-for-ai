# file: ch09_mapping/incremental_load.py
"""Load the mapped data in batches: one named graph per source and batch,
a PROV-O record for every load, and a diff against the previous batch."""
import sqlite3
from datetime import datetime, timezone

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, RDFS, XSD

from build_source_db import build
from ekai.ns import DATA
from ekai.store import LocalStore
from sql_to_rdf import run_mappings

VOID = Namespace("http://rdfs.org/ns/void#")
LOADS = DATA["graph/loads"]  # the named graph that holds load records
AGENT = DATA["agent/ch09-sql-mapper"]


def now() -> Literal:
    return Literal(datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   datatype=XSD.dateTime)


def batch_graph(source: str, batch: int):
    return DATA[f"graph/{source}/batch-{batch:04d}"]


def current_batch(store: LocalStore, source: str):
    """The latest batch graph of a source that has not been invalidated."""
    rows = store.query(f"""
        PREFIX prov: <{PROV}>
        SELECT ?g WHERE {{ GRAPH <{LOADS}> {{
            ?g prov:wasAttributedTo <{DATA[f"source/{source}"]}> .
            FILTER NOT EXISTS {{ ?g prov:invalidatedAtTime ?t }} }} }}""")
    return rows[0]["g"] if rows else None


def load_batch(store: LocalStore, source: str, batch: int, new: Graph) -> str:
    started, old_iri = now(), current_batch(store, source)
    old = Graph()
    if old_iri:
        old = store.query(f"CONSTRUCT {{ ?s ?p ?o }} WHERE "
                          f"{{ GRAPH <{old_iri}> {{ ?s ?p ?o }} }}")
    added, removed = new - old, old - new
    if old_iri and not added and not removed:
        return f"batch {batch}: no changes, nothing loaded"
    graph_iri = batch_graph(source, batch)
    store.load_graph(new, graph=str(graph_iri))  # 1. load the new snapshot
    activity, src = DATA[f"load/{source}/{batch:04d}"], DATA[f"source/{source}"]
    rec = Graph()  # 2. record how it got there (PROV-O)
    rec.add((activity, RDF.type, PROV.Activity))
    rec.add((activity, PROV.used, src))
    rec.add((activity, PROV.wasAssociatedWith, AGENT))
    rec.add((activity, PROV.startedAtTime, started))
    rec.add((activity, PROV.endedAtTime, now()))
    rec.add((AGENT, RDF.type, PROV.SoftwareAgent))
    rec.add((src, RDF.type, PROV.Entity))
    rec.add((src, DCTERMS.title, Literal("kestrelford_ops.db (SQLite)")))
    rec.add((graph_iri, RDF.type, PROV.Entity))
    rec.add((graph_iri, PROV.wasGeneratedBy, activity))
    rec.add((graph_iri, PROV.wasAttributedTo, src))
    rec.add((graph_iri, VOID.triples, Literal(len(new))))
    rec.add((graph_iri, RDFS.comment,
             Literal(f"added {len(added)}, removed {len(removed)}")))
    if old_iri:  # 3. retire the previous snapshot, keep its history
        rec.add((graph_iri, PROV.wasRevisionOf, URIRef(old_iri)))
        rec.add((URIRef(old_iri), PROV.invalidatedAtTime, now()))
        store.update(f"DROP GRAPH <{old_iri}>")
    store.load_graph(rec, graph=str(LOADS))
    return f"batch {batch}: +{len(added)} -{len(removed)} -> {graph_iri}"


def change_source(db) -> None:
    """Simulate a day of business in the operational database."""
    con = sqlite3.connect(db)
    con.execute("UPDATE policies SET premium = '51250.00' "
                "WHERE policy_number = 'POL-1001'")
    con.execute("INSERT INTO coverages VALUES ('COV-1006-B', 'POL-1006', "
                "'Products and completed operations', 'Annual aggregate', "
                "'2000000.00', '2500.00', 'USD')")
    con.commit()
    con.close()


if __name__ == "__main__":
    db, store = build(), LocalStore()
    for batch in (1, 2, 3):
        if batch == 2:
            change_source(db)
        graph, _ = run_mappings(sqlite3.connect(db))
        print(load_batch(store, "policy-admin", batch, graph))
    history = store.query(f"""
        PREFIX prov: <{PROV}> PREFIX rdfs: <{RDFS}>
        SELECT ?g ?change ?replaced WHERE {{ GRAPH <{LOADS}> {{
            ?g prov:wasGeneratedBy ?load ; rdfs:comment ?change .
            OPTIONAL {{ ?g prov:invalidatedAtTime ?replaced }} }} }}
        ORDER BY ?g""")
    for row in history:
        state = "retired" if "replaced" in row else "current"
        print(f"  {row['g'][len(DATA):]:<30} {row['change']:<22} {state}")
    print("triples visible to queries:", store.count())
