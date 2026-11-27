"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fastapi import HTTPException
from fichero_server.models import DocType
import pytest
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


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


def test_a_folder_of_two_thousand_segments_costs_a_bounded_number_of_queries(db):
    from fichero_server.api.routes.document.organize import relations_in_scope

    one, two, a, b = _two_folders(db)
    inside = [_segment(db, a, i / 4000) for i in range(2000)]
    far = _segment(db, b, 0.5)
    for seg in inside[:50]:
        _run(db, "typed_link.create", {"from_id": seg.id, "to_id": far.id, "link_type": "glosses"})
    counted = []
    real_execute, real_fetch = db._execute, db._execute_fetch_with_columns

    def counting_execute(sql, *args, **kwargs):
        counted.append(sql)
        return real_execute(sql, *args, **kwargs)

    def counting_fetch(sql, *args, **kwargs):
        counted.append(sql)
        return real_fetch(sql, *args, **kwargs)

    # query_in runs through _execute_fetch_with_columns, so both entry points are counted.
    db._execute, db._execute_fetch_with_columns = counting_execute, counting_fetch
    try:
        got = relations_in_scope(db, one.id, limit=10, offset=0)
    finally:
        del db._execute, db._execute_fetch_with_columns
    assert [(lk.from_id, lk.to_id, lk.count) for lk in got.links] == [(a.id, b.id, 50)]
    assert got.total == 1
    assert len(counted) <= 8, f"{len(counted)} queries for a 2,000 segment folder"
    assert relations_in_scope(db, one.id, limit=10, offset=5).total == 1
