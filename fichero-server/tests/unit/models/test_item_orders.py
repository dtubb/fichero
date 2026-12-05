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


def test_every_organize_route_is_typed_and_takes_its_input_as_a_body():
    from fastapi.routing import APIRoute

    from fichero_server.api.routes.document.organize import router

    routes = [r for r in router.routes if isinstance(r, APIRoute)]
    assert routes
    for route in routes:
        assert route.response_model not in (None, dict), f"{route.path} {route.methods} is untyped"
        if route.methods & {"POST", "PATCH"}:
            assert not route.dependant.query_params, f"{route.path} {route.methods} takes its input as a query"
            assert route.body_field is not None, f"{route.path} {route.methods} takes no body"


def test_rename_and_place_through_their_routes(db):
    import asyncio

    from fichero_server.api.routes.document.organize import (
        ItemOrderPlaceBody, SetRenameBody, place_in_item_order, rename_set)

    folder = _node(db, DocType.folder, "f")
    page = _node(db, DocType.page, "p", folder.id)
    made = _run(db, "set.create", {"folder_id": folder.id, "label": "s", "set_kind": "free"})["set_id"]
    renamed = asyncio.run(rename_set(made, SetRenameBody(label="Letters"), db=db, ctx=_person()))
    assert (renamed.set_id, renamed.label) == (made, "Letters")
    order = _order(db, folder)["order_id"]
    placed = asyncio.run(place_in_item_order(
        order, ItemOrderPlaceBody(item_id=page.id, at_end=True), http=None, db=db, ctx=_person(), library_path=""))
    assert db.get(ReadingOrderEntry, placed.entry_id).item_id == page.id


def test_an_item_order_lists_its_entries_paged_and_the_segment_route_refuses_it(db):
    import asyncio

    from fichero_server.api.routes.document.organize import item_order_entries
    from fichero_server.api.routes.document.reading_orders import list_order_entries

    folder = _node(db, DocType.folder, "f")
    pages = [_node(db, DocType.page, f"p{i}", folder.id) for i in range(4)]
    order = _order(db, folder)["order_id"]
    placed = [_run(db, "item_order.place", {"order_id": order, "item_id": p.id, "at_end": True}) for p in pages]

    got = asyncio.run(item_order_entries(order, None, limit=2, offset=1, x_fichero_library_path=None, db=db))
    assert got.total == 4
    assert [(e.id, e.item_id) for e in got.entries] == [(placed[i]["entry_id"], pages[i].id) for i in (1, 2)]
    with pytest.raises(HTTPException) as refused:
        asyncio.run(list_order_entries(order, parent_entry_id=None, db=db))
    assert refused.value.status_code == 422


def test_an_item_order_cannot_be_a_flow(db):
    folder = _node(db, DocType.folder, "f")
    with pytest.raises(HTTPException) as refused:
        _order(db, folder, "lines", "flow")
    assert refused.value.status_code == 422
    assert "flow" in refused.value.detail


def test_the_segment_and_line_actions_refuse_an_item_order(db):
    folder = _node(db, DocType.folder, "f")
    page = _node(db, DocType.page, "p", folder.id)
    line = _segment(db, page, 0.1)
    order = _order(db, folder)["order_id"]
    placed = _run(db, "item_order.place", {"order_id": order, "item_id": page.id, "at_end": True})
    for action, params in (
        ("reading_order.place", {"order_id": order, "segment_id": line.id}),
        ("reading_order.remove", {"entry_id": placed["entry_id"]}),
    ):
        with pytest.raises(HTTPException) as refused:
            _run(db, action, params)
        assert refused.value.status_code == 422, action
    assert [e.item_id for e in db.query(ReadingOrderEntry, order_id=order)] == [page.id]


def test_the_entries_route_answers_a_segment_flow_with_a_refusal_not_a_500(db):
    import asyncio

    from fichero_server.api.routes.document.organize import item_order_entries

    folder = _node(db, DocType.folder, "f")
    page = _node(db, DocType.page, "p", folder.id)
    line = _segment(db, page, 0.1)
    flow = _run(db, "reading_order.create", {
        "document_id": page.id, "pass_id": line.pass_id, "name": "lines", "kind": "flow"})["order_id"]
    _run(db, "reading_order.place", {"order_id": flow, "segment_id": line.id})
    with pytest.raises(HTTPException) as refused:
        asyncio.run(item_order_entries(flow, None, limit=10, offset=0, x_fichero_library_path=None, db=db))
    assert refused.value.status_code == 422


def test_a_crowded_item_order_is_fixed_by_renumbering(db):
    folder = _node(db, DocType.folder, "f")
    pages = [_node(db, DocType.page, f"p{i}", folder.id) for i in range(3)]
    order = _order(db, folder)["order_id"]
    first = _run(db, "item_order.place", {"order_id": order, "item_id": pages[0].id, "at_end": True})
    _run(db, "item_order.place", {"order_id": order, "item_id": pages[1].id, "at_end": True})
    with pytest.raises(HTTPException) as crowded:
        for _ in range(200):  # each page goes right after the first, halving the gap until none is left
            _run(db, "item_order.place",
                 {"order_id": order, "item_id": pages[2].id, "after_entry_id": first["entry_id"]})
            _run(db, "item_order.place",
                 {"order_id": order, "item_id": pages[1].id, "after_entry_id": first["entry_id"]})
    assert crowded.value.status_code == 422
    assert _run(db, "reading_order.renumber", {"order_id": order})["order_id"] == order
    _run(db, "item_order.place", {"order_id": order, "item_id": pages[2].id, "after_entry_id": first["entry_id"]})


def test_restore_place_refuses_an_entry_of_the_wrong_kind_for_its_order(db):
    folder = _node(db, DocType.folder, "f")
    page = _node(db, DocType.page, "p", folder.id)
    line = _segment(db, page, 0.1)
    order = _order(db, folder)["order_id"]
    with pytest.raises(HTTPException) as refused:
        _run(db, "reading_order.restore_place",
             {"entry_id": "new", "order_id": order, "segment_id": line.id, "position": 1.0})
    assert refused.value.status_code == 422
    assert not db.query(ReadingOrderEntry, order_id=order)
