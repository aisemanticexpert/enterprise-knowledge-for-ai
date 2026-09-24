# file: ch17_agents/tools_demo.py
"""Call each tool directly, as an agent would, and show the guardrails."""
import json
import textwrap

from kg_tools import call_tool

PROPOSED_CLAIM = """
@prefix ins: <https://ontology.example.com/insurance/> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
<https://data.example.com/claim/CLM-3001> a ins:Claim ;
    ins:claimAgainst <https://data.example.com/policy/POL-9999> ;
    ins:hasClaimant <https://data.example.com/party/P003> ;
    ins:claimAmount "-1200.00"^^xsd:decimal ;
    ins:claimCurrency "USD" ;
    ins:lossDate "2026-08-02"^^xsd:date .
"""

CALLS = [
    ("describe_concept", {"term": "high-value claim"}),
    ("run_sparql", {"query": """
        SELECT ?claim ?amount WHERE {
          ?c a ins:HighValueClaim ; ent:identifier ?claim ;
             ins:claimAmount ?amount .
        } ORDER BY DESC(?amount)"""}),
    ("run_sparql", {"query": "DELETE WHERE { ?s ?p ?o }"}),
    ("run_sparql", {"query": "SELECT * WHERE { SERVICE <https://x.example.org/q>"
                             " { ?s ?p ?o } }"}),
    ("validate_record", {"turtle": PROPOSED_CLAIM}),
    ("search_documents", {"query": "extortion payment consent", "k": 2}),
    ("drop_graph", {}),
]

for name, args in CALLS:
    result = json.loads(call_tool(name, args))
    if "problems" in result:  # SHACL report: the messages are what matter
        result = [problem["message"] for problem in result["problems"]]
    print(f"== {name}")
    print(textwrap.fill(json.dumps(result, ensure_ascii=False)[:230], 80))
