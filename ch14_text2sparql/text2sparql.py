# file: ch14_text2sparql/text2sparql.py
"""Ontology-grounded Text2SPARQL: digest -> generate -> validate -> run.

Router: a confident template match answers first. Otherwise the model
writes a query, which is validated and run inside a bounded
self-correction loop. If that fails too, the user gets no answer plus the
closest question shape the template library can answer.
Run from the repository root:  python ch14_text2sparql/text2sparql.py
"""
import os
import sys
from pathlib import Path

from pydantic import BaseModel, Field
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD
from rdflib.paths import Path as PropertyPath
from rdflib.plugins.sparql import prepareQuery

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import label_index  # noqa: E402
from ch14_text2sparql.templates import route  # noqa: E402
from ekai.kit import (load_knowledge_graph, load_ontology,  # noqa: E402
                      load_vocabularies)
from ekai.ns import DATA, PREFIXES, bind_all  # noqa: E402
from ekai.store import LocalStore  # noqa: E402

MAX_ATTEMPTS, DEFAULT_LIMIT = 3, 100
LAYERS = ("enterprise", "insurance", "finance", "commercial")
STANDARD = {RDF.type, RDFS.label, RDFS.subClassOf, SKOS.prefLabel,
            SKOS.broader, DCTERMS.description}
OPEN = (str(DATA), str(XSD))  # instance IRIs and datatypes need no allow-list
EXAMPLES = """Q: Which policies does Tallowmere Bank plc hold?
SELECT ?policyNumber WHERE { ?p ins:hasPolicyHolder ?h ;
  ins:policyNumber ?policyNumber . ?h ent:name "Tallowmere Bank plc" . }
Q: What is the total claimed per currency?
SELECT ?cur (SUM(?amt) AS ?total) WHERE { ?c a ins:Claim ;
  ins:claimAmount ?amt ; ins:claimCurrency ?cur . } GROUP BY ?cur"""


class SparqlDraft(BaseModel):
    sparql: str = Field(description="One SPARQL SELECT or ASK query, "
                                    "without PREFIX lines")
    explanation: str = Field(description="One sentence on how it answers")


class Rejected(Exception):
    """A generated query that must not run."""


def qname(iri, names=bind_all(Graph()).namespace_manager) -> str:
    return names.normalizeUri(iri)  # ins:Claim rather than the full IRI


def schema_digest() -> tuple[str, set]:
    """A compact, model-readable view of the ontology + the allowed terms."""
    onto, vocab = load_ontology(LAYERS), load_vocabularies()
    lines, allowed = ["Classes:"], set(STANDARD)
    for cls in sorted(set(onto.subjects(RDF.type, OWL.Class)), key=str):
        if isinstance(cls, URIRef):
            allowed.add(cls)
            parents = [qname(p) for p in onto.objects(cls, RDFS.subClassOf)
                       if isinstance(p, URIRef)]
            extra = f" (subclass of {', '.join(parents)})" if parents else ""
            lines.append(f"  {qname(cls)}{extra}")
    lines.append("Properties (domain -> range):")
    for kind in (OWL.ObjectProperty, OWL.DatatypeProperty):
        for prop in sorted(onto.subjects(RDF.type, kind), key=str):
            allowed.add(prop)
            dom, rng = onto.value(prop, RDFS.domain), onto.value(prop, RDFS.range)
            ends = [qname(x) if isinstance(x, URIRef) else "?"
                    for x in (dom, rng)]
            lines.append(f"  {qname(prop)}: {ends[0]} -> {ends[1]}")
    concepts = sorted(vocab.subjects(RDF.type, SKOS.Concept), key=str)
    allowed.update(concepts)
    lines.append("Reference concepts: " + ", ".join(map(qname, concepts)))
    return "\n".join(lines), allowed


def iris_in(node, found: set) -> set:
    """Every IRI mentioned anywhere in a parsed query's algebra."""
    if isinstance(node, URIRef):
        found.add(node)
    elif isinstance(node, dict):
        iris_in(list(node.values()), found)
    elif isinstance(node, (list, tuple, set)):
        for value in node:
            iris_in(value, found)
    elif isinstance(node, PropertyPath):
        iris_in(list(vars(node).values()), found)
    return found


def validate(sparql: str, allowed: set) -> str:
    """Parse, check read-only and vocabulary, add a LIMIT. Returns the query."""
    text = PREFIXES + sparql if "PREFIX" not in sparql.upper() else sparql
    try:
        query = prepareQuery(text)  # updates (INSERT, DELETE ...) fail here
    except Exception as err:
        raise Rejected("syntax error: " + str(err).split("  (at char")[0][:90])
    if query.algebra.name not in ("SelectQuery", "AskQuery"):
        raise Rejected("only SELECT and ASK queries are allowed")
    if "ServiceGraphPattern" in repr(query.algebra):
        raise Rejected("SERVICE (federated queries) is not allowed")
    unknown = sorted(qname(i) for i in iris_in(query.algebra, set())
                     if i not in allowed and not str(i).startswith(OPEN))
    if unknown:
        raise Rejected("terms not in the ontology: " + ", ".join(unknown))
    if query.algebra.name == "SelectQuery" and query.algebra.p.name != "Slice":
        text += f"\nLIMIT {DEFAULT_LIMIT}"
        prepareQuery(text)  # still valid with the LIMIT added?
    return text


def generate(question: str, store, digest: str, allowed: set):
    """Ask the model for a query; feed errors and empty results back."""
    from ekai.llm import MODEL, client
    messages = [
        {"role": "system", "content": "Write SPARQL for this ontology. Use only "
         "the terms listed. Prefixes ent, ins, fin, com, voc, rdfs, skos, xsd "
         f"are declared for you.\n{digest}\n\nExamples:\n{EXAMPLES}"},
        {"role": "user", "content": question}]
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            reply = client.chat.completions.parse(
                model=MODEL, messages=messages, response_format=SparqlDraft)
            draft = reply.choices[0].message.parsed
            sparql = validate(draft.sparql, allowed)
            rows = store.query(sparql)
            if rows == []:
                raise Rejected("the query ran but returned no rows")
            return sparql, rows
        except Exception as err:  # Rejected, API or store errors
            feedback = str(err)[:300]
            print(f"   attempt {attempt} failed: {feedback[:60]}")
            messages.append({"role": "user", "content": f"That failed: "
                             f"{feedback}. Return a corrected query."})
    return None


def answer(question: str, store, index: dict, digest: str, allowed: set):
    """Return (route, sparql, rows, note); route: template|generated|none."""
    match = route(question, index)
    if match and match[2]:
        return "template", match[1], store.query(match[1]), match[0].name
    if os.getenv("OPENAI_API_KEY"):
        result = generate(question, store, digest, allowed)
        if result:
            return "generated", result[0], result[1], ""
    # Degrade gracefully: never run a weak guess, point to what we can answer.
    note = f"closest template: {match[0].question}" if match else "no template"
    return "none", None, [], note


def main() -> None:
    store = LocalStore()
    store.load_graph(load_knowledge_graph(with_rules=True))
    index, (digest, allowed) = label_index(store), schema_digest()
    print(f"Schema digest: {len(digest.splitlines())} lines, "
          f"{len(allowed)} allowed terms")
    for query in ("SELECT ?p WHERE { ?p ins:holder ?h }",
                  "DELETE WHERE { ?s ?p ?o }",
                  "SELECT ?c WHERE { ?c a ins:Claim }"):
        try:
            checked = validate(query, allowed)
            print(f"   accepted, ends with: {checked.splitlines()[-1]}")
        except Rejected as err:
            print(f"   rejected: {str(err)[:70]}")
    for question in ("Which policies does Brambleway Retail hold?",
                     "Which portfolios hold instruments issued by Wrenfield Air?",
                     "How many claims are there per line of business?"):
        print(f"\nQ: {question}")
        how, sparql, rows, note = answer(question, store, index, digest, allowed)
        print(f"   route: {how} ({note})" if note else f"   route: {how}")
        for row in (rows[:3] if isinstance(rows, list) else [rows]):
            print(f"   {row}")


if __name__ == "__main__":
    main()
