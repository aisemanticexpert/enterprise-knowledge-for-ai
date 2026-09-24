# file: ch20_capstone/platform/frontdoor.py
"""The front door: decide how to answer, then answer. Data questions go to
vetted SPARQL templates, 'what does X mean' goes to the ontology, and
everything else goes to hybrid retrieval plus a grounded answer."""
import json
import re
import time

from rdflib.plugins.sparql import prepareQuery

from ekai.kit import load_query
from ekai.ns import PREFIXES

from .answer import grounded_answer
from .retrieve import retriever

PARTY_POLICIES = PREFIXES + """
SELECT ?policyNumber ?type WHERE {
  ?party ent:name ?name . FILTER (STRSTARTS(LCASE(?name), LCASE("NAME")))
  ?policy ins:hasPolicyHolder ?party ; ins:policyNumber ?policyNumber ;
          a ?t . ?t rdfs:label ?type . } ORDER BY ?policyNumber"""
TEMPLATES = {  # name: (question pattern, SPARQL, placeholder for group 1)
    "high_value_claims": (r"high.value claims?", load_query("high_value_claims"),
                          None),
    "concentrated_positions": (r"concentrated positions?",
                               load_query("concentrated_positions"), None),
    "claims_per_policy": (r"claims per policy|how many claims",
                          load_query("claims_per_policy"), None),
    "policies_in_force": (r"in force on (\d{4}-\d{2}-\d{2})",
                          load_query("policies_in_force"), "2027-01-01"),
    "coverage_lookup": (r"coverages? (?:of|on|for) (POL-\d+)",
                        load_query("coverage_lookup"), "POL-1001"),
    "party_policies": (r"policies (?:does|do) ([\w .&-]+?) (?:hold|have)",
                       PARTY_POLICIES, "NAME"),
}
ROUTER_TOOL = {"type": "function", "function": {
    "name": "route", "description": "Choose how to answer the question.",
    "parameters": {"type": "object", "additionalProperties": False,
                   "required": ["destination", "term"], "properties": {
                       "destination": {"type": "string", "enum": [
                           "graph_query", "concept", "documents"]},
                       "term": {"type": "string",
                                "description": "Concept name, if any."}}}}}


def to_sparql(question: str) -> tuple[str, str] | None:
    for name, (pattern, query, slot) in TEMPLATES.items():
        if match := re.search(pattern, question, re.I):
            if slot:  # values come from a strict regex group, never raw text
                query = query.replace(slot, match.group(1).strip())
            if prepareQuery(query).algebra.name != "SelectQuery":
                raise ValueError("templates must be read-only SELECT queries")
            return name, query
    return None


def describe(term: str) -> list[dict]:
    term = re.sub(r"[^\w -]", "", term).strip().lower()
    return retriever().store.query(PREFIXES + f"""
        SELECT ?concept ?label ?definition WHERE {{
          ?concept rdfs:label|skos:prefLabel ?label ; skos:definition ?definition .
          FILTER (LCASE(STR(?label)) = "{term}") }} LIMIT 3""")


def choose_route(question: str, use_llm: bool) -> tuple[str, str]:
    concept = re.match(r"(?:what does|define|what is meant by)\s+(?:an? |the )?"
                       r"([\w -]+?)(?: mean)?\??$", question, re.I)
    if concept and describe(concept.group(1)):
        return "concept", concept.group(1)
    if to_sparql(question):
        return "graph_query", ""
    if use_llm:  # let the model pick; fall back to documents on anything odd
        from ekai.llm import MODEL, client
        msg = client.chat.completions.create(
            model=MODEL, tools=[ROUTER_TOOL], tool_choice="required",
            messages=[{"role": "user", "content": question}]).choices[0].message
        args = json.loads(msg.tool_calls[0].function.arguments or "{}") \
            if msg.tool_calls else {}
        if args.get("destination") == "concept" and describe(args.get("term", "")):
            return "concept", args["term"]
    return "documents", ""


def ask(question: str, use_llm: bool = False, k: int = 6) -> dict:
    start = time.perf_counter()
    route, term = choose_route(question, use_llm)
    result = {"question": question, "route": route}
    if route == "graph_query":
        name, query = to_sparql(question)
        result.update(template=name, sparql=query,
                      rows=retriever().store.query(query))
    elif route == "concept":
        result.update(rows=describe(term))
    else:
        evidence = retriever().retrieve(question, k)
        result.update(evidence=evidence,
                      **grounded_answer(question, evidence, use_llm))
    result["ms"] = round((time.perf_counter() - start) * 1000, 1)
    return result
