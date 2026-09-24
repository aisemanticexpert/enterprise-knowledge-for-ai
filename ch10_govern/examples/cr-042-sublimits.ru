# file: ch10_govern/examples/cr-042-sublimits.ru
# Change request CR-042 (Claims and Commercial Underwriting), as SPARQL Update
# applied to ontology/insurance.ttl 1.0.0. Result: release 1.1.0.
PREFIX ins:     <https://ontology.example.com/insurance/>
PREFIX owl:     <http://www.w3.org/2002/07/owl#>
PREFIX rdfs:    <http://www.w3.org/2000/01/rdf-schema#>
PREFIX skos:    <http://www.w3.org/2004/02/skos/core#>
PREFIX xsd:     <http://www.w3.org/2001/XMLSchema#>
PREFIX dcterms: <http://purl.org/dc/terms/>

# 1. New version identity, linked to the previous release.
DELETE { ?o owl:versionIRI ?iri ; owl:versionInfo ?info }
INSERT {
  ?o owl:versionIRI <https://ontology.example.com/insurance/releases/1.1.0> ;
     owl:versionInfo "1.1.0" ;
     owl:priorVersion ?iri ;
     owl:backwardCompatibleWith ?iri .
}
WHERE { ?o a owl:Ontology ; owl:versionIRI ?iri ; owl:versionInfo ?info } ;

# 2. Additions (minor): sublimits, and a clearer name for the notice date.
INSERT DATA {
  ins:Sublimit a owl:Class ;
    rdfs:subClassOf ins:Limit ;
    rdfs:label "Sublimit"@en ;
    skos:definition "A limit that is part of, not added to, a coverage limit."@en .
  ins:hasSublimit a owl:ObjectProperty ;
    rdfs:label "has sublimit"@en ;
    skos:definition "Relates a coverage to a sublimit within its limit."@en ;
    rdfs:domain ins:Coverage ;
    rdfs:range ins:Sublimit .
  ins:notificationDate a owl:DatatypeProperty , owl:FunctionalProperty ;
    rdfs:label "notification date"@en ;
    skos:definition "The date on which a claim was first notified to the insurer."@en ;
    rdfs:domain ins:Claim ;
    rdfs:range xsd:date .
  # 3. Deprecation, never deletion: old data and queries keep working.
  ins:reportedDate owl:deprecated true ;
    dcterms:isReplacedBy ins:notificationDate ;
    rdfs:comment "Deprecated in 1.1.0; use ins:notificationDate."@en .
} ;

# 4. A clarified definition (patch-level on its own).
DELETE { ins:Deductible skos:definition ?old }
INSERT {
  ins:Deductible skos:definition
    "The amount of each loss or occurrence that the insured bears first."@en
}
WHERE { ins:Deductible skos:definition ?old }
