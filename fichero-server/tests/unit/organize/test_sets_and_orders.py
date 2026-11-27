"""Canvas organize, Stage 1.2: sets, item orders, the filed order, one listing for a scope.

Spec: docs/contributor_manual/specs/ui/canvas-organize.md, section A.
"""
from __future__ import annotations

import asyncio

import pytest
from fastapi import HTTPException

from fichero_server.actions.registry import ActionContext, registry
from fichero_server.models import DocType, Document, FileType, Segment, Status
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.canvas import CanvasItem
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.reading_orders import ReadingOrderEntry
from fichero_server.models.segments import SegmentPass
from fichero_server.models.typed_links import TypedLink


def _person() -> ActionContext:
    return ActionContext(actor="historian", is_bootstrap=True)


def _run(db, action, params):
    return registry.invoke(db, action, params, _person()).result


def _node(db, doc_type, name, parent=None, sort_order=0, sequence=None) -> Document:
    row = Document(name=name, doc_type=doc_type, file_type=FileType.image, path=f"/p/{name}",
                   status=Status.completed, parent_id=parent, sort_order=sort_order, sequence=sequence)
    db.save(row)
    return row


def _two_folders(db):
    one, two = _node(db, DocType.folder, "box 1"), _node(db, DocType.folder, "box 2")
    a = _node(db, DocType.page, "a", one.id, sort_order=3, sequence=1)
    b = _node(db, DocType.page, "b", two.id, sort_order=7, sequence=2)
    return one, two, a, b


def _filed(db, *ids):
    return {i: (d.parent_id, d.sort_order, d.sequence) for i in ids if (d := db.get(Document, i))}


def _add(db, member, set_id):
    return _run(db, "typed_link.create", {"from_id": member.id, "to_id": set_id, "link_type": "member_of",
                                          "from_kind": "document", "to_kind": "canvas_item"})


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
    members = {l.from_id for l in db.query(TypedLink, to_id=item.id, link_type="member_of")}
    assert members == {a.id, b.id}
    assert _run(db, "set.rename", {"set_id": item.id, "label": "Renamed"})["label"] == "Renamed"
    assert _run(db, "set.delete", {"set_id": item.id})["deleted"] is True
    assert db.get(CanvasItem, item.id) is None
    assert all(l.deleted_at for l in db.query(TypedLink, to_id=item.id))
    assert _filed(db, a.id, b.id) == before


def test_a_set_needs_a_kind_and_a_folder(db):
    one = _node(db, DocType.folder, "f")
    with pytest.raises(HTTPException) as refused:
        _run(db, "set.create", {"folder_id": one.id, "label": "x", "set_kind": " "})
    assert refused.value.status_code == 422
    with pytest.raises(HTTPException) as refused:
        _run(db, "set.create", {"folder_id": "nope", "label": "x", "set_kind": "free"})
    assert refused.value.status_code == 404


def _order(db, folder, name="Postmarks", kind="chronological"):
    return _run(db, "item_order.create",
                {"owner_kind": "folder", "owner_id": folder.id, "name": name, "kind": kind, "certainty": 0.7})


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


def test_organizing_changes_no_parent_and_no_sort_order(db):
    from fichero_server.api.routes.document.organize import filed_order

    one, two, a, b = _two_folders(db)
    c = _node(db, DocType.page, "c", one.id, sort_order=1, sequence=3)
    ids = (a.id, b.id, c.id)
    before = _filed(db, *ids)
    s = _run(db, "set.create", {"folder_id": one.id, "label": "s", "set_kind": "series"})["set_id"]
    for page in (a, b, c):
        _add(db, page, s)
    _run(db, "typed_link.create", {"from_id": a.id, "to_id": b.id, "link_type": "joins",
                                   "from_kind": "document", "to_kind": "document"})
    _run(db, "typed_link.create", {"from_id": c.id, "to_id": two.id, "link_type": "belongs_in",
                                   "from_kind": "document", "to_kind": "document"})
    order = _order(db, one)["order_id"]
    for page in (c, a):
        _run(db, "item_order.place", {"order_id": order, "item_id": page.id, "at_end": True})
    assert _filed(db, *ids) == before
    # As Filed is the library's own order and is never stored as one
    assert filed_order(db, one.id) == [c.id, a.id]
    with pytest.raises(HTTPException) as refused:
        _order(db, one, name="As Filed")
    assert refused.value.status_code == 422


def _segment(db, doc, y):
    pass_row = next(iter(db.query(SegmentPass, document_id=doc.id)), None)
    if pass_row is None:
        pass_row = SegmentPass(document_id=doc.id, name="hand", provenance_kind=ProvenanceKind.human)
        db.save(pass_row)
    row = Segment(document_id=doc.id, pass_id=pass_row.id, kind="line", doc_kind=f"{doc.id}:line",
                  anchor=SourceAnchor(document_id=doc.id, rect=[0.1, y, 0.4, 0.04]),
                  bbox_x=0.1, bbox_y=y, bbox_w=0.4, bbox_h=0.04, tile="", provenance_kind=ProvenanceKind.human)
    db.save(row)
    return row


def test_segment_links_roll_up_to_their_pages(db):
    from fichero_server.api.routes.document.organize import relations_in_scope

    one, two, a, b = _two_folders(db)
    inside = _node(db, DocType.page, "inside", one.id)
    outside = _node(db, DocType.page, "outside", two.id)
    s1, s2, s3 = _segment(db, a, 0.1), _segment(db, a, 0.5), _segment(db, inside, 0.2)
    for src in (s1, s2):
        _run(db, "typed_link.create", {"from_id": src.id, "to_id": s3.id, "link_type": "glosses"})
    _run(db, "typed_link.create", {"from_id": a.id, "to_id": outside.id, "link_type": "answers",
                                   "from_kind": "document", "to_kind": "document"})
    s = _run(db, "set.create", {"folder_id": one.id, "label": "s", "set_kind": "free"})["set_id"]
    _add(db, a, s)
    order = _order(db, one)["order_id"]
    _run(db, "item_order.place", {"order_id": order, "item_id": a.id, "at_end": True})

    got = relations_in_scope(db, one.id, limit=100, offset=0)
    glosses = [l for l in got.links if l.link_type == "glosses"]
    assert len(glosses) == 1
    assert (glosses[0].from_id, glosses[0].to_id, glosses[0].count, glosses[0].rolled_up) == (a.id, inside.id, 2, True)
    assert any(l.link_type == "answers" and l.to_id == outside.id and l.count == 1 for l in got.links)
    assert [(x.id, x.label, x.set_kind, x.member_ids) for x in got.sets] == [(s, "s", "free", [a.id])]
    assert [(o.id, o.entry_count) for o in got.orders] == [(order, 1)]
    page = relations_in_scope(db, one.id, limit=1, offset=0)
    assert len(page.links) == 1 and page.total == len(got.links)
    with pytest.raises(HTTPException):
        relations_in_scope(db, "nope", limit=10, offset=0)
