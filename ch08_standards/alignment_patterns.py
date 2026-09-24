# file: ch08_standards/alignment_patterns.py
"""Same two classes, five ways to align them, very different consequences.

We align ent:Person with FIBO's Person, then ask an OWL 2 RL reasoner what
follows for one Kestrelford person and one person from a FIBO-based feed.
"""
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import OWL, RDF, RDFS, SKOS

from ekai.kit import load_ontology, reason
from ekai.ns import DATA, ENT

FIBO_PPL = Namespace(
    "https://spec.edmcouncil.org/fibo/ontology/FND/AgentsAndPeople/People/")
OURS = DATA["party/P010"]                                 # Amelia Thornbury
FEED = URIRef("https://data.example.org/fibo-feed/person/77")  # external record

MAPPINGS = {
    "ent:Person subClassOf fibo:Person": (ENT.Person, RDFS.subClassOf,
                                          FIBO_PPL.Person),
    "fibo:Person subClassOf ent:Person": (FIBO_PPL.Person, RDFS.subClassOf,
                                          ENT.Person),
    "owl:equivalentClass": (ENT.Person, OWL.equivalentClass, FIBO_PPL.Person),
    "skos:exactMatch": (ENT.Person, SKOS.exactMatch, FIBO_PPL.Person),
    "skos:closeMatch": (ENT.Person, SKOS.closeMatch, FIBO_PPL.Person),
}
QUESTIONS = {  # column header -> the triple we hope the reasoner infers
    "P010 fibo": (OURS, RDF.type, FIBO_PPL.Person),
    "feed Person": (FEED, RDF.type, ENT.Person),
    "feed Party": (FEED, RDF.type, ENT.Party),
}


def main() -> None:
    base = load_ontology(("enterprise",))
    base.add((OURS, RDF.type, ENT.Person))
    base.add((FEED, RDF.type, FIBO_PPL.Person))
    print(f"{'mapping':36}" + "".join(f"{q:>13}" for q in QUESTIONS))
    for name, axiom in MAPPINGS.items():
        g = Graph() + base
        g.add(axiom)
        closure = reason(g, "owlrl")
        answers = ["yes" if t in closure else "no" for t in QUESTIONS.values()]
        print(f"{name:36}" + "".join(f"{a:>13}" for a in answers))


if __name__ == "__main__":
    main()
