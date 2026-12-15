"""`transport.ios-outbox-never-drops` (#7685, #3281): an upload sent again is the document it already made.

WHY: a capture's upload can reach the engine and lose its answer (the phone is killed, the connection drops), so the
outbox sends it again. The engine keys the second arrival on the bytes: same name, same content hash, same parent is
the document already there, as a path import of an unchanged file already is (#6225).
"""
from __future__ import annotations

import os
import tempfile

import pytest

from fichero_server.models import ActionAudit, Document


@pytest.fixture(autouse=True)
def _staged_uploads_are_importable(monkeypatch):
    # The staged temp file is checked against the import roots; a test run's temp dir is not one by default.
    monkeypatch.setenv(
        "FICHERO_LIBRARY_ALLOWED_ROOTS",
        os.pathsep.join(p for p in (os.environ.get("FICHERO_LIBRARY_ALLOWED_ROOTS", ""), tempfile.gettempdir()) if p),
    )


def _upload(client, name: str, data: bytes, parent_id: str | None = None) -> dict:
    response = client.post(
        "/api/documents/import-batch",
        params={"parent_id": parent_id} if parent_id else None,
        files=[("files", (name, data, "text/plain"))],
    )
    assert response.status_code == 200, response.text
    assert response.json()["failed"] == {}, response.text
    [document] = response.json()["documents"]
    return document


def _live_documents(db) -> list[Document]:
    return [d for d in db.query(Document) if d.deleted_at is None]


def test_the_same_upload_sent_again_is_the_document_it_already_made(client, db):
    first = _upload(client, "capture-1.txt", b"page one of the diary")
    count, recorded = len(_live_documents(db)), {a.id for a in db.query(ActionAudit)}

    again = _upload(client, "capture-1.txt", b"page one of the diary")

    assert again["id"] == first["id"]
    assert len(_live_documents(db)) == count
    # The second arrival records no document of its own, so its Undo cannot remove the one the first upload made.
    assert [a.after for a in db.query(ActionAudit) if a.id not in recorded] == [None]


def test_other_bytes_under_the_same_name_are_a_second_document(client, db):
    first = _upload(client, "capture-1.txt", b"page one of the diary")

    other = _upload(client, "capture-1.txt", b"page two of the diary")

    assert other["id"] != first["id"]


def test_the_same_bytes_under_another_name_are_a_second_document(client, db):
    first = _upload(client, "capture-1.txt", b"page one of the diary")

    other = _upload(client, "capture-2.txt", b"page one of the diary")

    assert other["id"] != first["id"]


def test_the_same_upload_into_another_folder_is_a_second_document(client, db):
    folder = client.post("/api/documents", json={"name": "Box 4", "doc_type": "folder"})
    assert folder.status_code in (200, 201), folder.text
    first = _upload(client, "capture-1.txt", b"page one of the diary")

    other = _upload(client, "capture-1.txt", b"page one of the diary", parent_id=folder.json()["id"])

    assert other["id"] != first["id"]


def test_an_upload_sent_again_after_its_document_went_to_the_trash_is_a_new_document(client, db):
    first = _upload(client, "capture-1.txt", b"page one of the diary")
    assert client.delete(f"/api/documents/{first['id']}").status_code in (200, 204)

    again = _upload(client, "capture-1.txt", b"page one of the diary")

    assert again["id"] != first["id"]
