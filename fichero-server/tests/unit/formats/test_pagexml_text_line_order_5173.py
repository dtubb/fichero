"""PAGE XML's `textLineOrder` says which way a vertical page's columns advance (#5173).

Spec: `languages-scripts-signs.md` -- `source.dir.ttb-lr`.

WHY: PAGE says a vertical line with `readingDirection="top-to-bottom"`, and which way the columns
succeed with `textLineOrder` on the region or the page. Read without `textLineOrder`, a Mongolian
page (`left-to-right`) and a Chinese page (`right-to-left`) both arrive as `ttb`, so the Mongolian
one is laid out with its columns reversed; written without it, a `ttb-lr` page leaves Fichero as a
Chinese-ordered one and nothing says so.

The files below are written by us, in PAGE's own vocabulary; no Mongolian PAGE file with a stated
licence is in the corpus yet (the spec line says so).
"""

from __future__ import annotations

import pytest
from lxml import etree

from fichero_server.formats import read_page, round_trip, write_page
from fichero_server.formats.harness import PageSegment, SourcePage

pytestmark = pytest.mark.source_model

NS = "http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"


def _file(page_attrs: str = "", region_attrs: str = "", line_attrs: str = "") -> bytes:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="{NS}">
  <Metadata><Creator>test</Creator><Created>2026-12-15T00:00:00</Created><LastChange>2026-12-15T00:00:00</LastChange></Metadata>
  <Page imageFilename="p.jpg" imageWidth="1000" imageHeight="2000" {page_attrs}>
    <TextRegion id="r1" {region_attrs}>
      <Coords points="100,100 900,100 900,1900 100,1900"/>
      <TextLine id="l1" {line_attrs}>
        <Coords points="100,100 200,100 200,1900 100,1900"/>
        <TextEquiv><Unicode>ᠮᠣᠩᠭᠣᠯ</Unicode></TextEquiv>
      </TextLine>
    </TextRegion>
  </Page>
</PcGts>
""".encode()


def _read(data: bytes) -> tuple[SourcePage, dict[str, PageSegment]]:
    page = read_page("pagexml", data)
    return page, {s.ref: s for s in page.segments}


class TestOnImport:
    def test_a_vertical_region_whose_lines_succeed_left_to_right_is_ttb_lr(self):
        _page, by_ref = _read(_file(
            region_attrs='readingDirection="top-to-bottom" textLineOrder="left-to-right"',
        ))

        assert by_ref["r1"].direction == "ttb-lr"

    def test_its_line_takes_the_column_order_its_region_states(self):
        """A `TextLine` has no `textLineOrder` of its own: the nearest element above that states
        one decides."""
        _page, by_ref = _read(_file(
            region_attrs='readingDirection="top-to-bottom" textLineOrder="left-to-right"',
            line_attrs='readingDirection="top-to-bottom"',
        ))

        assert by_ref["l1"].direction == "ttb-lr"

    def test_the_pages_own_order_reaches_the_page_and_a_region_that_states_none(self):
        page, by_ref = _read(_file(
            page_attrs='readingDirection="top-to-bottom" textLineOrder="left-to-right"',
            region_attrs='readingDirection="top-to-bottom"',
        ))

        assert page.direction == "ttb-lr"
        assert by_ref["r1"].direction == "ttb-lr"

    @pytest.mark.parametrize("order", ['textLineOrder="right-to-left"', ""])
    def test_columns_right_to_left_or_unstated_stay_ttb(self, order):
        _page, by_ref = _read(_file(region_attrs=f'readingDirection="top-to-bottom" {order}'))

        assert by_ref["r1"].direction == "ttb"

    def test_a_horizontal_region_is_not_turned_by_its_line_order(self):
        """`left-to-right` lines whose order is also `left-to-right` is not a vertical page."""
        _page, by_ref = _read(_file(
            region_attrs='readingDirection="left-to-right" textLineOrder="left-to-right"',
        ))

        assert by_ref["r1"].direction == "ltr"


def _mongolian_page(region_direction: str | None = "ttb-lr") -> SourcePage:
    return SourcePage(
        producer="Fichero",
        image_name="p.jpg",
        image_size=(1000, 2000),
        direction=region_direction,
        segments=[
            PageSegment(
                kind="region", ref="r1", script="Mong", direction=region_direction,
                polygon=[[0.1, 0.05], [0.9, 0.05], [0.9, 0.95], [0.1, 0.95]],
            ),
            PageSegment(
                kind="line", ref="l1", parent_ref="r1", script="Mong", direction="ttb-lr",
                polygon=[[0.1, 0.05], [0.2, 0.05], [0.2, 0.95], [0.1, 0.95]],
                readings=[("transcription", "ᠮᠣᠩᠭᠣᠯ")],
            ),
        ],
    )


class TestOnExport:
    def test_a_ttb_lr_page_is_written_in_pages_two_attributes(self):
        data, _report = write_page("pagexml", _mongolian_page())

        root = etree.fromstring(data)
        page_el = root.find(f"{{{NS}}}Page")
        region = page_el.find(f"{{{NS}}}TextRegion")
        line = region.find(f"{{{NS}}}TextLine")
        for element in (page_el, region):
            assert element.get("readingDirection") == "top-to-bottom"
            assert element.get("textLineOrder") == "left-to-right"
        assert line.get("readingDirection") == "top-to-bottom"
        assert line.get("textLineOrder") is None, "PAGE has no textLineOrder on a TextLine"

    def test_it_comes_back_as_it_left_and_nothing_is_reported_lost(self):
        original = _mongolian_page()

        returned, report = round_trip("pagexml", original)

        by_ref = {s.ref: s for s in returned.segments}
        assert returned.direction == "ttb-lr"
        assert by_ref["r1"].direction == "ttb-lr"
        assert by_ref["l1"].direction == "ttb-lr"
        assert "direction" not in report.lost

    def test_a_line_alone_in_ttb_lr_is_reported_because_page_cannot_say_it(self):
        """The line's region states no direction, and a `TextLine` cannot carry the column order:
        the file says top to bottom only, and the report says what it could not."""
        _data, report = write_page("pagexml", _mongolian_page(region_direction=None))

        assert "direction" in report.lost
        assert any("ttb-lr" in loss.why for loss in report.losses)
