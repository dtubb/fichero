"""`kg.search.one-field`, `kg.search.filters-are-the-lens`: GET /api/kg/search folds accents and old spellings,
finds an entity by its linked authority's other names, and narrows by type, state, confidence and years."""
from __future__ import annotations

from fichero_server.knowledge.authorities import link_entity
from fichero_server.models.knowledge import (
    AuthoritySnapshot,
    ClaimCurationState,
    EntityCurationState,
    EntityType,
    EvidenceBasis,
    EvidentialDateRange,
    KnowledgeClaim,
    KnowledgeEntity,
)


def _hits(client, **params):
    r = client.get("/api/kg/search", params=params)
    assert r.status_code == 200, r.text
    return {(h["hit_type"], h["id"]) for h in r.json()["hits"]}


def test_a_name_typed_without_its_accent_finds_it(db, client):
    db.save(KnowledgeEntity(id="e-q", canonical_name="Quibdó", entity_type=EntityType.location))
    assert ("entity", "e-q") in _hits(client, q="quibdo")
    hit = client.get("/api/kg/search", params={"q": "quibdo"}).json()["hits"][0]
    assert hit["matched_by"] == "folded"


def test_an_old_spelling_finds_the_modern_one(db, client):
    db.save(KnowledgeEntity(id="e-j", canonical_name="Joseph Hernández", entity_type=EntityType.person))
    assert ("entity", "e-j") in _hits(client, q="Josef Hernandez")


def test_a_statement_is_found_without_its_accent(db, client):
    db.save(KnowledgeClaim(id="c-1", text="Fundó Quibdó en 1690"))
    assert ("claim", "c-1") in _hits(client, q="quibdo")


def test_a_linked_authority_other_name_finds_the_entity(db, client):
    db.save(KnowledgeEntity(id="e-a", canonical_name="Constantinople", entity_type=EntityType.location))
    db.save(AuthoritySnapshot(authority="wikidata", authority_id="Q406", label="Istanbul",
                              aliases=["Byzantion"], source_url="https://www.wikidata.org/wiki/Q406"))
    link_entity(db, "e-a", "wikidata", "Q406", provenance_kind="human", created_by="test")
    assert ("entity", "e-a") in _hits(client, q="byzantion")
    hit = client.get("/api/kg/search", params={"q": "byzantion"}).json()["hits"][0]
    assert hit["matched_by"] == "authority"
    db.save(KnowledgeEntity(id="e-b", canonical_name="Unlinked", entity_type=EntityType.location))
    assert ("entity", "e-b") not in _hits(client, q="byzantion")


def test_entity_type_and_state_narrow_entities(db, client):
    db.save(KnowledgeEntity(id="p1", canonical_name="Mosquera one", entity_type=EntityType.person))
    db.save(KnowledgeEntity(id="o1", canonical_name="Mosquera two", entity_type=EntityType.location,
                            curation_state=EntityCurationState.verified))
    assert _hits(client, q="mosquera", entity_type="person") == {("entity", "p1")}
    assert _hits(client, q="mosquera", state="verified") == {("entity", "o1")}


def test_min_confidence_and_years_narrow_statements(db, client):
    db.save(KnowledgeClaim(id="sure", text="Mosquera sold land", confidence=0.9,
                           date_values=[EvidentialDateRange(start="1690", end="1695", basis=EvidenceBasis.source_anchored)]))
    db.save(KnowledgeClaim(id="weak", text="Mosquera sold a house", confidence=0.2,
                           date_values=[EvidentialDateRange(start="1750", basis=EvidenceBasis.source_anchored)],
                           curation_state=ClaimCurationState.curated))
    assert _hits(client, q="mosquera", types="claim", min_confidence=0.5) == {("claim", "sure")}
    assert _hits(client, q="mosquera", types="claim", year_from=1700) == {("claim", "weak")}
    assert _hits(client, q="mosquera", types="claim", year_to=1692) == {("claim", "sure")}
    assert _hits(client, q="mosquera", types="claim", state="curated") == {("claim", "weak")}


def test_a_historical_bc_year_is_read_on_the_astronomical_count(db, client):
    # Historical numbering has no year 0: -330 is 330 BC, astronomical -329. A search from -329 holds it.
    db.save(KnowledgeEntity(id="bc", canonical_name="Mosquera bc", date_values=[EvidentialDateRange(
        start="-330", end="-330", numbering="historical", basis=EvidenceBasis.source_anchored)]))
    assert ("entity", "bc") in _hits(client, q="mosquera", types="entity", year_from=-329, year_to=-329)
    assert ("entity", "bc") not in _hits(client, q="mosquera", types="entity", year_from=-330, year_to=-330)
