"""A page marked checked for names (#5545), tested to the spec
(docs/contributor_manual/specs/kg/kg-confidence-and-provenance.md): `kg.teach.page-is-checked-for-names`.

Through the public routes: the mark as the audited action `page.mark_checked` through `POST /api/actions/invoke`,
its undo through `POST /api/actions/audit/{id}/undo`; the state read with `knowledge/page_checked.checked_state` and `GET /api/pages/{id}/checked`; the mark taken away
as `page.unmark_checked`.
"""
from __future__ import annotations

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.knowledge.page_checked import WORKS, checked_state, stored_mark
from fichero_server.models import DocType, Document, FileType


def _page(db, text="Ysabel de Rojas fue a Cali."):
    doc = Document(name="p.png", doc_type=DocType.file, file_type=FileType.image, page_content=text)
    db.save(doc)
    return doc.id


def _ok(response):
    assert response.status_code == 200, response.text
    return response.json()


def _mark(client, doc_id, work="names"):
    return _ok(client.post("/api/actions/invoke", json={"name": "page.mark_checked",
                                                        "params": {"document_id": doc_id, "work": work}}))


def _checked(db, doc_id):
    document = db.get(Document, doc_id)
    return {work: checked_state(db, document, work) for work in WORKS}


def test_kg_teach_page_is_checked_for_names__the_mark_names_who_and_when_per_kind_of_work(db, client):
    """kg.teach.page-is-checked-for-names: "The mark is per page and per kind of work (names; statements,
    separately), names who made it and when"; a page with no mark is not checked."""
    doc_id = _page(db)
    assert _checked(db, doc_id)["names"] == {"checked": False, "by": None, "at": None, "cleared": None}

    marked = _mark(client, doc_id)
    names = _checked(db, doc_id)["names"]
    assert names["checked"] is True and names["by"] and names["at"] and names["cleared"] is None
    assert _checked(db, doc_id)["statements"]["checked"] is False, "names and statements are marked apart"
    assert checked_state(db, db.get(Document, doc_id), "names")["checked"] is True
    assert checked_state(db, db.get(Document, _page(db)), "names")["checked"] is False

    _ok(client.post(f"/api/actions/audit/{marked['audit_id']}/undo"))
    assert _checked(db, doc_id)["names"]["checked"] is False, "the mark is an audited, undoable action"


def test_kg_teach_page_is_checked_for_names__a_correction_of_the_reading_clears_the_mark_in_words(db, client):
    """kg.teach.page-is-checked-for-names: the mark "is cleared in words when the page's text changes under it (a
    correction of the reading after the mark)"."""
    doc_id = _page(db)
    _mark(client, doc_id)
    page = db.get(Document, doc_id)
    page.page_content = "Ysabel de Rojas fue a Popayán."
    db.save(page)

    names = _checked(db, doc_id)["names"]
    assert names["checked"] is False
    assert names["cleared"].startswith("the page's text changed after the mark")
    assert checked_state(db, db.get(Document, doc_id), "names")["checked"] is False


def test_kg_teach_page_is_checked_for_names__an_unknown_page_or_work_is_refused(db, client):
    assert client.post("/api/actions/invoke", json={"name": "page.mark_checked",
                                                    "params": {"document_id": "nope", "work": "names"}}
                       ).status_code == 404
    assert client.post("/api/actions/invoke", json={"name": "page.mark_checked",
                                                    "params": {"document_id": _page(db), "work": "dates"}}
                       ).status_code == 422


def test_kg_teach_page_is_marked_by_a_person__the_read_route_answers_the_state_in_words(db, client):
    """kg.teach.page-is-marked-by-a-person: the app reads who marked the page and when, and the words saying a
    correction of the reading cleared it, through `GET /api/pages/{id}/checked`."""
    doc_id = _page(db)
    assert _ok(client.get(f"/api/pages/{doc_id}/checked")) == {"checked": False, "by": None, "at": None, "cleared": None}
    _mark(client, doc_id)
    state = _ok(client.get(f"/api/pages/{doc_id}/checked?work=names"))
    assert state["checked"] is True and state["by"] and state["at"] and state["cleared"] is None
    assert _ok(client.get(f"/api/pages/{doc_id}/checked?work=statements"))["checked"] is False
    page = db.get(Document, doc_id)
    page.page_content = "Ysabel de Rojas fue a Popayán."
    db.save(page)
    cleared = _ok(client.get(f"/api/pages/{doc_id}/checked"))
    assert cleared["checked"] is False and cleared["cleared"].startswith("the page's text changed after the mark")
    assert client.get("/api/pages/nope/checked").status_code == 404
    assert client.get(f"/api/pages/{doc_id}/checked?work=dates").status_code == 422


def test_kg_teach_page_is_marked_by_a_person__taking_the_mark_away_is_one_undoable_step(db, client):
    """The Page menu's item clears the mark as `page.unmark_checked`; undoing it puts the person's mark back."""
    doc_id = _page(db)
    _mark(client, doc_id)
    before = stored_mark(db.get(Document, doc_id), "names")
    cleared = _ok(client.post("/api/actions/invoke", json={"name": "page.unmark_checked",
                                                           "params": {"document_id": doc_id, "work": "names"}}))
    assert _checked(db, doc_id)["names"]["checked"] is False
    _ok(client.post(f"/api/actions/audit/{cleared['audit_id']}/undo"))
    assert stored_mark(db.get(Document, doc_id), "names") == before
    assert _checked(db, doc_id)["names"]["checked"] is True


def _restore(client, doc_id, previous, audit_id, work="names"):
    return client.post("/api/actions/invoke", json={"name": "page.restore_checked", "params": {
        "document_id": doc_id, "work": work, "previous": previous, "audit_id": audit_id}})


def _twice_marked(db, client):
    """A page marked twice: the second mark's audit row recorded the first mark as the one it replaced."""
    doc_id = _page(db)
    _mark(client, doc_id)
    first = stored_mark(db.get(Document, doc_id), "names")
    return doc_id, first, _mark(client, doc_id)["audit_id"]


def test_kg_teach_page_is_checked_for_names__a_restore_refuses_a_malformed_or_extra_mark(db, client):
    """An undo's `previous` is a typed mark: no missing hash, no unknown field (the audit id is a real one, so it
    is `PageMark` that refuses); a damaged stored mark reads unchecked."""
    doc_id, first, audit_id = _twice_marked(db, client)
    assert _restore(client, doc_id, first, audit_id).status_code == 200, "the same call with a real mark is allowed"
    for previous in ({"by": "someone", "at": "2020-01-01"}, {**first, "text_sha256": "zz"}, {**first, "extra": 1}):
        response = _restore(client, doc_id, previous, audit_id)
        assert response.status_code == 422 and "previous" in response.text, response.text

    page = db.get(Document, doc_id)
    page.metadata = {"checked_for": {"names": {"by": "x"}}}
    db.save(page)
    assert _checked(db, doc_id)["names"]["checked"] is False


def test_kg_teach_page_is_checked_for_names__a_restore_refuses_a_well_formed_forged_mark(db, client):
    """A client cannot write a mark credited to someone else: the audit row it names must be a `page.mark_checked`
    row of this page and work that recorded exactly this `previous`."""
    doc_id, first, audit_id = _twice_marked(db, client)
    other_page = _page(db)
    undone = _ok(client.post(f"/api/actions/audit/{_mark(client, other_page)['audit_id']}/undo"))
    assert undone["audit_id"], undone
    refused = {
        "an audit row of another page": _restore(client, other_page, first, audit_id),
        "an audit row of the other work": _restore(client, doc_id, first, audit_id, work="statements"),
        "a mark the row did not record": _restore(client, doc_id, {**first, "by": "another person"}, audit_id),
        "a row that is not a mark": _restore(client, doc_id, first, undone["audit_id"]),
        "no such row": _restore(client, doc_id, first, "nope"),
    }
    for why, response in refused.items():
        assert response.status_code == 422, (why, response.text)
    assert _checked(db, doc_id)["names"]["by"] != "another person"
