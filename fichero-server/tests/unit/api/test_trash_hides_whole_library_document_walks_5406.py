"""`safety.trash.every-read-leaves-it-out` (#5406): a read that walks every document leaves the Trash out.

Each read is asked three times: with both documents live, with one in the Trash, and after Put Back.
"""

from __future__ import annotations

import pytest

import fichero_server.api.routes.document.documents  # noqa: F401  (registers the actions)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document

CTX = ActionContext(actor="tester", library_path="/tmp/library.fichero")


@pytest.fixture(autouse=True)
def _quiet(monkeypatch):
    monkeypatch.setattr(
        "fichero_server.api.routes.document.documents.auto_snapshot_before_risky_operation", lambda *_a, **_k: None
    )


def _each_state(db, doc):
    """Yield True while `doc` is live, False while it is in the Trash, True again after Put Back."""
    yield True
    registry.invoke(db, "document.delete", {"doc_id": doc.id}, CTX)
    yield False
    registry.invoke(db, "document.restore", {"doc_id": doc.id}, CTX)
    yield True


def _two(db, **fields):
    trashed = Document(name="trashed.jpg", doc_type=DocType.file, **fields)
    live = Document(name="live.jpg", doc_type=DocType.file, **fields)
    db.save(trashed)
    db.save(live)
    return trashed, live


def test_the_source_list_leaves_a_trashed_source_out(db, client):
    trashed, live = _two(db, metadata={"_fichero_source": True})
    for is_live in _each_state(db, trashed):
        body = client.get("/api/sources").json()
        assert {item["id"] for item in body["items"]} == ({trashed.id, live.id} if is_live else {live.id})
        assert body["count"] == (2 if is_live else 1)


def test_the_explained_keyword_search_leaves_a_trashed_page_out(db, client):
    trashed, live = _two(db, page_content="the quagga crossed the river")
    for is_live in _each_state(db, trashed):
        response = client.post("/api/search/explain", json={"query": "quagga", "search_type": "fulltext"})
        assert response.status_code == 200, response.text
        found = {source["source_id"] for source in response.json()["sources"]}
        assert found == ({trashed.id, live.id} if is_live else {live.id})


def test_a_live_folders_columns_leave_a_trashed_pages_rows_out(db, client):
    from fichero_server.models.knowledge import Annotation, AnnotationKind

    folder = Document(name="Letters", doc_type=DocType.folder)
    db.save(folder)
    trashed, live = _two(db, parent_id=folder.id)
    marks = {}
    for page in (trashed, live):
        mark = Annotation(kind=AnnotationKind.highlight, document_id=page.id, text=page.name)
        db.save(mark)
        marks[page.id] = mark.id
    for is_live in _each_state(db, trashed):
        response = client.post(
            "/api/library-items/columns", json={"item_ids": [folder.id], "include_descendants": True})
        assert response.status_code == 200, response.text
        found = {annotation["id"] for annotation in response.json()["items"][0]["annotations"]}
        assert found == (set(marks.values()) if is_live else {marks[live.id]})
