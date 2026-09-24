# file: ch01_why/three_answers.py
"""One question, three departmental answers, then one answer from a graph.

Question: "What is Kestrelford Group's exposure to Brambleway Retail?"
"""
from ekai.kit import load_instances, load_ontology
from ekai.ns import DATA, ENT, PREFIXES

# --- Part 1: three department extracts, as each system really stores them.
UNDERWRITING = [  # policy admin system: "customer", exposure = sum of limits
    {"customer": "Brambleway Retail Inc", "policy": "POL-1001",
     "exposure": 19_500_000, "ccy": "USD"},
    {"customer": "Brambleway Retail Inc", "policy": "POL-1002",
     "exposure": 6_000_000, "ccy": "USD"},
]
CLAIMS = [  # claims system: "claimant", exposure = amount still open
    {"claimant": "BRAMBLEWAY RETAIL INC.", "claim": "CLM-2001",
     "exposure": 245_000, "ccy": "USD", "status": "Open"},
    {"claimant": "BRAMBLEWAY RETAIL INC.", "claim": "CLM-2002",
     "exposure": 0, "ccy": "USD", "status": "Closed"},
]
WEALTH = [  # investment risk system: "issuer", exposure = market value
    {"issuer": "Brambleway Retail Incorporated", "holding": "POS-001",
     "exposure": 286_000, "ccy": "USD"},
    {"issuer": "Brambleway Retail Incorporated", "holding": "POS-002",
     "exposure": 214_500, "ccy": "USD"},
    {"issuer": "Brambleway Retail Incorporated", "holding": "POS-003",
     "exposure": 47_700, "ccy": "USD"},
]
SYSTEMS = [("Underwriting", UNDERWRITING, "customer"),
           ("Claims", CLAIMS, "claimant"),
           ("Wealth", WEALTH, "issuer")]


def naive_answer(name: str, fuzzy: bool = False) -> None:
    """What a quick report (or an LLM given raw tables) would do."""
    def match(value: str) -> bool:
        if fuzzy:  # "clean up" names: lower case, compare the first word
            return value.lower().split()[0] == name.lower().split()[0]
        return value == name

    print(f'{"Fuzzy" if fuzzy else "Exact"} lookup for "{name}":')
    total = 0
    for system, rows, column in SYSTEMS:
        hits = [r for r in rows if match(r[column])]
        subtotal = sum(r["exposure"] for r in hits)
        total += subtotal
        print(f"  {system:<12} matched {len(hits)} rows, 'exposure' = {subtotal:,}")
    print(f"  Total 'exposure' = {total:,}\n")


# --- Part 2: the same facts in one graph with shared meaning.
QUERY = PREFIXES + """
SELECT ?role ?thing ?measure ?amount ?ccy WHERE {
  BIND(<https://data.example.com/party/P003> AS ?org)
  {   # insurance: the organisation holds policies with coverage limits
      ?thing ins:hasPolicyHolder ?org ; ent:currency ?ccy .
      { SELECT ?thing (SUM(?l) AS ?amount) WHERE {
          ?thing ins:hasCoverage/ins:hasLimit/ent:amount ?l } GROUP BY ?thing }
      BIND("policyholder" AS ?role) BIND("sum of coverage limits" AS ?measure)
  } UNION {   # claims: the organisation made claims that are still open
      ?thing ins:hasClaimant ?org ; ins:claimAmount ?amount ;
             ins:claimCurrency ?ccy ; ins:claimStatus voc:ClaimOpen .
      BIND("claimant" AS ?role) BIND("open claim amount" AS ?measure)
  } UNION {   # wealth: portfolios hold instruments the organisation issued
      ?thing fin:positionIn/fin:issuedBy ?org ; fin:marketValue ?amount .
      ?pf fin:holdsPosition ?thing ; fin:baseCurrency ?ccy .
      BIND("issuer" AS ?role) BIND("market value held" AS ?measure)
  }
} ORDER BY ?role ?thing
"""


def graph_answer() -> None:
    graph = load_ontology() + load_instances()
    print(f"Unified graph: {len(graph):,} triples")
    name = graph.value(DATA["party/P003"], ENT.name)
    print(f"One party, one IRI: data:party/P003 = {name}")
    for row in graph.query(QUERY):
        thing = str(row.thing).rsplit("/", 1)[-1]
        amount = float(row.amount)
        print(f"  as {row.role:<12} {thing:<9} {row.measure:<24} "
              f"{amount:>14,.2f} {row.ccy}")


if __name__ == "__main__":
    naive_answer("Brambleway Retail Inc")
    naive_answer("Brambleway Retail Inc", fuzzy=True)
    graph_answer()
