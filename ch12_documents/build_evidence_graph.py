# file: ch12_documents/build_evidence_graph.py
"""From documents to an evidence graph.

1. chunk every wording in docs/ by structure (chunker.py)
2. describe documents and chunks with the ev: ontology and PROV-O
3. embed the chunks; the vector index ids ARE the chunk IRIs
4. link each exclusion in the kit data to the clause that states it
5. validate with SHACL, load into the store, and ask the graph
   "which clause supports this exclusion?"
"""
import re
from datetime import datetime, timezone
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, RDFS, XSD

from chunker import MAX_CHARS, chunk_document
from ekai.kit import document_iri, load_instances, load_shapes, validate
from ekai.ns import COM, DATA, ENT, EV, INS, SH, bind_all
from ekai.paths import DOCS_DIR
from ekai.store import LocalStore
from vector_index import VectorIndex

HERE = Path(__file__).parent
FORMS = {  # policy class -> wording; a product catalogue would hold this
    COM.CommercialPropertyPolicy: "kestrelford-commercial-property-policy",
    COM.CyberPolicy: "kestrelford-cyber-policy",
    INS.HomeownersPolicy: "kestrelford-homeowners-policy",
}


def now() -> Literal:
    return Literal(datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   datatype=XSD.dateTime)


def chunk_graph(paths) -> tuple[Graph, list]:
    g, run, chunks = bind_all(Graph()), DATA["activity/chunking-run"], []
    g.add((run, RDF.type, EV.ExtractionActivity))
    g.add((run, RDFS.comment, Literal(
        f"Split at headings and pages; paragraphs after {MAX_CHARS} chars")))
    g.add((run, PROV.startedAtTime, now()))
    for path in paths:
        title, version, doc_chunks = chunk_document(path)
        doc = document_iri(path.name)  # the same IRI the kit data uses
        g.add((doc, RDF.type, EV.SourceDocument))
        g.add((doc, DCTERMS.title, Literal(title)))
        g.add((doc, EV.documentVersion, Literal(version)))
        g.add((run, PROV.used, doc))
        for c in doc_chunks:
            iri = DATA[f"chunk/{c.chunk_id}"]
            g.add((iri, RDF.type, EV.Chunk))
            g.add((iri, EV.inDocument, doc))
            g.add((iri, EV.text, Literal(c.text)))
            g.add((iri, EV.sectionTitle, Literal(c.section)))
            g.add((iri, EV.pageNumber, Literal(c.page)))
            g.add((iri, EV.chunkIndex, Literal(c.index)))
            g.add((iri, PROV.wasGeneratedBy, run))
            chunks.append((str(iri), f"{title} > {c.section}\n{c.text}", c))
    return g, chunks


def link_exclusions(kit: Graph, chunks: list) -> tuple[Graph, list]:
    """Support each exclusion by the chunk that contains its clause number."""
    g, run, unsupported = Graph(), DATA["activity/clause-linking-run"], []
    g.add((run, RDF.type, EV.ExtractionActivity))
    g.add((run, PROV.startedAtTime, now()))
    for exc in sorted(kit.subjects(RDF.type, INS.Exclusion)):
        ref = str(kit.value(exc, INS.clauseReference))
        number = ref.removeprefix("Section ")
        policy = kit.value(None, INS.hasExclusion, exc)
        form = FORMS.get(kit.value(policy, RDF.type))
        hits = [iri for iri, _, c in chunks if c.doc == form and re.search(
            rf"^{re.escape(number)} ", c.text, re.MULTILINE)]
        if not hits:
            unsupported.append(exc)
            continue
        fact = DATA[f"fact/{exc.split('/')[-1]}-clause"]
        g.add((fact, RDF.type, EV.ExtractedFact))
        g.add((fact, EV.factSubject, exc))
        g.add((fact, EV.factPredicate, INS.clauseReference))
        g.add((fact, EV.factValue, Literal(ref)))
        g.add((fact, EV.confidence, Literal("0.95", datatype=XSD.decimal)))
        g.add((fact, PROV.wasGeneratedBy, run))
        for chunk in map(URIRef, hits):
            g.add((fact, EV.supportedBy, chunk))
            g.add((fact, PROV.wasDerivedFrom, chunk))
            g.add((exc, EV.supportedBy, chunk))  # shortcut for simple queries
    return g, unsupported


def clause_for(store: LocalStore, policy_number: str, exclusion: str) -> list:
    query = (HERE / "clause_for_exclusion.rq").read_text().replace(
        '("POL-1001" "Flood")', f'("{policy_number}" "{exclusion}")')
    return store.query(query)


if __name__ == "__main__":
    kit = load_instances()
    evidence, chunks = chunk_graph(sorted(DOCS_DIR.glob("*.md")))
    index = VectorIndex.build([iri for iri, _, _ in chunks],
                              [text for _, text, _ in chunks])
    index.save(HERE / "out")
    print(f"{len(chunks)} chunks embedded with {index.model}; "
          f"vectors {index.vectors.shape} saved to out/")
    links, unsupported = link_exclusions(kit, chunks)
    evidence += links
    shapes = load_shapes().parse(HERE / "evidence-extra-shapes.ttl")
    conforms, report, _ = validate(evidence + kit, shapes_g=shapes,
                                   allow_warnings=True)
    print(f"SHACL conforms: {conforms}")
    for result in report.subjects(SH.resultSeverity, SH.Warning):
        print("  warning:", report.value(result, SH.resultMessage))
    for exc in unsupported:  # a suggestion for a person, never an auto-link
        name = kit.value(exc, ENT.name)
        best_id, score = index.search(str(name), k=1)[0]
        print(f"  unsupported {exc.split('/')[-1]} '{name}'\n  nearest chunk "
              f"{best_id.split('/')[-1]} (cosine {score:.2f}) -> review queue")
    store = LocalStore()
    store.load_graph(kit, graph=str(DATA["graph/instances"]))
    store.load_graph(evidence, graph=str(DATA["graph/evidence"]))
    for number, name in (("POL-1001", "Flood"), ("POL-1007", "Earth")):
        for row in clause_for(store, number, name):
            clause = next(line for line in row["text"].splitlines()
                          if line.startswith(("4.", "3.")) and name in line)
            print(f"{number} '{name}' is supported by: {row['document']}\n"
                  f"  {row['version']}, page {row['page']}, {row['section']}\n"
                  f"  chunk {row['chunk'].split('/')[-1]}: {clause[:52]} ...")
    query = "Is flood damage covered at the Chicago warehouse?"
    print(f"Vector search: {query}")
    for chunk_id, score in index.search(query, k=3):
        row = store.query(f"""PREFIX ev: <{EV}> SELECT ?d ?s ?p WHERE {{
            <{chunk_id}> ev:sectionTitle ?s ; ev:pageNumber ?p ;
                         ev:inDocument ?d }}""")[0]
        print(f"  {score:.2f} {row['d'].split('/')[-1][12:]:<24} "
              f"p{row['p']} {row['s'][:32]}")
