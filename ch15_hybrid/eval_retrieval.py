# file: ch15_hybrid/eval_retrieval.py
"""Compare vector, BM25, graph and hybrid retrieval on labelled questions.

Relevant chunks are labelled by document and clause text, not by chunk id,
so the labels survive re-chunking. Metrics: recall@5 and MRR (cut at 10).
Run from the repository root:  python ch15_hybrid/eval_retrieval.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from ch15_hybrid.hybrid_retrieval import HybridRetriever  # noqa: E402

CP, FLOOD = "commercial-property-policy", "cp-endorsement-flood"
CYBER, HOME = "cyber-policy", "homeowners-policy"
WEALTH = "wealth-investment-policy-statement"
LABELLED = [
    ("What is the flood deductible on Brambleway Retail's property policy?",
     [(FLOOD, "6.2 Flood deductible")]),
    ("How quickly must a flood occurrence be notified under END-1001-01?",
     [(FLOOD, "5.3 Notice")]),
    ("What is the cyber extortion sublimit for Wrenfield Air Ltd?",
     [(CYBER, "6.2 Cyber extortion sublimit")]),
    ("Within how many hours must Saffronreach Software report a data breach?",
     [(CYBER, "5.1 Notification")]),
    ("Will Amelia Thornbury's home policy pay for temporary accommodation?",
     [(HOME, "2.4 Additional living expenses")]),
    ("Is theft covered while Harriet Lowe's home is unoccupied?",
     [(HOME, "3.5 Unoccupancy"), (HOME, "1.6 Unoccupied")]),
    ("Is wear and tear excluded on Quillmarsh Logistik's property policy?",
     [(CP, "4.3 Wear and tear")]),
    ("How is an occurrence defined in the commercial property wording?",
     [(CP, "1.7 Occurrence")]),
    ("What is the target equity allocation of a Growth portfolio?",
     [(WEALTH, "3.1 Growth portfolios")]),
    ("What weight limit applies to one position in the Thornbury Growth "
     "Portfolio?", [(WEALTH, "4.1 Single-position concentration")]),
    ("Must stock be kept off the floor for flood cover at Brambleway's "
     "Chicago site?", [(FLOOD, "3.2 Stock and contents")]),
    ("What security controls must Wrenfield Air maintain for cyber cover?",
     [(CYBER, "5.3 Security controls")]),
    ("How are holdings in Kestrelford Insurance policyholders disclosed?",
     [(WEALTH, "4.6 Related-party exposure")]),
    ("What does Daniel Okafor's policy say about earth movement?",
     [(HOME, "3.2 Earth movement")]),
    ("How soon must Marrowbank Clinics tell us about a loss?",
     [(CP, "5.2 Notice of loss")]),
    ("What if Wrenfield Air pays a ransom without asking us first?",
     [(CYBER, "4.6 Payments without consent")]),
    ("Is Daniel Okafor covered if he runs a business from home?",
     [(HOME, "3.4 Business use")]),
    ("Are Saffronreach Software's losses from a regional power cut covered?",
     [(CYBER, "4.2 Failure of public infrastructure")]),
]


def relevant_ids(retriever, labels) -> set[str]:
    ids = {c.id for c in retriever.chunks.values() for doc, snippet in labels
           if c.doc.endswith(doc) and snippet in c.text}
    assert ids, f"label matches no chunk: {labels}"
    return ids


def metrics(ranked: list[str], relevant: set[str]) -> tuple[float, float]:
    recall = len(relevant & set(ranked[:5])) / len(relevant)
    rr = next((1 / r for r, i in enumerate(ranked[:10], 1) if i in relevant), 0.0)
    return recall, rr


def main() -> None:
    retriever = HybridRetriever()
    systems = {
        "vector only": retriever.vector,
        "BM25 only": retriever.lexical,
        "graph only": retriever.graph,
        "hybrid RRF": lambda q: retriever.search(q, 10),
        "hybrid RRF + centrality": lambda q: retriever.search(q, 10, True),
    }
    print(f"{len(LABELLED)} questions, {len(retriever.chunks)} chunks\n")
    print(f"{'system':24} {'recall@5':>9} {'MRR':>6}")
    for name, run in systems.items():
        totals = [0.0, 0.0]
        for question, labels in LABELLED:
            ranked = [chunk_id for chunk_id, _ in run(question)]
            recall, rr = metrics(ranked, relevant_ids(retriever, labels))
            totals[0] += recall
            totals[1] += rr
        n = len(LABELLED)
        print(f"{name:24} {totals[0] / n:9.3f} {totals[1] / n:6.3f}")


if __name__ == "__main__":
    main()
