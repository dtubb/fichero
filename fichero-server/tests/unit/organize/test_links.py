"""Canvas organize, Stage 1.1: the eight archival link types, links between documents, evidence.

Spec: docs/contributor_manual/specs/ui/canvas-organize.md, section A.
"""
from __future__ import annotations

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document, FileType, Status
from fichero_server.models.canvas import CanvasItem
from fichero_server.models.typed_links import LibraryLinkType, TypedLink

EIGHT = ("joins", "verso_of", "encloses", "copy_of", "draft_of", "stacked_on", "belongs_in", "member_of")


def _person() -> ActionContext:
    return ActionContext(actor="historian", is_bootstrap=True)


def _doc(db, doc_type: DocType, name: str = "d") -> Document:
    row = Document(name=name, doc_type=doc_type, file_type=FileType.image, path=f"/p/{name}", status=Status.completed)
    db.save(row)
    return row


def _link(db, one, other, link_type, from_kind="document", to_kind="document", **extra):
    return registry.invoke(
        db, "typed_link.create",
        {"from_id": one.id, "to_id": other.id, "link_type": link_type,
         "from_kind": from_kind, "to_kind": to_kind, **extra},
        _person(),
    ).result


def test_the_eight_types_are_seeded_once(db):
    rows = [r for r in db.query(LibraryLinkType) if r.key in EIGHT]
    assert sorted(r.key for r in rows) == sorted(EIGHT)
    assert all(r.builtin and r.label and r.inverse_label for r in rows)
    db._seed_builtin_link_types()
    assert len([r for r in db.query(LibraryLinkType) if r.key in EIGHT]) == 8
    joins = next(r for r in rows if r.key == "joins")
    assert joins.label == joins.inverse_label


def test_joins_is_symmetric_and_the_rest_are_directed(db):
    one, other = _doc(db, DocType.page, "a"), _doc(db, DocType.page, "b")
    assert _link(db, one, other, "joins")["directed"] is False
    assert _link(db, one, other, "verso_of")["directed"] is True


def test_a_letter_answers_a_letter(db):
    a, b = _doc(db, DocType.group, "a"), _doc(db, DocType.group, "b")
    made = _link(db, a, b, "answers")
    link = db.get(TypedLink, made["link_id"])
    assert (link.from_kind, link.from_id, link.to_id) == ("document", a.id, b.id)
    undone = registry.invoke(db, "typed_link.delete", {"link_id": link.id}, _person())
    assert undone.ok and db.get(TypedLink, link.id).deleted_at is not None


def test_a_canvas_item_is_an_end(db):
    folder = _doc(db, DocType.folder, "f")
    page = _doc(db, DocType.page, "p")
    note = CanvasItem(folder_id=folder.id)
    db.save(note)
    assert _link(db, note, page, "answers", from_kind="canvas_item")["link_id"]


def test_an_id_that_is_no_document_is_refused(db):
    a = _doc(db, DocType.page, "a")
    ghost = type("G", (), {"id": "no-such-id"})()
    with pytest.raises(HTTPException) as refused:
        _link(db, a, ghost, "answers")
    assert refused.value.status_code == 404
    chunk = _doc(db, DocType.chunk, "c")
    with pytest.raises(HTTPException) as refused:
        _link(db, a, chunk, "answers")
    assert refused.value.status_code == 422


def test_a_type_that_does_not_fit_its_ends_is_refused(db):
    folder, page = _doc(db, DocType.folder, "f"), _doc(db, DocType.page, "p")
    with pytest.raises(HTTPException) as refused:
        _link(db, folder, page, "joins")
    assert refused.value.status_code == 422
    # a page may belong in a folder
    assert _link(db, page, folder, "belongs_in")["link_id"]


def test_a_hand_made_link_says_a_person_made_it(db):
    a, b = _doc(db, DocType.page, "a"), _doc(db, DocType.page, "b")
    made = _link(db, a, b, "verso_of")
    link = db.get(TypedLink, made["link_id"])
    assert len(link.evidence) == 1
    row = link.evidence[0]
    assert (row.source_kind, row.source) == ("person", "historian")


def test_evidence_is_kept_and_returned_with_the_link(db):
    import asyncio

    from fichero_server.api.routes.document.typed_links import links_of

    a, b = _doc(db, DocType.page, "a"), _doc(db, DocType.page, "b")
    evidence = [{"source_kind": "recognizer", "source": "torn-edge", "method_version": "1", "score": 0.8,
                 "reason": "edges fit", "from_segment_id": None, "to_segment_id": None}]
    made = _link(db, a, b, "joins", evidence=evidence)
    link = db.get(TypedLink, made["link_id"])
    assert [(e.source_kind, e.source, e.score) for e in link.evidence] == [("recognizer", "torn-edge", 0.8)]
    read = asyncio.run(links_of(a.id, include_deleted=False, db=db))
    assert read.links[0].evidence[0].reason == "edges fit"
