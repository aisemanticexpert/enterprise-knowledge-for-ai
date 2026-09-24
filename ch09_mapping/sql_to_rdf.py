# file: ch09_mapping/sql_to_rdf.py
"""Map the SQLite database to RDF, driven by a mapping table (MAPPINGS).
Each entry is a 'triples map', the idea behind W3C R2RML."""
import re
import sqlite3
import unicodedata
from datetime import date
from decimal import Decimal
from urllib.parse import quote

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import RDF, SKOS, XSD

from build_source_db import build
from ekai.kit import POLICY_CLASSES, load_vocabularies, validate
from ekai.ns import DATA, ENT, INS, VOC, bind_all

PARTY_CLASSES = {"Person": ENT.Person, "Organization": ENT.Organization}
MAPPINGS = [
    {"sql": "SELECT * FROM parties", "subject": ("party", "{party_id}"),
     "class": ("party_type", PARTY_CLASSES),
     "properties": [
         (ENT.identifier, "{party_id}", XSD.string),
         (ENT.name, "{name}", XSD.string),
         (ENT.email, "{email}", XSD.string),
         (ENT.jurisdiction, "{jurisdiction}", ("check", VOC.Jurisdictions))]},
    {"sql": "SELECT * FROM policies", "subject": ("policy", "{policy_number}"),
     "class": ("policy_type", POLICY_CLASSES),
     "properties": [
         (INS.policyNumber, "{policy_number}", XSD.string),
         (INS.hasPolicyHolder, "{holder_id}", ("ref", "party")),
         (INS.underwrittenBy, "{insurer_id}", ("ref", "party")),
         (INS.lineOfBusiness, "{line_of_business}",
          ("concept", VOC.LinesOfBusiness)),
         (ENT.effectiveDate, "{effective_date}", XSD.date),
         (ENT.expiryDate, "{expiry_date}", XSD.date),
         (INS.premium, "{premium}", XSD.decimal),
         (ENT.currency, "{currency}", ("check", VOC.Currencies)),
         (ENT.jurisdiction, "{jurisdiction}", ("check", VOC.Jurisdictions))]},
    {"sql": "SELECT * FROM coverages", "subject": ("coverage", "{coverage_id}"),
     "class": INS.Coverage,
     "properties": [
         (ENT.identifier, "{coverage_id}", XSD.string),
         (ENT.name, "{name}", XSD.string),
         (INS.hasCoverage, "{policy_number}", ("inverse", "policy")),
         (INS.hasLimit, "{coverage_id}-L", ("ref", "limit"))]},
    {"sql": "SELECT * FROM coverages", "subject": ("limit", "{coverage_id}-L"),
     "class": INS.Limit,
     "properties": [
         (ENT.name, "{limit_name}", XSD.string),
         (ENT.amount, "{limit_amount}", XSD.decimal),
         (ENT.currency, "{currency}", ("check", VOC.Currencies))]},
    {"sql": "SELECT * FROM coverages WHERE deductible_amount <> ''",
     "subject": ("deductible", "{coverage_id}-D"), "class": INS.Deductible,
     "properties": [
         (ENT.amount, "{deductible_amount}", XSD.decimal),
         (ENT.currency, "{currency}", ("check", VOC.Currencies)),
         (INS.hasDeductible, "{coverage_id}", ("inverse", "coverage"))]},
]


def mint(kind: str, key: str) -> URIRef:
    """IRI rules: one path segment per type; the key is the source system's
    stable business key (never a row number, name or e-mail); normalise it
    (Unicode NFC, trimmed) and percent-encode anything unsafe."""
    key = unicodedata.normalize("NFC", key).strip()
    if not key:
        raise ValueError(f"empty key for {kind}")
    return DATA[f"{kind}/{quote(key, safe='-._~')}"]


CONVERT = {  # canonical lexical forms, so "48500.00" and "48500" never differ
    XSD.decimal: lambda v: format(Decimal(v).normalize(), "f"),
    XSD.date: lambda v: date.fromisoformat(v).isoformat()}


def to_literal(value: str, datatype: URIRef) -> Literal:
    """Parse the source value first; a typed literal must hold a valid value."""
    if datatype == XSD.string:  # plain literal: rdflib treats "x" and
        return Literal(value)  # "x"^^xsd:string as different terms
    try:
        return Literal(CONVERT[datatype](value), datatype=datatype)
    except (ArithmeticError, ValueError):
        kind = datatype.split("#")[-1]
        raise ValueError(f"{value!r} is not a valid xsd:{kind}") from None


def _norm(text) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


class ConceptLookup:
    """Find a SKOS concept in a scheme by its notation, prefLabel or altLabel."""

    def __init__(self, vocab: Graph):
        self.index = {}
        for concept, scheme in vocab.subject_objects(SKOS.inScheme):
            for prop in (SKOS.notation, SKOS.prefLabel, SKOS.altLabel):
                for label in vocab.objects(concept, prop):
                    self.index[(scheme, _norm(label))] = concept

    def __call__(self, scheme: URIRef, code: str) -> URIRef:
        concept = self.index.get((scheme, _norm(code)))
        if concept is None:
            raise ValueError(f"{code!r} is not in scheme {scheme.split('/')[-1]}")
        return concept


def map_row(tmap: dict, row: dict, lookup: ConceptLookup) -> Graph:
    """Apply one triples map to one row. Raises ValueError on bad data."""
    out = Graph()
    kind, key_template = tmap["subject"]
    subject = mint(kind, key_template.format(**row))
    cls = tmap["class"]
    if isinstance(cls, tuple):  # class chosen by a column value
        column, choices = cls
        if row[column] not in choices:
            raise ValueError(f"unknown {column} {row[column]!r}")
        cls = choices[row[column]]
    out.add((subject, RDF.type, cls))
    problems = []
    for predicate, template, how in tmap["properties"]:
        value = template.format(**row).strip()
        if not value:
            continue  # empty optional column: no triple (open world)
        try:
            out.add(_triple(subject, predicate, value, how, lookup))
        except ValueError as err:
            problems.append(str(err))
    if problems:  # all or nothing: never load half a row
        raise ValueError("; ".join(problems))
    return out


def _triple(subject, predicate, value: str, how, lookup: ConceptLookup):
    if not isinstance(how, tuple):
        return subject, predicate, to_literal(value, how)
    kind, arg = how
    if kind == "ref":
        return subject, predicate, mint(arg, value)
    if kind == "inverse":
        return mint(arg, value), predicate, subject
    if kind == "concept":
        return subject, predicate, lookup(arg, value)
    lookup(arg, value)  # "check": keep the code, but only if it is known
    return subject, predicate, Literal(value)


def run_mappings(con: sqlite3.Connection) -> tuple[Graph, list]:
    """Map every table; return (graph, quarantined rows as messages)."""
    con.row_factory = sqlite3.Row
    lookup = ConceptLookup(load_vocabularies())
    graph, errors = bind_all(Graph()), []
    for tmap in MAPPINGS:
        for row in con.execute(tmap["sql"]):
            try:
                graph += map_row(tmap, dict(row), lookup)
            except ValueError as err:
                key = tmap["subject"][1].format(**dict(row))
                errors.append(f"{tmap['subject'][0]} {key}: {err}")
    return graph, errors


if __name__ == "__main__":
    con = sqlite3.connect(build())  # a fresh copy of the source database
    graph, errors = run_mappings(con)
    print(f"Mapped {len(graph)} triples")
    for message in errors:
        print("  quarantined", message.replace("; ", "\n" + " " * 14))
    sample = bind_all(Graph())
    sample += graph.triples((DATA["policy/POL-1005"], None, None))
    print(sample.serialize(format="turtle").strip())
    conforms, _, text = validate(graph, allow_warnings=True)
    print("SHACL conforms:", conforms)
