# file: ch19_evaluation/baseline.py
"""The system under test: a small, deterministic question-answering pipeline.

route    a question matching a SPARQL template goes to the graph, else to text
retrieve BM25 over clause-level chunks of docs/ (same chunker as Chapter 17)
answer   extractive (offline) or an LLM with a JSON schema (--llm)
Every call returns a dict the evaluator can score.
"""
import json
import math
import re
from collections import Counter
from functools import lru_cache

from ekai.kit import load_knowledge_graph, load_query
from ekai.paths import DOCS_DIR
from ekai.store import LocalStore

STOP = set("a an and any are as at be by for from in is it of on or the to "
           "what when which who with does do how our we you your".split())
ABSTAIN_BELOW = 7.0  # BM25 score under which we say "I don't know"


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


@lru_cache(maxsize=1)
def chunks() -> list[dict]:
    out = []
    for path in sorted(DOCS_DIR.glob("*.md")):
        doc, section, page = path.stem.removeprefix("kestrelford-"), "", 1
        for n, block in enumerate(re.split(r"\n\s*\n", path.read_text())):
            block = block.strip()
            if found := re.match(r"<!-- page: (\d+) -->", block):
                page = int(found.group(1))
            elif block.startswith("## "):
                section = block[3:]
            elif block and not block.startswith("# "):
                clause = re.match(r"(\d+\.\d+)\s", block)
                ref = clause.group(1) if clause else f"p{n}"
                out.append({"chunk_id": f"{doc}:{ref}", "section": section,
                            "page": page, "text": block})
    return out


def retrieve(question: str, k: int = 5) -> list[tuple[str, float]]:
    """Return [(chunk_id, score)] best first (Okapi BM25, k1=1.5, b=0.75)."""
    docs = [Counter(tokens(c["text"])) for c in chunks()]
    avg = sum(sum(d.values()) for d in docs) / len(docs)
    df = Counter(t for d in docs for t in d)
    scored = []
    for d, chunk in zip(docs, chunks()):
        score, norm = 0.0, 1.5 * (0.25 + 0.75 * sum(d.values()) / avg)
        for t in set(tokens(question)):
            idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
            score += idf * d[t] * 2.5 / (d[t] + norm)
        scored.append((chunk["chunk_id"], round(score, 3)))
    return sorted(scored, key=lambda x: -x[1])[:k]


TEMPLATES = [  # (pattern, kit query, {placeholder: regex group})
    (r"high.value claims?", "high_value_claims", {}),
    (r"concentrated positions?", "concentrated_positions", {}),
    (r"claims per policy|how many claims", "claims_per_policy", {}),
    (r"in force on (\d{4}-\d{2}-\d{2})", "policies_in_force",
     {'"2027-01-01"': 1}),
    (r"coverages? (?:of|on|for) (POL-\d+)", "coverage_lookup", {'"POL-1001"': 1}),
]


@lru_cache(maxsize=1)
def store() -> LocalStore:
    s = LocalStore()
    s.load_graph(load_knowledge_graph(with_rules=True))
    return s


def to_sparql(question: str) -> str | None:
    """Fill the first matching template, or return None (not a data question)."""
    for pattern, name, slots in TEMPLATES:
        if match := re.search(pattern, question, re.I):
            query = load_query(name)
            for literal, group in slots.items():
                query = query.replace(literal, f'"{match.group(group)}"')
            return query
    return None


def extractive_answer(question: str, hits: list[tuple[str, float]]) -> dict:
    if not hits or hits[0][1] < ABSTAIN_BELOW:
        return {"answer": "", "citations": [], "abstain": True}
    text = {c["chunk_id"]: c["text"] for c in chunks()}[hits[0][0]]
    return {"answer": re.sub(r"\*\*", "", text), "citations": [hits[0][0]],
            "abstain": False}


ANSWER_SCHEMA = {"type": "object", "additionalProperties": False,
                 "required": ["answer", "citations", "abstain"],
                 "properties": {"answer": {"type": "string"},
                                "citations": {"type": "array",
                                              "items": {"type": "string"}},
                                "abstain": {"type": "boolean"}}}


def llm_answer(question: str, hits: list[tuple[str, float]]) -> dict:
    from ekai.llm import MODEL, client  # only needed with --llm
    text = {c["chunk_id"]: c["text"] for c in chunks()}
    evidence = "\n".join(f"[{cid}]\n{text[cid]}" for cid, _ in hits)
    prompt = ("Answer from the evidence only. Cite chunk ids in citations. "
              "If the evidence does not answer the question, set abstain to "
              f"true.\n\nEvidence:\n{evidence}\n\nQuestion: {question}")
    response = client.chat.completions.create(
        model=MODEL, messages=[{"role": "user", "content": prompt}],
        response_format={"type": "json_schema", "json_schema": {
            "name": "answer", "strict": True, "schema": ANSWER_SCHEMA}})
    usage = response.usage
    try:
        result = json.loads(response.choices[0].message.content or "{}")
    except json.JSONDecodeError:
        result = {"answer": "", "citations": [], "abstain": True}
    result["tokens"] = (usage.prompt_tokens, usage.completion_tokens) if usage \
        else (0, 0)
    return result


def ask(question: str, k: int = 5, use_llm: bool = False) -> dict:
    """Run the pipeline on one question and return everything we measure."""
    sparql = to_sparql(question)
    if sparql is not None:
        return {"route": "sparql", "sparql": sparql,
                "rows": store().query(sparql), "retrieved": [], "abstain": False}
    hits = retrieve(question, k)
    answerer = llm_answer if use_llm else extractive_answer
    return {"route": "documents", "retrieved": [cid for cid, _ in hits],
            **answerer(question, hits)}
