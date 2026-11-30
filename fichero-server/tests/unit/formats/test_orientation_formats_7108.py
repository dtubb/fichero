"""A segment's text orientation in PAGE XML and ALTO (`source.segment.text-orientation`, #7108).

The model's number is degrees clockwise the text is turned from upright; both formats write the angle
that corrects it, which is its negative (PAGE `orientation`: clockwise to correct, negative = anti-clockwise;
ALTO `ROTATION`: degrees the content is turned counter-clockwise). Every assertion reads the FILE with lxml
or compares against the number the test built, never against what our other end produced.
"""

from __future__ import annotations

import pytest
from lxml import etree

from fichero_server.formats import read_page, round_trip, write_page
from fichero_server.formats.harness import PageSegment, SourcePage

SQUARE = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.2], [0.1, 0.2]]


def _page(region_turn=None, line_turn=None, region=True) -> SourcePage:
    segments = []
    if region:
        segments.append(PageSegment(kind="region", ref="r1", polygon=SQUARE, orientation=region_turn))
    segments.append(PageSegment(
        kind="line", ref="l1", parent_ref="r1" if region else None, polygon=SQUARE,
        baseline=[[0.1, 0.15], [0.9, 0.15]], readings=[("transcription", "spine")], orientation=line_turn,
    ))
    return SourcePage(producer="Fichero", image_name="p.jpg", image_size=(1000, 2000), segments=segments)


def _by_ref(page: SourcePage) -> dict[str, PageSegment]:
    return {s.ref: s for s in page.segments}


def _root(data: bytes):
    return etree.fromstring(data)


def _named(root, name: str) -> list:
    return [el for el in root.iter() if isinstance(el.tag, str) and etree.QName(el).localname == name]


@pytest.mark.parametrize("turn", [90, 180, 270, 12.5])
def test_a_region_and_a_line_keep_their_orientation_through_page_xml(turn):
    returned, _report = round_trip("pagexml", _page(region_turn=turn, line_turn=(turn + 90) % 360))
    got = _by_ref(returned)
    assert got["r1"].orientation == pytest.approx(turn)
    assert got["l1"].orientation == pytest.approx((turn + 90) % 360)


def test_page_xml_writes_the_angle_that_corrects_the_turn_on_the_region():
    data, _report = write_page("pagexml", _page(region_turn=90))
    region = _named(_root(data), "TextRegion")[0]
    assert float(region.get("orientation")) == -90


def test_a_page_xml_line_has_no_orientation_attribute_so_it_is_written_in_custom():
    # PAGE's TextLineType has no `orientation`; writing one fails the validation `write_page` runs.
    data, _report = write_page("pagexml", _page(line_turn=90))
    line = _named(_root(data), "TextLine")[0]
    assert line.get("orientation") is None
    assert "orientation" in line.get("custom")


def test_page_xml_reads_a_regions_orientation_and_reading_orientation_together():
    xml = (
        b'<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"><Page imageFilename="p.jpg" '
        b'imageWidth="1000" imageHeight="2000"><TextRegion id="r1" orientation="-30" readingOrientation="-60">'
        b'<Coords points="100,100 900,100 900,200 100,200"/></TextRegion>'
        b'<TextRegion id="r2" readingOrientation="-90"><Coords points="100,300 900,300 900,400 100,400"/></TextRegion>'
        b'</Page></PcGts>'
    )
    got = _by_ref(read_page("pagexml", xml))
    assert got["r1"].orientation == pytest.approx(90)
    assert got["r2"].orientation == pytest.approx(90)


@pytest.mark.parametrize("degrees", ["nan", "inf", "-inf", "abc"])
def test_page_xml_drops_a_line_orientation_that_is_not_a_finite_number(degrees):
    xml = (
        b'<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"><Page imageFilename="p.jpg" '
        b'imageWidth="1000" imageHeight="2000"><TextRegion id="r1"><Coords points="0,0 900,0 900,900 0,900"/>'
        b'<TextLine id="l1" custom="fichero-orientation {degrees:' + degrees.encode() + b';}">'
        b'<Coords points="100,100 900,100 900,200 100,200"/></TextLine></TextRegion></Page></PcGts>'
    )
    got = _by_ref(read_page("pagexml", xml))
    assert got["l1"].orientation is None


@pytest.mark.parametrize("turn", [90, 270, 12.5])
def test_a_region_keeps_its_orientation_through_alto_as_rotation(turn):
    data, _report = write_page("alto", _page(region_turn=turn))
    block = _named(_root(data), "TextBlock")[0]
    assert float(block.get("ROTATION")) % 360 == pytest.approx((-turn) % 360)
    returned = read_page("alto", data)
    assert _by_ref(returned)["r1"].orientation == pytest.approx(turn)


def test_a_line_with_no_region_keeps_its_orientation_in_alto_on_the_block_invented_around_it():
    returned, _report = round_trip("alto", _page(line_turn=90, region=False))
    assert _by_ref(returned)["l1"].orientation == pytest.approx(90)


def test_a_line_that_differs_from_its_regions_block_is_a_reported_loss_in_alto():
    # ALTO's TextLine has no ROTATION, so a line cannot differ from its block; the loss is said.
    _data, report = write_page("alto", _page(region_turn=0, line_turn=90))
    assert any("orientation" in note.what for note in report.losses)


def test_a_file_through_the_library_keeps_its_orientation_on_the_segment_and_exports_it_again(db, client, tmp_path):
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.models import DocType, Document, FileType, Status
    from fichero_server.page_export import page_from_library
    from tests.unit.api.test_segment_inspect import _of_kind

    doc = Document(name="spine", doc_type=DocType.file, file_type=FileType.image, path="/p/spine.jpg", status=Status.completed)
    db.save(doc)
    xml = (
        '<PcGts xmlns="http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"><Page imageFilename="spine.jpg" '
        'imageWidth="1000" imageHeight="2000"><TextRegion id="r1" orientation="-90">'
        '<Coords points="100,100 900,100 900,400 100,400"/>'
        '<TextLine id="l1" custom="fichero-orientation {degrees:180;}"><Coords points="100,100 900,100 900,200 100,200"/>'
        '<Baseline points="100,190 900,190"/><TextEquiv><Unicode>spine</Unicode></TextEquiv></TextLine>'
        '</TextRegion></Page></PcGts>'
    )
    path = tmp_path / "spine7108.page.xml"
    path.write_text(xml)
    boot = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
    registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(path)}, boot)

    region = _of_kind(client, doc.id, "region")[0]
    line = _of_kind(client, doc.id, "line")[0]
    assert region["orientation"] == 90
    assert line["orientation"] == 180
    exported = {s.kind: s.orientation for s in page_from_library(db, doc.id)[0].segments}
    assert exported == {"region": 90, "line": 180}
