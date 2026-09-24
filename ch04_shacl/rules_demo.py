# file: ch04_shacl/rules_demo.py
"""SHACL-AF rules with pySHACL: three ways to run them, and one trap."""
import pyshacl
from rdflib import Graph
from rdflib.namespace import RDF

from ekai.kit import apply_rules, load_instances, load_rules
from ekai.ns import FIN, INS


def derived(g: Graph) -> dict:
    """What the kit's rules derive, as short ids."""
    def ids(triples):
        return sorted(str(s).rsplit("/", 1)[-1] for s, _, _ in triples)
    return {
        "HighValueClaim": ids(g.triples((None, RDF.type, INS.HighValueClaim))),
        "ConcentratedPosition": ids(
            g.triples((None, RDF.type, FIN.ConcentratedPosition))),
        "policyHolderOf": ids(g.triples((None, INS.policyHolderOf, None))),
    }


rules = load_rules()
print("Rule shapes loaded:", len(rules), "triples")

# 1. validate(advanced=True): rules run, but on pySHACL's working copy.
data = load_instances()
before = len(data)
conforms, _, _ = pyshacl.validate(data, shacl_graph=rules, advanced=True)
print(f"\n1. validate(advanced=True): conforms={conforms}, "
      f"data graph grew by {len(data) - before} triples")

# 2. validate(advanced=True, inplace=True): results land in YOUR graph.
pyshacl.validate(data, shacl_graph=rules, advanced=True, inplace=True)
print(f"2. ... inplace=True: data graph grew by {len(data) - before} triples")
for name, found in derived(data).items():
    print(f"     {name:<21} {found}")

# 3. shacl_rules(): no validation at all, returns data + derived triples.
expanded = pyshacl.shacl_rules(load_instances(), shacl_graph=rules)
print(f"3. shacl_rules(): returned a {type(expanded).__name__} "
      f"with {len(expanded)} triples")

# The trap: the policyholder rule targets ins:InsurancePolicy, but the data
# only says com:CyberPolicy, ins:MotorPolicy ... SHACL sees subclasses only
# through rdfs:subClassOf triples in the DATA graph, so it fired 0 times.
print("\nWith class hierarchy (kit.apply_rules):")
for name, found in derived(apply_rules(load_instances())).items():
    shown = found if len(found) <= 4 else found[:4] + [f"+{len(found) - 4} more"]
    print(f"     {name:<21} {shown}")
