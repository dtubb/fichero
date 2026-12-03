"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fastapi import HTTPException
from fichero_server.models import DocType
import pytest
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


def _count_queries(db, monkeypatch) -> list:
    counted: list = []
    for name in ("_execute", "_execute_fetch_with_columns"):
        real = getattr(db, name)

        def counting(sql, *args, _real=real, **kwargs):
            counted.append(sql)
            return _real(sql, *args, **kwargs)

        monkeypatch.setattr(db, name, counting)
    return counted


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
    glosses = [lk for lk in got.links if lk.link_type == "glosses"]
    assert len(glosses) == 1
    assert (glosses[0].from_id, glosses[0].to_id, glosses[0].count, glosses[0].rolled_up) == (a.id, inside.id, 2, True)
    assert any(lk.link_type == "answers" and lk.to_id == outside.id and lk.count == 1 for lk in got.links)
    assert [(x.id, x.label, x.set_kind, x.member_ids) for x in got.sets] == [(s, "s", "free", [a.id])]
    assert [(o.id, o.entry_count) for o in got.orders] == [(order, 1)]
    page = relations_in_scope(db, one.id, limit=1, offset=0)
    assert len(page.links) == 1 and page.total == len(got.links)
    with pytest.raises(HTTPException):
        relations_in_scope(db, "nope", limit=10, offset=0)


def test_scope_listing_does_not_build_a_segment_model_per_line(db, monkeypatch):
    from fichero_server.api.routes.document.organize import relations_in_scope
    from fichero_server.models import Segment

    one, two, a, b = _two_folders(db)
    s1, s2 = _segment(db, a, 0.1), _segment(db, b, 0.2)
    _run(db, "typed_link.create", {"from_id": s1.id, "to_id": s2.id, "link_type": "glosses"})
    real = db.query_in

    def guarded(model, column, values):
        assert model is not Segment, "the scope listing must select only segment id and page, not whole Segment rows"
        return real(model, column, values)

    monkeypatch.setattr(db, "query_in", guarded)
    got = relations_in_scope(db, one.id, limit=100, offset=0)
    assert [(lk.from_id, lk.to_id, lk.count) for lk in got.links if lk.link_type == "glosses"] == [(a.id, b.id, 1)]


def test_a_folder_of_two_thousand_segments_costs_a_bounded_number_of_queries(db, monkeypatch):
    from fichero_server.api.routes.document.organize import relations_in_scope

    one, two, a, b = _two_folders(db)
    inside = [_segment(db, a, i / 4000) for i in range(2000)]
    far = _segment(db, b, 0.5)
    for seg in inside[:50]:
        _run(db, "typed_link.create", {"from_id": seg.id, "to_id": far.id, "link_type": "glosses"})
    counted = _count_queries(db, monkeypatch)
    got = relations_in_scope(db, one.id, limit=10, offset=0)
    assert [(lk.from_id, lk.to_id, lk.count) for lk in got.links] == [(a.id, b.id, 50)]
    assert got.total == 1
    assert len(counted) <= 8, f"{len(counted)} queries for a 2,000 segment folder"
    assert relations_in_scope(db, one.id, limit=10, offset=5).total == 1


def test_a_folder_of_two_thousand_pages_costs_a_bounded_number_of_queries(db, monkeypatch):
    from fichero_server.api.routes.document.organize import relations_in_scope

    one, two, a, b = _two_folders(db)
    pages = [_node(db, DocType.page, f"p{i}", one.id, sort_order=i) for i in range(2000)]
    s = _run(db, "set.create", {"folder_id": one.id, "label": "s", "set_kind": "free"})["set_id"]
    for page in pages[:30]:
        _add(db, page, s)
    order = _order(db, one)["order_id"]
    for page in pages[:3]:
        _run(db, "item_order.place", {"order_id": order, "item_id": page.id, "at_end": True})
    counted = _count_queries(db, monkeypatch)

    got = relations_in_scope(db, one.id, limit=10, offset=0)

    assert len(counted) <= 6, f"{len(counted)} queries for a 2,000 page folder"
    assert not any("parent_id IN" in sql for sql in counted), "the scope is walked in SQL, not level by level"
    assert got.total == 30 and len(got.links) == 10
    assert [(x.id, x.member_count, len(x.member_ids)) for x in got.sets] == [(s, 30, 20)]
    assert [(o.id, o.entry_count) for o in got.orders] == [(order, 3)]


def test_sets_and_orders_are_paged_with_the_links(db):
    from fichero_server.api.routes.document.organize import relations_in_scope

    one, two, a, b = _two_folders(db)
    sets = sorted(_run(db, "set.create", {"folder_id": one.id, "label": f"s{i}", "set_kind": "free"})["set_id"]
                  for i in range(3))
    orders = sorted(_order(db, one, name=f"o{i}")["order_id"] for i in range(3))

    got = relations_in_scope(db, one.id, limit=2, offset=1)

    assert [x.id for x in got.sets] == sets[1:3] and got.sets_total == 3
    assert [o.id for o in got.orders] == orders[1:3] and got.orders_total == 3
