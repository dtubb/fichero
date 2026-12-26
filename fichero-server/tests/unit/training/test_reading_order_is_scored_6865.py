"""readers.page.order-is-scored (#6865): the share of ground-truth neighbours a run keeps in order, per page.

WHY: a reader at 3% on given lines gave a page 26 to 32% wrong when the columns interleaved; no figure told the order
from the reading. `read_whole_page` now reports `order_kept`: for each pair of lines that follow each other in the
checked page, whether the run puts the line found over the first before the line found over the second.
"""
from __future__ import annotations

from fichero_server.training import evaluation


def _box(x0, y0, x1, y1):
    return {"polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]}


def _page(boxes):
    return {"lines": [{**_box(*b), "text": f"line {i}"} for i, b in enumerate(boxes)]}


def test_a_page_read_column_by_column_keeps_every_neighbour_in_order():
    boxes = [(0, 0, 40, 45), (0, 48, 40, 93), (60, 0, 100, 45), (60, 48, 100, 93)]
    found = [{**_box(*b), "id": f"f{i}"} for i, b in enumerate(boxes)]
    got = evaluation.read_whole_page(_page(boxes), found, lambda lines, frame: [f"line {i}" for i in range(4)])
    assert got["order_kept"] == {"kept": 3, "pairs": 3, "share": 1.0}


def test_neighbours_the_run_puts_the_wrong_way_round_are_not_kept(monkeypatch):
    boxes = [(0, 0, 40, 10), (0, 12, 40, 22), (0, 24, 40, 34)]
    found = [{**_box(*b), "id": f"f{i}"} for i, b in enumerate(boxes)]
    monkeypatch.setattr(evaluation, "page_reading_order", lambda lines: [1, 0, 2])  # the run reads 1, 0, 2
    got = evaluation.read_whole_page(_page(boxes), found, lambda lines, frame: [f"line {i}" for i in range(3)])
    assert got["order_kept"] == {"kept": 1, "pairs": 2, "share": 0.5}  # the pair (0,1) is swapped; the pair (1,2) is kept
