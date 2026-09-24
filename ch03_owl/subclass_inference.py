# file: ch03_owl/subclass_inference.py
"""RDFS inference in miniature: subclasses, domains and ranges."""
import owlrl
from rdflib import Graph

from ekai.ns import PREFIXES, bind_all

TBOX_AND_DATA = """
@prefix ent:  <https://ontology.example.com/enterprise/> .
@prefix ins:  <https://ontology.example.com/insurance/> .
@prefix com:  <https://ontology.example.com/commercial/> .
@prefix fin:  <https://ontology.example.com/finance/> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix pol:  <https://data.example.com/policy/> .
@prefix inst: <https://data.example.com/instrument/> .
@prefix clm:  <https://data.example.com/claim/> .

# --- the schema (TBox): what the words mean
com:CommercialPolicy rdfs:subClassOf ins:InsurancePolicy .
ins:InsurancePolicy  rdfs:subClassOf ent:Agreement .
fin:EquityOption     rdfs:subClassOf fin:Derivative .
fin:Derivative       rdfs:subClassOf fin:FinancialInstrument .
ins:claimAgainst rdfs:domain ins:Claim ;
                 rdfs:range  ins:InsurancePolicy .

# --- the data (ABox): what each department recorded
pol:POL-1001  a com:CommercialPolicy .
inst:INST-009 a fin:EquityOption .
clm:CLM-2005  ins:claimAgainst pol:POL-1012 .
"""

QUESTIONS = {
    "Which agreements do we have?": "SELECT ?x WHERE { ?x a ent:Agreement }",
    "Which insurance policies?": "SELECT ?x WHERE { ?x a ins:InsurancePolicy }",
    "Which financial instruments?":
        "SELECT ?x WHERE { ?x a fin:FinancialInstrument }",
    "Which claims?": "SELECT ?x WHERE { ?x a ins:Claim }",
}


def ask(graph: Graph, label: str) -> None:
    print(f"--- {label} ({len(graph)} triples)")
    for question, sparql in QUESTIONS.items():
        rows = graph.query(PREFIXES + sparql + " ORDER BY ?x")
        answer = ", ".join(str(r.x).split("/", 3)[-1] for r in rows) or "(none)"
        print(f"  {question:<30} {answer}")


graph = bind_all(Graph()).parse(data=TBOX_AND_DATA, format="turtle")
ask(graph, "asserted facts only")

owlrl.DeductiveClosure(owlrl.RDFS_Semantics, axiomatic_triples=False,
                       datatype_axioms=False).expand(graph)
ask(graph, "after RDFS reasoning")

print("--- every type of INST-009, most specific first")
chain = graph.query(PREFIXES + """
    SELECT ?type (COUNT(DISTINCT ?super) AS ?supers) WHERE {
      <https://data.example.com/instrument/INST-009> a ?type .
      FILTER(STRSTARTS(STR(?type), STR(fin:)))
      OPTIONAL { ?type rdfs:subClassOf ?super FILTER(?super != ?type) }
    } GROUP BY ?type ORDER BY DESC(?supers)""")
for row in chain:
    name = row.type.n3(graph.namespace_manager)
    print(f"  {name:<25} {row.supers} class(es) above it")
