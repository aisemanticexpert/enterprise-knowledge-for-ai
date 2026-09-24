# file: ch06_capture/glossary_to_skos.py
"""Turn the claims team's glossary (a CSV kept by business people) into a
SKOS concept scheme, and report the problems a reviewer must resolve."""
import csv
from pathlib import Path

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).parent
GLOSSARY = Namespace("https://ontology.example.com/vocab/claims-glossary/")
SCHEME = GLOSSARY["scheme"]


def concept_iri(term: str):
    """Stable, readable IRI from the preferred term: 'Loss date' -> LossDate."""
    return GLOSSARY["".join(word.capitalize() for word in term.split())]


def build(rows: list[dict]) -> tuple[Graph, list[str]]:
    g = Graph()
    g.bind("cg", GLOSSARY)
    g.add((SCHEME, RDF.type, SKOS.ConceptScheme))
    g.add((SCHEME, SKOS.prefLabel, Literal("Claims glossary", lang="en")))
    problems, known = [], {r["term"].lower(): r["term"] for r in rows}
    labels_seen: dict[str, str] = {}
    for row in rows:
        term, concept = row["term"].strip(), concept_iri(row["term"])
        g.add((concept, RDF.type, SKOS.Concept))
        g.add((concept, SKOS.inScheme, SCHEME))
        g.add((concept, SKOS.prefLabel, Literal(term, lang="en")))
        g.add((concept, DCTERMS.creator, Literal(row["steward"])))
        if row["definition"].strip():
            g.add((concept, SKOS.definition,
                   Literal(row["definition"].strip(), lang="en")))
        else:
            problems.append(f"{term}: no definition")
        broader = row["broader"].strip()
        if not broader:
            g.add((concept, SKOS.topConceptOf, SCHEME))
            g.add((SCHEME, SKOS.hasTopConcept, concept))
        elif broader.lower() in known:
            g.add((concept, SKOS.broader, concept_iri(known[broader.lower()])))
        else:
            problems.append(f"{term}: broader term '{broader}' is not defined")
        for label in [term] + [s for s in row["synonyms"].split("|") if s]:
            owner = labels_seen.setdefault(label.lower(), term)
            if owner != term:
                problems.append(f"{term}: label '{label}' also used by {owner}")
            if label != term:
                g.add((concept, SKOS.altLabel, Literal(label, lang="en")))
    return g, problems


def main() -> None:
    with open(HERE / "claims_glossary.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    g, problems = build(rows)
    out = HERE / "out"
    out.mkdir(exist_ok=True)
    g.serialize(out / "claims_glossary.ttl", format="turtle")
    print(f"{len(rows)} terms -> {len(g)} triples in out/claims_glossary.ttl\n")
    print(_one_concept(g, "Case reserve").strip() + "\n")
    print(f"Review needed ({len(problems)}):")
    for p in problems:
        print(f"  - {p}")


def _one_concept(g: Graph, term: str) -> str:
    """Turtle for one concept, to show what the generator produced."""
    one = Graph()
    one.bind("cg", GLOSSARY)
    for triple in g.triples((concept_iri(term), None, None)):
        one.add(triple)
    return one.serialize(format="turtle")


if __name__ == "__main__":
    main()
