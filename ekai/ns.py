"""ekai.ns - the namespaces of the Kestrelford enterprise ontology.

Import the ones you need, e.g. `from ekai.ns import ENT, INS, DATA, bind_all`.
Every IRI uses the example.com domain, which is reserved for documentation.
"""
from rdflib import Graph, Namespace
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, RDFS, SH, SKOS, XSD

_BASE = "https://ontology.example.com/"

# Our own ontology layers (see ontology/*.ttl)
ENT = Namespace(_BASE + "enterprise/")  # enterprise (core) layer
INS = Namespace(_BASE + "insurance/")  # insurance domain layer
FIN = Namespace(_BASE + "finance/")  # finance / wealth domain layer
COM = Namespace(_BASE + "commercial/")  # commercial-lines departmental layer
ALN = Namespace(_BASE + "alignment/")  # alignment to public standards
EV = Namespace(_BASE + "evidence/")  # documents, chunks and extracted facts
VOC = Namespace(_BASE + "vocab/")  # SKOS reference data (ontology/vocabularies.ttl)
SHP = Namespace(_BASE + "shapes/")  # SHACL shapes (shapes/*.ttl)
RUL = Namespace(_BASE + "rules/")  # SHACL-AF rules (rules/*.ttl)

# Instance data: https://data.example.com/<type>/<ID>, e.g. DATA["policy/POL-1001"]
DATA = Namespace("https://data.example.com/")

# Standard vocabularies, re-exported so chapters import from one place
DCT = DCTERMS
__all__ = [
    "ENT", "INS", "FIN", "COM", "ALN", "EV", "VOC", "SHP", "RUL", "DATA",
    "SH", "PROV", "SKOS", "DCT", "OWL", "RDF", "RDFS", "XSD",
    "PREFIX_MAP", "PREFIXES", "bind_all",
]

# prefix -> namespace, in the order they appear in PREFIXES
PREFIX_MAP = {
    "ent": ENT, "ins": INS, "fin": FIN, "com": COM, "aln": ALN, "ev": EV,
    "voc": VOC, "shp": SHP, "rul": RUL, "data": DATA,
    "rdf": RDF, "rdfs": RDFS, "owl": OWL, "xsd": XSD, "skos": SKOS,
    "sh": SH, "prov": PROV, "dcterms": DCT,
}

# A ready-made SPARQL prefix block: query = PREFIXES + "SELECT ..."
PREFIXES = "".join(f"PREFIX {p}: <{ns}>\n" for p, ns in PREFIX_MAP.items())


def bind_all(graph: Graph) -> Graph:
    """Bind every prefix above to `graph` (for readable Turtle output)."""
    for prefix, namespace in PREFIX_MAP.items():
        graph.bind(prefix, namespace, override=True)
    return graph
