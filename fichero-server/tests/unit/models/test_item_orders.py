"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fastapi import HTTPException
from fichero_server.models import DocType
from fichero_server.models.reading_orders import ReadingOrderEntry
import pytest
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


def test_moving_one_item_writes_one_row(db):
    folder = _node(db, DocType.folder, "f")
    pages = [_node(db, DocType.page, f"p{i}", folder.id) for i in range(4)]
    order = _order(db, folder)["order_id"]
    placed = [_run(db, "item_order.place", {"order_id": order, "item_id": p.id, "at_end": True}) for p in pages]
    rows = {e.id: (e.position, e.version) for e in db.query(ReadingOrderEntry, order_id=order)}
    # move the last page between the first and the second
    _run(db, "item_order.place", {"order_id": order, "item_id": pages[3].id, "after_entry_id": placed[0]["entry_id"]})
    after = {e.id: (e.position, e.version) for e in db.query(ReadingOrderEntry, order_id=order)}
    changed = [k for k in rows if rows[k] != after[k]]
    assert changed == [placed[3]["entry_id"]]
    ordered = sorted(db.query(ReadingOrderEntry, order_id=order), key=lambda e: e.position)
    assert [e.item_id for e in ordered] == [pages[0].id, pages[3].id, pages[1].id, pages[2].id]


def test_an_order_carries_kind_author_certainty_and_items_can_be_in_several(db):
    from fichero_server.models.reading_orders import ReadingOrder

    folder = _node(db, DocType.folder, "f")
    page = _node(db, DocType.page, "p", folder.id)
    first, second = _order(db, folder, "one")["order_id"], _order(db, folder, "two", "physical")["order_id"]
    for order in (first, second):
        _run(db, "item_order.place", {"order_id": order, "item_id": page.id, "at_end": True})
    row = db.get(ReadingOrder, second)
    assert (row.kind, row.created_by, row.certainty, row.owner_kind, row.owner_id) == (
        "physical", "historian", 0.7, "folder", folder.id)
    assert len(db.query(ReadingOrderEntry, item_id=page.id)) == 2
    removed = _run(db, "item_order.remove", {"entry_id": db.query(ReadingOrderEntry, order_id=first)[0].id})
    assert removed["removed"] is True
    assert _run(db, "item_order.delete", {"order_id": second})["deleted"] is True
    assert db.get(ReadingOrder, second).deleted_at is not None


def test_an_item_that_is_no_document_is_refused(db):
    folder = _node(db, DocType.folder, "f")
    order = _order(db, folder)["order_id"]
    with pytest.raises(HTTPException) as refused:
        _run(db, "item_order.place", {"order_id": order, "item_id": "ghost", "at_end": True})
    assert refused.value.status_code == 404


@pytest.mark.parametrize("params", [
    {"name": "n" * 201},
    {"kind": "k" * 65},
    {"owner_kind": "shelf"},
    {"certainty": 1.5},
    {"certainty": -0.1},
])
def test_an_out_of_range_order_field_is_refused(db, params):
    from pydantic import ValidationError

    one, two, a, b = _two_folders(db)
    with pytest.raises(ValidationError):
        _run(db, "item_order.create", {"owner_kind": "folder", "owner_id": one.id, "name": "n", **params})
