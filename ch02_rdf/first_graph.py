# file: ch02_rdf/first_graph.py
"""Build RDF triples in code, read a Turtle file, query it, emit JSON-LD."""
from decimal import Decimal
from pathlib import Path

from rdflib import BNode, Graph, Literal
from rdflib.namespace import RDF, XSD

from ekai.ns import DATA, ENT, INS, bind_all

HERE = Path(__file__).parent

# --- Part A: three business facts, one triple each (plus two more).
g = bind_all(Graph())
brambleway = DATA["party/P003"]
claim = DATA["claim/CLM-2001"]
g.add((brambleway, RDF.type, ENT.Organization))
g.add((brambleway, ENT.name, Literal("Brambleway Retail Inc")))
g.add((claim, INS.hasClaimant, brambleway))
g.add((claim, INS.claimAmount, Literal(Decimal("245000.00"))))
g.add((claim, INS.lossDate, Literal("2026-02-14", datatype=XSD.date)))
print(f"Part A: {len(g)} triples")
print(g.serialize(format="turtle"))

# Datatypes matter: a Python float becomes xsd:double, not xsd:decimal.
for value in (Literal(245000.00), Literal(Decimal("245000.00")), Literal(42)):
    print(f"{value.n3(g.namespace_manager):<32} -> {value.toPython()!r}")

# --- Part B: read a hand-written Turtle file and look inside it.
policy = bind_all(Graph()).parse(HERE / "policy.ttl", format="turtle")
print(f"\nPart B: policy.ttl holds {len(policy)} triples")
pol = DATA["policy/POL-1005"]
for p, o in policy.predicate_objects(pol):
    print(f"  {p.n3(policy.namespace_manager):<22} {o.n3(policy.namespace_manager)}")

where = policy.value(DATA["party/P004"], ENT.locatedIn)
print(f"Wrenfield is located in a {type(where).__name__}:",
      policy.value(where, ENT.name))
print("Blank node?", isinstance(where, BNode))

QUERY = """
SELECT ?coverage ?limit ?ccy WHERE {
  ?policy ins:policyNumber "POL-1005" ;
          ins:hasCoverage ?c .
  ?c ent:name ?coverage ;
     ins:hasLimit [ ent:amount ?limit ; ent:currency ?ccy ] .
} ORDER BY DESC(?limit)
"""
for row in policy.query(QUERY):  # prefixes come from the graph's bindings
    print(f"  {row.coverage:<22} {row.limit:>12} {row.ccy}")

# --- Part C: the same party as JSON-LD, then back again.
party = policy.cbd(DATA["party/P004"])  # the party plus its blank nodes
context = {"ent": str(ENT), "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
           "name": "ent:name"}
json_ld = party.serialize(format="json-ld", context=context, indent=2)
print("\nPart C: JSON-LD\n" + json_ld)
back = Graph().parse(data=json_ld, format="json-ld")
print("Round trip keeps", len(back), "of", len(party), "triples")
