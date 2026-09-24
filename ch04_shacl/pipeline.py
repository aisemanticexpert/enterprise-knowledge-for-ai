# file: ch04_shacl/pipeline.py
"""A load pipeline: validate -> quarantine -> derive -> reason -> re-validate."""
from rdflib import Graph, URIRef
from rdflib.namespace import RDF, SH

from ekai.kit import apply_rules, load_instances, load_ontology, reason, validate
from ekai.ns import INS


def failing_claims(report: Graph, data: Graph) -> set[URIRef]:
    """Claims with a Violation - directly, or through a node they point to."""
    bad = set()
    for result in report.subjects(SH.resultSeverity, SH.Violation):
        focus = report.value(result, SH.focusNode)
        if (focus, RDF.type, INS.Claim) in data:
            bad.add(focus)
        else:  # e.g. the phantom POL-12: blame the claims that point at it
            bad.update(data.subjects(INS.claimAgainst, focus))
    return bad


# Step 1: validate the incoming batch (RDFS inference, as the shapes expect).
batch = load_instances(claims_file="claims_with_errors.csv")
conforms, report, _ = validate(batch)
rejected = failing_claims(report, batch)
print(f"1. Validate batch: conforms={conforms}; claims rejected: "
      f"{sorted(c.rsplit('/', 1)[-1] for c in rejected)}")

# Step 2: quarantine - keep rejected claims out of the knowledge graph.
quarantine = Graph()
for claim in rejected:
    for triple in batch.triples((claim, None, None)):
        quarantine.add(triple)
        batch.remove(triple)
print(f"2. Quarantined {len(quarantine)} triples; {len(batch)} remain")

# Step 3: re-validate what is left. Warnings may pass, violations may not.
conforms, _, text = validate(batch, allow_warnings=True)
print(f"3. Re-validate accepted data (warnings allowed): conforms={conforms}")

# Step 4: derive business classifications with the SHACL-AF rules.
derived = apply_rules(batch)
print(f"4. Rules added {len(derived) - len(batch)} triples")

# Step 5: OWL 2 RL closure for querying (ontology + accepted data).
closure = reason(load_ontology() + derived)
print(f"5. OWL 2 RL closure: {len(closure):,} triples")

# Step 6: validate the final graph too - inference can create violations.
conforms, _, _ = validate(closure, allow_warnings=True)
print(f"6. Validate closure (warnings allowed): conforms={conforms}")
