"""The generic canvas actions do not make, re-kind or hard-delete a set; `set.create` and `set.delete` do (canvas-organize Stage 1)."""
from __future__ import annotations

from fastapi import HTTPException
from fichero_server.models import DocType
from fichero_server.models.canvas import CanvasItem, CanvasItemKind
from fichero_server.models.typed_links import TypedLink
import pytest
from ._organize_fixtures import _add, _node, _run, _two_folders


def test_the_canvas_actions_refuse_to_make_a_set(db):
    folder = _node(db, DocType.folder, "f")
    with pytest.raises(HTTPException) as refused:
        _run(db, "canvas.item.create", {"folder_id": folder.id, "kind": "set", "text": "x"})
    assert refused.value.status_code == 422
    assert db.query(CanvasItem, folder_id=folder.id, kind=CanvasItemKind.set) == []


def test_the_canvas_actions_refuse_to_re_kind_to_or_from_a_set(db):
    folder = _node(db, DocType.folder, "f")
    note = _run(db, "canvas.item.create", {"folder_id": folder.id, "kind": "note", "text": "n"})
    with pytest.raises(HTTPException) as to_set:
        _run(db, "canvas.item.update", {"folder_id": folder.id, "item_id": note["id"], "kind": "set"})
    assert to_set.value.status_code == 422
    made = _run(db, "set.create", {"folder_id": folder.id, "label": "s", "set_kind": "free"})["set_id"]
    with pytest.raises(HTTPException) as from_set:
        _run(db, "canvas.item.update", {"folder_id": folder.id, "item_id": made, "kind": "note"})
    assert from_set.value.status_code == 422
    assert db.get(CanvasItem, made).kind == CanvasItemKind.set


def test_the_canvas_delete_leaves_a_set_to_set_delete(db):
    one, _two, a, _b = _two_folders(db)
    made = _run(db, "set.create", {"folder_id": one.id, "label": "s", "set_kind": "free"})["set_id"]
    _add(db, a, made)
    with pytest.raises(HTTPException) as refused:
        _run(db, "canvas.item.delete", {"folder_id": one.id, "item_id": made})
    assert refused.value.status_code == 422
    assert db.get(CanvasItem, made) is not None
    assert all(lk.deleted_at is None for lk in db.query(TypedLink, to_id=made))


@pytest.mark.parametrize("change", [{"text": "renamed"}, {"payload": {"x": 1}}])
def test_the_canvas_update_leaves_a_set_label_and_payload_to_set_rename(db, change):
    folder = _node(db, DocType.folder, "f")
    made = _run(db, "set.create", {"folder_id": folder.id, "label": "s", "set_kind": "free"})["set_id"]
    before = db.get(CanvasItem, made).model_dump(mode="json")
    with pytest.raises(HTTPException) as refused:
        _run(db, "canvas.item.update", {"folder_id": folder.id, "item_id": made, **change})
    assert refused.value.status_code == 422
    assert db.get(CanvasItem, made).model_dump(mode="json") == before
    assert _run(db, "set.rename", {"set_id": made, "label": "renamed"})["label"] == "renamed"
