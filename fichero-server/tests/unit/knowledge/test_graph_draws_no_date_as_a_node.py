"""A date is never drawn as a graph node (#6768): spec kg.graph.dates-are-never-nodes, pressed through the route."""

from __future__ import annotations

from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity


def _seed(db):
    with db.defer_embeddings():
        db.save(KnowledgeEntity(id="e-pedro", canonical_name="Pedro", entity_type=EntityType.person))
        for cid, obj in (("c-date", "el tres de mayo"), ("c-year", "1910"), ("c-century", "siglo XVII"),
                         ("c-house", "una casa")):
            db.save(KnowledgeClaim(
                id=cid, text=f"Pedro compró {obj}.", source_document_id="doc-1", entity_ids=["e-pedro"],
                metadata={"verb": "compró", "object": obj},
            ))


def test_a_date_object_draws_no_node_and_another_literal_stays_a_leaf(client, db):
    _seed(db)
    r = client.get("/api/kg/graph/neighborhood/e-pedro")
    assert r.status_code == 200, r.text
    by_claim = {e["claim_id"]: e for e in r.json()["edges"]}
    assert set(by_claim) == {"c-house"}
    assert by_claim["c-house"]["target_is_entity"] is False
    assert by_claim["c-house"]["target_label"] == "una casa"
