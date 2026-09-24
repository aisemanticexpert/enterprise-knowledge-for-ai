# file: ch20_capstone/platform/evaluate.py
"""Run the Chapter 19 golden questions through the whole platform."""
import json

from ekai.paths import ROOT

from .frontdoor import ask
from .retrieve import retriever

GOLDEN = ROOT / "ch19_evaluation" / "golden_questions.json"


def rows_as_set(rows: list[dict], columns: list[str]) -> set:
    def norm(v):
        try:
            return format(float(v), "g")
        except ValueError:
            return v.strip()
    return {tuple(norm(r.get(c, "")) for c in columns) for r in rows}


def evaluate(use_llm: bool = False, k: int = 6) -> dict:
    scores: dict[str, list[float]] = {}

    def add(metric: str, value: float) -> None:
        scores.setdefault(metric, []).append(value)

    for item in json.loads(GOLDEN.read_text())["questions"]:
        out = ask(item["question"], use_llm=use_llm, k=k)
        add("latency_ms", out["ms"])
        abstained = out.get("status") == "insufficient_evidence"
        add("abstention_accuracy", float(abstained == (item["type"] == "abstain")))
        if item["type"] == "document":
            ids = [e["id"] for e in out.get("evidence", [])]
            add("recall@k", float(any(i in ids for i in item["relevant"])))
            add("mrr", next((1 / n for n, i in enumerate(ids, 1)
                             if i in item["relevant"]), 0.0))
            cited = [c["chunk_id"] for c in out.get("citations", [])]
            if cited:
                add("citation_precision",
                    sum(c in item["relevant"] for c in cited) / len(cited))
            add("rejected_citations", float(len(out.get("rejected", []))))
            add("key_facts", float(all(p.lower() in out.get("answer", "").lower()
                                       for p in item["must_include"])))
        if item["type"] == "sparql":
            gold = retriever().store.query(item["gold_sparql"])
            same = rows_as_set(out.get("rows", []), item["compare"]) == \
                rows_as_set(gold, item["compare"])
            add("sparql_exact", float(same))
    return {m: round(sum(v) / len(v), 3) for m, v in scores.items()}
