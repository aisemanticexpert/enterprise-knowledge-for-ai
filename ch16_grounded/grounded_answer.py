# file: ch16_grounded/grounded_answer.py
"""Evidence-grounded answers: pack -> answer -> verify -> render.

The model sees evidence labels (E1, E2 ... and F1, F2 ... for graph facts)
and must cite them. The backend checks every citation and resolves the
labels to document, section and page itself; the model never writes a
source reference. Without OPENAI_API_KEY the program verifies two
hand-written answers instead of calling a model.
Run from the repository root:  python ch16_grounded/grounded_answer.py
"""
import os
import re
import sys
import textwrap
from pathlib import Path

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import labels_for, tokenize  # noqa: E402
from ch13_graphrag.evidence_index import link_entities, verbalise  # noqa: E402
from ch13_graphrag.local_search import expand  # noqa: E402
from ch15_hybrid.hybrid_retrieval import HybridRetriever  # noqa: E402
from ekai.ns import PREFIXES  # noqa: E402

QUESTION = "What is the cyber extortion sublimit for Wrenfield Air Ltd?"
TOP_K, MAX_FACTS, MIN_OVERLAP = 5, 8, 2
RULES = ("Answer only from the evidence. Cite every claim with [E#] or [F#] "
         "and copy a short exact quote for each [E#]. If the evidence does "
         "not answer the question, set abstain to true.")


class Citation(BaseModel):
    evidence_id: str = Field(description="An evidence label such as E2")
    quote: str = Field(description="Words copied exactly from that evidence")


class GroundedAnswer(BaseModel):
    answer: str = Field(description="The answer, with [E#] or [F#] markers")
    citations: list[Citation]
    graph_facts_used: list[str] = Field(description="Fact labels such as F1")
    abstain: bool = Field(description="True if the evidence cannot answer")


def pack(retriever, question: str):
    """Label the retrieved chunks E1.. and nearby graph facts F1.."""
    hits = retriever.search(question, TOP_K)
    evidence = {f"E{n}": retriever.chunks[cid] for n, (cid, _) in
                enumerate(hits, start=1)}
    seeds = list(link_entities(question, retriever.names).values())
    triples = [t for t in expand(retriever.store, seeds, 1)  # IRI objects,
               if t[3] and not t[1].endswith("#type")][:MAX_FACTS]  # no types
    iris = {x for s, p, o, _ in triples for x in (s, p, o)}
    sentences = verbalise(triples, labels_for(retriever.store, sorted(iris)))
    facts = {f"F{n}": (t, s) for n, (t, s) in
             enumerate(zip(triples, sentences), start=1)}
    text = "\n\n".join(f"[{label}] {c.section}\n{c.text}"
                       for label, c in evidence.items())
    lines = [f"[{label}] {sentence}" for label, (_, sentence) in facts.items()]
    return evidence, facts, text + "\n\nGraph facts:\n" + "\n".join(lines)


def ask(question: str, packed: str) -> GroundedAnswer:
    from ekai.llm import MODEL, client
    messages = [{"role": "system", "content": RULES},
                {"role": "user", "content": f"{packed}\n\nQuestion: {question}"}]
    reply = client.chat.completions.parse(model=MODEL, messages=messages,
                                          response_format=GroundedAnswer)
    return reply.choices[0].message.parsed


def norm(text: str) -> str:
    return " ".join(text.replace("**", "").split()).lower()


def verify(ans: GroundedAnswer, evidence: dict, facts: dict, store):
    """Return (verified citations, verified fact labels, problems)."""
    good, good_facts, problems = [], [], []
    for c in ans.citations:
        chunk = evidence.get(c.evidence_id)
        if chunk is None:
            problems.append(f"{c.evidence_id}: not an evidence label we sent")
        elif len(c.quote.split()) < 3 or norm(c.quote) not in norm(chunk.text):
            problems.append(f"{c.evidence_id}: quote not found in the chunk")
        else:
            good.append(c)
    for label in ans.graph_facts_used:
        if label not in facts:
            problems.append(f"{label}: not a fact label we sent")
            continue
        s, p, o, _ = facts[label][0]
        if store.query(f"ASK {{ <{s}> <{p}> <{o}> }}"):  # still in the graph?
            good_facts.append(label)
        else:
            problems.append(f"{label}: fact no longer in the graph")
    return good, good_facts, problems


def render(ans: GroundedAnswer, good: list, good_facts: list, evidence: dict,
           facts: dict, store) -> str:
    """Replace labels with [1], [2] ... and list sources from metadata."""
    numbers = {}
    for c in good:
        numbers.setdefault(c.evidence_id, len(numbers) + 1)
    text = re.sub(r"\[(E\d+)\]", lambda m: f"[{numbers[m.group(1)]}]"
                  if m.group(1) in numbers else "", ans.answer)
    text = re.sub(r"\[(F\d+)\]", lambda m: "[G]" if m.group(1) in good_facts
                  else "", text)  # G: a fact checked against the graph
    lines = [textwrap.fill(text, 84), "", "Sources:"]
    for label, n in numbers.items():
        c = evidence[label]
        version = store.query(PREFIXES + f"""SELECT ?v WHERE {{
            <https://data.example.com/document/{c.doc}> ev:documentVersion ?v }}""")
        form = f" ({version[0]['v']})" if version else ""
        lines.append(f"  [{n}] {c.title}{form}\n      {c.section}, page {c.page}")
    for label in good_facts:
        lines.append(f"  [G] Knowledge graph: {facts[label][1]}")
    return "\n".join(lines)


def answer_question(retriever, question: str, draft: GroundedAnswer | None = None):
    evidence, facts, packed = pack(retriever, question)
    overlap = max((len(set(tokenize(question)) & set(tokenize(c.text)))
                   for c in evidence.values()), default=0)
    if overlap < MIN_OVERLAP:  # nothing worth sending to a model
        return "Abstained: no retrieved evidence matches the question.", []
    ans = draft or ask(question, packed)
    good, good_facts, problems = verify(ans, evidence, facts, retriever.store)
    if ans.abstain:
        return "Abstained: the model found no answer in the evidence.", problems
    if problems or not good:  # strict: one bad citation sinks the answer
        return f"No answer: {len(problems)} citation(s) failed checks.", problems
    return render(ans, good, good_facts, evidence, facts, retriever.store), []


def main() -> None:
    retriever = HybridRetriever()
    print(f"Q: {QUESTION}")
    if os.getenv("OPENAI_API_KEY"):
        drafts = {"model": None}
    else:  # two hand-written drafts: one honest, one that invents things
        evidence, facts, _ = pack(retriever, QUESTION)
        e = next(k for k, c in evidence.items() if "6.2 Cyber extortion" in c.text)
        f = next(k for k, (_, s) in facts.items() if "of POL-1005" in s)
        drafts = {
            "honest draft": GroundedAnswer(
                answer=f"Wrenfield Air holds cyber policy POL-1005 [{f}]. Unless "
                       "the Schedule says otherwise, extortion cover is limited "
                       f"to 20 per cent of the Data breach response limit [{e}].",
                citations=[Citation(evidence_id=e, quote="a sublimit of 20 per "
                                    "cent of the Data breach response limit")],
                graph_facts_used=[f], abstain=False),
            "careless draft": GroundedAnswer(
                answer="The sublimit is GBP 5,000,000 [E9], as stated in [E1].",
                citations=[Citation(evidence_id="E9", quote="GBP 5,000,000"),
                           Citation(evidence_id="E1", quote="a sublimit of "
                                    "GBP 5,000,000 applies")],
                graph_facts_used=["F42"], abstain=False)}
    for name, draft in drafts.items():
        text, problems = answer_question(retriever, QUESTION, draft)
        print(f"\n--- {name}\n{text}")
        for problem in problems:
            print(f"  rejected: {problem}")
    text, _ = answer_question(retriever, "What is the capital of France?",
                              drafts.get("honest draft"))
    print(f"\n--- off-topic question\n{text}")


if __name__ == "__main__":
    main()
