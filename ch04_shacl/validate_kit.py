# file: ch04_shacl/validate_kit.py
"""Validate the Kestrelford data with the kit's shapes, with and without
RDFS inference, and summarise the reports by message."""
from collections import defaultdict

from rdflib import Graph, URIRef
from rdflib.namespace import RDF, RDFS, SH

from ekai.kit import load_instances, load_ontology, reason, validate
from ekai.ns import DATA, INS


def summarise(report: Graph) -> dict:
    """Group results: (severity, focus nodes) -> the messages they share."""
    by_message = defaultdict(set)
    for result in report.objects(None, SH.result):
        severity = str(report.value(result, SH.resultSeverity)).split("#")[-1]
        message = str(report.value(result, SH.resultMessage))
        focus = str(report.value(result, SH.focusNode)).rsplit("/", 1)[-1]
        by_message[(severity, message)].add(focus)
    groups = defaultdict(list)
    for (severity, message), foci in sorted(by_message.items()):
        groups[(severity, tuple(sorted(foci)))].append(message)
    return dict(sorted(groups.items()))


def show(title: str, data: Graph, inference: str) -> None:
    conforms, report, _ = validate(data, inference=inference)
    print(f"\n{title} | inference={inference} | conforms={conforms}")
    for (severity, foci), messages in summarise(report).items():
        more = f" +{len(foci) - 3} more" if len(foci) > 3 else ""
        print(f"  {severity:<9} on {', '.join(foci[:3])}{more}")
        print(f"      {messages[0]}")
        if len(messages) > 1:
            print(f"      ... and {len(messages) - 1} other message(s)")


good = load_instances()
bad = load_instances(claims_file="claims_with_errors.csv")

show("claims.csv", good, "rdfs")
show("claims.csv", good, "none")
show("claims_with_errors.csv", bad, "rdfs")
show("claims_with_errors.csv", bad, "none")

# Why does POL-12 - a policy nobody ever registered - collect results?
pol_12 = DATA["policy/POL-12"]
entailed = reason(load_ontology() + bad, semantics="rdfs")
nm = entailed.namespace_manager
print("\nPOL-12 asserted types:", list(bad.objects(pol_12, RDF.type)))
print("POL-12 types after RDFS:", sorted(
    t.n3(nm) for t in entailed.objects(pol_12, RDF.type) if isinstance(t, URIRef)))
print("Reason: ins:claimAgainst rdfs:range",
      entailed.value(INS.claimAgainst, RDFS.range).n3(nm))
