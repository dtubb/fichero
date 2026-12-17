"""The knowledge graph's namespace IRIs, as plain strings.

Kept apart from `triples` so a module that only needs the IRIs (the JSON-LD context, which the
SPARQL route imports at app build) does not load rdflib with them (#5228: ~80 ms of every launch).
"""

# Fichero's own namespace for IDs and predicates that don't have a
# standard schema.org / FOAF equivalent. Stable URI — don't rename
# after the first export ships, or external consumers' queries break.
FICHERO_IRI = "https://fichero.app/ns#"

# schema.org — vocab for events, places, organizations.
SCHEMA_IRI = "https://schema.org/"

# The Web Annotation vocabulary: a statement's span is an oa:Annotation with a position and a quote selector (#7937).
OA_IRI = "http://www.w3.org/ns/oa#"

# PROV-O: a statement's earlier versions are prov:Entity, each prov:wasRevisionOf the one before (#7972).
PROV_IRI = "http://www.w3.org/ns/prov#"
