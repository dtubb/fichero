"""A region's free key/value attributes, and the lines under it inheriting them, in PAGE XML (#6749)."""

from __future__ import annotations

from lxml import etree

from fichero_server.formats import round_trip, write_page
from fichero_server.formats.harness import PageSegment, SourcePage

SQUARE = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.2], [0.1, 0.2]]
ATTRS = {"hand": "Hand A", "date": "1584", "note": "title; see {f. 2}"}


def _page() -> SourcePage:
    return SourcePage(producer="Fichero", image_name="p.jpg", image_size=(1000, 2000), segments=[
        PageSegment(kind="region", ref="r1", polygon=SQUARE, attributes=dict(ATTRS)),
        PageSegment(kind="line", ref="l1", parent_ref="r1", polygon=SQUARE, baseline=[[0.1, 0.15], [0.9, 0.15]],
                    readings=[("transcription", "spine")]),
    ])


def test_a_regions_attributes_survive_page_xml():
    returned, _report = round_trip("pagexml", _page())
    got = {s.ref: s for s in returned.segments}
    assert got["r1"].attributes == ATTRS
    assert got["l1"].attributes == {}


def test_page_xml_writes_the_attributes_in_custom_without_foreign_leftovers():
    data, _report = write_page("pagexml", _page())
    region = next(el for el in etree.fromstring(data).iter() if isinstance(el, etree._Element)
                  and isinstance(el.tag, str) and etree.QName(el).localname == "TextRegion")
    assert "fichero-attributes" in region.get("custom")
    returned, _ = round_trip("pagexml", _page())
    assert "fichero-attributes" not in str({s.ref: s.foreign for s in returned.segments})
