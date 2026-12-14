"""The Reader's page follows the reading order it is asked for (#6576): `reader.order.switchable`.

`GET /view/document/{id}?order=<order id>` derives that page's text and line map in the named order;
without it the page keeps the working order's stored text.
"""
from __future__ import annotations

from fichero_server.actions.registry import registry
from fichero_server.models.reading_orders import ReadingOrderEntry
from fichero_server.api.routes.document.segment_readings import document_text
from tests.unit.api.test_page_text_follows_the_file import BOOT
from tests.unit.api.test_reader_line_map import _view
from tests.unit.api.test_where_the_readers_disagree_5665 import _lines, _page, _read


def _page_with_three_lines(db):
    page, pass_row = _page(db)
    lines = _lines(db, page, pass_row, 3)
    for line, text in zip(lines, ("first line", "second line", "third line"), strict=True):
        _read(db, page, line, text)
    return page, pass_row, lines


def _order_with_last_line_first(db, page, pass_row, lines):
    made = registry.invoke(db, "reading_order.create", {
        "document_id": page.id, "pass_id": pass_row.id, "name": "Mine", "kind": "imposed", "seed_from_pass": True,
    }, BOOT)
    assert made.ok, made
    order_id = made.result["order_id"]
    last = next(e for e in db.all(ReadingOrderEntry) if e.order_id == order_id and e.segment_id == lines[-1].id)
    placed = registry.invoke(db, "reading_order.place", {
        "order_id": order_id, "segment_id": last.segment_id, "after_entry_id": None,
    }, BOOT)
    assert placed.ok, placed
    return order_id


def test_a_page_asked_for_an_order_reads_in_that_order(db, client):
    page, pass_row, lines = _page_with_three_lines(db)
    order_id = _order_with_last_line_first(db, page, pass_row, lines)

    plain, _ = _view(client, page.id)
    followed, _ = _view(client, f"{page.id}?order={order_id}")

    shown = followed["pages"][0]
    assert shown["content"] == document_text(db, page.id, order=order_id).text
    assert shown["content"].startswith("third line")
    assert not plain["pages"][0]["content"].startswith("third line"), "without an order the page is unchanged"
    assert [line["segment_id"] for line in shown["lines"]][0] == lines[-1].id
