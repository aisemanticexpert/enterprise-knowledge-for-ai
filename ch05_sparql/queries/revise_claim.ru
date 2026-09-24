# file: ch05_sparql/queries/revise_claim.ru
# SPARQL Update: the loss adjuster revises claim CLM-2001 down to 95,000.
PREFIX ent: <https://ontology.example.com/enterprise/>
PREFIX ins: <https://ontology.example.com/insurance/>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>

DELETE { GRAPH <https://data.example.com/graph/instances> {
           ?claim ins:claimAmount ?old } }
INSERT { GRAPH <https://data.example.com/graph/instances> {
           ?claim ins:claimAmount "95000.00"^^xsd:decimal } }
WHERE  { GRAPH <https://data.example.com/graph/instances> {
           ?claim ent:identifier "CLM-2001" ;
                  ins:claimAmount ?old } }
