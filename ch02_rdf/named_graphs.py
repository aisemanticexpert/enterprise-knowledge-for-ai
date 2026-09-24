# file: ch02_rdf/named_graphs.py
"""Named graphs in rdflib and pyoxigraph, and an RDF 1.2 statement annotation."""
from pyoxigraph import RdfFormat, Store
from rdflib import Dataset, Literal, URIRef
from rdflib.namespace import RDF

from ekai.kit import load_instances, load_ontology
from ekai.ns import DATA, ENT, PREFIXES
from ekai.store import LocalStore

CRM = URIRef("https://data.example.com/graph/crm")
CLAIMS = URIRef("https://data.example.com/graph/claims")
P003 = DATA["party/P003"]

# --- Part A: two systems, two named graphs, one shared party IRI (rdflib).
ds = Dataset()
ds.bind("ent", ENT)
crm = ds.graph(CRM)
crm.add((P003, RDF.type, ENT.Organization))
crm.add((P003, ENT.name, Literal("Brambleway Retail Inc")))
crm.add((P003, ENT.jurisdiction, Literal("US-IL")))
claims = ds.graph(CLAIMS)
claims.add((P003, ENT.name, Literal("BRAMBLEWAY RETAIL INC.")))
claims.add((P003, ENT.email, Literal("risk.brambleway@example.com")))

print("Part A: which system says what about P003?")
rows = ds.query("""
    SELECT ?g ?p ?o WHERE { GRAPH ?g { ?s ?p ?o } } ORDER BY ?g ?p""",
    initBindings={"s": P003})
for row in rows:
    source, prop = row.g.rsplit("/", 1)[-1], row.p.n3(ds.namespace_manager)
    print(f"  {source:<7} {prop:<17} {row.o}")

# --- Part B: the whole Kestrelford graph in pyoxigraph, split by layer.
store = LocalStore()  # in memory; LocalStore("kg-data") would persist to disk
store.load_graph(load_ontology(), graph="https://data.example.com/graph/ontology")
store.load_graph(load_instances(), graph="https://data.example.com/graph/instances")
print(f"\nPart B: {store.count():,} triples in the store")
per_graph = store.query("""
    SELECT ?g (COUNT(*) AS ?n) WHERE { GRAPH ?g { ?s ?p ?o } }
    GROUP BY ?g ORDER BY ?g""")
for row in per_graph:
    print(f"  {row['g']:<45} {int(row['n']):>5}")
policies = store.query(PREFIXES + """
    SELECT ?number ?holder WHERE {
      ?p ins:policyNumber ?number ; ins:hasPolicyHolder/ent:name ?holder .
    } ORDER BY ?number LIMIT 3""")
for row in policies:
    print(f"  {row['number']}  {row['holder']}")

# --- Part C: RDF 1.2 - say where a single statement came from.
TURTLE_12 = """
PREFIX ent: <https://ontology.example.com/enterprise/>
PREFIX src: <https://data.example.com/source/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
<https://data.example.com/party/P003> ent:jurisdiction "US-IL"
    {| ent:recordedIn src:crm ; ent:effectiveDate "2024-05-01"^^xsd:date |} .
"""
rdf12 = Store()  # pyoxigraph parses RDF 1.2 drafts; rdflib 7.6 does not (yet)
rdf12.load(TURTLE_12.encode(), format=RdfFormat.TURTLE)
print(f"\nPart C: 1 annotated statement became {len(rdf12)} triples")
answer = rdf12.query("""
    PREFIX ent: <https://ontology.example.com/enterprise/>
    SELECT ?source ?since WHERE {
      <https://data.example.com/party/P003> ent:jurisdiction "US-IL"
          {| ent:recordedIn ?source ; ent:effectiveDate ?since |} .
    }""")
for solution in answer:
    print(f"  US-IL is recorded in {solution['source'].value}"
          f" since {solution['since'].value}")
