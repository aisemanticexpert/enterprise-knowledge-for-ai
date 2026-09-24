# file: ch09_mapping/resolve_parties.py
"""Entity resolution between the policy system (parties) and the wealth CRM
(crm_clients): fuzzy names + a shared identifier -> links or review."""
import csv
import re
import sqlite3
from difflib import SequenceMatcher
from pathlib import Path

from rdflib import Graph, Literal
from rdflib.namespace import OWL, PROV, RDF, SKOS

from build_source_db import build
from ekai.kit import reason
from ekai.ns import DATA, ENT, bind_all

SUFFIXES = r"\b(inc|incorporated|ltd|limited|llc|plc|gmbh|pvt)\b"
REVIEW_FILE = Path(__file__).with_name("match_review.csv")
LINKSET = DATA["graph/links/party-resolution"]


def normalise(name: str) -> str:
    """Lower case, no punctuation, no legal-form suffixes."""
    name = re.sub(r"[^a-z0-9 ]", " ", name.lower())
    return " ".join(re.sub(SUFFIXES, " ", name).split())


def compare(party: dict, client: dict) -> dict:
    name_sim = SequenceMatcher(None, normalise(party["name"]),
                               normalise(client["display_name"])).ratio()
    same_email = party["email"].lower() == client["email"].lower()
    if same_email and name_sim >= 0.85:
        decision = "link"  # two independent signals agree
    elif same_email or name_sim >= 0.85:
        decision = "review"  # one signal only: a person decides
    else:
        decision = "none"
    return {"crm": client["client_id"], "party": party["party_id"],
            "crm_name": client["display_name"], "party_name": party["name"],
            "name_sim": round(name_sim, 2), "same_email": same_email,
            "decision": decision}


def resolve(con: sqlite3.Connection) -> list[dict]:
    con.row_factory = sqlite3.Row
    parties = [dict(r) for r in con.execute("SELECT * FROM parties")]
    results = []
    for client in map(dict, con.execute("SELECT * FROM crm_clients")):
        # Blocking: only compare records in the same country.
        block = [p for p in parties
                 if p["jurisdiction"].split("-")[0] == client["country"]]
        scored = [compare(p, client) for p in block]
        best = max(scored, key=lambda m: (m["decision"] != "none",
                                          m["name_sim"]), default=None)
        if best and best["decision"] != "none":
            results.append(best)
        else:
            results.append({"crm": client["client_id"], "decision": "new",
                            "crm_name": client["display_name"]})
    return results


def linkset(results: list[dict]) -> Graph:
    g = bind_all(Graph())
    run = DATA["activity/party-resolution-run"]
    g.add((run, RDF.type, PROV.Activity))
    g.add((LINKSET, PROV.wasGeneratedBy, run))
    for m in results:
        if m["decision"] == "link":
            g.add((DATA[f"crm-client/{m['crm']}"], SKOS.exactMatch,
                   DATA[f"party/{m['party']}"]))
    return g


def same_as_demo() -> None:
    """What owl:sameAs does to a wrong match (C-04 is not P010)."""
    p010, c04 = DATA["party/P010"], DATA["crm-client/C-04"]
    g = Graph()
    g.add((p010, ENT.email, Literal("amelia.thornbury@example.com")))
    g.add((c04, ENT.email, Literal("a.thornberry@example.com")))
    for link in (SKOS.exactMatch, OWL.sameAs):
        closed = reason(g + Graph().add((c04, link, p010)))
        emails = sorted(str(e).split("@")[0]
                        for e in closed.objects(p010, ENT.email))
        print(f"  with {link.n3(g.namespace_manager)}: P010 has "
              f"{len(emails)} e-mail(s) {emails}")


if __name__ == "__main__":
    results = resolve(sqlite3.connect(build()))
    for m in results:
        extra = (f"-> {m['party']:<5} name {m['name_sim']:.2f} "
                 f"email {'yes' if m['same_email'] else 'no '}"
                 if "party" in m else "")
        print(f"{m['crm']} {m['crm_name']:<31} {m['decision']:<7}{extra}")
    with open(REVIEW_FILE, "w", newline="", encoding="utf-8") as f:
        review = [m for m in results if m["decision"] == "review"]
        writer = csv.DictWriter(f, fieldnames=list(review[0]) + ["verdict"])
        writer.writeheader()
        writer.writerows(review)
    print(f"{len(review)} candidate(s) written to {REVIEW_FILE.name}")
    print(f"{len(linkset(results))} triples in the linkset graph")
    same_as_demo()
