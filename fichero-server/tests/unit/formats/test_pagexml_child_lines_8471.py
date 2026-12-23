"""A line with a child line (a gloss, an interlinear, a sub-line) exports to PAGE XML that validates (#8471).

PAGE 2019 has no `TextLine` inside a `TextLine`; the child is written as its own line in the region.
"""

from __future__ import annotations

from lxml import etree

from fichero_server.formats import PageSegment, SourcePage, read_page, write_page


def _page() -> SourcePage:
    box = lambda y: [[0.1, y], [0.9, y], [0.9, y + 0.05], [0.1, y + 0.05]]  # noqa: E731
    return SourcePage(image_size=(1000, 1000), segments=[
        PageSegment(kind="region", ref="r1"),
        PageSegment(kind="line", ref="l1", parent_ref="r1", polygon=box(0.1), readings=[("transcription", "main")]),
        PageSegment(kind="line", ref="l1g", parent_ref="l1", polygon=box(0.16), readings=[("transcription", "gloss")]),
        PageSegment(kind="line", ref="l2", parent_ref="r1", polygon=box(0.3), readings=[("transcription", "next")]),
    ])


def test_a_line_with_a_child_line_exports_valid_with_no_line_inside_a_line():
    data, _ = write_page("pagexml", _page())  # validated against the PAGE schema, or raises InvalidExport
    root = etree.fromstring(data)
    assert not [e for e in root.iter() if e.tag.endswith("}TextLine") and e.getparent().tag.endswith("}TextLine")]


def test_the_export_round_trips_to_the_same_lines():
    data, _ = write_page("pagexml", _page())
    back = {s.ref: s for s in read_page("pagexml", data).segments if s.kind == "line"}
    assert {r: s.readings for r, s in back.items()} == {
        "l1": [("transcription", "main")], "l1g": [("transcription", "gloss")], "l2": [("transcription", "next")]}
