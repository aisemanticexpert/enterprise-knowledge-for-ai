# file: ch14_text2sparql/templates.py
"""A small library of reviewed SPARQL templates and a router that picks one.

Each template answers one frequent question shape. Slots are filled with
IRIs found by entity linking, never with raw user text, so a template
cannot be turned into a different query by what the user types.
"""
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import link_entities, tokenize  # noqa: E402
from ekai.ns import DATA, PREFIXES  # noqa: E402


@dataclass
class Template:
    name: str
    question: str       # the question shape, shown to users as a suggestion
    keywords: set[str]  # words that signal this question shape
    slots: list[str]    # kinds of entity the template needs, e.g. ["policy"]
    body: str           # SPARQL with {policy}, {party} ... placeholders


TEMPLATES = [
    Template("claims_on_policy", "Which claims were made against a policy?",
             {"claim", "made", "against"}, ["policy"], """
SELECT ?claimId ?amount ?currency WHERE {
  ?claim ins:claimAgainst <{policy}> ; ent:identifier ?claimId ;
         ins:claimAmount ?amount ; ins:claimCurrency ?currency .
} ORDER BY ?claimId"""),
    Template("coverages_of_policy", "What cover and limits does a policy have?",
             {"coverage", "cover", "limit"}, ["policy"], """
SELECT ?coverage ?limit ?currency WHERE {
  <{policy}> ins:hasCoverage ?cov .
  ?cov ent:name ?coverage ; ins:hasLimit ?lim .
  ?lim ent:amount ?limit ; ent:currency ?currency .
} ORDER BY ?coverage"""),
    Template("policies_of_party", "Which policies does a party hold?",
             {"policy", "hold", "held"}, ["party"], """
SELECT ?policyNumber ?type WHERE {
  ?policy ins:hasPolicyHolder <{party}> ; ins:policyNumber ?policyNumber ;
          a/rdfs:label ?type .
} ORDER BY ?policyNumber"""),
    Template("open_claims", "Which claims are open?",
             {"open", "outstanding", "claim"}, [], """
SELECT ?claimId ?policyNumber WHERE {
  ?claim ins:claimStatus voc:ClaimOpen ; ent:identifier ?claimId ;
         ins:claimAgainst/ins:policyNumber ?policyNumber .
} ORDER BY ?claimId"""),
    Template("portfolio_holdings", "What does a portfolio hold?",
             {"hold", "holding", "position", "portfolio"}, ["portfolio"], """
SELECT ?instrument ?weight WHERE {
  <{portfolio}> fin:holdsPosition ?pos .
  ?pos fin:positionIn/ent:name ?instrument ; fin:portfolioWeight ?weight .
} ORDER BY DESC(?weight)"""),
]


def route(question: str, index: dict[str, str]):
    """Return (template, sparql, confident) for the best template, or None.

    Words are compared in singular form ("claims" -> "claim"). A template
    is a candidate only when every slot it needs was found; it is
    *confident* when at least two of its keywords appear as well.
    """
    words = {w.removesuffix("ies") + "y" if w.endswith("ies") else w.rstrip("s")
             for w in tokenize(question)}
    found: dict[str, str] = {}
    for iri in link_entities(question, index).values():
        found.setdefault(iri.removeprefix(str(DATA)).split("/")[0], iri)
    best, best_score = None, 0
    for t in TEMPLATES:
        hits = len(t.keywords & words)
        if hits == 0 or any(slot not in found for slot in t.slots):
            continue
        score = hits + 2 * len(t.slots)  # prefer the more specific template
        if score > best_score:
            sparql = t.body
            for slot in t.slots:  # plain replace: SPARQL itself uses braces
                sparql = sparql.replace("{" + slot + "}", found[slot])
            best, best_score = (t, PREFIXES + sparql, hits >= 2), score
    return best
