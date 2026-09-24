# file: ch19_evaluation/metrics.py
"""Plain-Python metrics for knowledge-grounded question answering."""
import re

STOP = set("a an and any are as at be by for from in is it of on or the to "
           "we you your our this that with not".split())


def recall_at_k(ranked: list[str], relevant: list[str], k: int) -> float:
    """Share of the relevant items that appear in the top k."""
    if not relevant:
        return 0.0
    return len(set(ranked[:k]) & set(relevant)) / len(set(relevant))


def reciprocal_rank(ranked: list[str], relevant: list[str]) -> float:
    """1/rank of the first relevant item (0 if none). Averaged, this is MRR."""
    for rank, item in enumerate(ranked, start=1):
        if item in relevant:
            return 1.0 / rank
    return 0.0


def _norm(value: str) -> str:
    """Compare values, not spellings: 312500 == 312500.00, trim spaces."""
    value = value.strip()
    try:
        return format(float(value), "g")
    except ValueError:
        return value


def result_set_scores(predicted: list[dict], gold: list[dict],
                      columns: list[str]) -> dict:
    """Compare two SELECT results as sets of tuples over the given columns."""
    def as_set(rows):
        return {tuple(_norm(row.get(c, "")) for c in columns) for row in rows}
    pred, true = as_set(predicted), as_set(gold)
    hit = len(pred & true)
    precision = hit / len(pred) if pred else 0.0
    recall = hit / len(true) if true else float(not pred)
    f1 = 2 * precision * recall / (precision + recall) if hit else 0.0
    return {"exact": float(pred == true), "precision": precision,
            "recall": recall, "f1": f1}


def citation_scores(cited: list[str], retrieved: list[str],
                    relevant: list[str]) -> dict:
    """validity: cited ids were really retrieved (not invented);
    precision: cited ids are ones the golden set marks as relevant."""
    if not cited:
        return {"validity": 0.0, "precision": 0.0}
    valid = sum(c in retrieved for c in cited) / len(cited)
    precise = sum(c in relevant for c in cited) / len(cited)
    return {"validity": valid, "precision": precise}


def content_words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9][a-z0-9,.\-]*[a-z0-9]|[a-z0-9]", text.lower())
    return {w for w in words if w not in STOP}


def faithfulness(answer: str, evidence: list[str], threshold: float = 0.6) -> float:
    """Lexical proxy: share of answer sentences whose content words are mostly
    found in the cited evidence. An LLM judge (as in RAGAS) is stricter."""
    sentences = [s for s in re.split(r"(?<=[.!?])\s+", answer) if s.strip()]
    if not sentences:
        return 0.0
    support = content_words(" ".join(evidence))
    supported = 0
    for sentence in sentences:
        words = content_words(sentence)
        if words and len(words & support) / len(words) >= threshold:
            supported += 1
    return supported / len(sentences)


def answer_correct(answer: str, must_include: list[str]) -> float:
    """1.0 if every required phrase occurs in the answer (case-insensitive)."""
    return float(all(p.lower() in answer.lower() for p in must_include))


def percentile(values: list[float], pct: float) -> float:
    """Nearest-rank percentile, e.g. pct=95 for p95 latency."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round(pct / 100 * len(ordered)) - 1))
    return ordered[index]
