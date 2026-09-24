# file: ch05_sparql/cross_domain.py
"""Cross-domain question: commercial policyholders exposed to volatile paper.

Usage:  python ch05_sparql/cross_domain.py [threshold]   (default 0.80)
"""
import re
import sys
from pathlib import Path

from kg_store import build_store

QUERY = (Path(__file__).parent / "queries" / "volatile_exposure.rq").read_text()


def with_threshold(query: str, threshold: float) -> str:
    """Bind ?threshold by rewriting the VALUES clause of the query template.

    float() has already rejected anything that is not a number, so no text
    supplied by a user can reach the query (no SPARQL injection).
    """
    if not 0.0 <= threshold <= 1.0:
        raise ValueError("volatility scores run from 0 to 1")
    values = f"VALUES ?threshold {{ {threshold:.2f} }}"
    return re.sub(r"VALUES \?threshold \{[^}]*\}", values, query)


def main() -> None:
    threshold = float(sys.argv[1]) if len(sys.argv) > 1 else 0.80
    store = build_store()
    top = store.query("""
        PREFIX fin: <https://ontology.example.com/finance/>
        SELECT (MAX(?v) AS ?maxVolatility) WHERE { ?i fin:volatilityScore ?v }""")
    print(f"Highest volatility score in the graph: {top[0]['maxVolatility']}")
    print(f"Threshold: {threshold:.2f}\n")
    rows = store.query(with_threshold(QUERY, threshold))
    if not rows:
        print("No commercial policyholder is exposed above this threshold.")
    for r in rows:
        print(f"{r['holderName']}: {r['policyNumber']} ({r['policyType']})")
        print(f"    {r['instrumentName']} ({r['volatility']}) "
              f"in {r['portfolioName']}")


if __name__ == "__main__":
    main()
