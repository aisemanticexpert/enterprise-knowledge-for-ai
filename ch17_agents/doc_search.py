# file: ch17_agents/doc_search.py
"""search_documents: Okapi BM25 keyword search over clause-level chunks of the
Kestrelford documents in docs/. Swap in a vector index when you need
paraphrase matching; the tool's contract (chunk ids, text, page) stays."""
import math
import re
from collections import Counter
from functools import lru_cache

from ekai.paths import DOCS_DIR

STOP = set("a an and any are as at be by for from in is it of on or the to "
           "what when which who with does do how our we you your".split())


def tokens(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP]


@lru_cache(maxsize=1)
def chunks() -> list[dict]:
    """Cut every document into clause-level chunks with section and page."""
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


def search_documents(query: str, k: int = 5) -> dict:
    """Okapi BM25 over the chunks (k1=1.5, b=0.75); k is capped at 10."""
    docs = [Counter(tokens(c["text"])) for c in chunks()]
    avg = sum(sum(d.values()) for d in docs) / len(docs)
    df = Counter(t for d in docs for t in d)
    scores = []
    for d, chunk in zip(docs, chunks()):
        length, score = sum(d.values()), 0.0
        for t in set(tokens(query)):
            idf = math.log(1 + (len(docs) - df[t] + 0.5) / (df[t] + 0.5))
            tf = d[t]
            score += idf * tf * 2.5 / (tf + 1.5 * (0.25 + 0.75 * length / avg))
        scores.append((round(score, 3), chunk))
    ranked = sorted(scores, key=lambda x: -x[0])[:max(1, min(k, 10))]
    return {"results": [{**c, "score": s} for s, c in ranked if s > 0]}
