"""The Reader lays a `ttb-lr` page out in columns that advance left to right (#5173).

Spec: `languages-scripts-signs.md` -- `source.dir.ttb-lr`.

WHY: the Reader drew `ttb` as `vertical-rl` and knew no other vertical direction, so a Mongolian
page, whose columns run left to right, came out as horizontal rows. If this regresses, a page whose
lines resolve `ttb-lr` is drawn as if it were English.

The PAGE file is written for this test (no Mongolian PAGE file with a stated licence is in the
corpus); it goes through the real `format.import`, the served page is read from `/view/document`,
and the page's own functions are cut from that HTML and run in node. On a machine with no node
(the test runners have none) the two script checks read the served script's own text instead, so
no check is skipped; the lines' directions and the style rules never need node.
"""

from __future__ import annotations

import shutil

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import registry
from fichero_server.models import DocType, Document, FileType, Status
from tests.unit.api.test_page_text_follows_the_file import BOOT
from tests.unit.api.test_reader_directions import _body
from tests.unit.api.test_reader_line_map import _node, _view

pytestmark = pytest.mark.source_model

NODE = shutil.which("node")

MONGOLIAN_PAGE = """<?xml version="1.0" encoding="UTF-8"?>
<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15">
  <Metadata><Creator>test</Creator><Created>2026-12-15T00:00:00</Created><LastChange>2026-12-15T00:00:00</LastChange></Metadata>
  <Page imageFilename="mongolian.jpg" imageWidth="1000" imageHeight="2000">
    <TextRegion id="r1" readingDirection="top-to-bottom" textLineOrder="left-to-right">
      <Coords points="100,100 900,100 900,1900 100,1900"/>
      <TextLine id="l1" readingDirection="top-to-bottom">
        <Coords points="100,100 200,100 200,1900 100,1900"/>
        <TextEquiv><Unicode>ᠮᠣᠩᠭᠣᠯ ᠪᠢᠴᠢᠭ</Unicode></TextEquiv>
      </TextLine>
      <TextLine id="l2" readingDirection="top-to-bottom">
        <Coords points="300,100 400,100 400,1900 300,1900"/>
        <TextEquiv><Unicode>ᠬᠦᠮᠦᠨ ᠪᠦᠷ</Unicode></TextEquiv>
      </TextLine>
    </TextRegion>
  </Page>
</PcGts>
"""


@pytest.fixture
def served(db, client, tmp_path):
    path = tmp_path / "mongolian.page.xml"
    path.write_text(MONGOLIAN_PAGE, encoding="utf-8")
    doc = Document(name="mongolian", doc_type=DocType.file, file_type=FileType.image,
                   path="/p/mongolian.jpg", status=Status.completed, metadata={"width": 1000, "height": 2000})
    db.save(doc)
    registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path)}, BOOT)
    return _view(client, doc.id)


def test_every_line_of_the_page_says_ttb_lr(served):
    payload, _html = served

    assert [line["direction"] for line in payload["pages"][0]["lines"]] == ["ttb-lr", "ttb-lr"]


def test_the_page_body_is_marked_ttb_lr_and_drawn_vertical_lr(served):
    payload, html = served

    assert 'data-direction="ttb-lr"] {\n            writing-mode: vertical-lr;' in html
    if NODE:
        body = _body(html, payload["pages"][0])
        assert body.startswith('<div class="transcript-page-body" data-direction="ttb-lr">')
    else:
        assert 'base === "ttb" || base === "ttb-lr" ? ` data-direction="${base}"`' in html


def test_a_ttb_page_is_still_vertical_rl(served):
    _payload, html = served

    assert 'data-direction="ttb"] {\n            writing-mode: vertical-rl;' in html


def test_a_regions_rule_starts_at_the_top_of_either_vertical_page(served):
    _payload, html = served
    start = html.index("function regionRuleSide(direction)")
    function = html[start:html.index("\n}\n", start) + 3]

    if NODE:
        sides = _node(function + 'console.log(JSON.stringify(["ttb-lr", "ttb", "rtl", "ltr"].map(regionRuleSide)));')
        assert sides == ["top", "top", "right", "left"]
    else:
        assert 'direction === "ttb" || direction === "ttb-lr" ? "top"' in function
