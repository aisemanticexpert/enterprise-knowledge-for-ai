# file: ch03_owl/kit_closure.py
"""OWL 2 RL reasoning over the Kestrelford ontology and data with owlrl."""
import textwrap
import time

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import RDF

from ekai.kit import load_instances, load_ontology, reason
from ekai.ns import DATA, FIN, INS, PREFIXES

ERR = Namespace("http://www.daml.org/2002/03/agents/agent-ont#")  # owlrl errors


def named_types(g: Graph, node: URIRef) -> str:
    """Types of a node as prefixed names, skipping anonymous restrictions."""
    names = sorted(t.n3(g.namespace_manager) for t in g.objects(node, RDF.type)
                   if isinstance(t, URIRef))
    return ", ".join(names)


def say(label: str, text: str) -> None:
    """Print a labelled line, wrapped to fit a book page."""
    print(textwrap.fill(f"{label} {text}", width=80, subsequent_indent="     "))


def exposures(g: Graph) -> int:
    """How many fin:hasExposureTo triples a graph contains."""
    return len(list(g.triples((None, FIN.hasExposureTo, None))))


asserted = load_ontology() + load_instances()
start = time.perf_counter()
closure = reason(asserted, semantics="owlrl")  # a copy; `asserted` is unchanged
seconds = time.perf_counter() - start
print(f"Asserted: {len(asserted):,} triples; after OWL 2 RL: {len(closure):,} "
      f"({len(closure) - len(asserted):,} inferred in {seconds:.1f}s)")

# 1. Subclass inference: a cyber policy is also a commercial policy, etc.
policy = DATA["policy/POL-1005"]
print()
say("1. POL-1005 asserted:", named_types(asserted, policy))
say("   POL-1005 inferred:", named_types(closure, policy))

# 2. The property chain: holdsPosition o positionIn -> hasExposureTo
print(f"\n2. fin:hasExposureTo triples: asserted {exposures(asserted)}, "
      f"after reasoning {exposures(closure)}")
rows = closure.query(PREFIXES + """
    SELECT ?pfName (GROUP_CONCAT(?instName; separator=" | ") AS ?exposures)
    WHERE {
      ?pf fin:hasExposureTo ?inst ; ent:name ?pfName .
      ?inst a fin:Derivative ; ent:name ?instName .
    } GROUP BY ?pfName ORDER BY ?pfName""")
for row in rows:
    print(f"   {row.pfName}: derivatives -> {row.exposures}")

# 3. Inverse properties: the claim points at the policy, so the policy
#    now points back at the claim.
claims = sorted(str(c).rsplit("/", 1)[-1]
                for c in closure.objects(DATA["policy/POL-1001"], INS.hasClaim))
print("\n3. POL-1001 ins:hasClaim (inferred via owl:inverseOf):", claims)

# 4. Inconsistency: a *person* holding a *commercial* policy.
bad = load_ontology() + Graph().parse(format="turtle", data="""
    @prefix ent: <https://ontology.example.com/enterprise/> .
    @prefix ins: <https://ontology.example.com/insurance/> .
    @prefix com: <https://ontology.example.com/commercial/> .
    <https://data.example.com/policy/POL-7001> a com:CyberPolicy ;
        ins:hasPolicyHolder <https://data.example.com/party/P010> .
    <https://data.example.com/party/P010> a ent:Person .
    <https://data.example.com/policy/POL-7002> a com:CyberPolicy .
""")
bad_closure = reason(bad)
print()
say("4. P010 inferred:", named_types(bad_closure, DATA["party/P010"]))
for message in bad_closure.objects(None, ERR.error):
    say("   owlrl error:", message)

# 5. Open world: POL-7002 has no policyholder, yet nothing complains.
holders = list(bad_closure.objects(DATA["policy/POL-7002"], INS.hasPolicyHolder))
errors = [str(m) for m in bad_closure.objects(None, ERR.error) if "7002" in m]
print(f"\n5. POL-7002 holders: {holders}; errors about POL-7002: {errors}")
