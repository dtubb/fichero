"""Regions and lines come in reading order from where they are, not in the order a segmenter listed them.

WHY: a page's regions were saved in the order the segmenter listed them: Kraken lists regions by type then its own order, so
the Order tab's Region 1 was not the top block and the Reader text followed. Invented geometry, no model: a header over two columns, a margin note, a right-to-left page, a
vertical page, and Kraken's payload end to end.
"""

from __future__ import annotations

import random

from fichero_server.media.layout_order import order_payload, reading_order


def test_top_down_then_left_to_right_whatever_order_they_were_listed_in():
    boxes = {"title": (0, 0, 100, 10), "left": (0, 20, 45, 100), "right": (55, 20, 100, 100), "foot": (0, 110, 100, 120)}
    names = list(boxes)
    for seed in range(20):
        shuffled = names[:]
        random.Random(seed).shuffle(shuffled)
        got = reading_order([boxes[n] for n in shuffled])
        assert [shuffled[i] for i in got] == ["title", "left", "right", "foot"]


def test_columns_are_read_column_by_column_not_row_by_row():
    boxes = [(0, 0, 40, 45), (0, 48, 40, 93), (60, 0, 100, 45), (60, 48, 100, 93)]   # two columns, aligned paragraphs
    assert reading_order(boxes) == [0, 1, 2, 3]


def test_right_to_left_pages_take_their_columns_from_the_right():
    boxes = [(0, 0, 40, 100), (60, 0, 100, 100)]
    assert reading_order(boxes, direction="rtl") == [1, 0]
    assert reading_order(boxes, direction="ttb") == [1, 0]
    assert reading_order(boxes, direction="ttb-lr") == [0, 1]


def test_marginalia_come_after_the_body_block_they_sit_beside():
    boxes = [(0, 0, 70, 40), (0, 50, 70, 90), (75, 45, 100, 85), (0, 100, 70, 140)]
    kinds = ["text", "text", "marginalia", "text"]
    got = reading_order(boxes, kinds=kinds)
    assert got == [0, 1, 2, 3], "the margin note sits beside block 1, so it follows block 1"


def test_a_payload_comes_out_with_regions_then_their_lines_in_order():
    def poly(x0, y0, x1, y1):
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    payload = {"width": 1000, "height": 1000, "regions": [
        {"id": "low", "type": "text", "polygon": poly(0, 500, 900, 900)},
        {"id": "high", "type": "text", "polygon": poly(0, 50, 900, 400)}],
        "lines": [
            {"region": "low", "polygon": poly(0, 700, 900, 760), "baseline": []},
            {"region": "low", "polygon": poly(0, 520, 900, 580), "baseline": []},
            {"region": "high", "polygon": poly(0, 200, 900, 260), "baseline": []},
            {"region": "high", "polygon": poly(0, 60, 900, 120), "baseline": []}]}
    out = order_payload(payload)
    assert [r["id"] for r in out["regions"]] == ["high", "low"]
    assert [line["polygon"][0][1] for line in out["lines"]] == [60, 200, 520, 700]


def test_a_payload_with_nothing_to_order_is_left_as_it_is():
    payload = {"width": 10, "height": 10, "regions": [], "lines": []}
    assert order_payload(payload) is payload


def test_find_regions_geometry_lists_regions_and_their_lines_in_reading_order():
    """Through `geometry_from_segmentation`: the order Find Regions saves (the Order tab's, the Reader's)."""
    from fichero_server.llm.kraken_runtime import geometry_from_segmentation
    from fichero_server.media.ocr_geometry import OCRGeometryLevel

    def poly(x0, y0, x1, y1):
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    payload = {"width": 1000, "height": 1000, "regions": [
        {"id": "second", "type": "text", "polygon": poly(50, 520, 900, 900)},
        {"id": "first", "type": "text", "polygon": poly(50, 50, 900, 400)}],
        "lines": [
            {"region": "second", "polygon": poly(60, 560, 880, 620), "baseline": []},
            {"region": "first", "polygon": poly(60, 80, 880, 140), "baseline": []}]}
    result = geometry_from_segmentation(payload)
    regions = [b for b in result.boxes if b.level is OCRGeometryLevel.REGION]
    lines = [b for b in result.boxes if b.level is OCRGeometryLevel.LINE]
    assert [round(b.bbox[1], 2) for b in regions] == [0.05, 0.52], "the top block is region 1"
    assert [round(b.bbox[1], 2) for b in lines] == [0.08, 0.56], "and its line comes first"
    assert [b.metadata["line_index"] for b in lines] == [0, 1]


def test_the_read_path_joins_its_transcript_in_reading_order(monkeypatch):
    """`recognize_to_geometry`: the text a Read saves follows the order too, not the segmenter's."""
    from fichero_server.llm import kraken_runtime

    def poly(x0, y0, x1, y1):
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    payload = {"width": 1000, "height": 1000, "regions": [
        {"id": "second", "type": "text", "polygon": poly(50, 520, 900, 900)},
        {"id": "first", "type": "text", "polygon": poly(50, 50, 900, 400)}],
        "lines": [
            {"region": "second", "polygon": poly(60, 560, 880, 620), "baseline": [], "text": "The second block's line"},
            {"region": "first", "polygon": poly(60, 80, 880, 140), "baseline": [], "text": "The first block's first line"}]}
    monkeypatch.setattr(kraken_runtime, "recognize_lines", lambda *args, **kwargs: payload)
    result = kraken_runtime.recognize_to_geometry("page.png", "model.mlmodel")
    assert result.text == "The first block's first line\nThe second block's line"
    lines = [b for b in result.boxes if b.text]
    assert [b.text for b in lines] == ["The first block's first line", "The second block's line"]
    assert lines[0].char_start == 0 and lines[1].char_start == len("The first block's first line") + 1


def test_plain_find_lines_orders_an_rtl_page_right_to_left(monkeypatch):
    """`segment_to_geometry` passes the page's direction on: two columns of an rtl page come right column first."""
    from fichero_server.llm import kraken_runtime

    def poly(x0, y0, x1, y1):
        return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
    payload = {"width": 1000, "height": 1000, "regions": [], "lines": [
        {"region": None, "polygon": poly(50, 100, 400, 800), "baseline": []},      # left column
        {"region": None, "polygon": poly(600, 100, 950, 800), "baseline": []}]}   # right column
    monkeypatch.setattr(kraken_runtime, "segment_lines", lambda *args, **kwargs: payload)
    rtl = kraken_runtime.segment_to_geometry("page.png", direction="rtl")
    ltr = kraken_runtime.segment_to_geometry("page.png")
    assert [round(b.bbox[0], 2) for b in rtl.boxes] == [0.6, 0.05]
    assert [round(b.bbox[0], 2) for b in ltr.boxes] == [0.05, 0.6]


# The three layouts measured on two-column corpus pages (#6823, #6080), as boxes on a 1000 x 1000 page.
def _lines_in_two_columns(gutter: float, *, gap_at: float | None = None) -> list[tuple[float, float, float, float]]:
    """Lines of two columns side by side, each line level with its neighbour across the gutter; `gap_at` puts a
    paragraph break at that height in both columns at once."""
    left, right, boxes = (50, 500 - gutter / 2), (500 + gutter / 2, 950), []
    y = 50.0
    while y < 950:
        boxes += [(left[0], y, left[1], y + 30), (right[0], y, right[1], y + 30)]
        y += 40 + (80 if gap_at is not None and abs(y - gap_at) < 20 else 0)
    return boxes


def test_lines_level_across_the_gutter_are_read_one_column_then_the_other():
    """Layout 1: the page read line by line across both columns, because a paragraph break level in both columns is
    wider than the gutter."""
    boxes = _lines_in_two_columns(20, gap_at=500)
    got = reading_order(boxes)
    left = [i for i in got if boxes[i][0] < 500]
    assert got == left + [i for i in got if boxes[i][0] > 500], "every left-column line before any right-column line"
    assert [boxes[i][1] for i in left] == sorted(boxes[i][1] for i in left)


def test_blocks_broken_at_the_same_height_are_read_a_whole_column_at_a_time():
    """Layout 2: half a column at a time, because both columns break at mid-page and the break is wider than the gutter."""
    boxes = [(50, 50, 470, 450), (50, 550, 470, 950), (530, 50, 950, 450), (530, 550, 950, 950)]
    assert reading_order(boxes) == [0, 1, 2, 3]


def test_right_to_left_columns_broken_at_the_same_height_take_the_right_column_whole_first():
    """Layout 3: right-to-left columns, the right column to its foot before the left."""
    boxes = [(50, 50, 470, 450), (50, 550, 470, 950), (530, 50, 950, 450), (530, 550, 950, 950)]
    assert reading_order(boxes, direction="rtl") == [2, 3, 0, 1]


def test_a_payload_of_lines_in_no_region_comes_out_column_by_column():
    """Through `order_payload`, as Kraken's lines with no region come: the transcript's lines, not only the boxes."""
    boxes = _lines_in_two_columns(20, gap_at=500)
    payload = {"width": 1000, "height": 1000, "regions": [], "lines": [
        {"region": None, "polygon": [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], "baseline": []} for x0, y0, x1, y1 in boxes]}
    xs = [line["polygon"][0][0] for line in order_payload(payload)["lines"]]
    assert xs == sorted(xs), "the left column's lines, then the right column's"


def test_a_short_line_beside_a_column_does_not_make_the_page_two_columns():
    """A page number off to the side of one column is not a column: it comes where it sits, at the foot."""
    boxes = [(50, y, 700, y + 30) for y in range(50, 900, 40)] + [(850, 950, 900, 980)]
    assert reading_order(boxes) == list(range(len(boxes)))


def test_order_kept_is_the_share_of_reference_neighbours_still_next_to_each_other():
    """The corpus measure's order figure: how many of the checked text's line-to-next-line steps the read kept."""
    from fichero_server.media.layout_order import order_kept

    reference = ["l1", "l2", "l3", "r1", "r2", "r3"]
    assert order_kept(reference, reference) == 1.0
    interleaved = ["l1", "r1", "l2", "r2", "l3", "r3"]
    assert order_kept(reference, interleaved) == 0.0
    half = ["l1", "l2", "r1", "r2", "l3", "r3"]
    assert order_kept(reference, half) == 2 / 5     # l1>l2 and r1>r2 kept; l2>l3, l3>r1 and r2>r3 lost
    assert order_kept(reference, ["l1", "l2"]) == 1 / 5, "a line the read lost breaks its steps"
    assert order_kept(["only"], ["only"]) == 1.0
