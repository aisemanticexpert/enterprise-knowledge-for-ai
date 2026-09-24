"""ekai.kit - load, validate and reason over the Kestrelford knowledge graph.

Typical use in a chapter program:

    from ekai.kit import load_ontology, load_instances, validate
    data = load_instances()
    conforms, report_graph, report_text = validate(data)

The CSV-to-RDF mapping in this module is written out by hand, one small
function per file, so that you can read exactly how each column becomes a
triple. Chapter 9 explains the choices (IRI minting, datatypes, provenance).
"""
import csv
from pathlib import Path

import owlrl
import pyshacl
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF, RDFS, XSD

from ekai.ns import COM, DATA, ENT, FIN, INS, VOC, bind_all
from ekai.paths import DATA_DIR, ONTOLOGY_DIR, QUERIES_DIR, RULES_DIR, SHAPES_DIR

# The five layers loaded by default, and every layer the kit ships.
DEFAULT_LAYERS = ("enterprise", "insurance", "finance", "commercial", "alignment")
ALL_LAYERS = DEFAULT_LAYERS + ("evidence",)


# ------------------------------------------------------------------ loading


def _parse_files(paths) -> Graph:
    """Parse several Turtle files into one graph with our prefixes bound."""
    graph = bind_all(Graph())
    for path in paths:
        graph.parse(path, format="turtle")
    return graph


def load_ontology(layers=DEFAULT_LAYERS) -> Graph:
    """Return the requested ontology layers (ontology/<layer>.ttl) as one graph."""
    return _parse_files(ONTOLOGY_DIR / f"{layer}.ttl" for layer in layers)


def load_vocabularies() -> Graph:
    """Return the SKOS reference data (lines of business, currencies ...)."""
    return _parse_files([ONTOLOGY_DIR / "vocabularies.ttl"])


def load_shapes() -> Graph:
    """Return every SHACL shapes file in shapes/ as one graph."""
    return _parse_files(sorted(SHAPES_DIR.glob("*.ttl")))


def load_rules() -> Graph:
    """Return every SHACL-AF rules file in rules/ as one graph."""
    return _parse_files(sorted(RULES_DIR.glob("*.ttl")))


def load_query(name: str) -> str:
    """Return the text of queries/<name>.rq (the .rq suffix is optional)."""
    return (QUERIES_DIR / f"{name.removesuffix('.rq')}.rq").read_text()


# ------------------------------------------------------- CSV -> RDF mapping


def data_iri(kind: str, ident: str) -> URIRef:
    """Mint an instance IRI: data_iri("policy", "POL-1001") ->
    https://data.example.com/policy/POL-1001"""
    return DATA[f"{kind}/{ident.strip()}"]


def document_iri(filename: str) -> URIRef:
    """IRI of a document in docs/, e.g. document/kestrelford-cyber-policy."""
    return data_iri("document", Path(filename).stem)


def _slug(text: str) -> str:
    return "-".join(text.lower().split())


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _dec(value: str) -> Literal:
    return Literal(value.strip(), datatype=XSD.decimal)


def _date(value: str) -> Literal:
    return Literal(value.strip(), datatype=XSD.date)


def _str(value: str) -> Literal:
    return Literal(value.strip())  # plain literal = xsd:string


# Values found in the CSV files, mapped to ontology and vocabulary terms.
POLICY_CLASSES = {
    "CommercialPropertyPolicy": COM.CommercialPropertyPolicy,
    "GeneralLiabilityPolicy": COM.GeneralLiabilityPolicy,
    "CyberPolicy": COM.CyberPolicy,
    "HomeownersPolicy": INS.HomeownersPolicy,
    "MotorPolicy": INS.MotorPolicy,
}
INSTRUMENT_CLASSES = {  # CSV value -> (class, asset-class concept)
    "Equity": (FIN.Equity, VOC.AssetClassEquity),
    "Bond": (FIN.Bond, VOC.AssetClassFixedIncome),
    "EquityOption": (FIN.EquityOption, VOC.AssetClassDerivative),
}
CLAIM_STATUS = {
    "Open": VOC.ClaimOpen,
    "InReview": VOC.ClaimInReview,
    "Closed": VOC.ClaimClosed,
    "Denied": VOC.ClaimDenied,
}


class _Mapper:
    """Adds triples for one CSV file and records where every subject came from."""

    def __init__(self, graph: Graph, csv_path: Path):
        self.g = graph
        # The source file itself becomes a PROV entity with a stable IRI.
        self.source = data_iri("source", csv_path.name)
        graph.add((self.source, RDF.type, PROV.Entity))
        graph.add((self.source, DCTERMS.title, Literal(csv_path.name)))

    def new(self, subject: URIRef, rdf_type: URIRef) -> URIRef:
        """Type a subject and link it to the source file (prov:wasDerivedFrom)."""
        self.g.add((subject, RDF.type, rdf_type))
        self.g.add((subject, PROV.wasDerivedFrom, self.source))
        return subject

    def add(self, s, p, o) -> None:
        self.g.add((s, p, o))


def map_parties(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        party = m.new(data_iri("party", row["party_id"]), ENT[row["party_type"]])
        m.add(party, ENT.identifier, _str(row["party_id"]))
        m.add(party, ENT.name, _str(row["name"]))
        m.add(party, RDFS.label, _str(row["name"]))
        m.add(party, ENT.email, _str(row["email"]))
        m.add(party, ENT.jurisdiction, _str(row["jurisdiction"]))
        city = m.new(data_iri("location", _slug(row["city"])), ENT.Location)
        m.add(city, ENT.name, _str(row["city"]))
        m.add(city, ENT.jurisdiction, _str(row["jurisdiction"]))
        m.add(party, ENT.locatedIn, city)


def map_policies(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        number = row["policy_number"]
        policy = m.new(data_iri("policy", number), POLICY_CLASSES[row["policy_type"]])
        holder = data_iri("party", row["holder_id"])
        m.add(policy, RDFS.label, _str(number))
        m.add(policy, INS.policyNumber, _str(number))
        m.add(policy, INS.hasPolicyHolder, holder)
        m.add(policy, INS.underwrittenBy, data_iri("party", row["insurer_id"]))
        m.add(policy, INS.lineOfBusiness, VOC[row["line_of_business"]])
        m.add(policy, ENT.effectiveDate, _date(row["effective_date"]))
        m.add(policy, ENT.expiryDate, _date(row["expiry_date"]))
        m.add(policy, INS.premium, _dec(row["premium"]))
        m.add(policy, ENT.currency, _str(row["currency"]))
        m.add(policy, ENT.jurisdiction, _str(row["jurisdiction"]))
        if row["risk_city"]:
            location = data_iri("location", _slug(row["risk_city"]))
            m.add(policy, COM.riskLocation, location)
        # The role pattern: the holder plays the policyholder role of this policy.
        role = m.new(data_iri("role", f"{number}-policyholder"), INS.Policyholder)
        m.add(role, ENT.rolePlayedBy, holder)
        m.add(holder, ENT.playsRole, role)
        m.add(policy, ENT.hasRole, role)


def map_coverages(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        cov_id, currency = row["coverage_id"], _str(row["currency"])
        coverage = m.new(data_iri("coverage", cov_id), INS.Coverage)
        m.add(coverage, ENT.identifier, _str(cov_id))
        m.add(coverage, ENT.name, _str(row["name"]))
        m.add(coverage, RDFS.label, _str(row["name"]))
        m.add(data_iri("policy", row["policy_number"]), INS.hasCoverage, coverage)
        limit = m.new(data_iri("limit", f"{cov_id}-L"), INS.Limit)
        m.add(limit, ENT.name, _str(row["limit_name"]))
        m.add(limit, ENT.amount, _dec(row["limit_amount"]))
        m.add(limit, ENT.currency, currency)
        m.add(coverage, INS.hasLimit, limit)
        if row["deductible_amount"]:  # some coverages have no deductible
            deductible = m.new(data_iri("deductible", f"{cov_id}-D"), INS.Deductible)
            m.add(deductible, ENT.amount, _dec(row["deductible_amount"]))
            m.add(deductible, ENT.currency, currency)
            m.add(coverage, INS.hasDeductible, deductible)


def map_exclusions(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        exclusion = m.new(data_iri("exclusion", row["exclusion_id"]), INS.Exclusion)
        m.add(exclusion, ENT.identifier, _str(row["exclusion_id"]))
        m.add(exclusion, ENT.name, _str(row["name"]))
        m.add(exclusion, RDFS.label, _str(row["name"]))
        m.add(exclusion, INS.clauseReference, _str(row["clause_ref"]))
        m.add(data_iri("policy", row["policy_number"]), INS.hasExclusion, exclusion)
        if row["coverage_id"]:
            coverage = data_iri("coverage", row["coverage_id"])
            m.add(exclusion, INS.appliesToCoverage, coverage)


def map_endorsements(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        policy = data_iri("policy", row["policy_number"])
        endorsement = m.new(data_iri("endorsement", row["endorsement_id"]),
                            INS.Endorsement)
        m.add(endorsement, ENT.identifier, _str(row["endorsement_id"]))
        m.add(endorsement, ENT.name, _str(row["name"]))
        m.add(endorsement, RDFS.label, _str(row["name"]))
        m.add(endorsement, ENT.effectiveDate, _date(row["effective_date"]))
        m.add(endorsement, ENT.aboutAgreement, policy)
        m.add(policy, INS.hasEndorsement, endorsement)
        if row["document"]:  # the full wording lives in docs/
            m.add(endorsement, RDFS.seeAlso, document_iri(row["document"]))


def map_claims(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        claim = m.new(data_iri("claim", row["claim_id"]), INS.Claim)
        m.add(claim, ENT.identifier, _str(row["claim_id"]))
        m.add(claim, RDFS.label, _str(row["claim_id"]))
        m.add(claim, INS.claimAgainst, data_iri("policy", row["policy_number"]))
        m.add(claim, INS.hasClaimant, data_iri("party", row["claimant_id"]))
        m.add(claim, INS.lossDate, _date(row["loss_date"]))
        m.add(claim, INS.reportedDate, _date(row["reported_date"]))
        m.add(claim, INS.claimAmount, _dec(row["amount"]))
        m.add(claim, INS.claimCurrency, _str(row["currency"]))
        m.add(claim, INS.claimStatus, CLAIM_STATUS[row["status"]])
        m.add(claim, DCTERMS.description, _str(row["description"]))


def map_instruments(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        cls, asset_class = INSTRUMENT_CLASSES[row["instrument_type"]]
        instrument = m.new(data_iri("instrument", row["instrument_id"]), cls)
        m.add(instrument, ENT.identifier, _str(row["instrument_id"]))
        m.add(instrument, ENT.name, _str(row["name"]))
        m.add(instrument, RDFS.label, _str(row["name"]))
        m.add(instrument, FIN.issuedBy, data_iri("party", row["issuer_id"]))
        m.add(instrument, ENT.currency, _str(row["currency"]))
        m.add(instrument, FIN.assetClass, asset_class)
        m.add(instrument, FIN.volatilityScore, _dec(row["volatility_score"]))
        if row["underlying_id"]:
            underlying = data_iri("instrument", row["underlying_id"])
            m.add(instrument, FIN.underlying, underlying)
        if row["maturity_date"]:
            m.add(instrument, FIN.maturityDate, _date(row["maturity_date"]))


def map_portfolios(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        owner = data_iri("party", row["owner_id"])
        account = m.new(data_iri("account", row["account_id"]), FIN.Account)
        m.add(account, ENT.identifier, _str(row["account_id"]))
        m.add(account, FIN.ownedBy, owner)
        portfolio = m.new(data_iri("portfolio", row["portfolio_id"]), FIN.Portfolio)
        m.add(portfolio, ENT.identifier, _str(row["portfolio_id"]))
        m.add(portfolio, ENT.name, _str(row["name"]))
        m.add(portfolio, RDFS.label, _str(row["name"]))
        m.add(portfolio, FIN.ownedBy, owner)
        m.add(portfolio, FIN.heldInAccount, account)
        m.add(portfolio, FIN.baseCurrency, _str(row["base_currency"]))


def map_positions(g: Graph, path: Path) -> None:
    m = _Mapper(g, path)
    for row in _read_csv(path):
        position = m.new(data_iri("position", row["position_id"]), FIN.Position)
        m.add(position, ENT.identifier, _str(row["position_id"]))
        m.add(data_iri("portfolio", row["portfolio_id"]), FIN.holdsPosition, position)
        m.add(position, FIN.positionIn, data_iri("instrument", row["instrument_id"]))
        m.add(position, FIN.quantity, _dec(row["quantity"]))
        m.add(position, FIN.marketValue, _dec(row["market_value"]))
        m.add(position, FIN.portfolioWeight, _dec(row["weight"]))


def load_instances(data_dir: Path = DATA_DIR, claims_file: str = "claims.csv") -> Graph:
    """Build the Kestrelford instance graph from the CSV files in data/.

    Pass claims_file="claims_with_errors.csv" to load deliberately bad claims
    (used to demonstrate SHACL validation failures).
    """
    g = bind_all(Graph())
    data_dir = Path(data_dir)
    map_parties(g, data_dir / "parties.csv")
    map_policies(g, data_dir / "policies.csv")
    map_coverages(g, data_dir / "coverages.csv")
    map_exclusions(g, data_dir / "exclusions.csv")
    map_endorsements(g, data_dir / "endorsements.csv")
    map_claims(g, data_dir / claims_file)
    map_instruments(g, data_dir / "instruments.csv")
    map_portfolios(g, data_dir / "portfolios.csv")
    map_positions(g, data_dir / "positions.csv")
    return g


# ----------------------------------------------- validation, rules, reasoning


def validate(data_g: Graph, shapes_g: Graph | None = None, inference: str = "rdfs",
             ont_g: Graph | None = None, reference_g: Graph | None = None,
             allow_warnings: bool = False):
    """Validate data with SHACL. Returns (conforms, report_graph, report_text).

    ont_g (default: every ontology layer) lets RDFS inference see that, for
    example, a com:CyberPolicy is an ins:InsurancePolicy. pySHACL copies only
    the ontology's axioms from it, so reference data (default: the SKOS
    vocabularies) is added to a copy of the data graph instead. The graph
    you pass in is never changed. Warnings make conforms False unless
    allow_warnings=True.
    """
    if shapes_g is None:
        shapes_g = load_shapes()
    if ont_g is None:
        ont_g = load_ontology(ALL_LAYERS)
    if reference_g is None:
        reference_g = load_vocabularies()
    return pyshacl.validate(
        data_g + reference_g, shacl_graph=shapes_g, ont_graph=ont_g,
        inference=inference, allow_warnings=allow_warnings,
    )


def apply_rules(data_g: Graph, rules_g: Graph | None = None) -> Graph:
    """Run the SHACL-AF rules and return a NEW graph: data + derived triples.

    SHACL finds the targets of sh:targetClass through rdfs:subClassOf triples
    in the data graph, so the ontology's named class hierarchy is added to a
    working copy (a rule on ins:InsurancePolicy then also fires for a
    com:CyberPolicy) and removed again from the result.
    """
    if rules_g is None:
        rules_g = load_rules()
    hierarchy = Graph()
    for sub, sup in load_ontology(ALL_LAYERS).subject_objects(RDFS.subClassOf):
        if isinstance(sub, URIRef) and isinstance(sup, URIRef):
            hierarchy.add((sub, RDFS.subClassOf, sup))
    expanded = pyshacl.shacl_rules(data_g + hierarchy, shacl_graph=rules_g,
                                   iterate_rules=True)
    result = bind_all(Graph())
    for triple in expanded.triples((None, None, None)):
        if triple not in hierarchy or triple in data_g:
            result.add(triple)
    return result


def reason(g: Graph, semantics: str = "owlrl") -> Graph:
    """Return a COPY of g expanded with its RDFS or OWL 2 RL closure.

    semantics is "rdfs" or "owlrl". Axiomatic and datatype triples are left
    out to keep the result readable; the input graph is not changed.
    """
    rules = {"rdfs": owlrl.RDFS_Semantics, "owlrl": owlrl.OWLRL_Semantics}
    closure = bind_all(Graph())
    closure += g
    owlrl.DeductiveClosure(rules[semantics], axiomatic_triples=False,
                           datatype_axioms=False).expand(closure)
    return closure


def load_knowledge_graph(with_rules: bool = True) -> Graph:
    """Ontology (all layers) + vocabularies + instances, optionally with the
    triples derived by the SHACL-AF rules. Handy for queries and demos."""
    instances = load_instances()
    if with_rules:
        instances = apply_rules(instances)
    return bind_all(load_ontology(ALL_LAYERS) + load_vocabularies() + instances)
