"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fastapi import HTTPException
from fichero_server.actions.registry import registry
from fichero_server.models import DocType
from fichero_server.models.canvas import CanvasItem
from fichero_server.models.typed_links import TypedLink
import pytest
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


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
