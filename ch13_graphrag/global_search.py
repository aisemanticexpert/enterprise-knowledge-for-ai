# file: ch13_graphrag/global_search.py
"""GraphRAG global search: communities, community reports, map-reduce.

1. Project the knowledge graph onto an entity graph (networkx).
2. Detect communities with Louvain (Leiden needs an extra backend).
3. Write one report per community (LLM, or an offline extractive report).
4. Answer a whole-portfolio question by map-reduce over the reports.
Run from the repository root:  python ch13_graphrag/global_search.py
"""
import os
import sys
import textwrap
from collections import Counter
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import build_evidence, labels_for  # noqa: E402
from ch13_graphrag.evidence_index import verbalise  # noqa: E402
from ch13_graphrag.local_search import expand  # noqa: E402
from ekai.ns import DATA, PREFIXES  # noqa: E402

SHOW = 3  # communities to print
QUESTION = "What are the main risk themes across Kestrelford's clients?"
EDGES = PREFIXES + """
SELECT DISTINCT ?a ?b WHERE {
  { ?a ins:hasPolicyHolder ?b } UNION { ?a ins:claimAgainst ?b }
  UNION { ?a ins:hasEndorsement ?b } UNION { ?a fin:ownedBy ?b }
  UNION { ?a fin:holdsPosition/fin:positionIn ?b } UNION { ?a fin:issuedBy ?b }
  UNION { ?a fin:underlying ?b } UNION { ?a com:riskLocation ?b }
  UNION { ?a ent:locatedIn ?b }
}"""


def kind(iri: str) -> str:
    return iri.removeprefix(str(DATA)).split("/")[0]


def report_for(store, members: list[str], labels: dict) -> str:
    """One community report. Offline: an extractive summary of the facts."""
    triples = [t for t in expand(store, members, 1) if t[0] in members]
    iris = {x for s, p, o, is_iri in triples for x in (s, p, o if is_iri else s)}
    facts = verbalise(triples, labels_for(store, sorted(iris)))[:60]
    if os.getenv("OPENAI_API_KEY"):
        from ekai.llm import CHEAP_MODEL, chat
        prompt = ("Write a community report for an insurance and wealth firm: "
                  "a short title, then three sentences on the main entities, "
                  "their relationships and any risks. Use only these facts.\n"
                  + "\n".join(facts))
        return chat(prompt, model=CHEAP_MODEL)
    kinds = Counter(kind(m) for m in members)
    names = ", ".join(sorted(labels[m] for m in members if kind(m) != "location"))
    claims = [f for f in facts if "description:" in f]
    return (f"Members ({', '.join(f'{n} {k}' for k, n in kinds.items())}): "
            f"{names}." + (" Claims: " + " ".join(claims) if claims else ""))


def main() -> None:
    store, _, _ = build_evidence()
    graph = nx.Graph()
    graph.add_edges_from(sorted((r["a"], r["b"]) for r in store.query(EDGES)))
    print(f"Entity graph: {graph.number_of_nodes()} nodes, "
          f"{graph.number_of_edges()} edges")

    communities = nx.community.louvain_communities(graph, seed=42)
    communities = sorted((sorted(c) for c in communities),
                         key=lambda c: (-len(c), c))  # stable order
    labels = labels_for(store, sorted(graph.nodes))
    reports = []
    for number, members in enumerate(communities, start=1):
        if len(members) < 3:  # tiny communities rarely deserve a report
            continue
        report = report_for(store, members, labels)
        reports.append(report)
        if number <= SHOW:
            short = textwrap.shorten(report, 250)
            print(f"\nCommunity {number} ({len(members)} nodes)")
            print(textwrap.fill(short, 84, initial_indent="  ",
                                subsequent_indent="  "))
    print(f"\n... {len(communities) - SHOW} more communities, "
          f"{len(reports)} reports in total")

    if not os.getenv("OPENAI_API_KEY"):
        print(f"\n(Set OPENAI_API_KEY to map-reduce {len(reports)} reports.)")
        return
    from ekai.llm import CHEAP_MODEL, chat
    partials = []
    for report in reports:  # map: one partial answer per report
        partial = chat(f"Report:\n{report}\n\nQuestion: {QUESTION}\n"
                       "Answer from the report only, or reply NONE.",
                       model=CHEAP_MODEL)
        if partial.strip().upper() != "NONE":
            partials.append(partial)
    answer = chat("Combine these partial answers into one answer of at most "
                  f"five bullet points.\nQuestion: {QUESTION}\n\n"
                  + "\n---\n".join(partials))  # reduce
    print(f"\nGlobal answer from {len(partials)} partial answers:\n{answer}")


if __name__ == "__main__":
    main()
