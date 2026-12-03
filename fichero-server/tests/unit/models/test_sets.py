"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fastapi import HTTPException
from fichero_server.models import DocType
from fichero_server.models.canvas import CanvasItem
from fichero_server.models.typed_links import TypedLink
import pytest
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


def test_a_set_holds_items_from_two_folders_and_moves_none(db):
    one, two, a, b = _two_folders(db)
    before = _filed(db, a.id, b.id)
    made = _run(db, "set.create", {"folder_id": one.id, "label": "Letters of 1850", "set_kind": "correspondence"})
    item = db.get(CanvasItem, made["set_id"])
    assert (item.kind.value, item.text, item.payload["set_kind"]) == ("set", "Letters of 1850", "correspondence")
    _add(db, a, item.id)
    _add(db, b, item.id)
    other = _run(db, "set.create", {"folder_id": two.id, "label": "Also", "set_kind": "free"})
    _add(db, a, other["set_id"])  # a thing can be in several sets
    assert _filed(db, a.id, b.id) == before
    members = {lk.from_id for lk in db.query(TypedLink, to_id=item.id, link_type="member_of")}
    assert members == {a.id, b.id}
    assert _run(db, "set.rename", {"set_id": item.id, "label": "Renamed"})["label"] == "Renamed"
    assert _run(db, "set.delete", {"set_id": item.id})["deleted"] is True
    assert db.get(CanvasItem, item.id) is None
    assert all(lk.deleted_at for lk in db.query(TypedLink, to_id=item.id))
    assert _filed(db, a.id, b.id) == before


def test_a_set_needs_a_kind_and_a_folder(db):
    one = _node(db, DocType.folder, "f")
    with pytest.raises(HTTPException) as refused:
        _run(db, "set.create", {"folder_id": one.id, "label": "x", "set_kind": " "})
    assert refused.value.status_code == 422
    with pytest.raises(HTTPException) as refused:
        _run(db, "set.create", {"folder_id": "nope", "label": "x", "set_kind": "free"})
    assert refused.value.status_code == 404


@pytest.mark.parametrize("params", [
    {"label": "x" * 201, "set_kind": "free"},
    {"label": "s", "set_kind": "k" * 65},
    {"label": "s", "set_kind": "free", "color": "c" * 33},
])
def test_an_oversized_set_field_is_refused(db, params):
    from pydantic import ValidationError

    one, two, a, b = _two_folders(db)
    with pytest.raises(ValidationError):
        _run(db, "set.create", {"folder_id": one.id, **params})
    made = _run(db, "set.create", {"folder_id": one.id, "label": "s", "set_kind": "free"})["set_id"]
    with pytest.raises(ValidationError):
        _run(db, "set.rename", {"set_id": made, "label": "x" * 201})
