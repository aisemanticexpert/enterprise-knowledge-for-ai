# file: ch20_capstone/platform/__main__.py
"""Command line for the platform. From the repository root:

  python -m ch20_capstone.platform ingest [--api-embeddings]
  python -m ch20_capstone.platform ask "What is the flood deductible?" [--llm]
  python -m ch20_capstone.platform eval [--llm]
"""
import argparse
import textwrap

from .evaluate import evaluate
from .frontdoor import ask
from .ingest import ingest


def show(result: dict) -> None:
    print(f"route: {result['route']}  ({result['ms']} ms)")
    if "sparql" in result:
        print("template:", result["template"])
    for row in result.get("rows", [])[:10]:
        print(textwrap.fill("; ".join(f"{k}={v}" for k, v in row.items()), 88,
                            initial_indent="  ", subsequent_indent="    "))
    if "answer" in result:
        print("status:", result["status"])
        print(textwrap.fill("answer: " + result["answer"], 88))
        for c in result["citations"]:
            print(f"  cited [{c['chunk_id']}] \"{c['quote'][:48]}...\"")
        for c in result.get("rejected", []):
            print(f"  REJECTED citation {c.get('chunk_id')} (not verifiable)")
        print(textwrap.fill("evidence: " + ", ".join(
            f"{e['id']} ({'+'.join(e['sources'])})" for e in result["evidence"][:4]),
            88, subsequent_indent="  ", break_on_hyphens=False))


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m ch20_capstone.platform")
    parser.add_argument("command", choices=["ingest", "ask", "eval"])
    parser.add_argument("question", nargs="?", default="")
    parser.add_argument("--llm", action="store_true", help="use the LLM")
    parser.add_argument("--api-embeddings", action="store_true")
    args = parser.parse_args()
    if args.command == "ingest":
        for key, value in ingest(args.api_embeddings).items():
            print(f"{key:<15} {value}")
    elif args.command == "ask":
        show(ask(args.question or "What is the flood deductible?", args.llm))
    else:
        for metric, value in evaluate(args.llm).items():
            print(f"{metric:<22} {value}")


if __name__ == "__main__":
    main()
