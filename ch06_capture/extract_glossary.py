# file: ch06_capture/extract_glossary.py
"""Draft glossary entries from a policy wording with an LLM, then prepare
them for human review: check every quote against the source text and look
each term up in the existing ontology and vocabularies.

Usage:  python ch06_capture/extract_glossary.py [doc-name]
"""
import csv
import re
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field
from rdflib.namespace import RDFS, SKOS

from ekai.kit import ALL_LAYERS, load_ontology, load_vocabularies
from ekai.llm import MODEL, client
from ekai.paths import DOCS_DIR

OUT = Path(__file__).parent / "out"


class CandidateTerm(BaseModel):
    term: str = Field(description="The business term, as written in the text")
    definition: str = Field(description="A one-sentence plain-English definition")
    kind: Literal["class", "property", "concept", "out_of_scope"] = Field(
        description="class = kind of thing; property = attribute or relation; "
                    "concept = reference-data value; out_of_scope = not business")
    quote: str = Field(description="Exact words from the text that define it")
    source_id: str = Field(description="The [id] of the paragraph quoted")


class Glossary(BaseModel):
    terms: list[CandidateTerm]


def definition_paragraphs(doc: str) -> str:
    """Return the Definitions section, one '[D1.3]' labelled paragraph each."""
    section = doc.split("## Section 1. Definitions", 1)[-1].split("\n## ", 1)[0]
    paragraphs = re.findall(r"^(\d+\.\d+) (.+)$", section, flags=re.M)
    return "\n".join(f"[D{num}]\n{text}" for num, text in paragraphs)


def known_labels() -> dict[str, str]:
    """lower-case label -> IRI, from ontology labels and SKOS pref/alt labels."""
    g = load_ontology(ALL_LAYERS) + load_vocabularies()
    labels = {}
    for prop in (RDFS.label, SKOS.prefLabel, SKOS.altLabel):
        for subject, label in g.subject_objects(prop):
            labels[str(label).lower()] = str(subject)
    return labels


def extract(text: str) -> list[CandidateTerm]:
    response = client.chat.completions.parse(
        model=MODEL,
        messages=[
            {"role": "system", "content": (
                "You help an insurance ontology team build a business glossary. "
                "Extract only terms that the text itself defines. Quote the "
                "defining words exactly. Never invent terms.")},
            {"role": "user", "content": text},
        ],
        response_format=Glossary,
    )
    parsed = response.choices[0].message.parsed
    return parsed.terms if parsed else []


def main() -> None:
    name = sys.argv[1] if len(sys.argv) > 1 else "kestrelford-cyber-policy"
    doc = (DOCS_DIR / f"{name}.md").read_text(encoding="utf-8")
    text = definition_paragraphs(doc)
    if not text:
        sys.exit(f"No numbered Definitions section found in {name}.md")
    candidates = extract(text)
    labels = known_labels()
    flat_doc = " ".join(doc.replace("**", "").split())
    OUT.mkdir(exist_ok=True)
    queue = OUT / f"review_{name}.csv"
    with open(queue, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["term", "kind", "definition", "source_id", "quote_found",
                         "existing_iri", "decision"])
        for c in candidates:
            found = " ".join(c.quote.replace("**", "").split()) in flat_doc
            existing = labels.get(c.term.strip().lower(), "")
            writer.writerow([c.term, c.kind, c.definition, c.source_id, found,
                             existing, "pending"])
            status = ("KNOWN " + existing.rsplit("/", 2)[-2] + ":"
                      + existing.rsplit("/", 1)[-1]) if existing else "NEW"
            flag = "" if found else "  (quote not in text: check!)"
            print(f"{c.source_id:7} {c.term:22} {c.kind:12} {status}{flag}")
    print(f"\n{len(candidates)} candidates written to {queue.relative_to(OUT.parent)}"
          " with decision=pending")


if __name__ == "__main__":
    main()
