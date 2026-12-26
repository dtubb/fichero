"""#8582: `kg.clear` clears a library's (or one folder's) stored knowledge graph in one audited action.

Spec (kg-interactions.md, `kg.clear`): removes statements, entities and their mention rows for the scope; a merge
candidate is computed on read, so it is gone with the rows it was read from. Rows a person confirmed (a claim
`curated`, an entity `verified`) or edited (a claim `provenance_kind=human`) stay unless `include_edits` is set. Undo
goes through the action layer: the action records the removed rows, and `kg.clear.restore` writes them back. No
storage snapshot is taken.
"""

from __future__ import annotations

import asyncio

import pytest
from starlette.requests import Request

import fichero_server.api.routes.kg.clear  # noqa: F401  (mounts the route, registers kg.clear)
import fichero_server.actions.kg_clear as clear_module
from fichero_server.actions.kg_clear import preview_clear
from fichero_server.knowledge import entity_vectors
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.routes.system.actions_registry import undo_action
from fichero_server.db import Database
from fichero_server.models import ActionAudit, DocType, Document
from fichero_server.models.knowledge import (
    ClaimCurationState,
    EntityCurationState,
    KnowledgeClaim,
    KnowledgeEntity,
    ProvenanceKind,
)

LIB = "/lib/test.fichero"


def _ctx() -> ActionContext:
    return ActionContext(actor="ui", library_path=LIB)


def _undo(db, audit_id: str):
    request = Request(
        {
            "type": "http",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "scheme": "https",
            "server": ("testserver", 443),
            "path": f"/api/actions/audit/{audit_id}/undo",
            "query_string": b"",
        }
    )
    return asyncio.run(
        undo_action(audit_id, request=request, db=db, x_fichero_library_path=LIB, x_fichero_origin_window=None)
    )


def _fixture(db) -> None:
    """Two folders: D (page P1) and O (page Q). Claims C1, C2 and C3 (confirmed) on P1; C4 on Q.
    Entities E1 (only on P1), E2 (only on Q) and E3 (verified, on P1)."""
    db.save(Document(id="fold-d", name="D", doc_type=DocType.folder))
    db.save(Document(id="fold-o", name="O", doc_type=DocType.folder))
    db.save(Document(id="p1", name="P1", doc_type=DocType.page, parent_id="fold-d"))
    db.save(Document(id="q", name="Q", doc_type=DocType.page, parent_id="fold-o"))
    db.save(KnowledgeEntity(id="e1", canonical_name="Ana", source_document_ids=["p1"]))
    db.save(KnowledgeEntity(id="e2", canonical_name="Bo", source_document_ids=["q"]))
    db.save(
        KnowledgeEntity(
            id="e3", canonical_name="Cy", source_document_ids=["p1"], curation_state=EntityCurationState.verified
        )
    )
    db.save(KnowledgeClaim(id="c1", text="one", source_document_id="p1", entity_ids=["e1"]))
    db.save(KnowledgeClaim(id="c2", text="two", source_document_id="p1", entity_ids=["e1"]))
    db.save(
        KnowledgeClaim(
            id="c3",
            text="confirmed",
            source_document_id="p1",
            entity_ids=["e3"],
            curation_state=ClaimCurationState.curated,
        )
    )
    db.save(KnowledgeClaim(id="c4", text="four", source_document_id="q", entity_ids=["e2"]))


def _ids(db, model) -> set[str]:
    return {row.id for row in db.all(model)}


def _mention_claims(db) -> set[str]:
    return {row[0] for row in db.conn.execute("SELECT claim_id FROM kg_mentions WHERE claim_id IS NOT NULL").fetchall()}


def _clear(db, **params):
    return registry.invoke(db, "kg.clear", params, _ctx())


@pytest.fixture(autouse=True)
def _no_embedder(monkeypatch):
    """Undo re-embeds the restored entities; the tests here do not load the embedding model. A test that counts
    the re-embeds sets its own instance-level stub, which wins over this one."""
    monkeypatch.setattr(Database, "embed_entities", lambda self, entities, **kwargs: 0)


def test_library_clear_removes_all_but_the_confirmed_claim(db):
    _fixture(db)
    _clear(db)
    assert _ids(db, KnowledgeClaim) == {"c3"}
    assert _ids(db, KnowledgeEntity) == {"e3"}
    assert _mention_claims(db) <= {"c3"}


def test_clear_records_an_audit_entry(db):
    _fixture(db)
    result = _clear(db)
    audits = [row for row in db.all(ActionAudit) if row.action_name == "kg.clear"]
    assert len(audits) == 1
    assert audits[0].id == result.audit_id


def test_include_edits_also_removes_the_confirmed_rows(db):
    _fixture(db)
    _clear(db, include_edits=True)
    assert _ids(db, KnowledgeClaim) == set()
    assert _ids(db, KnowledgeEntity) == set()


def test_undo_restores_the_cleared_rows(db):
    _fixture(db)
    result = _clear(db)
    _undo(db, result.audit_id)
    assert _ids(db, KnowledgeClaim) == {"c1", "c2", "c3", "c4"}
    assert _ids(db, KnowledgeEntity) == {"e1", "e2", "e3"}
    assert {"c1", "c2", "c4"} <= _mention_claims(db)


def test_clear_keeps_human_edited_claims(db):
    _fixture(db)
    claim = db.get(KnowledgeClaim, "c1")
    claim.provenance_kind = ProvenanceKind.human
    db.save(claim)
    _clear(db)
    assert _ids(db, KnowledgeClaim) == {"c1", "c3"}


def _folder_fixture(db) -> None:
    """`_fixture` plus a subfolder of D: fold-d1 holds page p5 with claim c5 on entity e4.
    Entity e5 is named by a claim on P1 and by one on Q, so it is in neither folder's sole scope."""
    _fixture(db)
    db.save(Document(id="fold-d1", name="D1", doc_type=DocType.folder, parent_id="fold-d"))
    db.save(Document(id="p5", name="P5", doc_type=DocType.page, parent_id="fold-d1"))
    db.save(KnowledgeEntity(id="e4", canonical_name="Di", source_document_ids=["p5"]))
    db.save(KnowledgeClaim(id="c5", text="five", source_document_id="p5", entity_ids=["e4"]))
    db.save(KnowledgeEntity(id="e5", canonical_name="Ed", source_document_ids=["p1", "q"]))
    db.save(KnowledgeClaim(id="c6", text="six", source_document_id="p1", entity_ids=["e5"]))
    db.save(KnowledgeClaim(id="c7", text="seven", source_document_id="q", entity_ids=["e5"]))


def test_folder_clear_includes_subfolders(db):
    _folder_fixture(db)
    _clear(db, folder_id="fold-d")
    # Claims on P1 and P5 (a subfolder of D) go; C3 is confirmed and stays; Q's claims are out of scope.
    assert _ids(db, KnowledgeClaim) == {"c3", "c4", "c7"}


def test_folder_clear_keeps_entities_not_wholly_inside_the_folder(db):
    _folder_fixture(db)
    _clear(db, folder_id="fold-d")
    # E1 and E4 are wholly inside D; E3 is verified; E5 has a source on Q, so it is not in D's scope.
    assert _ids(db, KnowledgeEntity) == {"e2", "e3", "e5"}


def test_folder_clear_leaves_other_folders_alone(db):
    _folder_fixture(db)
    _clear(db, folder_id="fold-d")
    assert {"c4", "c7"} <= _ids(db, KnowledgeClaim)
    assert "e2" in _ids(db, KnowledgeEntity)


def test_folder_clear_undo_restores_all_of_it(db):
    _folder_fixture(db)
    before_claims = _ids(db, KnowledgeClaim)
    before_entities = _ids(db, KnowledgeEntity)
    result = _clear(db, folder_id="fold-d")
    _undo(db, result.audit_id)
    assert _ids(db, KnowledgeClaim) == before_claims
    assert _ids(db, KnowledgeEntity) == before_entities


def test_folder_clear_preview_counts_without_clearing(db):
    _folder_fixture(db)
    before_claims = _ids(db, KnowledgeClaim)
    preview = preview_clear(db, folder_id="fold-d")
    assert preview == {"claims": 4, "entities": 2}
    assert _ids(db, KnowledgeClaim) == before_claims
    assert not [row for row in db.all(ActionAudit) if row.action_name == "kg.clear"]


def _derived_stores(monkeypatch, db):
    """Record the derived-store calls: entity vector removals, entity re-embeds, and kg.nt rebuilds."""
    removed: list[str] = []
    embedded: list[str] = []
    rebuilt: list[dict] = []
    monkeypatch.setattr(entity_vectors, "remove", lambda db, entity_id: removed.append(entity_id))
    monkeypatch.setattr(clear_module, "rebuild_kg", lambda db, **kwargs: rebuilt.append(kwargs) or {})
    monkeypatch.setattr(db, "embed_entities", lambda entities, **kwargs: embedded.extend(e.id for e in entities) or 0)
    return removed, embedded, rebuilt


def test_clear_removes_the_vectors_of_the_entities_it_deletes(db, monkeypatch):
    _fixture(db)
    removed, _, _ = _derived_stores(monkeypatch, db)
    _clear(db)
    assert sorted(removed) == ["e1", "e2"]


def test_clear_refreshes_the_triple_file_without_touching_vectors(db, monkeypatch):
    _fixture(db)
    _, _, rebuilt = _derived_stores(monkeypatch, db)
    _clear(db)
    assert rebuilt == [{"vectors": False, "triples": True}]


def test_undo_reindexes_the_restored_entities_and_refreshes_the_triple_file(db, monkeypatch):
    _fixture(db)
    _, embedded, rebuilt = _derived_stores(monkeypatch, db)
    result = _clear(db)
    _undo(db, result.audit_id)
    assert sorted(embedded) == ["e1", "e2"]
    assert len(rebuilt) == 2


def test_preview_touches_no_derived_store(db, monkeypatch):
    _folder_fixture(db)
    removed, embedded, rebuilt = _derived_stores(monkeypatch, db)
    preview_clear(db, folder_id="fold-d")
    assert (removed, embedded, rebuilt) == ([], [], [])


# --- the HTTP route: the same action, reached through the app (#8582) ---


def test_the_clear_route_previews_a_folder_without_clearing(db, client):
    _folder_fixture(db)
    before_claims = _ids(db, KnowledgeClaim)
    response = client.get("/api/kg/clear/preview", params={"folder_id": "fold-d"})
    assert response.status_code == 200
    assert response.json() == {"claims": 4, "entities": 2}
    assert _ids(db, KnowledgeClaim) == before_claims


def test_the_clear_route_clears_a_folder_and_undo_restores_it(db, client):
    _folder_fixture(db)
    before_claims = _ids(db, KnowledgeClaim)
    response = client.post("/api/kg/clear", json={"folder_id": "fold-d"})
    assert response.status_code == 200
    assert _ids(db, KnowledgeClaim) == {"c3", "c4", "c7"}
    assert client.post(f"/api/actions/audit/{response.json()['audit_id']}/undo").status_code == 200
    assert _ids(db, KnowledgeClaim) == before_claims
