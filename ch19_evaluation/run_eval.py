# file: ch19_evaluation/run_eval.py
"""Run the golden questions through the system and write a Markdown report.

Run:  python ch19_evaluation/run_eval.py [--llm] [--k 5]
Writes ch19_evaluation/out/report.md and results.json.
"""
import argparse
import json
import os
import time
from pathlib import Path

import baseline
import metrics as m
from ontology_quality import ontology_report

HERE = Path(__file__).parent
GOLDEN = HERE / "golden_questions.json"
# Your model's prices per million tokens (input, output). Look them up on
# the provider's pricing page; left at 0 the report shows token counts only.
PRICE_IN = float(os.getenv("EKAI_PRICE_IN_PER_M", "0"))
PRICE_OUT = float(os.getenv("EKAI_PRICE_OUT_PER_M", "0"))


def score(item: dict, out: dict, k: int) -> dict:
    """All metrics that apply to one golden item."""
    s = {"id": item["id"], "type": item["type"], "route": out["route"],
         "abstain_ok": float(out.get("abstain", False) == (item["type"] == "abstain"))}
    if item["type"] == "document":
        ranked, relevant = out["retrieved"], item["relevant"]
        text = {c["chunk_id"]: c["text"] for c in baseline.chunks()}
        cited = out.get("citations", [])
        s.update({"recall@k": m.recall_at_k(ranked, relevant, k),
                  "rr": m.reciprocal_rank(ranked, relevant),
                  **m.citation_scores(cited, ranked, relevant),
                  "faithfulness": m.faithfulness(
                      out.get("answer", ""), [text.get(c, "") for c in cited]),
                  "correct": m.answer_correct(out.get("answer", ""),
                                              item["must_include"])})
    if item["type"] == "sparql":
        gold = baseline.store().query(item["gold_sparql"])
        s.update({f"sparql_{key}": value for key, value in m.result_set_scores(
            out.get("rows", []), gold, item["compare"]).items()})
    return s


def mean(rows: list[dict], key: str) -> float | None:
    values = [r[key] for r in rows if key in r]
    return sum(values) / len(values) if values else None


def evaluate(use_llm: bool = False, k: int = 5) -> tuple[list, dict]:
    golden = json.loads(GOLDEN.read_text())["questions"]
    rows, latencies, tokens = [], [], [0, 0]
    for item in golden:
        start = time.perf_counter()
        out = baseline.ask(item["question"], k=k, use_llm=use_llm)
        latencies.append((time.perf_counter() - start) * 1000)
        for i, n in enumerate(out.get("tokens", (0, 0))):
            tokens[i] += n
        rows.append(score(item, out, k))
    keys = ["recall@k", "rr", "validity", "precision", "faithfulness",
            "correct", "sparql_exact", "sparql_f1", "abstain_ok"]
    summary = {key: mean(rows, key) for key in keys}
    summary.update({"latency_p50_ms": m.percentile(latencies, 50),
                    "latency_p95_ms": m.percentile(latencies, 95),
                    "tokens_in": tokens[0], "tokens_out": tokens[1],
                    "cost": (tokens[0] * PRICE_IN + tokens[1] * PRICE_OUT) / 1e6})
    return rows, summary


def write_report(rows: list[dict], summary: dict, onto: dict, path: Path) -> None:
    names = {"recall@k": "Retrieval recall@k", "rr": "Retrieval MRR",
             "validity": "Citation validity", "precision": "Citation precision",
             "faithfulness": "Answer faithfulness (lexical)",
             "correct": "Answer contains key facts",
             "sparql_exact": "SPARQL exact match", "sparql_f1": "SPARQL F1",
             "abstain_ok": "Abstention accuracy"}
    lines = ["# Kestrelford evaluation report", "",
             "| Metric | Value |", "|---|---|"]
    lines += [f"| {names[k]} | {summary[k]:.2f} |" for k in names
              if summary[k] is not None]
    lines += [f"| Latency p50 / p95 (ms) | {summary['latency_p50_ms']:.1f} / "
              f"{summary['latency_p95_ms']:.1f} |",
              f"| Label / definition completeness | "
              f"{onto['label_completeness']:.2f} / "
              f"{onto['definition_completeness']:.2f} |",
              f"| Competency-question coverage | {onto['cq_coverage']:.2f} |",
              f"| SHACL conformance | {onto['shacl_conformance']:.2f} |",
              "", "## Failures", ""]
    for r in rows:
        failed = [k for k in ("recall@k", "correct", "sparql_exact", "abstain_ok")
                  if k in r and r[k] < 1]
        if failed:
            lines.append(f"- {r['id']} ({r['route']}): " + ", ".join(failed))
    path.parent.mkdir(exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true", help="LLM answers")
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    rows, summary = evaluate(args.llm, args.k)
    report = HERE / "out" / "report.md"
    write_report(rows, summary, ontology_report(), report)
    (HERE / "out" / "results.json").write_text(json.dumps(
        {"summary": summary, "questions": rows}, indent=2))
    print(report.read_text())
