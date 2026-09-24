# file: ch13_graphrag/local_search.py
"""GraphRAG local search on the Kestrelford graph.

1. Vector-only baseline: the top chunks for a relationship question.
2. Entity linking: names in the question -> IRIs in the graph.
3. k-hop neighbourhood expansion with SPARQL.
4. Subgraph -> sentences -> LLM context (answer only if a key is set).
Run from the repository root:  python ch13_graphrag/local_search.py
"""
import os
import sys
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import (VectorIndex, build_evidence,  # noqa: E402
                                          label_index, labels_for,
                                          link_entities, verbalise)
from ekai.ns import DATA, PREFIXES  # noqa: E402

QUESTION = "Which claims has Brambleway Retail made, and against which policies?"
HOPS = 2
MAX_SENTENCES = 40
# Predicates that add noise rather than meaning to an answer context.
SKIP = ["prov:wasDerivedFrom", "ent:email", "ins:underwrittenBy", "ent:playsRole",
        "ent:hasRole", "ent:rolePlayedBy", "rdfs:seeAlso", "ev:supportedBy",
        "rdfs:label", "ent:identifier", "ent:name"]
EXPANDABLE = ("party", "policy", "claim", "endorsement", "coverage", "exclusion",
              "portfolio", "instrument", "location")

HOP_QUERY = PREFIXES + """
SELECT ?s ?p ?o (isIRI(?o) AS ?iri) WHERE {{
  VALUES ?n {{ {nodes} }}
  {{ ?n ?p ?o . BIND(?n AS ?s) }} UNION {{ ?s ?p ?n . BIND(?n AS ?o) }}
  FILTER (?p NOT IN ({skip}))
}}"""


def expand(store, seeds: list[str], hops: int) -> list[tuple]:
    """Triples within `hops` steps of the seeds, nearest hop first."""
    triples, seen, frontier = {}, set(seeds), list(seeds)
    for _ in range(hops):
        if not frontier:
            break
        nodes = " ".join(f"<{n}>" for n in frontier)
        rows = store.query(HOP_QUERY.format(nodes=nodes, skip=", ".join(SKIP)))
        frontier = []
        for r in sorted(rows, key=lambda r: (r["s"], r["p"], r["o"])):
            is_iri = r["iri"] == "true"
            triples.setdefault((r["s"], r["p"], r["o"], is_iri), None)
            for node in (r["s"], r["o"] if is_iri else None):
                kind = str(node).removeprefix(str(DATA)).split("/")[0]
                if node and node not in seen and kind in EXPANDABLE:
                    seen.add(node)
                    frontier.append(node)
    return list(triples)  # dicts keep insertion order


def main() -> None:
    store, chunks, _ = build_evidence()
    print(f"Question: {QUESTION}\n")

    print("1) Vector-only retrieval (top 3 chunks)")
    for chunk_id, score in VectorIndex(list(chunks.values())).search(QUESTION, 3):
        c = chunks[chunk_id]
        print(f"   {score:.3f} {c.doc} | {c.section}")
        print(f"         mentions a claim id? {'CLM-' in c.text}")

    print("\n2) Entity linking")
    seeds = link_entities(QUESTION, label_index(store))
    for mention, iri in seeds.items():
        print(f"   {mention!r:22} -> {iri}")
    if not seeds:
        print("   no entity found: fall back to vector search")
        return

    triples = expand(store, list(seeds.values()), HOPS)
    iris = {x for s, p, o, is_iri in triples for x in (s, p, o if is_iri else s)}
    sentences = verbalise(triples, labels_for(store, sorted(iris)))
    print(f"\n3) {HOPS}-hop neighbourhood: {len(triples)} triples")
    context = "\n".join(sentences[:MAX_SENTENCES])
    print(f"\n4) Context: {len(sentences[:MAX_SENTENCES])} sentences. About claims:")
    for line in context.splitlines():
        if line.startswith("CLM-"):
            print("   " + textwrap.shorten(line, 80))

    if not os.getenv("OPENAI_API_KEY"):
        print("\n(Set OPENAI_API_KEY to generate the answer.)")
        return
    from ekai.llm import chat
    answer = chat([
        {"role": "system", "content": "Answer only from the facts given. "
         "If the facts do not contain the answer, say so."},
        {"role": "user", "content": f"Facts:\n{context}\n\nQuestion: {QUESTION}"}])
    print("\n5) Answer\n" + answer)


if __name__ == "__main__":
    main()
