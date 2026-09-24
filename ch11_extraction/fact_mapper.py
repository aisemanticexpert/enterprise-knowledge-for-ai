# file: ch11_extraction/fact_mapper.py
"""Map a parsed extraction onto the ontology: section chunks, entity
linking to existing kit IRIs, domain triples and one ev:ExtractedFact
(with confidence, supporting chunk and PROV-O activity) per triple."""
import hashlib
import re
from difflib import SequenceMatcher
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, XSD

from ekai.ns import DATA, ENT, EV, INS, bind_all


def h(*parts) -> str:
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:16]


def squash(text: str) -> str:
    return " ".join(re.sub(r"[*_`]", "", text).split()).lower()


def section_chunks(path: Path, doc: URIRef) -> tuple[Graph, list[dict]]:
    """One ev:Chunk per '## ' section (Chapter 12 builds proper chunks)."""
    text = path.read_text(encoding="utf-8")
    g = bind_all(Graph())
    g.add((doc, RDF.type, EV.SourceDocument))
    g.add((doc, DCTERMS.title, Literal(text.splitlines()[0].lstrip("# "))))
    g.add((doc, EV.documentVersion, Literal("sha256:" + h(text))))
    chunks = []
    for i, part in enumerate(re.split(r"\n(?=## )", text)):
        iri = DATA[f"chunk/{h(doc, part)}"]
        chunks.append({"iri": iri, "label": f"S{i}", "text": part})
        for p, o in ((RDF.type, EV.Chunk), (EV.inDocument, doc),
                     (EV.text, Literal(part)), (EV.chunkIndex, Literal(i)),
                     (EV.sectionTitle, Literal(part.splitlines()[0].lstrip("# ")))):
            g.add((iri, p, o))
    return g, chunks


def link(kit: Graph, candidates, name: str | None):
    """Entity linking: reuse an existing IRI when the names agree."""
    for iri in candidates:
        known = str(kit.value(iri, ENT.name) or "")
        if name and SequenceMatcher(None, squash(known), squash(name)).ratio() > .9:
            return iri
    return None


def supporting(chunks: list[dict], quote: str | None) -> list:
    """Chunks whose text contains the quote (ignoring case and markup)."""
    return [c["iri"] for c in chunks
            if quote and squash(quote) in squash(c["text"])]


def to_graph(result, policy, kit, chunks, activity) -> list[dict]:
    """Turn the parsed result into items: domain triples + ExtractedFacts."""
    items = []
    for kind, objs in (("coverage", result.coverages),
                       ("exclusion", result.exclusions)):
        for obj in objs:
            prop, cls = INS[f"has{kind.title()}"], INS[kind.title()]
            known = link(kit, kit.objects(policy, prop), obj.name)
            s = known or DATA[f"{kind}/x-{h(policy, kind, obj.name)}"]
            triples = []  # (triple, the quote that supports it)
            if not known:
                triples += [((s, RDF.type, cls), obj.quote),
                            ((policy, prop, s), obj.quote),
                            ((s, ENT.name, Literal(obj.name or "")), obj.quote)]
            if getattr(obj, "clauseReference", None):
                triples.append(((s, INS.clauseReference,
                                 Literal(obj.clauseReference)), obj.quote))
            for amount_kind in ("Limit", "Deductible"):
                sub = getattr(obj, f"has{amount_kind}", None)
                if sub is None:
                    continue
                m = DATA[f"{amount_kind.lower()}/x-{h(s, sub.model_dump())}"]
                amount = Literal(str(sub.amount), datatype=XSD.decimal)
                triples += [((s, INS[f"has{amount_kind}"], m), sub.quote),
                            ((m, RDF.type, INS[amount_kind]), sub.quote),
                            ((m, ENT.amount, amount), sub.quote),
                            ((m, ENT.currency, Literal(sub.currency)), sub.quote)]
                if getattr(sub, "name", None):
                    triples.append(((m, ENT.name, Literal(sub.name)), sub.quote))
            g = Graph()
            for t, quote in triples:  # one ev:ExtractedFact per triple
                g.add(t)
                fact = DATA[f"fact/{h(*t)}"]
                g.add((fact, RDF.type, EV.ExtractedFact))
                g.add((fact, EV.factSubject, t[0]))
                g.add((fact, EV.factPredicate, t[1]))
                g.add((fact, EV.factValue if isinstance(t[2], Literal)
                       else EV.factObject, t[2]))
                g.add((fact, EV.confidence, Literal(
                    str(round(obj.confidence, 2)), datatype=XSD.decimal)))
                g.add((fact, PROV.wasGeneratedBy, activity))
                for chunk in supporting(chunks, quote):
                    g.add((fact, EV.supportedBy, chunk))
            items.append({"kind": kind, "label": obj.name, "graph": g,
                          "confidence": obj.confidence, "quote": obj.quote})
    return items
