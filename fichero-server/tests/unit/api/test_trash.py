"""The Trash, engine half (`docs/contributor_manual/specs/safety/undo-trash-rollback.md`, #2077, #5243).

Pins `safety.trash.one-per-project`, `safety.trash.lists-what-and-why`, `safety.trash.put-back`,
`safety.trash.empty-names-moved-items`, `safety.trash.empty-is-one-step` and
`safety.trash.dependants-go-with-their-source`, against a real library database.
"""

from __future__ import annotations

import asyncio

import pytest

import fichero_server.api.routes.claim.claims  # noqa: F401  (registers the actions)
import fichero_server.api.routes.document.documents  # noqa: F401
import fichero_server.api.routes.entity.entities  # noqa: F401
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.routes.claim.claims import list_claims_impl
from fichero_server.api.routes.document.documents import list_deleted_documents
from fichero_server.api.routes.entity.entities import list_entities_impl
from fichero_server.db.manager import db_manager
from fichero_server.importers.sources_folder import find_sources_folder
from fichero_server.models import ActionAudit, DocType, Document, DocumentListResponse
from fichero_server.models.knowledge import EntityCurationState, KnowledgeClaim, KnowledgeEntity

LIB = "/lib/test.fichero"


def _ctx() -> ActionContext:
    return ActionContext(actor="ana", library_path=LIB)


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    monkeypatch.setattr("fichero_server.api.change_stream.emit_change", lambda *a, **k: None)


def _doc(db, name, parent=None, kind=DocType.file) -> Document:
    doc = Document(name=name, doc_type=kind, parent_id=parent.id if parent else None)
    db.save(doc)
    return doc


def _delete(db, doc, **extra):
    return registry.invoke(db, "document.delete", {"doc_id": doc.id, **extra}, _ctx())


def _trash(db):
    return asyncio.run(list_deleted_documents(db=db, limit=None, offset=0, readable=lambda rows: (rows, 0)))


def _put_back(db, doc):
    return registry.invoke(db, "document.restore", {"doc_id": doc.id}, _ctx()).result["put_back"]


class TestTheListing:
    def test_each_project_lists_only_its_own_trash(self, db, tmp_path):
        """`safety.trash.one-per-project`: one database per project, so one Trash per project."""
        other_path = tmp_path / "other.fichero"
        other_path.mkdir()
        other = db_manager.get_database(other_path)
        _delete(db, _doc(db, "here.jpg"))
        _delete(other, _doc(other, "there.jpg"))

        assert [item.name for item in _trash(db).items] == ["here.jpg"]
        assert [item.name for item in _trash(other).items] == ["there.jpg"]

    def test_a_trashed_folder_is_listed_once_with_its_count_and_where_it_was(self, db):
        box = _doc(db, "Box 3", kind=DocType.folder)
        folder = _doc(db, "Letters", box, kind=DocType.folder)
        for i in range(3):
            _doc(db, f"page-{i}.jpg", folder)
        _delete(db, folder)

        listing = _trash(db)

        assert listing.total == 1
        item = listing.items[0]
        assert (item.name, item.item_count, item.deleted_by) == ("Letters", 3, "ana")
        assert (item.from_folder_state, item.from_where) == ("live", "Box 3")
        assert (item.reason, item.why) == ("deleted", "Deleted by ana")

    def test_a_page_trashed_on_its_own_before_its_folder_stays_its_own_item(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        early = _doc(db, "early.jpg", folder)
        _doc(db, "later.jpg", folder)
        _delete(db, early)
        _delete(db, folder)

        items = {item.name: item for item in _trash(db).items}

        assert set(items) == {"Letters", "early.jpg"}
        assert items["Letters"].item_count == 1
        assert items["early.jpg"].from_folder_state == "in-trash"

    def test_an_item_a_move_sent_here_says_where_it_went_and_when(self, db):
        """The transfer's soft delete names the target: `moved_to = {project, transfer_id}`."""
        page = _doc(db, "moved.jpg")
        _delete(db, page, moved_to={"project": "Istmina", "transfer_id": "t-1"})

        item = _trash(db).items[0]

        assert (item.reason, item.moved_to_project, item.transfer_id) == ("moved", "Istmina", "t-1")
        assert item.moved_on is not None
        assert item.why == f"Moved to Istmina on {item.moved_on.day} {item.moved_on.strftime('%b %Y')}"

    def test_a_moved_item_put_back_and_deleted_again_is_just_deleted(self, db):
        page = _doc(db, "moved.jpg")
        _delete(db, page, moved_to={"project": "Istmina", "transfer_id": "t-1"})
        _put_back(db, page)
        _delete(db, page)

        assert _trash(db).items[0].reason == "deleted"


class TestTheListingIsTheFolderListingsShape:
    """`safety.trash.listed-like-a-folder`: the envelope and the rows are the folder listing's, plus four more columns."""

    def test_the_answer_is_the_folder_listings_envelope_of_documents(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        _delete(db, _doc(db, "p.jpg", folder), moved_to={"project": "Istmina", "transfer_id": "t-1"})

        listing = _trash(db)

        assert isinstance(listing, DocumentListResponse)
        assert (listing.count, listing.withheld) == (1, 0)
        row = listing.items[0]
        assert isinstance(row, Document)
        assert row.model_dump(mode="json").keys() >= Document.model_fields.keys() - {"embedding"}

    def test_each_row_has_where_from_when_by_whom_and_why(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        _delete(db, _doc(db, "p.jpg", folder))

        row = _trash(db).items[0].model_dump(mode="json")

        assert (row["name"], row["from_where"], row["deleted_by"], row["why"]) == ("p.jpg", "Letters", "ana", "Deleted by ana")
        assert row["deleted_at"] is not None

    def test_a_trashed_folder_is_one_row_with_its_count_and_the_listing_total(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        _doc(db, "a.jpg", folder)
        _doc(db, "b.jpg", folder)
        _delete(db, folder)

        listing = _trash(db)

        row = listing.items[0].model_dump(mode="json")
        assert (listing.count, listing.total, len(listing.items)) == (1, 1, 1)
        assert (row["name"], row["doc_type"], row["item_count"], row["from_where"]) == ("Letters", "folder", 2, "The top of the project")

    def test_the_route_serialises_the_folder_listings_shape(self, db):
        from fichero_server.api.routes.document.documents import router

        route = next(r for r in router.routes if getattr(r, "path", "") == "/trash")
        assert issubclass(route.response_model, DocumentListResponse)


    def test_the_http_answer_carries_the_four_columns_beside_the_folder_listings_fields(self, db, client):
        folder = _doc(db, "Letters", kind=DocType.folder)
        _delete(db, _doc(db, "p.jpg", folder))

        body = client.get("/api/documents/trash").json()

        row = body["items"][0]
        assert (body["count"], body["withheld"], body["total"]) == (1, 0, 1)
        assert (row["name"], row["from_where"], row["deleted_by"], row["why"]) == ("p.jpg", "Letters", "ana", "Deleted by ana")
        assert row["deleted_at"] is not None

    def test_the_contract_requires_the_rows_id(self):
        """The generated Swift client reads `id` as non-optional only while the schema requires it."""
        from fichero_server.api.routes.document.trash import TrashItem

        assert "id" in TrashItem.model_json_schema()["required"]


class TestPutBack:
    def test_into_its_folder_when_the_folder_is_live(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        page = _doc(db, "p.jpg", folder)
        _delete(db, page)

        answer = _put_back(db, page)

        assert (answer["folder_id"], answer["into_sources"]) == (folder.id, False)
        assert answer["message"] == "Put back in Letters."
        assert db.get(Document, page.id).deleted_at is None

    def test_into_sources_when_its_folder_is_in_the_trash(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        page = _doc(db, "p.jpg", folder)
        _delete(db, page)
        _delete(db, folder)

        answer = _put_back(db, page)

        sources = find_sources_folder(db)
        assert answer["into_sources"] is True
        assert answer["folder_id"] == sources.id
        assert answer["folder_in_trash_id"] == folder.id
        assert answer["message"] == "Put back in Sources: its folder is in the Trash."
        restored = db.get(Document, page.id)
        assert (restored.deleted_at, restored.parent_id) == (None, sources.id)
        assert db.get(Document, folder.id).deleted_at is not None

    def test_into_sources_when_its_folder_is_gone(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        page = _doc(db, "p.jpg", folder)
        _delete(db, page)
        db.delete(db.get(Document, folder.id))

        answer = _put_back(db, page)

        assert answer["message"] == "Put back in Sources: its folder is gone."
        assert db.get(Document, page.id).parent_id == find_sources_folder(db).id

    def test_a_folder_brings_back_what_went_with_it_only(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        early = _doc(db, "early.jpg", folder)
        later = _doc(db, "later.jpg", folder)
        _delete(db, early)
        _delete(db, folder)

        _put_back(db, folder)

        assert db.get(Document, later.id).deleted_at is None
        assert db.get(Document, early.id).deleted_at is not None

    def test_into_the_folder_it_was_dropped_on(self, db):
        """Dragged out of the Trash onto a folder: the same step, with that folder as the place."""
        letters = _doc(db, "Letters", kind=DocType.folder)
        maps = _doc(db, "Maps", kind=DocType.folder)
        page = _doc(db, "p.jpg", letters)
        _delete(db, page)

        answer = registry.invoke(
            db, "document.restore", {"doc_id": page.id, "to_folder_id": maps.id}, _ctx()
        ).result["put_back"]

        assert (answer["folder_id"], answer["into_sources"]) == (maps.id, False)
        assert answer["message"] == "Put back in Maps."
        restored = db.get(Document, page.id)
        assert (restored.deleted_at, restored.parent_id) == (None, maps.id)
        assert find_sources_folder(db) is None

    def test_a_drop_on_a_folder_that_cannot_take_it_is_refused_and_nothing_is_put_back(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        gone = _doc(db, "Old", kind=DocType.folder)
        page = _doc(db, "p.jpg")
        _delete(db, folder)
        _delete(db, gone)
        _delete(db, page)

        for target in (gone.id, page.id, "no-such-folder", folder.id):
            dragged = folder if target == folder.id else page
            with pytest.raises(ValueError):
                registry.invoke(db, "document.restore", {"doc_id": dragged.id, "to_folder_id": target}, _ctx())
            assert db.get(Document, dragged.id).deleted_at is not None

    def test_a_drop_on_a_live_folder_inside_the_item_is_refused(self, db):
        """The trashed set leaves live descendants out; the whole subtree is what the item cannot enter."""
        outer = _doc(db, "Letters", kind=DocType.folder)
        inner = _doc(db, "1936", outer, kind=DocType.folder)
        _delete(db, outer)
        _put_back(db, inner)
        live = db.get(Document, inner.id)
        live.parent_id = outer.id
        db.save(live)

        with pytest.raises(ValueError, match="inside itself"):
            registry.invoke(db, "document.restore", {"doc_id": outer.id, "to_folder_id": inner.id}, _ctx())

        after = db.get(Document, outer.id)
        assert (after.deleted_at is not None, after.parent_id) == (True, None)

    def test_a_folder_named_for_an_item_that_is_not_in_the_trash_is_refused(self, db):
        """`to_folder_id` is where a trashed item is put back, not a second way to move a live one."""
        outer = _doc(db, "Letters", kind=DocType.folder)
        inner = _doc(db, "1936", outer, kind=DocType.folder)
        maps = _doc(db, "Maps", kind=DocType.folder)

        for target in (inner.id, maps.id):
            with pytest.raises(ValueError, match="not in the Trash"):
                registry.invoke(db, "document.restore", {"doc_id": outer.id, "to_folder_id": target}, _ctx())
            assert db.get(Document, outer.id).parent_id is None

    def test_a_put_back_into_a_dropped_on_folder_is_taken_back_to_the_trash(self, db):
        from fichero_server.actions.undo import undo_set

        maps = _doc(db, "Maps", kind=DocType.folder)
        page = _doc(db, "p.jpg")
        _delete(db, page)
        result = registry.invoke(db, "document.restore", {"doc_id": page.id, "to_folder_id": maps.id}, _ctx())
        assert db.get(Document, page.id).parent_id == maps.id

        undo_set(db, [result.audit_id], _ctx())

        assert db.get(Document, page.id).deleted_at is not None

    def test_put_back_is_a_step_that_can_be_taken_back(self, db):
        from fichero_server.actions.undo import undo_set

        page = _doc(db, "p.jpg")
        _delete(db, page)
        result = registry.invoke(db, "document.restore", {"doc_id": page.id}, _ctx())

        undo_set(db, [result.audit_id], _ctx())

        assert db.get(Document, page.id).deleted_at is not None


class TestEmptyTrash:
    @pytest.fixture
    def snapshots(self, monkeypatch):
        taken: list[str] = []
        monkeypatch.setattr(
            "fichero_server.api.routes.document.documents.auto_snapshot_before_risky_operation",
            lambda path, **_k: taken.append(path),
        )
        return taken

    def _fill(self, db):
        folder = _doc(db, "Letters", kind=DocType.folder)
        pages = [_doc(db, f"p{i}.jpg", folder) for i in range(2)]
        moved = [_doc(db, f"m{i}.jpg") for i in range(3)]
        keep = _doc(db, "keep.jpg")
        db.save(KnowledgeClaim(text="on a trashed page", source_document_id=pages[0].id))
        db.save(KnowledgeClaim(text="on a live page", source_document_id=keep.id))
        _delete(db, folder)
        for page in moved:
            _delete(db, page, moved_to={"project": "Istmina", "transfer_id": "t-9"})
        return folder, pages, moved, keep

    def test_the_preview_counts_and_names_the_moved_items_and_changes_nothing(self, db, client):
        self._fill(db)

        preview = client.get("/api/documents/trash/empty").json()

        assert (preview["items"], preview["documents"], preview["statements"]) == (4, 6, 1)
        assert preview["sentence"] == "Delete 4 items for good? This cannot be undone."
        [group] = preview["moved"]
        assert (group["project"], group["count"]) == ("Istmina", 3)
        assert group["sentence"].startswith("3 of these were moved to Istmina on ")
        assert group["sentence"].endswith("; emptying makes those moves permanent.")
        assert _trash(db).total == 4

    def test_empty_is_one_recorded_step_after_one_snapshot(self, db, snapshots):
        folder, pages, moved, keep = self._fill(db)

        result = registry.invoke(db, "document.empty_trash", {}, _ctx())

        assert snapshots == [LIB]
        assert len(db.query(ActionAudit, action_name="document.empty_trash")) == 1
        assert result.result["documents"] == 6
        assert result.result["moved"][0]["count"] == 3
        for doc in [folder, *pages, *moved]:
            assert db.get(Document, doc.id) is None
        assert db.get(Document, keep.id) is not None
        assert [c.text for c in db.all(KnowledgeClaim)] == ["on a live page"]
        assert _trash(db).total == 0

    def test_the_snapshot_before_emptying_says_before_so_settings_files_it_as_a_destructive_step(self, db, monkeypatch):
        reasons: list[str] = []
        monkeypatch.setattr(
            "fichero_server.api.routes.document.documents.auto_snapshot_before_risky_operation",
            lambda path, reason="", **_k: reasons.append(reason),
        )
        _delete(db, _doc(db, "p.jpg"))

        registry.invoke(db, "document.empty_trash", {}, _ctx())

        assert [r.startswith("Before ") for r in reasons] == [True]

    def test_no_snapshot_no_empty(self, db, monkeypatch):
        from fichero_server.db.storage_snapshots import SnapshotRefused
        from fastapi import HTTPException

        def refuse(*_a, **_k):
            raise SnapshotRefused("No room for a snapshot.")

        monkeypatch.setattr(
            "fichero_server.api.routes.document.documents.auto_snapshot_before_risky_operation", refuse
        )
        page = _doc(db, "p.jpg")
        _delete(db, page)

        with pytest.raises(HTTPException) as refused:
            registry.invoke(db, "document.empty_trash", {}, _ctx())

        assert refused.value.status_code == 503
        assert db.get(Document, page.id) is not None


class TestKnowledgeGoesWithItsSource:
    """`safety.trash.dependants-go-with-their-source`: hidden while trashed, back on Put Back,
    pruned on Empty Trash."""

    def _knowledge(self, db):
        page = _doc(db, "trashed.jpg")
        other = _doc(db, "live.jpg")
        only_here = KnowledgeEntity(canonical_name="Only Here", source_document_ids=[page.id])
        verified = KnowledgeEntity(
            canonical_name="Verified Here", source_document_ids=[page.id],
            curation_state=EntityCurationState.verified,
        )
        both = KnowledgeEntity(canonical_name="Both Places", source_document_ids=[page.id])
        for entity in (only_here, verified, both):
            db.save(entity)
        db.save(KnowledgeClaim(text="zebra rests here", source_document_id=page.id, entity_ids=[only_here.id]))
        db.save(KnowledgeClaim(
            text="zebra rests on two", source_document_id=page.id, source_ids=[other.id], entity_ids=[both.id]
        ))
        return page

    def _seen(self, db, client):
        claims = {c.text for c in list_claims_impl(db)}
        entities = {e.canonical_name for e in list_entities_impl(db, limit=100)}
        hits = client.get("/api/kg/search", params={"q": "zebra"}).json()["hits"]
        return claims, entities, {h["title"] for h in hits}

    def test_hidden_then_back_then_pruned(self, db, client, monkeypatch):
        monkeypatch.setattr(
            "fichero_server.api.routes.document.documents.auto_snapshot_before_risky_operation",
            lambda *_a, **_k: None,
        )
        page = self._knowledge(db)
        before = self._seen(db, client)
        assert before[0] == {"zebra rests here", "zebra rests on two"}

        _delete(db, page)
        claims, entities, hits = self._seen(db, client)
        assert claims == {"zebra rests on two"}
        assert entities == {"Verified Here", "Both Places"}
        assert hits == {"zebra rests on two"}
        assert len(db.all(KnowledgeClaim)) == 2  # hidden, not deleted

        _put_back(db, page)
        assert self._seen(db, client) == before

        _delete(db, page)
        registry.invoke(db, "document.empty_trash", {}, _ctx())
        assert db.all(KnowledgeClaim) == []


def test_a_trash_poll_reads_the_trash_and_the_folders_above_it_not_the_library(db):
    """The Air's 69k-row scan on every poll (review L4): a live page next to a trashed one is never read."""
    from fichero_server.api.routes.document.trash import _trash_and_its_folders

    box = _doc(db, "box", kind=DocType.folder)
    folder = _doc(db, "folder", box, kind=DocType.folder)
    trashed, live = _doc(db, "trashed", folder), _doc(db, "live", folder)
    _doc(db, "elsewhere")
    _delete(db, trashed)
    assert set(_trash_and_its_folders(db)) == {trashed.id, folder.id, box.id}, live.id

