# file: ch04_shacl/first_shapes.py
"""Validate three incoming claims against the intake shapes; read the report."""
from pathlib import Path

import pyshacl
from rdflib import Graph, URIRef

from ekai.ns import PREFIXES, bind_all

HERE = Path(__file__).parent

CLAIMS = """
@prefix ins:     <https://ontology.example.com/insurance/> .
@prefix xsd:     <http://www.w3.org/2001/XMLSchema#> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix clm:     <https://data.example.com/claim/> .

clm:CLM-3001 a ins:Claim ;                      # a clean claim
    ins:claimAmount 18500.00 ; ins:claimCurrency "USD" ;
    ins:lossDate "2026-04-03"^^xsd:date ; ins:reportedDate "2026-04-10"^^xsd:date ;
    dcterms:description "Customer slipped on a wet floor in store" .

clm:CLM-3002 a ins:Claim ;                      # three hard errors, one warning
    ins:claimAmount "eighteen thousand" ; ins:claimCurrency "usd" ;
    ins:lossDate "2026-05-09"^^xsd:date ; ins:reportedDate "2026-05-02"^^xsd:date ;
    dcterms:description "Slip" .

clm:CLM-3003 a ins:Claim ;                      # only an Info finding
    ins:claimAmount 4200.00 ; ins:claimCurrency "EUR" ;
    ins:lossDate "2026-06-11"^^xsd:date ;
    dcterms:description "Hail damage to a delivery van windscreen" .
"""

REPORT_QUERY = PREFIXES + """
SELECT ?focus ?severity ?component ?message WHERE {
  ?report a sh:ValidationReport ; sh:result ?r .
  ?r sh:focusNode ?focus ; sh:resultSeverity ?severity ;
     sh:sourceConstraintComponent ?component ; sh:resultMessage ?message .
} ORDER BY ?focus ?severity ?message
"""

data = Graph().parse(data=CLAIMS, format="turtle")
shapes = Graph().parse(HERE / "intake_shapes.ttl", format="turtle")

conforms, report, text = pyshacl.validate(data, shacl_graph=shapes)
print("Conforms:", conforms)
print(text.splitlines()[2])  # "Results (n):"

# The report is itself an RDF graph, so we can query it like any other.
bind_all(report)
for row in report.query(REPORT_QUERY):
    focus = row.focus.rsplit("/", 1)[-1]
    severity = row.severity.split("#")[-1]
    component = row.component.split("#")[-1].removesuffix("ConstraintComponent")
    print(f"  {focus:<9} {severity:<9} {component:<12} {row.message}")

# Severity is a policy decision. Without the broken claim, only an Info
# finding is left: does the batch conform? That depends on your settings.
clean = Graph() + data
clean.remove((URIRef("https://data.example.com/claim/CLM-3002"), None, None))
for infos in (False, True):
    ok = pyshacl.validate(clean, shacl_graph=shapes, allow_infos=infos)[0]
    print(f"Without CLM-3002, allow_infos={infos}: conforms={ok}")
