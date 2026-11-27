"""A statement's two ends are entity ids set when it is written; the graph never matches the object by spelling (#6756)."""

from __future__ import annotations

import pytest

from fichero_server.knowledge.graph import build_graph
from fichero_server.models.knowledge import EntityType, KnowledgeClaim, KnowledgeEntity
from fichero_server.workflows.tools._entity_writer import save_claim


@pytest.fixture(autouse=True)
def _no_embedding(db, monkeypatch):
    for name in ("schedule_entity_embedding", "schedule_claim_embedding", "schedule_claim_embeddings"):
        monkeypatch.setattr(db, name, lambda *a, **k: None)


def _people(db):
    for eid, name in (("e-a", "Ana"), ("e-b", "Berta"), ("e-b2", "Berta")):
        db.save(KnowledgeEntity(id=eid, canonical_name=name, entity_type=EntityType.person))


def test_save_claim_stores_the_object_id_it_resolved(db):
    _people(db)
    db.save(KnowledgeEntity(id="e-c", canonical_name="Carla", entity_type=EntityType.person))
    claim = save_claim(
        db, "Ana wrote to Carla.", "d", entity_ids=["e-a"], subject_entity_id="e-a",
        predicate_verb="wrote to", svo_object="Carla", subject_canonical="Ana",
    )
    stored = db.get(KnowledgeClaim, claim)
    assert stored.object_entity_id == "e-c"


def test_object_row_in_the_link_table(db):
    claim = KnowledgeClaim(id="c1", text="x", entity_ids=["e-a"], subject_entity_id="e-a", object_entity_id="e-b")
    db.save(claim)
    rows = set(db.conn.execute("SELECT entity_id, role FROM kg_mentions WHERE claim_id = 'c1'").fetchall())
    assert rows == {("e-a", "subject"), ("e-b", "object")}
    db.rebuild_kg_mentions()
    rows = set(db.conn.execute("SELECT entity_id, role FROM kg_mentions WHERE claim_id = 'c1'").fetchall())
    assert rows == {("e-a", "subject"), ("e-b", "object")}


def test_build_graph_follows_the_stored_ids_not_the_spelling():
    ents = [
        KnowledgeEntity(id="e-a", canonical_name="Ana", entity_type=EntityType.person),
        KnowledgeEntity(id="e-b", canonical_name="Berta", entity_type=EntityType.person),
        KnowledgeEntity(id="e-b2", canonical_name="Berta", entity_type=EntityType.person),
    ]
    claim = KnowledgeClaim(
        id="c1", text="x", source_document_id="d", entity_ids=["e-a"], subject_entity_id="e-a",
        object_entity_id="e-b", metadata={"verb": "wrote to", "object": "Berta"},
    )
    unresolved = KnowledgeClaim(
        id="c2", text="y", source_document_id="d", entity_ids=["e-a"], subject_entity_id="e-a",
        metadata={"verb": "wrote to", "object": "Berta"},
    )
    g = build_graph(ents, [claim, unresolved])
    assert [(u, v) for u, v, d in g.edges(data=True) if d["claim_id"] == "c1"] == [("e-a", "e-b")]
    assert [(u, v) for u, v, d in g.edges(data=True) if d["claim_id"] == "c2"] == [("e-a", "object:Berta")]


def test_neighbourhood_route_follows_the_stored_object_id(client, db):
    _people(db)
    db.save(KnowledgeClaim(
        id="c1", text="Ana wrote to Berta.", source_document_id="d", entity_ids=["e-a"],
        subject_entity_id="e-a", object_entity_id="e-b2", metadata={"verb": "wrote to", "object": "Berta"},
    ))
    r = client.get("/api/kg/graph/neighborhood/e-a")
    assert r.status_code == 200, r.text
    assert {e["target_id"] for e in r.json()["edges"]} == {"e-b2"}


def _wrote_to_carla(db):
    return save_claim(
        db, "Ana wrote to Carla.", "d", source_page_label="1r", entity_ids=["e-a"], subject_entity_id="e-a",
        predicate_verb="wrote to", svo_object="Carla", subject_canonical="Ana",
    )


def test_writing_a_statement_again_fills_the_object_id_it_lacked(db):
    _people(db)
    first = _wrote_to_carla(db)
    assert db.get(KnowledgeClaim, first).object_entity_id is None
    db.save(KnowledgeEntity(id="e-c", canonical_name="Carla", entity_type=EntityType.person))
    assert _wrote_to_carla(db) == first
    assert db.get(KnowledgeClaim, first).object_entity_id == "e-c"
    rows = set(db.conn.execute("SELECT entity_id, role FROM kg_mentions WHERE claim_id = ?", [first]).fetchall())
    assert rows == {("e-a", "subject"), ("e-c", "object")}


def test_writing_a_statement_again_keeps_the_object_id_it_has(db):
    _people(db)
    db.save(KnowledgeEntity(id="e-c", canonical_name="Carla", entity_type=EntityType.person))
    first = _wrote_to_carla(db)
    stored = db.get(KnowledgeClaim, first)
    stored.object_entity_id = "e-b2"
    db.save(stored)
    assert _wrote_to_carla(db) == first
    assert db.get(KnowledgeClaim, first).object_entity_id == "e-b2"


def test_a_rerun_that_reproduces_an_edit_fills_the_object_id(db):
    from fichero_server.api.routes.claim.claims import ClaimPatchRequest, patch_claim_impl

    _people(db)
    first = save_claim(
        db, "Ana wrote to Karla.", "d", source_page_label="1r", entity_ids=["e-a"], subject_entity_id="e-a",
        predicate_verb="wrote to", object_phrase="Karla", subject_canonical="Ana",
    )
    patch_claim_impl(db, first, ClaimPatchRequest(text="Ana wrote to Carla.", object_phrase="Carla"), actor="ann")
    db.save(KnowledgeEntity(id="e-c", canonical_name="Carla", entity_type=EntityType.person))
    again = save_claim(
        db, "Ana wrote to Carla.", "d", source_page_label="1r", entity_ids=["e-a"], subject_entity_id="e-a",
        predicate_verb="wrote to", object_phrase="Carla", subject_canonical="Ana",
    )
    assert again == first
    assert db.get(KnowledgeClaim, first).object_entity_id == "e-c"
