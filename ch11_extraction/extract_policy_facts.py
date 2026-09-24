# file: ch11_extraction/extract_policy_facts.py
"""Ontology-constrained extraction: wording -> LLM -> triples -> SHACL ->
bounded retry -> accepted graph in the store + a human review queue.

Usage:  python ch11_extraction/extract_policy_facts.py [docs/<file>.md]
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV, RDF, RDFS, XSD

from ekai.kit import document_iri, load_instances, load_ontology, validate
from ekai.kit import load_shapes, load_vocabularies
from ekai.llm import MODEL, client
from ekai.ns import DATA, ENT, EV, PREFIXES, SH
from ekai.paths import DOCS_DIR
from ekai.store import LocalStore
from fact_mapper import section_chunks, to_graph
from ontology_models import build_models, schema_digest

REVIEW_FILE = Path(__file__).with_name("review_queue.jsonl")
MAX_ATTEMPTS, MIN_CONFIDENCE = 3, 0.7
SYSTEM = """You extract insurance facts for the Kestrelford knowledge graph.
Use only the classes and properties in the schema. Extract only what the
text states: never guess an amount, never convert a currency. Copy each
quote exactly from one labelled section. Use null for anything not stated.

Schema:
{digest}"""
FIX = """The knowledge graph rejected these items:
{problems}
Return the complete extraction again with these problems fixed. If the
text does not support an item, leave the item out."""


def ask(model, messages: list[dict]):
    completion = client.chat.completions.parse(
        model=MODEL, messages=messages, response_format=model)
    message = completion.choices[0].message
    return None if message.refusal else message.parsed


def violations(items: list[dict], context: Graph) -> dict[int, list[str]]:
    """Validate the graph as it would be after the merge (kit + chunks +
    new items), then route each violation back to the item that caused it."""
    data = context + sum((it["graph"] for it in items), Graph())
    _, report, _ = validate(data)
    found = {}
    for result in report.subjects(SH.resultSeverity, SH.Violation):
        focus = report.value(result, SH.focusNode)
        for i, it in enumerate(items):
            if (focus, None, None) in it["graph"]:
                found.setdefault(i, set()).add(
                    str(report.value(result, SH.resultMessage)))
    return {i: sorted(messages) for i, messages in found.items()}


def extract(model, digest, chunks, title, policy, kit, context, activity):
    """Ask, map, validate; feed violations back at most MAX_ATTEMPTS times."""
    sections = "\n\n".join(f"[{c['label']}] " + "\n".join(
        line for line in c["text"].splitlines() if line.strip())
        for c in chunks)
    messages = [{"role": "system", "content": SYSTEM.format(digest=digest)},
                {"role": "user", "content": f"Document: {title}\n\n{sections}"}]
    items, problems = [], {}
    for attempt in range(1, MAX_ATTEMPTS + 1):
        result = ask(model, messages)
        if result is None:  # refusal or unparsable: keep the last good try
            break
        items = to_graph(result, policy, kit, chunks, activity)
        problems = violations(items, kit + context)
        print(f"attempt {attempt}: {len(items)} items, "
              f"{len(problems)} with violations")
        if not problems:
            break
        listing = "\n".join(f"- {items[i]['kind']} {items[i]['label']!r}: {m}"
                            for i, ms in problems.items() for m in ms)
        messages += [{"role": "assistant", "content": result.model_dump_json()},
                     {"role": "user", "content": FIX.format(problems=listing)}]
    return items, problems


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        DOCS_DIR / "kestrelford-cp-endorsement-flood.md")
    onto, kit, doc = load_ontology(), load_instances(), document_iri(path.name)
    context, chunks = section_chunks(path, doc)
    # Entity linking for the policy: the graph already knows which policy
    # this document amends (endorsement rdfs:seeAlso document).
    policies = [kit.value(e, ENT.aboutAgreement)
                for e in kit.subjects(RDFS.seeAlso, doc)]
    policy = policies[0] if policies else DATA["policy/UNKNOWN"]
    activity = DATA[f"activity/extraction-{path.stem}"]
    agent = DATA[f"agent/{MODEL}"]
    context.add((activity, RDF.type, EV.ExtractionActivity))
    context.add((activity, PROV.used, doc))
    context.add((activity, PROV.wasAssociatedWith, agent))
    context.add((activity, PROV.startedAtTime, Literal(
        datetime.now(timezone.utc).isoformat(timespec="seconds"),
        datatype=XSD.dateTime)))
    context.add((agent, RDF.type, PROV.SoftwareAgent))
    model = build_models(onto, load_vocabularies())
    title = str(context.value(doc, DCTERMS.title))
    items, problems = extract(model, schema_digest(onto, load_shapes()),
                              chunks, title, policy, kit, context, activity)
    accepted, queue = Graph(), []
    for i, it in enumerate(items):
        reasons = problems.get(i, []) + (
            ["confidence below 0.7"] if it["confidence"] < MIN_CONFIDENCE else [])
        if policy == DATA["policy/UNKNOWN"]:
            reasons.append("no policy in the graph is linked to this document")
        if reasons:
            queue.append({"document": path.name, "kind": it["kind"],
                          "label": it["label"], "quote": it["quote"],
                          "confidence": it["confidence"], "reasons": reasons,
                          "triples": [" ".join(t.n3() for t in triple)
                                      for triple in it["graph"]]})
        else:
            accepted += it["graph"]
    with open(REVIEW_FILE, "w", encoding="utf-8") as f:
        f.writelines(json.dumps(entry) + "\n" for entry in queue)
    store = LocalStore()
    store.load_graph(kit, graph=str(DATA["graph/instances"]))
    store.load_graph(context + accepted,
                     graph=str(DATA[f"graph/extraction/{path.stem}"]))
    print(f"accepted {len(accepted)} triples; {len(queue)} item(s) queued "
          f"for review in {REVIEW_FILE.name}")
    rows = store.query(PREFIXES + """
        SELECT ?name ?property ?value ?section WHERE {
          ?fact a ev:ExtractedFact ; ev:factSubject ?s ; ev:factPredicate ?p ;
                ev:factValue ?value ; ev:supportedBy/ev:sectionTitle ?section .
          ?s ent:name ?name .
          FILTER (?p != ent:name)
          BIND (REPLACE(STR(?p), "^.*/", "") AS ?property)
        } ORDER BY ?name ?property""")
    for r in rows:
        print(f"  {r['name'][:22]:<22} {r['property']:<16} {r['value'][:12]:<12} "
              f"{r['section'][:26]}")
