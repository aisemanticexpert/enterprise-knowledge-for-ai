# file: ch16_grounded/faithfulness.py
"""Answer-level faithfulness: is every sentence supported by the evidence?

Two checks: a cheap lexical one that runs offline (share of each sentence's
words and numbers found in the cited chunks), and an optional LLM judge
that splits the answer into claims and marks each supported or not.
Run from the repository root:  python ch16_grounded/faithfulness.py
"""
import os
import re
import sys
from pathlib import Path

from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch13_graphrag.evidence_index import tokenize  # noqa: E402
from ch15_hybrid.hybrid_retrieval import HybridRetriever  # noqa: E402

QUESTION = "What is the cyber extortion sublimit for Wrenfield Air Ltd?"
THRESHOLD = 0.7  # a sentence is supported if 70% of its words are in evidence


class ClaimCheck(BaseModel):
    claim: str = Field(description="One factual claim from the answer")
    supported: bool = Field(description="True only if the evidence states it")


class Judgement(BaseModel):
    claims: list[ClaimCheck]


def sentences(answer: str) -> list[str]:
    text = re.sub(r"\[[A-Z]?\d+\]", "", answer)  # drop citation markers
    return [s.strip() for s in re.split(r"(?<=\.)\s+", text) if s.strip()]


def lexical_faithfulness(answer: str, evidence: str) -> float:
    """Share of sentences whose words are mostly found in the evidence."""
    known = set(tokenize(evidence))
    supported = 0
    for sentence in sentences(answer):
        words = set(tokenize(sentence))
        if words and len(words & known) / len(words) >= THRESHOLD:
            supported += 1
    return supported / max(1, len(sentences(answer)))


def judge_faithfulness(question: str, answer: str, evidence: str) -> float:
    """LLM-as-judge (as in RAGAS-style faithfulness): supported claims share."""
    from ekai.llm import CHEAP_MODEL, client
    reply = client.chat.completions.parse(
        model=CHEAP_MODEL, response_format=Judgement, messages=[
            {"role": "system", "content": "Split the answer into factual claims. "
             "Mark a claim supported only if the evidence states it."},
            {"role": "user", "content": f"Evidence:\n{evidence}\n\n"
             f"Question: {question}\nAnswer: {answer}"}])
    claims = reply.choices[0].message.parsed.claims
    return sum(c.supported for c in claims) / max(1, len(claims))


def main() -> None:
    retriever = HybridRetriever()
    hits = retriever.search(QUESTION, 5)
    evidence = "\n\n".join(retriever.chunks[cid].text for cid, _ in hits)
    answers = {
        "faithful": "Unless the Schedule states a different amount, cyber "
                    "extortion cover is subject to a sublimit of 20 per cent of "
                    "the Data breach response limit [1].",
        "embellished": "Cyber extortion cover is subject to a sublimit of 20 per "
                       "cent of the Data breach response limit [1]. Kestrelford "
                       "waives it for clients with a loyalty discount [1].",
    }
    for name, answer in answers.items():
        score = lexical_faithfulness(answer, evidence)
        print(f"{name:12} lexical faithfulness {score:.2f}")
        if os.getenv("OPENAI_API_KEY"):
            print(f"{'':12} judge faithfulness   "
                  f"{judge_faithfulness(QUESTION, answer, evidence):.2f}")


if __name__ == "__main__":
    main()
