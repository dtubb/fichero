"""`kg.teach.page-is-checked-for-names` (#5545): the mark is per page and per kind of work, names who made it and
when through an audit row, and is cleared in words when the page's text changes under it."""
from __future__ import annotations

from fichero_server.actions.page_text_cache import _store
from fichero_server.core.timeutil import utc_now
from fichero_server.models import ActionAudit, DocType, Document, FileType, Status


def _page(db, text="Pedro Ruiz firmó."):
    doc = Document(name="p1.jpg", doc_type=DocType.file, file_type=FileType.image, status=Status.completed,
                   page_content=text)
    db.save(doc)
    return doc


def _checked(client, doc_id, **body):
    response = client.post(f"/api/documents/{doc_id}/checked", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_mark_names_who_and_when_and_leaves_an_audit_row(client, db):
    doc = _page(db)
    answer = _checked(client, doc.id, kind="names")
    assert answer["checked"] is True and answer["by"] and answer["at"]
    mark = db.get(Document, doc.id).metadata["checked_for"]["names"]
    assert mark["by"] == answer["by"] and mark["at"] == answer["at"]
    assert "statements" not in db.get(Document, doc.id).metadata["checked_for"]  # per kind of work
    (audit,) = [a for a in db.query(ActionAudit) if a.action_name == "document.set_checked"]
    assert audit.target_ids == [doc.id] and audit.after["by"] == answer["by"]


def test_the_mark_can_be_taken_away(client, db):
    doc = _page(db)
    _checked(client, doc.id)
    assert _checked(client, doc.id, checked=False)["checked"] is False
    assert db.get(Document, doc.id).metadata["checked_for"] == {}


def test_correcting_the_reading_clears_the_mark_and_says_so(client, db):
    doc = _page(db)
    _checked(client, doc.id)
    _store(db, db.get(Document, doc.id), "Pedro Ruiz firmó ante Mena.", utc_now())
    metadata = db.get(Document, doc.id).metadata
    assert "names" not in metadata["checked_for"]
    assert metadata["checked_for_cleared"]["names"]["why"] == "the page text changed after it was marked checked"


def test_the_same_text_stored_again_keeps_the_mark(client, db):
    doc = _page(db)
    _checked(client, doc.id)
    _store(db, db.get(Document, doc.id), "Pedro Ruiz firmó.", utc_now())
    assert "names" in db.get(Document, doc.id).metadata["checked_for"]


def test_an_unknown_page_is_a_404(client):
    assert client.post("/api/documents/nope/checked", json={}).status_code == 404


def test_the_mark_is_one_undoable_step(client, db):
    doc = _page(db)
    marked = _checked(client, doc.id)
    assert marked["audit_id"]
    assert client.post(f"/api/actions/audit/{marked['audit_id']}/undo").status_code == 200
    assert db.get(Document, doc.id).metadata["checked_for"] == {}
    _checked(client, doc.id)
    taken = _checked(client, doc.id, checked=False)
    assert client.post(f"/api/actions/audit/{taken['audit_id']}/undo").status_code == 200
    assert "names" in db.get(Document, doc.id).metadata["checked_for"]
