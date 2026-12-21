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
    from fichero_server.api.routes.claim.claims import patch_claim_impl
    from fichero_server.api.routes.claim.requests import ClaimPatchRequest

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


def test_a_library_from_before_the_field_gets_its_object_ids_when_it_opens(client, db, test_package):
    """The column is dropped from a real library, as one made before the field has it, and the library is reopened."""
    from fichero_server.db import db_manager

    _people(db)
    db.save(KnowledgeEntity(id="e-c", canonical_name="Carla Ruiz", aliases=["Carla"], entity_type=EntityType.person))
    db.save_many([
        KnowledgeClaim(
            id="c-name", text="Ana wrote to Berta.", source_document_id="d", entity_ids=["e-a"],
            subject_entity_id="e-a", svo_object=" Berta ", metadata={"verb": "wrote to", "object": "Berta"},
        ),
        KnowledgeClaim(
            id="c-alias", text="Ana met Carla.", source_document_id="d", entity_ids=["e-a"],
            subject_entity_id="e-a", metadata={"verb": "met", "object": "carla"},
        ),
        KnowledgeClaim(
            id="c-literal", text="Ana sold the mine.", source_document_id="d", entity_ids=["e-a"],
            subject_entity_id="e-a", object_phrase="the mine", metadata={"verb": "sold", "object": "the mine"},
        ),
    ])
    by_name = db.entity_ids_by_lowered_name(["berta"])  # the lookup save_claim does; two entities are spelled Berta
    db.conn.execute("ALTER TABLE knowledgeclaims DROP COLUMN object_entity_id")
    db_manager.close_all()

    r = client.get("/api/kg/graph/neighborhood/e-a")
    assert r.status_code == 200, r.text
    assert {e["target_id"] for e in r.json()["edges"]} == {by_name["berta"], "e-c", "literal:the mine"}

    reopened = db_manager.get_database(test_package)
    stored = dict(reopened.conn.execute("SELECT id, object_entity_id FROM knowledgeclaims").fetchall())
    assert stored == {"c-name": by_name["berta"], "c-alias": "e-c", "c-literal": None}
    objects = set(reopened.conn.execute("SELECT claim_id, entity_id FROM kg_mentions WHERE role = 'object'").fetchall())
    assert objects == {("c-name", by_name["berta"]), ("c-alias", "e-c")}
    assert ("knowledgeclaims", "object_entity_id") in reopened._columns_added

    reopened.conn.execute("UPDATE knowledgeclaims SET object_entity_id = NULL WHERE id = 'c-alias'")
    db_manager.close_all()
    third = db_manager.get_database(test_package)
    # the column was already there on this open, so the step did not run again
    assert third.conn.execute("SELECT object_entity_id FROM knowledgeclaims WHERE id = 'c-alias'").fetchone() == (None,)


def _object_only_statement(db):
    """A statement that holds e-b only as its object: e-b is not in `entity_ids`."""
    _people(db)
    db.save(KnowledgeClaim(id="c-obj", text="Ana wrote to Berta.", entity_ids=["e-a"], subject_entity_id="e-a", object_entity_id="e-b"))


def _delete_entity(db, entity_id, *, cascade):
    import fichero_server.api.routes.entity.entities  # noqa: F401  (registers entity.delete)
    from fichero_server.actions.registry import ActionContext, registry

    registry.invoke(
        db, "entity.delete", {"entity_id": entity_id, "cascade_claims": cascade},
        ActionContext(actor="human", library_path="/lib/test.fichero"),
    )


def test_deleting_an_entity_clears_it_as_a_statements_object(db):
    _object_only_statement(db)
    _delete_entity(db, "e-b", cascade=False)
    after = db.get(KnowledgeClaim, "c-obj")
    assert after.object_entity_id is None
    assert after.subject_entity_id == "e-a"
    rows = set(db.conn.execute("SELECT entity_id, role FROM kg_mentions WHERE claim_id = 'c-obj'").fetchall())
    assert rows == {("e-a", "subject")}


def test_a_cascade_delete_removes_the_statement_that_holds_the_entity_as_its_object(db):
    _object_only_statement(db)
    _delete_entity(db, "e-b", cascade=True)
    assert db.get(KnowledgeClaim, "c-obj") is None
    assert db.conn.execute("SELECT count(*) FROM kg_mentions WHERE entity_id = 'e-b'").fetchone()[0] == 0


def test_an_object_saved_earlier_in_the_same_section_resolves_to_its_entity(db):
    from fichero_server.workflows.tools import extractors

    section = next(s for s in extractors._SECTIONS if s.get("schema_key") == "people")
    items = [
        {"name": "Carla", "verb": "is", "object": "a pilot"},
        {"name": "Ana", "verb": "wrote to", "object": "Carla"},
    ]
    entity_ids, claim_ids = extractors._write_kg_rows(db, section, items, "d", page_label="1")
    carla = db.entity_ids_by_lowered_name(["carla"])["carla"]
    to_carla = [c for c in (db.get(KnowledgeClaim, i) for i in claim_ids) if c.object_phrase == "Carla"]
    assert len(to_carla) == 1
    assert to_carla[0].object_entity_id == carla


def test_a_section_resolves_its_objects_in_one_lookup_after_every_entity_is_written(db, monkeypatch):
    from fichero_server.workflows.tools import extractors

    calls: list[list[str]] = []
    real = type(db).entity_ids_by_lowered_name

    def counting(self, names):
        calls.append(list(names))
        return real(self, names)

    monkeypatch.setattr(type(db), "entity_ids_by_lowered_name", counting)
    section = next(s for s in extractors._SECTIONS if s.get("schema_key") == "people")
    items = [
        {"name": "Ana", "verb": "wrote to", "object": "Carla"},
        {"name": "Ben", "verb": "wrote to", "object": "Carla"},
        {"name": "Carla", "verb": "is", "object": "a pilot"},
    ]
    _, claim_ids = extractors._write_kg_rows(db, section, items, "d", page_label="1")
    assert len(calls) == 1
    assert sorted(calls[0]) == ["a pilot", "carla"]
    carla = db.entity_ids_by_lowered_name(["carla"])["carla"]
    to_carla = [c for c in (db.get(KnowledgeClaim, i) for i in claim_ids) if c.object_phrase == "Carla"]
    assert len(to_carla) == 2
    assert {c.object_entity_id for c in to_carla} == {carla}
