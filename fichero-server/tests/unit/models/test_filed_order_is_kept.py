"""Canvas organize, Stage 1 (docs/contributor_manual/specs/ui/canvas-organize.md, section A)."""
from __future__ import annotations

from fastapi import HTTPException
from fichero_server.models import DocType
import pytest
from ._organize_fixtures import _add, _doc, _filed, _link, _node, _order, _person, _run, _segment, _two_folders, EIGHT  # noqa: F401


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


def test_the_filed_order_reads_ids_only_and_pages(db, monkeypatch):
    import asyncio

    from fichero_server.api.routes.document.organize import filed_order, folder_filed_order
    from fichero_server.models import Document

    one, two, a, b = _two_folders(db)
    pages = [_node(db, DocType.page, f"p{i}", one.id, sort_order=10 + i) for i in range(5)]
    expected = [a.id, *(p.id for p in pages)]
    real = db.query

    def guarded(model, **filters):
        assert model is not Document, "the filed order reads ids and sort keys, not whole Document rows"
        return real(model, **filters)

    monkeypatch.setattr(db, "query", guarded)
    assert filed_order(db, one.id) == expected
    monkeypatch.undo()

    got = asyncio.run(folder_filed_order(one.id, None, limit=2, offset=1, x_fichero_library_path=None, db=db))
    assert got.model_dump() == {"folder_id": one.id, "ids": expected[1:3], "total": 6, "withheld": 0}
