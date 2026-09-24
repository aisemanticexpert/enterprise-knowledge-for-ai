# file: ch05_sparql/explore.py
"""Run the Chapter 5 teaching queries (queries/q*.rq) against the kit graph."""
from pathlib import Path

from kg_store import build_store, show

QUERY_DIR = Path(__file__).parent / "queries"


def main() -> None:
    store = build_store()
    print(f"Loaded {store.count()} triples into 4 named graphs\n")
    for path in sorted(QUERY_DIR.glob("q*.rq")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[1].lstrip("# ")  # first comment after file:
        print(f"== {path.name}\n   {title}")
        result = store.query(text)
        if isinstance(result, bool):  # ASK queries return True or False
            print(result)
        else:
            show(result)
        print()


if __name__ == "__main__":
    main()
