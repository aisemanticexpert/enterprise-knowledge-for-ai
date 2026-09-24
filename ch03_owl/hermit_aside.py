# file: ch03_owl/hermit_aside.py
"""A full OWL 2 DL reasoner (HermiT, via owlready2). Needs Java on the PATH."""
from owlready2 import (AllDisjoint, Not, ObjectProperty, Thing, get_ontology,
                       sync_reasoner)

onto = get_ontology("https://ontology.example.com/aside/")

with onto:
    class InsurancePolicy(Thing): pass
    class Claim(Thing): pass
    class Party(Thing): pass
    class Person(Party): pass
    class Organization(Party): pass
    AllDisjoint([Person, Organization])
    # Covering axiom: every party is a person or an organisation.
    # OWL 2 RL (and so owlrl) cannot use a union on this side of an axiom.
    Party.equivalent_to.append(Person | Organization)

    class hasClaim(ObjectProperty):
        domain = [InsurancePolicy]
        range = [Claim]

    # A definition: a claimed policy IS a policy with at least one claim.
    class ClaimedPolicy(Thing):
        equivalent_to = [InsurancePolicy & hasClaim.some(Claim)]

    pol_1001 = InsurancePolicy("POL-1001")
    pol_1002 = InsurancePolicy("POL-1002")
    pol_1001.hasClaim = [Claim("CLM-2001")]
    # A party the CRM flags as "not an individual" but never types further.
    p099 = Party("P099")
    p099.is_a.append(Not(Person))

individuals = (pol_1001, pol_1002, p099)
before = {i.name: list(i.is_a) for i in individuals}
sync_reasoner(infer_property_values=True, debug=0)  # runs HermiT (Java)
for i in individuals:
    print(f"{i.name:<9} before: {before[i.name]}")
    print(f"{'':<9} after:  {i.is_a}")
