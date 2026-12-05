"""Tests for document management routes.

Documents are the primary model in the Fichero library — files, notes, and
hierarchical collections. Tests cover CRUD, hierarchy traversal, and
pagination. No external dependencies; uses real in-memory DB fixture.
"""


import asyncio
import logging
import time
from unittest.mock import AsyncMock

import pytest


from fichero_server.db import storage as storage_module
from fichero_server.db import EmbedOutcome
from fichero_server.actions.registry import ActionContext, ActionResult
from fichero_server.api.routes.document import documents as documents_routes
from fichero_server.api.routes.document.documents import related_documents
from fichero_server.models.knowledge import (
    ClassificationDimension,
    ClassificationValue,
    KnowledgeClaim,
    KnowledgeEntity,
    Milestone,
    MutationLog,
    Note,
)
from fichero_server.models import Document, DocType
from fichero_server.models.node_prototypes import resolve_prototype_attributes


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_doc(db, name: str = "Test Doc", parent_id: str | None = None) -> Document:
    doc = Document(name=name, parent_id=parent_id, doc_type=DocType.file)
    db.save(doc)
    return doc


def _ctx() -> ActionContext:
    return ActionContext(actor="tester", library_path="/tmp/library.fichero")


# ---------------------------------------------------------------------------
# GET /api/documents
# ---------------------------------------------------------------------------


class TestListDocuments:
    def test_empty_list(self, client):
        """An empty library really is EMPTY (ruling 2026-08-31).

        Nothing seeds an Inbox any more — it is created on demand by the first
        loose-file drop — so this list has no baseline row to allow for.
        """
        r = client.get("/api/documents")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_returns_saved_documents(self, client, db):
        _make_doc(db, "Doc A")
        _make_doc(db, "Doc B")
        r = client.get("/api/documents")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 2
        names = {item["name"] for item in items}
        assert names == {"Doc A", "Doc B"}

    def test_pagination_limit(self, client, db):
        for i in range(5):
            _make_doc(db, f"Doc {i}")
        r = client.get("/api/documents?limit=3")
        assert r.status_code == 200
        assert len(r.json()["items"]) == 3

    def test_pagination_offset(self, client, db):
        for i in range(5):
            _make_doc(db, f"Doc {i}")
        r = client.get("/api/documents?offset=3")
        assert r.status_code == 200
        assert len(r.json()["items"]) == 2


# ---------------------------------------------------------------------------
# GET /api/documents/collections
# ---------------------------------------------------------------------------


class TestListCollections:
    def test_returns_root_docs(self, client, db):
        root = _make_doc(db, "Root")
        _make_doc(db, "Child", parent_id=root.id)
        r = client.get("/api/documents/collections")
        assert r.status_code == 200
        ids = [d["id"] for d in r.json()["items"]]
        assert ids == [root.id]  # child excluded; no Inbox is seeded (2026-08-31)


# ---------------------------------------------------------------------------
# GET /api/documents/{doc_id}
# ---------------------------------------------------------------------------


class TestGetDocument:
    def test_get_existing(self, client, db):
        doc = _make_doc(db, "My Doc")
        r = client.get(f"/api/documents/{doc.id}")
        assert r.status_code == 200
        assert r.json()["id"] == doc.id

    def test_get_doc_prefixed_existing_returns_same_document(self, client, db):
        doc = _make_doc(db, "My Doc")
        r = client.get(f"/api/documents/doc:{doc.id}")
        assert r.status_code == 200
        assert r.json()["id"] == doc.id

    def test_get_missing_returns_404(self, client):
        r = client.get("/api/documents/nonexistent")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# /api/documents/{doc_id}/notes
# ---------------------------------------------------------------------------


class TestDocumentNotes:
    def test_put_then_get_document_note(self, client, db):
        doc = _make_doc(db, "Noted Doc")
        put = client.put(f"/api/documents/{doc.id}/notes", json={"content": "Remember this"})
        assert put.status_code == 200
        assert put.json()["document_id"] == doc.id
        assert put.json()["content"] == "Remember this"

        get = client.get(f"/api/documents/{doc.id}/notes")
        assert get.status_code == 200
        assert get.json()["content"] == "Remember this"

    def test_doc_prefixed_note_routes_resolve_same_document(self, client, db):
        doc = _make_doc(db, "Prefixed Notes Doc")

        put = client.put(f"/api/documents/doc:{doc.id}/notes", json={"content": "Remember this too"})
        get = client.get(f"/api/documents/doc:{doc.id}/notes")

        assert put.status_code == 200
        assert put.json()["document_id"] == doc.id
        assert get.status_code == 200
        assert get.json()["document_id"] == doc.id
        assert get.json()["content"] == "Remember this too"

    def test_put_updates_existing_note(self, client, db):
        doc = _make_doc(db, "Updatable Note")
        first = client.put(f"/api/documents/{doc.id}/notes", json={"content": "v1"})
        second = client.put(f"/api/documents/{doc.id}/notes", json={"content": "v2"})
        assert first.status_code == 200
        assert second.status_code == 200
        assert first.json()["id"] == second.json()["id"]
        assert second.json()["content"] == "v2"

    def test_a_document_with_no_note_answers_an_empty_note(self, client, db):
        # An absence, not an error (`openapi.mcp.refusals-in-words`, 2026-10-11); a missing document is still 404.
        doc = _make_doc(db, "No Note")
        r = client.get(f"/api/documents/{doc.id}/notes")
        assert r.status_code == 200 and r.json()["content"] == ""

    def test_delete_document_note(self, client, db):
        doc = _make_doc(db, "Delete Note")
        create = client.put(f"/api/documents/{doc.id}/notes", json={"content": "temp"})
        assert create.status_code == 200

        delete = client.delete(f"/api/documents/{doc.id}/notes")
        assert delete.status_code == 204

        gone = client.get(f"/api/documents/{doc.id}/notes")
        assert gone.status_code == 200 and gone.json()["content"] == "", "deleted: the note is empty again"

    def test_notes_missing_document_returns_404(self, client):
        r = client.put("/api/documents/no-such-doc/notes", json={"content": "x"})
        assert r.status_code == 404


class TestRelatedDocuments:
    def test_direct_helper_returns_envelope_with_items_not_row_list(self, db):
        seed = _make_doc(db, "Seed")
        peer = _make_doc(db, "Peer")
        db.save(KnowledgeEntity(id="ent-shared", canonical_name="Quibdo"))
        db.save(
            KnowledgeClaim(
                id="claim-seed",
                text="Seed mentions Quibdo.",
                source_document_id=seed.id,
                entity_ids=["ent-shared"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="claim-peer",
                text="Peer mentions Quibdo.",
                source_document_id=peer.id,
                entity_ids=["ent-shared"],
            )
        )

        response = asyncio.run(related_documents(seed.id, limit=10, db=db))

        assert response.count == 1
        assert len(response.items) == 1
        assert response.items[0].document_id == peer.id
        assert response.items[0].shared_entities == 1

    def test_route_returns_empty_when_document_has_no_claim_entities(self, client, db):
        doc = _make_doc(db, "Lonely")

        response = client.get(f"/api/documents/{doc.id}/related")

        assert response.status_code == 200
        assert response.json() == {"items": [], "count": 0}

    def test_route_excludes_self_deduplicates_per_entity_and_orders_by_overlap(self, client, db):
        seed = _make_doc(db, "Seed")
        top = _make_doc(db, "Top overlap")
        second = _make_doc(db, "Second overlap")
        outsider = _make_doc(db, "Outsider")

        for entity_id, name in [
            ("ent-a", "Leidy"),
            ("ent-b", "Quibdo"),
            ("ent-c", "Mining"),
        ]:
            db.save(KnowledgeEntity(id=entity_id, canonical_name=name))

        db.save(
            KnowledgeClaim(
                id="seed-1",
                text="Seed mentions Leidy and Quibdo.",
                source_document_id=seed.id,
                entity_ids=["ent-a", "ent-b"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="seed-2",
                text="Seed also mentions Mining.",
                source_document_id=seed.id,
                entity_ids=["ent-c"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="top-1",
                text="Top shares Leidy twice.",
                source_document_id=top.id,
                entity_ids=["ent-a"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="top-2",
                text="Top shares Leidy again.",
                source_document_id=top.id,
                entity_ids=["ent-a"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="top-3",
                text="Top also shares Quibdo.",
                source_document_id=top.id,
                entity_ids=["ent-b"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="second-1",
                text="Second only shares Mining.",
                source_document_id=second.id,
                entity_ids=["ent-c"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="outsider-1",
                text="Outsider mentions an unrelated thing.",
                source_document_id=outsider.id,
                entity_ids=["ent-outsider"],
            )
        )

        response = client.get(f"/api/documents/{seed.id}/related?limit=10")

        assert response.status_code == 200
        payload = response.json()
        assert payload["count"] == 2
        assert [item["document_id"] for item in payload["items"]] == [top.id, second.id]
        assert payload["items"][0]["shared_entities"] == 2
        assert payload["items"][1]["shared_entities"] == 1
        assert seed.id not in {item["document_id"] for item in payload["items"]}
        assert outsider.id not in {item["document_id"] for item in payload["items"]}
        assert set(payload["items"][0]["sample_entity_names"]) == {"Leidy", "Quibdo"}
        assert payload["items"][1]["sample_entity_names"] == ["Mining"]

    def test_direct_helper_ignores_malformed_entity_payloads(self, db):
        seed = _make_doc(db, "Seed")
        peer = _make_doc(db, "Peer")
        db.save(KnowledgeEntity(id="ent-valid", canonical_name="Valid Entity"))
        db.save(
            KnowledgeClaim(
                id="seed-bad-json",
                text="Malformed payload",
                source_document_id=seed.id,
                entity_ids=[],
            )
        )
        db._execute(
            "UPDATE knowledgeclaims SET entity_ids = $raw WHERE id = $id",
            {"raw": '{"unexpected": "shape"}', "id": "seed-bad-json"},
        )
        db.save(
            KnowledgeClaim(
                id="seed-valid",
                text="Valid payload",
                source_document_id=seed.id,
                entity_ids=["ent-valid"],
            )
        )
        db.save(
            KnowledgeClaim(
                id="peer-valid",
                text="Peer shares the valid entity",
                source_document_id=peer.id,
                entity_ids=["ent-valid"],
            )
        )

        response = asyncio.run(related_documents(seed.id, limit=10, db=db))

        assert response.count == 1
        assert [item.document_id for item in response.items] == [peer.id]
        assert response.items[0].sample_entity_names == ["Valid Entity"]

    def test_semantic_leg_surfaces_neighbors_without_any_claims(self, client, db, hashed_text_embedder):
        # #4120: the semantic leg works BEFORE knowledge extraction — no
        # entities, no claims, just embeddings.
        seed = Document(
            name="Cacao Report",
            page_content="Cacao farming along the Atrato river and its harvest cycles.",
            doc_type=DocType.file,
        )
        peer = Document(
            name="Cacao Notes",
            page_content="Notes on cacao harvest and river farming near the Atrato.",
            doc_type=DocType.file,
        )
        outsider = Document(
            name="Printer Manual",
            page_content="Replace the toner cartridge and clear paper jams monthly.",
            doc_type=DocType.file,
        )
        for doc in (seed, peer, outsider):
            db.save(doc)
            db.embed(doc)

        r = client.get(f"/api/documents/{seed.id}/related?limit=10")

        assert r.status_code == 200
        payload = r.json()
        by_id = {item["document_id"]: item for item in payload["items"]}
        assert peer.id in by_id
        peer_row = by_id[peer.id]
        assert peer_row["shared_entities"] == 0
        assert peer_row["similarity"] is not None
        assert 0.0 <= peer_row["similarity"] <= 1.0
        # The on-topic peer must outrank the off-topic outsider when both
        # appear (real cosine scores, not a flat 71% — #4119).
        ids = [item["document_id"] for item in payload["items"]]
        if outsider.id in by_id:
            assert ids.index(peer.id) < ids.index(outsider.id)
        assert seed.id not in by_id

    def test_semantic_and_entity_legs_merge_on_the_same_row(self, client, db, hashed_text_embedder):
        seed = Document(
            name="Mining Ledger",
            page_content="Gold mining accounts for the Condoto operation in 1948.",
            doc_type=DocType.file,
        )
        peer = Document(
            name="Mining Diary",
            page_content="Diary of the Condoto gold mining operation, 1948 season.",
            doc_type=DocType.file,
        )
        for doc in (seed, peer):
            db.save(doc)
            db.embed(doc)
        db.save(KnowledgeEntity(id="ent-condoto", canonical_name="Condoto"))
        for doc, claim_id in ((seed, "claim-ml"), (peer, "claim-md")):
            db.save(
                KnowledgeClaim(
                    id=claim_id,
                    text="Mentions Condoto.",
                    source_document_id=doc.id,
                    entity_ids=["ent-condoto"],
                )
            )

        r = client.get(f"/api/documents/{seed.id}/related?limit=10")

        assert r.status_code == 200
        by_id = {item["document_id"]: item for item in r.json()["items"]}
        assert peer.id in by_id
        assert by_id[peer.id]["shared_entities"] == 1
        assert by_id[peer.id]["similarity"] is not None

# ---------------------------------------------------------------------------
# GET /api/documents/{doc_id}/children
# ---------------------------------------------------------------------------


class TestGetChildren:
    def test_returns_children(self, client, db):
        parent = _make_doc(db, "Parent")
        child1 = _make_doc(db, "Child 1", parent_id=parent.id)
        child2 = _make_doc(db, "Child 2", parent_id=parent.id)
        r = client.get(f"/api/documents/{parent.id}/children")
        assert r.status_code == 200
        ids = [d["id"] for d in r.json()["items"]]
        assert child1.id in ids
        assert child2.id in ids

    def test_default_workflow_subfolder_children_route_resolves(self, client, db):
        """Regression (#11): a default-workflow subfolder node must load its
        children over the HTTP route. The old id scheme embedded the preset's
        `folder_path` verbatim (e.g. "system-default-workflows:/Transcribe"),
        so the raw "/" split the URL path and `GET /{doc_id}/children` 404'd.
        The id must now be a single, slash-free path segment that routes."""
        from fichero_server import db as db_module
        from fichero_server.workflows.default_workflows import seed_default_workflows

        seed_default_workflows(db)

        container = db.get(Document, db_module._DEFAULT_WORKFLOWS_CONTAINER_ID)
        subfolders = {s.name: s for s in db.query(Document, parent_id=container.id)}
        transcribe = subfolders["Transcribe"]

        # No raw "/" in the id — otherwise the route below can't match it.
        assert "/" not in transcribe.id

        response = client.get(f"/api/documents/{transcribe.id}/children")
        assert response.status_code == 200
        children = response.json()["items"]
        assert len(children) > 0
        assert all(c["node_kind"] == "workflow" for c in children)

    def test_returns_filed_entities_as_children(self, client, db):
        parent = Document(name="Parent", doc_type=DocType.folder)
        db.save(parent)
        entity = KnowledgeEntity(
            canonical_name="Eldorado",
            entity_type="location",
            parent_id=parent.id,
        )
        db.save(entity)

        response = client.get(f"/api/documents/{parent.id}/children")

        assert response.status_code == 200
        items = {item["id"]: item for item in response.json()["items"]}
        assert entity.id in items
        assert items[entity.id]["node_kind"] == "entity"
        assert items[entity.id]["name"] == "Eldorado"


class TestWorkspaceLogging:
    def test_normalize_curated_items_logs_bad_entries(self, caplog):
        items = [
            "bad-item",
            {"id": "ok", "target_type": "", "target_id": "doc-1"},
        ]

        with caplog.at_level(logging.WARNING, logger=documents_routes.logger.name):
            normalized = documents_routes._normalize_curated_items(items)

        assert normalized == []
        assert "workspace curated item is not an object: 'bad-item'" in caplog.text
        assert "workspace curated item missing required fields" in caplog.text


class TestFoldedChildren:
    def test_returns_folded_notes_and_milestones_as_children(self, client, db):
        parent = Document(name="Parent", doc_type=DocType.folder)
        db.save(parent)
        note = Note(title="Folder note", body="Node-backed", folder_id=parent.id)
        milestone = Milestone(title="Phase 1", parent_id=parent.id, status="active")
        db.save(note)
        db.save(milestone)

        response = client.get(f"/api/documents/{parent.id}/children")

        assert response.status_code == 200
        items = {item["id"]: item for item in response.json()["items"]}
        assert items[note.id]["node_kind"] == "note"
        assert items[note.id]["prototype_key"] == "note"
        assert items[milestone.id]["node_kind"] == "milestone"
        assert items[milestone.id]["prototype_key"] == "milestone"

    def test_retrieves_folded_note_and_milestone_documents_by_id(self, client, db):
        parent = Document(name="Parent", doc_type=DocType.folder)
        db.save(parent)
        note = Note(title="Retrievable note", body="Body", folder_id=parent.id)
        milestone = Milestone(
            title="Retrievable milestone",
            description="Ship P3",
            parent_id=parent.id,
            status="active",
        )
        db.save(note)
        db.save(milestone)

        note_response = client.get(f"/api/documents/{note.id}")
        assert note_response.status_code == 200
        assert note_response.json()["id"] == note.id
        assert note_response.json()["parent_id"] == parent.id
        assert note_response.json()["node_kind"] == "note"
        assert note_response.json()["prototype_key"] == "note"

        milestone_response = client.get(f"/api/documents/{milestone.id}")
        assert milestone_response.status_code == 200
        assert milestone_response.json()["id"] == milestone.id
        assert milestone_response.json()["parent_id"] == parent.id
        assert milestone_response.json()["node_kind"] == "milestone"
        assert milestone_response.json()["prototype_key"] == "milestone"

    def test_children_reflect_refiled_entity_parent_change(self, client, db):
        first = Document(name="Folder One", doc_type=DocType.folder)
        second = Document(name="Folder Two", doc_type=DocType.folder)
        db.save(first)
        db.save(second)
        entity = KnowledgeEntity(
            canonical_name="Atrato",
            entity_type="location",
            parent_id=first.id,
        )
        db.save(entity)

        before = client.get(f"/api/documents/{first.id}/children")
        assert before.status_code == 200
        assert entity.id in {item["id"] for item in before.json()["items"]}

        entity.parent_id = second.id
        db.save(entity)

        first_children = client.get(f"/api/documents/{first.id}/children")
        second_children = client.get(f"/api/documents/{second.id}/children")
        assert first_children.status_code == 200
        assert second_children.status_code == 200
        assert entity.id not in {item["id"] for item in first_children.json()["items"]}
        moved = {item["id"]: item for item in second_children.json()["items"]}
        assert moved[entity.id]["node_kind"] == "entity"
        assert moved[entity.id]["parent_id"] == second.id

    def test_returns_empty_for_leaf(self, client, db):
        doc = _make_doc(db)
        r = client.get(f"/api/documents/{doc.id}/children")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_missing_parent_returns_404(self, client):
        r = client.get("/api/documents/no-such-parent/children")
        assert r.status_code == 404

    def test_doc_prefixed_id_resolves_same_as_bare(self, client, db):
        """#1345: callers (e.g. the catalogue workflow) sometimes pass a
        ``doc:``-prefixed id. It must normalize to the bare hex id so the
        children lookup returns the same result instead of 404ing."""
        parent = _make_doc(db, "Parent")
        child = _make_doc(db, "Child 1", parent_id=parent.id)

        bare = client.get(f"/api/documents/{parent.id}/children")
        prefixed = client.get(f"/api/documents/doc:{parent.id}/children")

        assert bare.status_code == 200
        assert prefixed.status_code == 200  # not 404
        bare_ids = sorted(d["id"] for d in bare.json()["items"])
        prefixed_ids = sorted(d["id"] for d in prefixed.json()["items"])
        assert bare_ids == prefixed_ids
        assert child.id in prefixed_ids

    def test_doc_prefixed_missing_parent_still_404(self, client):
        """A ``doc:``-prefixed id for a genuinely-absent parent still 404s
        (normalization must not mask real misses)."""
        r = client.get("/api/documents/doc:no-such-parent/children")
        assert r.status_code == 404

    def test_returns_children_when_parent_lookup_is_transiently_missing(
        self, client, db, monkeypatch
    ):
        """#1345: don't 404 if children exist but parent lookup races to None."""
        from fichero_server.db import Database

        parent = _make_doc(db, "Parent")
        child = _make_doc(db, "Child 1", parent_id=parent.id)

        real_get = Database.get

        def flaky_get(self, model, doc_id):
            if model is Document and doc_id == parent.id:
                return None
            return real_get(self, model, doc_id)

        monkeypatch.setattr(Database, "get", flaky_get)

        r = client.get(f"/api/documents/{parent.id}/children")
        assert r.status_code == 200
        ids = [d["id"] for d in r.json()["items"]]
        assert child.id in ids

    def test_excludes_children_that_no_longer_resolve(self, client, db):
        # The resolvability check is IN-MEMORY now (perf 2026-08-19): the
        # listing reads one committed snapshot, so "no longer resolves"
        # means the row itself is soft-deleted — not a second fetch
        # disagreeing with the first.
        from datetime import datetime, timezone

        parent = _make_doc(db, "Parent")
        good_child = _make_doc(db, "Good Child", parent_id=parent.id)
        stale_child = _make_doc(db, "Stale Child", parent_id=parent.id)
        stale_child.deleted_at = datetime.now(timezone.utc)
        db.save(stale_child)

        r = client.get(f"/api/documents/{parent.id}/children")

        assert r.status_code == 200
        ids = [d["id"] for d in r.json()["items"]]
        assert good_child.id in ids
        assert stale_child.id not in ids

    def test_parent_browse_batches_child_resolution(self, client, db, monkeypatch):
        from fichero_server.db import Database

        parent = _make_doc(db, "Parent")
        first = _make_ordered_doc(db, "First", sort_order=0, parent_id=parent.id)
        second = _make_ordered_doc(db, "Second", sort_order=1, parent_id=parent.id)
        third = _make_ordered_doc(db, "Third", sort_order=2, parent_id=parent.id)
        child_ids = {first.id, second.id, third.id}

        real_get = Database.get
        real_query_in = Database.query_in
        child_gets: list[str] = []
        query_in_calls: list[tuple[str, tuple[str, ...]]] = []

        def counting_get(self, model, doc_id):
            if model is Document and doc_id in child_ids:
                child_gets.append(doc_id)
            return real_get(self, model, doc_id)

        def counting_query_in(self, model, column, values):
            if model is Document and column == "id":
                query_in_calls.append((column, tuple(values)))
            return real_query_in(self, model, column, values)

        monkeypatch.setattr(Database, "get", counting_get)
        monkeypatch.setattr(Database, "query_in", counting_query_in)

        r = client.get(f"/api/documents?parent_id={parent.id}")

        assert r.status_code == 200
        assert [item["name"] for item in r.json()["items"]] == [
            "First",
            "Second",
            "Third",
        ]
        assert child_gets == []
        # ZERO re-fetches (perf 2026-08-19): the resolvability check runs on
        # the rows already in memory — a regression to per-child (or even
        # one batched) re-read shows up here.
        assert query_in_calls == []


# ---------------------------------------------------------------------------
# Ordering: list + children honour sort_order (#572)
# ---------------------------------------------------------------------------


def _make_ordered_doc(db, name, sort_order, parent_id=None):
    doc = Document(
        name=name, parent_id=parent_id, doc_type=DocType.file, sort_order=sort_order
    )
    db.save(doc)
    return doc


class TestSortOrder:
    """After a reorder persists sort_order, list endpoints must return rows in
    sort_order ASC, name ASC order so the client doesn't have to re-sort and the
    drag-drop position survives refresh (#572)."""

    def test_children_ordered_by_sort_order(self, client, db):
        parent = _make_doc(db, "Parent")
        # Inserted out of order; sort_order should drive the result order.
        _make_ordered_doc(db, "Zebra", sort_order=0, parent_id=parent.id)
        _make_ordered_doc(db, "Apple", sort_order=1, parent_id=parent.id)
        _make_ordered_doc(db, "Mango", sort_order=2, parent_id=parent.id)
        r = client.get(f"/api/documents/{parent.id}/children")
        assert r.status_code == 200
        names = [d["name"] for d in r.json()["items"]]
        assert names == ["Zebra", "Apple", "Mango"]

    def test_children_tie_breaks_by_name(self, client, db):
        parent = _make_doc(db, "Parent")
        # Reorder-unaware siblings all tie at sort_order 0 → fall back to name.
        _make_ordered_doc(db, "Charlie", sort_order=0, parent_id=parent.id)
        _make_ordered_doc(db, "Alpha", sort_order=0, parent_id=parent.id)
        _make_ordered_doc(db, "Bravo", sort_order=0, parent_id=parent.id)
        r = client.get(f"/api/documents/{parent.id}/children")
        names = [d["name"] for d in r.json()["items"]]
        assert names == ["Alpha", "Bravo", "Charlie"]

    def test_list_documents_ordered_by_sort_order(self, client, db):
        parent = _make_doc(db, "Parent")
        _make_ordered_doc(db, "Third", sort_order=2, parent_id=parent.id)
        _make_ordered_doc(db, "First", sort_order=0, parent_id=parent.id)
        _make_ordered_doc(db, "Second", sort_order=1, parent_id=parent.id)
        r = client.get(f"/api/documents?parent_id={parent.id}")
        names = [d["name"] for d in r.json()["items"]]
        assert names == ["First", "Second", "Third"]

    def test_reorder_then_children_reflects_new_order(self, client, db):
        parent = _make_doc(db, "Parent")
        a = _make_ordered_doc(db, "A", sort_order=0, parent_id=parent.id)
        b = _make_ordered_doc(db, "B", sort_order=1, parent_id=parent.id)
        c = _make_ordered_doc(db, "C", sort_order=2, parent_id=parent.id)
        # Move C to the front.
        resp = client.post("/api/documents/reorder", json=[c.id, a.id, b.id])
        assert resp.status_code == 200
        r = client.get(f"/api/documents/{parent.id}/children")
        names = [d["name"] for d in r.json()["items"]]
        assert names == ["C", "A", "B"]


# ---------------------------------------------------------------------------
# GET /api/documents/{doc_id}/ancestors
# ---------------------------------------------------------------------------


class TestGetAncestors:
    def test_returns_ancestor_chain(self, client, db):
        grandparent = _make_doc(db, "Grandparent")
        parent = _make_doc(db, "Parent", parent_id=grandparent.id)
        child = _make_doc(db, "Child", parent_id=parent.id)
        r = client.get(f"/api/documents/{child.id}/ancestors")
        assert r.status_code == 200
        ids = [d["id"] for d in r.json()["items"]]
        assert parent.id in ids
        assert grandparent.id in ids

    def test_root_has_no_ancestors(self, client, db):
        doc = _make_doc(db)
        r = client.get(f"/api/documents/{doc.id}/ancestors")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_missing_returns_404(self, client):
        r = client.get("/api/documents/no-such-id/ancestors")
        assert r.status_code == 404


# ---------------------------------------------------------------------------
# POST /api/documents
# ---------------------------------------------------------------------------


class TestCreateDocument:
    def test_create_document(self, client):
        r = client.post("/api/documents", json={"name": "New Doc"})
        assert r.status_code == 201
        data = r.json()
        assert data["name"] == "New Doc"
        assert "id" in data

    def test_create_with_parent(self, client, db):
        parent = _make_doc(db, "Parent")
        r = client.post("/api/documents", json={"name": "Child", "parent_id": parent.id})
        assert r.status_code == 201
        assert r.json()["parent_id"] == parent.id

    def test_create_with_missing_parent_returns_400(self, client):
        r = client.post("/api/documents", json={"name": "Doc", "parent_id": "no-such-parent"})
        assert r.status_code == 400

    def test_create_route_offloads_sync_write_impl_to_thread(
        self, db, monkeypatch
    ):
        request = documents_routes.DocumentCreate(name="Threaded Doc")
        doc = Document(id="threaded-doc", name="Threaded Doc", doc_type=DocType.file)
        to_thread = AsyncMock(
            return_value=ActionResult(
                ok=True,
                result=doc.model_dump(mode="json"),
                audit_id="audit-1",
                changed_domains=["document"],
            )
        )

        monkeypatch.setattr(documents_routes.asyncio, "to_thread", to_thread)

        result = asyncio.run(
            documents_routes.create_document(
                doc=request,
                db=db,
                ctx=_ctx(),
            )
        )

        to_thread.assert_awaited_once()
        assert to_thread.await_args.args == (
            documents_routes.registry.invoke,
            db,
            "document.create",
            request.model_dump(mode="json"),
            _ctx(),
        )
        assert result.id == doc.id

    def test_slow_create_write_does_not_starve_event_loop(self, db, monkeypatch):
        request = documents_routes.DocumentCreate(name="Slow Doc")
        doc = Document(id="slow-doc", name="Slow Doc", doc_type=DocType.file)
        
        def slow_invoke(_db, _action_name, _params, _ctx):
            time.sleep(0.05)
            return ActionResult(
                ok=True,
                result=doc.model_dump(mode="json"),
                audit_id="audit-2",
                changed_domains=["document"],
            )

        monkeypatch.setattr(
            documents_routes.registry, "invoke", slow_invoke
        )

        async def run_with_probe():
            write_task = asyncio.create_task(
                documents_routes.create_document(
                    doc=request,
                    db=db,
                    ctx=_ctx(),
                )
            )
            started_at = time.perf_counter()
            await asyncio.sleep(0.01)
            probe_elapsed = time.perf_counter() - started_at
            result = await write_task
            return probe_elapsed, result

        probe_elapsed, result = asyncio.run(run_with_probe())

        assert probe_elapsed < 0.04
        assert result.id == doc.id

    @pytest.mark.parametrize(
        ("route", "action_name", "args", "thread_result"),
        [
            (
                documents_routes.update_document,
                "document.update",
                ("doc-1", documents_routes.DocumentUpdate(page_content="updated")),
                ActionResult(
                    ok=True,
                    result=Document(
                        id="doc-1", name="Doc", page_content="updated"
                    ).model_dump(mode="json"),
                    audit_id="audit-update",
                    changed_domains=["document"],
                ),
            ),
            (
                documents_routes.move_document,
                "document.move",
                ("doc-1", "parent-1"),
                ActionResult(
                    ok=True,
                    result=Document(
                        id="doc-1", name="Doc", parent_id="parent-1"
                    ).model_dump(mode="json"),
                    audit_id="audit-move",
                    changed_domains=["document"],
                ),
            ),
            (
                documents_routes.delete_document,
                "document.delete",
                ("doc-1",),
                ActionResult(
                    ok=True,
                    result={"deleted_document_ids": ["doc-1"]},
                    audit_id="audit-delete",
                    changed_domains=["document"],
                ),
            ),
        ],
    )
    def test_write_routes_offload_sync_db_work_to_thread(
        self, db, monkeypatch, route, action_name, args, thread_result
    ):
        to_thread = AsyncMock(return_value=thread_result)

        monkeypatch.setattr(documents_routes.asyncio, "to_thread", to_thread)

        if route is documents_routes.update_document:
            kwargs = {"db": db, "ctx": _ctx()}
            call_args = args
            expected_thread_args = (
                documents_routes.registry.invoke,
                db,
                action_name,
                {
                    "doc_id": args[0],
                    "update": args[1].model_dump(mode="json", exclude_unset=True),
                },
                _ctx(),
            )
        elif route is documents_routes.move_document:
            kwargs = {"db": db, "ctx": _ctx()}
            call_args = (args[0],)
            kwargs["parent_id"] = args[1]
            expected_thread_args = (
                documents_routes.registry.invoke,
                db,
                action_name,
                {"doc_id": args[0], "parent_id": args[1]},
                _ctx(),
            )
        elif route is documents_routes.delete_document:
            kwargs = {"db": db, "ctx": _ctx()}
            call_args = (args[0],)
            expected_thread_args = (
                documents_routes.registry.invoke,
                db,
                action_name,
                {"doc_id": args[0]},
                _ctx(),
            )

        asyncio.run(route(*call_args, **kwargs))

        to_thread.assert_awaited_once()
        assert to_thread.await_args.args == expected_thread_args
        assert to_thread.await_args.kwargs == {}


# ---------------------------------------------------------------------------
# POST /api/documents/import
# ---------------------------------------------------------------------------


class TestImportDocument:
    """Regression: #1104 — original filename must survive multipart upload.

    Before the fix, ``save_uploaded_file`` wrote the body to a tempfile
    named ``fichero_upload_<random><ext>`` and ``ingest_file`` set
    ``Document.name = path.name``, so every imported doc displayed as
    ``fichero_upload_*`` instead of the user's filename.
    """

    def test_import_preserves_original_filename(self, client):
        original = "analysis-mining-terms.md"
        body = b"# Analysis\n\nMining terms used in the corpus.\n"
        r = client.post(
            "/api/documents/import",
            files={"file": (original, body, "text/markdown")},
        )
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["name"] == original, (
            f"Document.name = {data['name']!r}, expected {original!r} "
            "(import endpoint must use multipart filename, not temp path)"
        )
        assert not data["name"].startswith("fichero_upload_")

    def test_import_offloads_sync_ingest_work_to_thread(
        self, db, tmp_path, monkeypatch
    ):
        class FakeRequest:
            headers = {"content-length": "12"}

        class FakeUpload:
            filename = "analysis-mining-terms.md"

        temp_path = tmp_path / "fichero_upload_tmp.md"
        temp_path.write_text("# Analysis\n", encoding="utf-8")
        action_result = ActionResult(
            ok=True,
            result=Document(
                id="imported-doc",
                name="analysis-mining-terms.md",
                doc_type=DocType.file,
            ).model_dump(mode="json"),
            audit_id="audit-import",
            changed_domains=["document"],
        )
        to_thread = AsyncMock(return_value=action_result)

        async def fake_save_uploaded_file(file, *, content_length=None):
            assert file.filename == "analysis-mining-terms.md"
            assert content_length == "12"
            return temp_path

        monkeypatch.setattr(storage_module, "save_uploaded_file", fake_save_uploaded_file)
        monkeypatch.setattr(documents_routes.asyncio, "to_thread", to_thread)
        result = asyncio.run(
            documents_routes.import_file(
                request=FakeRequest(),
                file=FakeUpload(),
                parent_id="parent-1",
                db=db,
                ctx=_ctx(),
            )
        )

        to_thread.assert_awaited_once()
        assert to_thread.await_args.args == (
            documents_routes.registry.invoke,
            db,
            "import.upload_file",
            {
                "path": str(temp_path),
                "original_filename": "analysis-mining-terms.md",
                "parent_id": "parent-1",
            },
            _ctx(),
        )
        assert to_thread.await_args.kwargs == {}
        assert result.id == "imported-doc"
        assert not temp_path.exists()

    def test_import_rejects_empty_upload_with_422(self, client):
        """A zero-byte upload is a failed read at the source (the 2026-08-23
        "Document" node: a drag provider promised data, wrote nothing, and the
        import minted a permanent hollow document). Refuse, never ingest."""
        r = client.post(
            "/api/documents/import",
            files={"file": ("Document", b"", "application/octet-stream")},
        )

        assert r.status_code == 422, r.text
        assert "Empty upload refused" in r.json()["detail"]
        assert client.get("/api/documents").json()["items"] == []

    def test_import_rejects_oversized_upload_with_413(self, client, db, monkeypatch):
        monkeypatch.setattr(storage_module.settings, "max_upload_bytes", 128)

        r = client.post(
            "/api/documents/import",
            files={"file": ("too-large.bin", b"x" * 512, "application/octet-stream")},
        )

        assert r.status_code == 413, r.text
        assert "maximum allowed size" in r.json()["detail"]
        assert client.get("/api/documents").json()["items"] == []

    # NOTE: the streaming-internals unit test (exact read_calls, asyncio.run on a
    # mock upload) was order-flaky under full-suite ordering — the UploadTooLargeError
    # escaped pytest.raises due to event-loop pollution from neighbouring async tests.
    # The cap is covered end-to-end by test_import_rejects_oversized_upload_with_413
    # (route-level, deterministic). Follow-up #2186 to re-add a robust async-isolated
    # streaming unit test.


# ---------------------------------------------------------------------------
# PUT /api/documents/{doc_id}
# ---------------------------------------------------------------------------


class TestUpdateDocument:
    def test_update_name(self, client, db):
        doc = _make_doc(db, "Old Name")
        r = client.put(f"/api/documents/{doc.id}", json={"name": "New Name"})
        assert r.status_code == 200
        assert r.json()["name"] == "New Name"

    def test_update_missing_returns_404(self, client):
        r = client.put("/api/documents/no-such-id", json={"name": "X"})
        assert r.status_code == 404

    def test_update_read_flag_star_state(self, client, db):
        doc = _make_doc(db, "Mail style states")
        r = client.put(
            f"/api/documents/{doc.id}",
            json={"is_read": True, "is_flagged": True, "is_starred": True},
        )
        assert r.status_code == 200
        payload = r.json()
        assert payload["is_read"] is True
        assert payload["is_flagged"] is True
        assert payload["is_starred"] is True

        r2 = client.get(f"/api/documents/{doc.id}")
        assert r2.status_code == 200
        payload2 = r2.json()
        assert payload2["is_read"] is True
        assert payload2["is_flagged"] is True
        assert payload2["is_starred"] is True

    def test_update_can_clear_read_flag_state(self, client, db):
        doc = _make_doc(db, "Unread toggle")
        client.put(
            f"/api/documents/{doc.id}",
            json={"is_read": True, "is_flagged": True, "is_starred": True},
        )
        r = client.put(
            f"/api/documents/{doc.id}",
            json={"is_read": False, "is_flagged": False, "is_starred": False},
        )
        assert r.status_code == 200
        payload = r.json()
        assert payload["is_read"] is False
        assert payload["is_flagged"] is False
        assert payload["is_starred"] is False

    def test_update_ignores_parent_id_even_when_client_sends_it(self, client, db):
        parent = _make_doc(db, "Parent")
        sibling_parent = _make_doc(db, "Sibling Parent")
        child = _make_doc(db, "Child", parent_id=parent.id)

        r = client.put(
            f"/api/documents/{child.id}",
            json={"name": "Renamed Child", "parent_id": sibling_parent.id},
        )

        assert r.status_code == 200
        payload = r.json()
        assert payload["name"] == "Renamed Child"
        assert payload["parent_id"] == parent.id
        assert db.get(Document, child.id).parent_id == parent.id

    def test_update_page_content_merges_metadata_and_marks_user_edit(self, client, db, monkeypatch):
        doc = Document(
            name="Transcript",
            doc_type=DocType.file,
            metadata={"existing": "keep"},
            page_content="before",
        )
        db.save(doc)
        embed_calls: list[str] = []
        monkeypatch.setattr(type(db), "embed", lambda self, saved_doc: embed_calls.append(saved_doc.id) or EmbedOutcome(embedded=True, document_id=saved_doc.id))

        r = client.put(
            f"/api/documents/{doc.id}",
            json={"page_content": "after", "metadata": {"source": "manual"}},
        )

        assert r.status_code == 200
        payload = r.json()
        assert payload["page_content"] == "after"
        assert payload["metadata"]["existing"] == "keep"
        assert payload["metadata"]["source"] == "manual"
        assert payload["metadata"]["page_content_user_edited_at"]
        assert embed_calls == [], "the re-embed is a queued job now (#5360), not inline"

    def test_update_position_round_trips(self, client):
        create = client.post("/api/documents", json={"name": "Positioned Node"})
        assert create.status_code == 201
        doc_id = create.json()["id"]
        assert create.json().get("position_x") is None
        assert create.json().get("position_y") is None
        assert create.json().get("position_z") is None
        assert create.json().get("rotation_z") is None
        assert create.json().get("scale") is None
        assert create.json().get("z_index") == 0

        update = client.put(
            f"/api/documents/{doc_id}",
            json={
                "position_x": 120.5,
                "position_y": 240.0,
                "position_z": 1.0,
                "rotation_z": 45.0,
                "scale": 1.25,
                "z_index": 3,
            },
        )
        assert update.status_code == 200
        payload = update.json()
        assert payload["position_x"] == 120.5
        assert payload["position_y"] == 240.0
        assert payload["position_z"] == 1.0
        assert payload["rotation_z"] == 45.0
        assert payload["scale"] == 1.25
        assert payload["z_index"] == 3

        single = client.get(f"/api/documents/{doc_id}")
        assert single.status_code == 200
        assert single.json()["position_x"] == 120.5
        assert single.json()["position_y"] == 240.0
        assert single.json()["position_z"] == 1.0
        assert single.json()["rotation_z"] == 45.0
        assert single.json()["scale"] == 1.25
        assert single.json()["z_index"] == 3

        list_resp = client.get("/api/documents")
        assert list_resp.status_code == 200
        item = next(i for i in list_resp.json()["items"] if i["id"] == doc_id)
        assert item["position_x"] == 120.5
        assert item["position_y"] == 240.0
        assert item["position_z"] == 1.0
        assert item["rotation_z"] == 45.0
        assert item["scale"] == 1.25
        assert item["z_index"] == 3


class TestBulkCreateDocuments:
    def test_bulk_create_preserves_order_and_parents(self, client, db):
        """#1848 pattern for the import page phase: N documents, one audited
        action, ids returned in request order, parents honoured."""
        folder = Document(name="Diary", doc_type=DocType.folder)
        db.save(folder)

        r = client.post(
            "/api/documents/bulk",
            json={
                "documents": [
                    {"name": f"page_{i:03d}", "parent_id": folder.id, "doc_type": "page"}
                    for i in range(1, 6)
                ]
            },
        )

        assert r.status_code == 201
        ids = r.json()["document_ids"]
        assert len(ids) == 5
        for i, doc_id in enumerate(ids, start=1):
            doc = db.get(Document, doc_id)
            assert doc is not None
            assert doc.name == f"page_{i:03d}"
            assert doc.parent_id == folder.id

    def test_bulk_create_unknown_parent_fails_loudly(self, client, db):
        r = client.post(
            "/api/documents/bulk",
            json={"documents": [{"name": "orphan", "parent_id": "no-such-parent"}]},
        )
        assert r.status_code == 400


class TestBatchExcludeDocuments:
    def test_batch_exclude_updates_documents_and_logs_mutation(self, client, db):
        doc_a = _make_doc(db, "Doc A")
        doc_b = _make_doc(db, "Doc B")

        r = client.patch(
            "/api/documents/batch-exclude",
            json={
                "document_ids": [doc_a.id, doc_b.id],
                "excluded": True,
                "reason": "curation",
            },
        )

        assert r.status_code == 200
        payload = r.json()
        assert payload["updated"] == 2
        assert set(payload["document_ids"]) == {doc_a.id, doc_b.id}

        refreshed_a = db.get(Document, doc_a.id)
        refreshed_b = db.get(Document, doc_b.id)
        assert refreshed_a is not None and refreshed_a.exclude_from_processing is True
        assert refreshed_b is not None and refreshed_b.exclude_from_processing is True

        # #4864: one trail -- the action's ActionAudit, no MutationLog row.
        assert not [
            m for m in db.query(MutationLog) if m.entity_id in {doc_a.id, doc_b.id}
        ]

    def test_batch_exclude_deduplicates_and_skips_blank_ids(self, client, db):
        doc = _make_doc(db, "Doc A")

        r = client.patch(
            "/api/documents/batch-exclude",
            json={
                "document_ids": ["", "  ", doc.id, doc.id],
                "excluded": True,
                "reason": "curation",
            },
        )

        assert r.status_code == 200
        payload = r.json()
        assert payload["updated"] == 1
        assert payload["document_ids"] == [doc.id]
        assert db.get(Document, doc.id).exclude_from_processing is True

    def test_batch_exclude_search_scope_sets_only_the_search_flag(self, client, db):
        """#4580: scope=search toggles exclude_from_search and leaves
        exclude_from_processing alone — two independent curation flags."""
        doc = _make_doc(db, "Cover page")

        r = client.patch(
            "/api/documents/batch-exclude",
            json={
                "document_ids": [doc.id],
                "excluded": True,
                "scope": "search",
                "reason": "front matter",
            },
        )

        assert r.status_code == 200
        refreshed = db.get(Document, doc.id)
        assert refreshed.exclude_from_search is True
        assert refreshed.exclude_from_processing is False

    def test_search_excluded_document_never_returns_and_never_embeds(self, client, db):
        """#4580 end to end at the db layer: the one active-document gate all
        search legs share refuses an excluded doc, and embed() spends nothing
        on it."""
        doc = _make_doc(db, "Front matter")
        doc.page_content = "Counting-House Calendar for 1923"
        doc.exclude_from_search = True
        db.save(doc)

        assert db._is_active_document_id(doc.id) is False
        assert db.embed(doc).embedded is False
        assert db.last_embed_outcome.reason == "excluded_from_search"

        # And the flag is honest curation: flipping it back re-admits the doc.
        doc.exclude_from_search = False
        db.save(doc)
        assert db._is_active_document_id(doc.id) is True

    def test_batch_exclude_missing_document_returns_404(self, client):
        r = client.patch(
            "/api/documents/batch-exclude",
            json={
                "document_ids": ["missing-doc"],
                "excluded": True,
                "reason": "curation",
            },
        )

        assert r.status_code == 404
        assert r.json()["detail"] == "Document not found: missing-doc"


# ---------------------------------------------------------------------------
# DELETE /api/documents/{doc_id}
# ---------------------------------------------------------------------------


class TestDeleteDocument:
    def test_delete_soft_deletes_document(self, client, db):
        doc = _make_doc(db)
        r = client.delete(f"/api/documents/{doc.id}")
        assert r.status_code == 204
        persisted = db.get(Document, doc.id)
        assert persisted is not None
        assert persisted.deleted_at is not None
        assert persisted.deleted_by == "owner"
        r2 = client.get(f"/api/documents/{doc.id}")
        assert r2.status_code == 404

    def test_a_root_folder_named_inbox_is_ordinary_content(self, client, db):
        """No system-folder guard on "Inbox" any more (ruling 2026-08-31).

        `_reject_if_root_inbox` 403'd delete/move/rename of a root folder named
        "Inbox". That guard existed to protect a folder the APP created. Nothing
        creates one now, so such a folder is something the USER made — and
        refusing to let them rename or delete their own folder is a bug.
        """
        inbox = Document(name="Inbox", parent_id=None, doc_type=DocType.folder)
        db.save(inbox)

        renamed = client.put(f"/api/documents/{inbox.id}", json={"name": "Later"})
        assert renamed.status_code == 200, renamed.text
        assert renamed.json()["name"] == "Later"

        back = client.put(f"/api/documents/{inbox.id}", json={"name": "Inbox"})
        assert back.status_code == 200, back.text

        # ...and MOVE, the third verb the guard refused.
        home = _make_doc(db, "Home")
        moved = client.put(f"/api/documents/{inbox.id}/move?parent_id={home.id}")
        assert moved.status_code == 200, moved.text
        assert db.get(Document, inbox.id).parent_id == home.id
        back_to_root = client.put(f"/api/documents/{inbox.id}/move")
        assert back_to_root.status_code == 200, back_to_root.text

        # Delete is SOFT, exactly like any other folder — the row survives for
        # Trash / restore, it is not purged out from under the user.
        assert client.delete(f"/api/documents/{inbox.id}").status_code == 204
        persisted = db.get(Document, inbox.id)
        assert persisted is not None, "delete must stay soft and undoable"
        assert persisted.deleted_at is not None
        assert persisted.deleted_by == "owner"

    def test_delete_missing_returns_404(self, client):
        r = client.delete("/api/documents/no-such-id")
        assert r.status_code == 404

    def test_delete_soft_deletes_children(self, client, db):
        parent = _make_doc(db, "Parent")
        child = _make_doc(db, "Child", parent_id=parent.id)
        client.delete(f"/api/documents/{parent.id}")
        assert db.get(Document, parent.id).deleted_at is not None
        assert db.get(Document, child.id).deleted_at is not None
        r = client.get(f"/api/documents/{child.id}")
        assert r.status_code == 404

    def test_delete_preserves_kg_rows_for_restore(self, client, db):
        """Soft-delete hides the document without destroying its KG rows."""
        from fichero_server.models.knowledge import (
            KnowledgeClaim,
            KnowledgeEntity,
        )

        doc = _make_doc(db, "Source Doc")
        entity = KnowledgeEntity(canonical_name="Eldorado")
        db.save(entity)
        claim = KnowledgeClaim(
            text="Eldorado is a mine.",
            source_document_id=doc.id,
            entity_ids=[entity.id],
        )
        db.save(claim)

        r = client.delete(f"/api/documents/{doc.id}")
        assert r.status_code == 204

        assert db.get(KnowledgeClaim, claim.id) is not None
        assert db.get(KnowledgeEntity, entity.id) is not None


class TestRestoreAndPurgeDocument:
    def test_restore_clears_deleted_flags(self, client, db):
        doc = _make_doc(db, "Restore Me")
        assert client.delete(f"/api/documents/{doc.id}").status_code == 204

        restore = client.post(f"/api/documents/{doc.id}/restore")
        assert restore.status_code == 200
        assert restore.json()["restored_document_ids"] == [doc.id]

        refreshed = db.get(Document, doc.id)
        assert refreshed is not None
        assert refreshed.deleted_at is None
        assert refreshed.deleted_by is None
        assert client.get(f"/api/documents/{doc.id}").status_code == 200

    # Known failure (manager's OK, 2026-10-19): 503 'no snapshot could be taken', since CHECKPOINT meets an open write
    # transaction; pre-existing on 1aae82b45. #5858, bugs lane.
    @pytest.mark.xfail(reason="#5858: purge's snapshot CHECKPOINT meets an open write transaction (503)", strict=False)
    def test_purge_hard_deletes_document_and_kg_rows(self, client, db):
        from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity, MutationLog

        doc = _make_doc(db, "Source Doc")
        entity = KnowledgeEntity(canonical_name="Eldorado")
        db.save(entity)
        claim = KnowledgeClaim(
            text="Eldorado is a mine.",
            source_document_id=doc.id,
            entity_ids=[entity.id],
        )
        db.save(claim)
        assert client.delete(f"/api/documents/{doc.id}").status_code == 204

        purge = client.delete(f"/api/documents/{doc.id}/purge")
        assert purge.status_code == 204

        assert db.get(Document, doc.id) is None
        assert db.get(KnowledgeClaim, claim.id) is None
        assert db.get(KnowledgeEntity, entity.id) is None
        logs = {(m.entity_type, m.entity_id): m for m in db.query(MutationLog)}
        assert logs[("KnowledgeClaim", claim.id)].operation.value == "delete"
        assert logs[("KnowledgeEntity", entity.id)].operation.value == "delete"

    def test_purge_writes_an_audit_row_naming_the_actor(self, client, db):
        """Purge is the one IRREVERSIBLE write, and it was the one with no
        audit row (#4488).

        Its four siblings — move, duplicate, delete, restore — all go through
        `registry.invoke`. Purge called its impl directly and hand-rolled an
        emit, so the write surface was audited in INVERSE proportion to
        consequence: delete is soft and has a tested undo path, purge
        permanently destroys a subtree. For an archive, "who destroyed this and
        when" is precisely what an audit log is for.

        Asserts the RECORD EXISTS, not that the call succeeded. A 204 proves
        nothing about attribution, and without this assertion the wiring
        regresses silently — which is the whole shape of #4487.
        """
        from fichero_server.models import ActionAudit

        doc = _make_doc(db, "Doomed Doc")
        before = {a.id for a in db.query(ActionAudit)}

        assert client.delete(f"/api/documents/{doc.id}/purge").status_code == 204

        new_rows = [a for a in db.query(ActionAudit) if a.id not in before]
        purges = [a for a in new_rows if a.action_name == "document.purge"]
        assert purges, (
            "purging a document wrote NO document.purge audit row — the "
            "irreversible operation is unattributable"
        )
        audit = purges[0]
        assert doc.id in (audit.target_ids or []), (
            f"the audit row does not name the purged document: {audit.target_ids}"
        )
        assert audit.actor, "the audit row records no actor at all"

    def test_purge_emits_once_not_twice(self, client, db):
        """The hand-rolled emit was DELETED, not left beside the audited one.

        Two emit paths for one operation is the defect class this codebase
        keeps hitting — and a duplicate `document.deleted` would make a client
        remove the same rows twice.
        """
        import fichero_server.api.routes.document.documents as documents_module

        doc = _make_doc(db, "Once Only")
        emits: list[str] = []
        original = documents_module._emit_document_change_ctx

        def _record(ctx, *, event_type, document_ids, **kw):
            emits.append(event_type)
            return original(ctx, event_type=event_type, document_ids=document_ids, **kw)

        documents_module._emit_document_change_ctx = _record
        try:
            assert client.delete(f"/api/documents/{doc.id}/purge").status_code == 204
        finally:
            documents_module._emit_document_change_ctx = original

        assert emits == [], (
            "the route still hand-rolls an emit beside the action's own "
            f"ChangeSpec: {emits}"
        )

    def test_trash_lists_deleted_without_normal_list_leak(self, client, db):
        doc = _make_doc(db, "Trash Entry")
        assert client.delete(f"/api/documents/{doc.id}").status_code == 204

        normal = client.get("/api/documents")
        assert normal.status_code == 200
        assert all(item["id"] != doc.id for item in normal.json()["items"])

        trash = client.get("/api/documents/trash")
        assert trash.status_code == 200
        assert any(item["id"] == doc.id for item in trash.json()["items"])


# ---------------------------------------------------------------------------
# GET /api/documents/{id}/parent
# ---------------------------------------------------------------------------


class TestGetDocumentParent:
    def test_get_parent_of_child_document(self, client, db):
        """Test getting the parent of a child document."""
        parent = _make_doc(db, "Parent Doc")
        child = _make_doc(db, "Child Doc", parent_id=parent.id)
        
        r = client.get(f"/api/documents/{child.id}/parent")
        assert r.status_code == 200
        result = r.json()
        assert result["id"] == parent.id
        assert result["name"] == "Parent Doc"
    
    def test_get_parent_of_root_document_returns_404(self, client, db):
        """Test getting parent of root document returns 404."""
        root = _make_doc(db, "Root Doc")
        
        r = client.get(f"/api/documents/{root.id}/parent")
        assert r.status_code == 404
    
    def test_get_parent_of_missing_document_returns_404(self, client, db):
        """Test getting parent of missing document returns 404."""
        r = client.get("/api/documents/missing-id/parent")
        assert r.status_code == 404
    
    def test_get_parent_when_parent_is_missing_returns_404(self, client, db):
        """Test getting parent when parent document is missing returns 404."""
        child = _make_doc(db, "Child Doc", parent_id="missing-parent-id")

        r = client.get(f"/api/documents/{child.id}/parent")
        assert r.status_code == 404


class TestDocumentPrototypes:
    def test_research_folder_prototype_is_labelled_research_folder(self, client):
        response = client.get("/api/classifications?dimension=document_prototype")

        assert response.status_code == 200
        labels = {row["key"]: row["label"] for row in response.json()["items"]}
        assert labels["research_workspace"] == "Research Folder"

    @pytest.mark.parametrize(
        "prototype_key",
        ["letter", "book", "folder", "room", "research_workspace"],
    )
    def test_assigns_builtin_prototype_keys(self, client, db, prototype_key):
        doc = _make_doc(db, f"{prototype_key} target")

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": prototype_key},
        )

        assert response.status_code == 200
        assert response.json()["updated_count"] == 1
        assert db.get(Document, doc.id).prototype_key == prototype_key

    def test_null_prototype_key_clears_the_assignment(self, client, db):
        # The inspector's "None" choice must reach the database — before
        # 2026-08-14 the client silently skipped the call and the server
        # could not have expressed it anyway (prototype_key was non-nullable).
        doc = _make_doc(db, "Was a letter")
        assert (
            client.put(
                f"/api/documents/{doc.id}/prototype",
                json={"prototype_key": "letter"},
            ).status_code
            == 200
        )

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": None},
        )

        assert response.status_code == 200
        assert response.json()["updated_count"] == 1
        assert response.json()["prototype_key"] is None
        assert db.get(Document, doc.id).prototype_key is None

    def test_unknown_prototype_key_still_404s(self, client, db):
        # Nullability must not have loosened the guard for real keys.
        doc = _make_doc(db, "Guarded")
        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "no_such_prototype"},
        )
        assert response.status_code == 404

    def test_assigns_builtin_prototype_against_fresh_db_fixture(self, client, db):
        doc = _make_doc(db, "Fresh Fixture Letter")

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "letter"},
        )

        assert response.status_code == 200
        assert db.get(Document, doc.id).prototype_key == "letter"

    def test_assigns_prototype_to_single_document(self, client, db):
        doc = _make_doc(db, "Letter A")
        r = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "letter"},
        )
        assert r.status_code == 200
        payload = r.json()
        assert payload["updated_count"] == 1
        refreshed = db.get(Document, doc.id)
        assert refreshed.prototype_key == "letter"

    def test_assigns_user_defined_prototype_and_resolves_inherited_attrs(self, client, db):
        db.save(
            ClassificationValue(
                dimension=ClassificationDimension.document_prototype,
                key="custom_parent",
                label="Custom Parent",
                attributes={"container_kind": "folder", "accent": "blue"},
            )
        )
        db.save(
            ClassificationValue(
                dimension=ClassificationDimension.document_prototype,
                key="custom_child",
                label="Custom Child",
                parent_key="custom_parent",
                attributes={"accent": "gold", "chat_enabled": True},
            )
        )
        doc = _make_doc(db, "Custom Proto")

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "custom_child"},
        )

        assert response.status_code == 200
        refreshed = db.get(Document, doc.id)
        assert refreshed.prototype_key == "custom_child"
        assert resolve_prototype_attributes(db, refreshed.prototype_key) == {
            "container_kind": "folder",
            "accent": "gold",
            "chat_enabled": True,
        }

    def test_assign_unknown_prototype_returns_404(self, client, db):
        doc = _make_doc(db, "Unknown Proto")

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "not-a-real-prototype"},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Unknown prototype key: not-a-real-prototype"
        assert db.get(Document, doc.id).prototype_key is None

    def test_reassignment_overrides_existing_prototype(self, client, db):
        doc = _make_doc(db, "Reassign Me")

        first = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "letter"},
        )
        assert first.status_code == 200

        second = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "room"},
        )

        assert second.status_code == 200
        refreshed = db.get(Document, doc.id)
        assert refreshed.prototype_key == "room"
        effective = resolve_prototype_attributes(db, "room")
        assert effective["container_kind"] == "folder"
        assert effective["supports_children"] is True
        assert effective["workspace_kind"] == "room"

    def test_room_assignment_resolves_inherited_folder_attributes(self, client, db):
        doc = _make_doc(db, "Room Target")

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "room"},
        )

        assert response.status_code == 200
        refreshed = db.get(Document, doc.id)
        assert refreshed.prototype_key == "room"
        assert resolve_prototype_attributes(db, refreshed.prototype_key) == {
            "container_kind": "folder",
            "supports_children": True,
            "spatial_layout": True,
            "workspace_kind": "room",
        }

    def test_research_workspace_assignment_resolves_inherited_folder_attributes(self, client, db):
        doc = _make_doc(db, "Workspace Target")

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "research_workspace"},
        )

        assert response.status_code == 200
        refreshed = db.get(Document, doc.id)
        assert refreshed.prototype_key == "research_workspace"
        effective = resolve_prototype_attributes(db, refreshed.prototype_key)
        assert effective["container_kind"] == "folder"
        assert effective["supports_children"] is True
        assert effective["chat_scope"] == "container"
        assert effective["carries_tasks"] is True
        assert effective["workspace_kind"] == "research"

    def test_assigns_user_defined_child_of_builtin_parent_and_leaf_override_wins(self, client, db):
        db.save(
            ClassificationValue(
                dimension=ClassificationDimension.document_prototype,
                key="custom_room",
                label="Custom Room",
                parent_key="room",
                attributes={"workspace_kind": "custom-room", "accent": "gold"},
            )
        )
        doc = _make_doc(db, "Custom Builtin Parent")

        response = client.put(
            f"/api/documents/{doc.id}/prototype",
            json={"prototype_key": "custom_room"},
        )

        assert response.status_code == 200
        refreshed = db.get(Document, doc.id)
        assert refreshed.prototype_key == "custom_room"
        assert resolve_prototype_attributes(db, refreshed.prototype_key) == {
            "container_kind": "folder",
            "supports_children": True,
            "spatial_layout": True,
            "workspace_kind": "custom-room",
            "accent": "gold",
        }

    def test_assigns_prototype_to_descendant_page_range(self, client, db):
        folder = _make_doc(db, "Folder")
        page1 = Document(name="p1", doc_type=DocType.page, parent_id=folder.id, sequence=1)
        page2 = Document(name="p2", doc_type=DocType.page, parent_id=folder.id, sequence=2)
        page3 = Document(name="p3", doc_type=DocType.page, parent_id=folder.id, sequence=3)
        db.save(page1)
        db.save(page2)
        db.save(page3)
        r = client.put(
            f"/api/documents/{folder.id}/prototype",
            json={
                "prototype_key": "chapter",
                "include_descendants": True,
                "page_start": 2,
                "page_end": 3,
            },
        )
        assert r.status_code == 200
        payload = r.json()
        assert payload["updated_count"] == 2
        assert db.get(Document, page1.id).prototype_key is None
        assert db.get(Document, page2.id).prototype_key == "chapter"
        assert db.get(Document, page3.id).prototype_key == "chapter"

    def test_descendant_page_range_reassignment_overrides_only_targeted_pages(self, client, db):
        db.save(
            ClassificationValue(
                dimension=ClassificationDimension.document_prototype,
                key="chapter",
                label="Chapter",
                attributes={"outline_level": 1},
            )
        )
        folder = _make_doc(db, "Folder")
        page1 = Document(name="p1", doc_type=DocType.page, parent_id=folder.id, sequence=1)
        page2 = Document(name="p2", doc_type=DocType.page, parent_id=folder.id, sequence=2)
        page3 = Document(name="p3", doc_type=DocType.page, parent_id=folder.id, sequence=3)
        db.save(page1)
        db.save(page2)
        db.save(page3)

        first = client.put(
            f"/api/documents/{folder.id}/prototype",
            json={
                "prototype_key": "chapter",
                "include_descendants": True,
                "page_start": 2,
                "page_end": 3,
            },
        )
        assert first.status_code == 200

        second = client.put(
            f"/api/documents/{folder.id}/prototype",
            json={
                "prototype_key": "letter",
                "include_descendants": True,
                "page_start": 3,
                "page_end": 3,
            },
        )

        assert second.status_code == 200
        assert second.json()["updated_count"] == 1
        assert db.get(Document, page1.id).prototype_key is None
        assert db.get(Document, page2.id).prototype_key == "chapter"
        assert db.get(Document, page3.id).prototype_key == "letter"


class TestDocumentPageRanges:
    def test_upsert_and_lookup_page_ranges(self, client, db):
        pdf = Document(name="Book PDF", doc_type=DocType.file)
        db.save(pdf)

        put = client.put(
            f"/api/documents/{pdf.id}/page-ranges",
            json={
                "items": [
                    {"name": "Chapter 1", "page_start": 1, "page_end": 10},
                    {"name": "Chapter 2", "page_start": 11, "page_end": 20},
                ]
            },
        )
        assert put.status_code == 200
        assert put.json()["count"] == 2

        get_all = client.get(f"/api/documents/{pdf.id}/page-ranges")
        assert get_all.status_code == 200
        assert get_all.json()["count"] == 2

        at_page = client.get(f"/api/documents/{pdf.id}/page-ranges/at/12")
        assert at_page.status_code == 200
        assert at_page.json()["name"] == "Chapter 2"


# ---------------------------------------------------------------------------
# node_kind round-trip (#2591)
# ---------------------------------------------------------------------------

class TestNodeKind:
    def test_default_node_kind_is_document(self, client, db):
        # Was read off the seeded Inbox; nothing is seeded now (2026-08-31), so
        # make the row this test is actually about.
        _make_doc(db, "Plain")
        r = client.get("/api/documents")
        assert r.status_code == 200
        plain = next(item for item in r.json()["items"] if item["name"] == "Plain")
        assert plain["node_kind"] == "document"

    def test_create_document_with_node_kind(self, client):
        r = client.post("/api/documents", json={"name": "Task A", "node_kind": "task"})
        assert r.status_code == 201
        assert r.json()["node_kind"] == "task"

    def test_update_document_node_kind(self, client, db):
        doc = _make_doc(db, "Doc")
        r = client.put(f"/api/documents/{doc.id}", json={"node_kind": "workspace"})
        assert r.status_code == 200
        assert r.json()["node_kind"] == "workspace"
        r = client.get(f"/api/documents/{doc.id}")
        assert r.json()["node_kind"] == "workspace"

    def test_list_documents_filter_by_node_kind(self, client, db):
        _make_doc(db, "Plain Doc")
        r = client.post("/api/documents", json={"name": "Saved Search A", "node_kind": "saved_search"})
        assert r.status_code == 201

        r = client.get("/api/documents?node_kind=saved_search")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) == 1
        assert items[0]["name"] == "Saved Search A"
        assert items[0]["node_kind"] == "saved_search"


def test_audited_delete_survives_an_invalidated_connection(client, db):
    """Every audited write goes through BEGIN TRANSACTION.

    BEGIN was the one DuckDB entry point without the reopen-and-retry every
    other entry point has, so an invalidated connection killed audited writes
    while untransacted ones recovered. This is the sibling case of
    ``test_bookmark_purge_reopens_closed_connection``; it failed for months
    before purge was routed through the audited path and exposed it.
    """
    doc = Document(id="delete-after-close", name="Delete Target", doc_type=DocType.file)
    db.save(doc)

    db.conn.close()

    deleted = client.delete(f"/api/documents/{doc.id}")
    assert deleted.status_code == 204


def test_audited_move_survives_an_invalidated_connection(client, db):
    parent = Document(id="move-dest-after-close", name="Dest", doc_type=DocType.folder)
    doc = Document(id="move-after-close", name="Move Target", doc_type=DocType.file)
    db.save(parent)
    db.save(doc)

    db.conn.close()

    moved = client.put(f"/api/documents/{doc.id}/move?parent_id={parent.id}")
    assert moved.status_code == 200
    assert moved.json()["parent_id"] == parent.id


class TestBatchIdListing:
    def test_ids_filter_fetches_exactly_those_rows(self, client, db):
        docs = [_make_doc(db, f"Doc {i}") for i in range(4)]
        wanted = [docs[0].id, docs[2].id]

        r = client.get(f"/api/documents?ids={','.join(wanted)}")

        assert r.status_code == 200
        assert sorted(d["id"] for d in r.json()["items"]) == sorted(wanted)

    def test_ids_filter_skips_deleted_and_unknown(self, client, db):
        from datetime import datetime, timezone

        alive = _make_doc(db, "Alive")
        dead = _make_doc(db, "Dead")
        dead.deleted_at = datetime.now(timezone.utc)
        db.save(dead)

        r = client.get(f"/api/documents?ids={alive.id},{dead.id},no-such-id")

        assert r.status_code == 200
        assert [d["id"] for d in r.json()["items"]] == [alive.id]
