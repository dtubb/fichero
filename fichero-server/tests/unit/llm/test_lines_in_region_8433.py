"""Line detection inside chosen regions (`segmentation.lines-in-region`, #8433).

A person names one or more regions of a page (or 'all regions'); the finder runs on each region's cut picture, what it
finds is carried back to the page's pixels, lines are ordered by their region's reading order, and only the chosen
regions' lines are replaced: every other region's lines stay as they were.
"""

from __future__ import annotations

import pytest
from PIL import Image

from fichero_server.llm import region_lines


def _region(rid: str, x: float, y: float, w: float, h: float) -> dict:
    return {"id": rid, "rect": [x, y, w, h]}


def test_the_crop_offset_maps_a_line_back_to_page_pixels(tmp_path, monkeypatch):
    page = tmp_path / "page.png"
    Image.new("RGB", (200, 100), "white").save(page)

    def finder(cut, **_):
        return {"lines": [{"polygon": [[1, 1], [10, 1], [10, 9], [1, 9]], "baseline": [[1, 8], [10, 8]]}]}

    result = region_lines.segment_in_regions(page, [_region("r1", 0.5, 0.5, 0.5, 0.5)], finder)
    line = result["lines"][0]
    # the cut starts at pixel (100, 50); a point (1, 1) in the cut is (101, 51) on the page
    assert line["polygon"] == [[101, 51], [110, 51], [110, 59], [101, 59]]
    assert line["baseline"] == [[101, 58], [110, 58]]
    assert line["region"] == "r1"


def test_choosing_regions_by_id_selects_only_those(tmp_path):
    rects = [_region("a", 0.0, 0.0, 0.5, 0.5), _region("b", 0.5, 0.0, 0.5, 0.5), _region("c", 0.0, 0.5, 1.0, 0.5)]
    assert [r["id"] for r in region_lines.choose_regions(rects, ["c", "a"])] == ["a", "c"]
    assert [r["id"] for r in region_lines.choose_regions(rects, None)] == ["a", "b", "c"]
    assert [r["id"] for r in region_lines.choose_regions(rects, "all")] == ["a", "b", "c"]


def test_an_unknown_region_id_fails_loudly():
    with pytest.raises(ValueError, match="nope"):
        region_lines.choose_regions([_region("a", 0.0, 0.0, 1.0, 1.0)], ["nope"])


def test_only_the_chosen_regions_lines_are_replaced():
    existing = [
        {"id": "old-a", "region": "a", "polygon": [[0, 0], [1, 0], [1, 1]]},
        {"id": "old-b", "region": "b", "polygon": [[5, 5], [6, 5], [6, 6]]},
    ]
    found = [{"id": "new-a", "region": "a", "polygon": [[2, 2], [3, 2], [3, 3]]}]
    merged = region_lines.replace_lines_in_regions(existing, found, ["a"], ["a", "b"])
    assert [line["id"] for line in merged] == ["old-b", "new-a"]
    assert merged[0] is existing[1]  # the other region's line is the same object, untouched


def test_lines_follow_the_reading_order_of_their_regions():
    # Two columns side by side on a right-to-left page: the right column is read first.
    left = _region("left", 0.0, 0.0, 0.5, 1.0)
    right = _region("right", 0.5, 0.0, 0.5, 1.0)
    ordered = [r["id"] for r in region_lines.ordered_regions([left, right], direction="rtl")]
    assert ordered == ["right", "left"]
    assert [r["id"] for r in region_lines.ordered_regions([left, right], direction="ltr")] == ["left", "right"]

    lines = [
        {"id": "l1", "region": "left", "polygon": [[0, 0]]},
        {"id": "r1", "region": "right", "polygon": [[60, 0]]},
        {"id": "r2", "region": "right", "polygon": [[60, 5]]},
    ]
    merged = region_lines.replace_lines_in_regions([], lines, ["left", "right"], ordered)
    assert [line["id"] for line in merged] == ["r1", "r2", "l1"]


def test_the_page_finder_is_given_only_the_chosen_regions(monkeypatch):
    from fichero_server.db import db_manager
    from fichero_server.workflows.tools import page_source

    regions = [_region("a", 0.0, 0.0, 0.5, 0.5), _region("b", 0.5, 0.0, 0.5, 0.5)]
    monkeypatch.setattr(page_source, "page_direction", lambda library_path, doc_id: {})
    monkeypatch.setattr(db_manager, "get_database", lambda library_path: None)
    monkeypatch.setattr(region_lines, "person_regions", lambda db, doc_id: regions)

    kw = page_source.page_finder_kw("/lib", "doc", region_ids=["b"])
    assert [r["id"] for r in kw["regions"]] == ["b"]
