"""A record with no file can be given one, and a record's file can be replaced, keeping the record (#9374).

`POST /api/documents/{id}/file` (multipart `file`) puts the upload in the library and points the existing
record at it: same id, so its name, metadata, note and links stay; the PDF's pages are made from the new file.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi import HTTPException

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import Document

FILES = Path(__file__).resolve().parents[4] / "test-fixtures" / "files"


def _record(client) -> dict:
    made = client.post(
        "/api/documents",
        json={"name": "Smith 2020", "metadata": {"citation_key": "smith2020"}},
    )
    assert made.status_code == 201, made.text
    return made.json()


def _attach(client, doc_id: str, name: str):
    data = (FILES / name).read_bytes()
    return client.post(f"/api/documents/{doc_id}/file", files={"file": (name, data, "application/pdf")})


def _pages(db, doc_id: str) -> list[Document]:
    return [d for d in db.query(Document, parent_id=doc_id) if d.deleted_at is None]


def test_attaching_a_pdf_gives_the_record_its_file_and_keeps_the_record(client, db):
    record = _record(client)
    assert client.put(f"/api/documents/{record['id']}/notes", json={"content": "read in 2021"}).status_code == 200

    answer = _attach(client, record["id"], "multipage.pdf")
    assert answer.status_code == 200, answer.text

    after = db.get(Document, record["id"])
    assert after.path and after.path.endswith(".pdf")
    assert after.file_type.value == "pdf"
    assert after.name == "Smith 2020"
    assert after.metadata["citation_key"] == "smith2020"
    assert after.metadata["source_filename"] == "multipage.pdf"
    assert len(_pages(db, record["id"])) > 1
    assert client.get(f"/api/documents/{record['id']}/notes").json()["content"] == "read in 2021"
    assert [d.id for d in db.query(Document, name="multipage.pdf")] == []  # no second record was made


def test_replacing_the_file_swaps_the_pages_and_keeps_the_record(client, db):
    record = _record(client)
    assert _attach(client, record["id"], "multipage.pdf").status_code == 200
    first_path = db.get(Document, record["id"]).path

    assert _attach(client, record["id"], "sample.pdf").status_code == 200

    after = db.get(Document, record["id"])
    assert after.path != first_path
    assert after.metadata["source_filename"] == "sample.pdf"
    assert after.metadata["citation_key"] == "smith2020"
    assert all(p.metadata.get("source_filename") != "multipage.pdf" for p in _pages(db, record["id"]))


def test_a_missing_record_and_an_empty_upload_are_refused(client, db):
    assert _attach(client, "nope", "sample.pdf").status_code == 404
    record = _record(client)
    empty = client.post(f"/api/documents/{record['id']}/file", files={"file": ("a.pdf", b"", "application/pdf")})
    assert empty.status_code == 422
    assert db.get(Document, record["id"]).path is None


def test_undo_gives_the_record_its_old_file_back(client, db):
    record = _record(client)
    answer = _attach(client, record["id"], "sample.pdf")
    assert answer.status_code == 200, answer.text
    assert answer.json()["document"]["id"] == record["id"]
    assert client.post(f"/api/actions/audit/{answer.json()['audit_id']}/undo").status_code == 200
    assert db.get(Document, record["id"]).path is None


def test_a_folder_is_refused_and_keeps_no_file(client, db):
    folder = client.post("/api/documents", json={"name": "Box 1", "doc_type": "folder"}).json()
    refused = _attach(client, folder["id"], "sample.pdf")
    assert refused.status_code == 422
    assert db.get(Document, folder["id"]).path is None


def test_undo_of_a_plain_upload_still_deletes_the_document_it_made(client, db):
    package = Path(db.path).parent
    (package / "plain.txt").write_text("hello")
    ctx = ActionContext(actor="ui", library_path=str(package), is_bootstrap=True)
    made = registry.invoke(db, "import.upload_file", {"path": "plain.txt", "original_filename": "plain.txt"}, ctx)
    doc_id = made.result["id"]
    assert client.post(f"/api/actions/audit/{made.audit_id}/undo").status_code == 200
    assert db.get(Document, doc_id).deleted_at is not None


def test_undo_of_a_replace_gives_back_the_first_file(client, db):
    record = _record(client)
    assert _attach(client, record["id"], "multipage.pdf").status_code == 200
    first = db.get(Document, record["id"])
    replaced = _attach(client, record["id"], "sample.pdf")
    assert replaced.status_code == 200, replaced.text
    undone = client.post(f"/api/actions/audit/{replaced.json()['audit_id']}/undo")
    assert undone.status_code == 200, undone.text
    after = db.get(Document, record["id"])
    assert after.path == first.path
    assert after.metadata["source_filename"] == "multipage.pdf"


def test_an_upload_path_outside_the_library_is_refused(db):
    package = Path(db.path).parent
    outside = package.parent / "outside_the_library.txt"
    outside.write_text("not yours")
    ctx = ActionContext(actor="ui", library_path=str(package), is_bootstrap=True)
    with pytest.raises(HTTPException) as refused:
        registry.invoke(db, "import.upload_file", {"path": str(outside), "original_filename": outside.name}, ctx)
    assert refused.value.status_code == 400
    assert "inside the library package" in refused.value.detail
