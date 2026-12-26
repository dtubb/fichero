"""A rich PAGE file through a library and out again loses nothing it does not name (#8318).

The probe file carries what real producers write: ranked and scored TextEquivs, region types, tables, a
page-level language, a reading order with groups. Each test names one thing that file says.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from lxml import etree
from PIL import Image

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.formats import write_page
from fichero_server.formats.pagexml import read as read_pagexml
from fichero_server.models import ContentRepresentation, DocType, Document, FileType, Segment, Status
from fichero_server.page_export import page_from_library

pytestmark = pytest.mark.source_model

FIXTURES = Path(__file__).parent / "fixtures"
PAGE_PROBE = FIXTURES / "rich_page_probe.page.xml"
ALTO_PROBE = FIXTURES / "rich_alto_probe.alto.xml"
CTX = ActionContext(actor="historian", library_path=None, is_bootstrap=True)
NS = {"p": "http://schema.primaresearch.org/PAGE/gts/pagecontent/2019-07-15"}


def _import(db, tmp_path, source: Path, **document) -> Document:
    return _import_with_result(db, tmp_path, source, **document)[0]


def _import_with_result(db, tmp_path, source: Path, **document):
    image = tmp_path / "x.jpg"
    Image.new("L", (2000, 3000), 255).save(image)
    doc = Document(name="x.jpg", path=str(image), doc_type=DocType.file, file_type=FileType.image,
                   status=Status.completed, **document)
    db.save(doc)
    result = registry.invoke(db, "format.import", {"document_id": doc.id, "path": str(source)}, CTX)
    return db.get(Document, doc.id), result


def _line(db, doc, ref_text: str) -> Segment:
    for segment in db.query(Segment, document_id=doc.id):
        texts = [r.content for r in db.query(ContentRepresentation, segment_id=segment.id)]
        if ref_text in texts:
            return segment
    raise AssertionError(ref_text)


def _export(db, doc, name: str):
    page, _ = page_from_library(db, doc.id)
    data, report = write_page(name, page)
    return etree.fromstring(data), report


def test_page_reads_text_equivs_in_their_index_order():
    page = read_pagexml(PAGE_PROBE.read_bytes())
    line = next(s for s in page.segments if s.ref == "l_b1")
    assert [t for _k, t in line.readings] == ["Dns Petrus Canisius", "Dus Petrus Camsius"]
    assert line.reading_confidences == [0.80, 0.60]
    assert line.reading_confidence == 0.80


def test_the_first_ranked_text_equiv_is_the_one_that_counts_and_keeps_its_confidence(db, tmp_path):
    doc = _import(db, tmp_path, PAGE_PROBE)
    line = _line(db, doc, "Dns Petrus Canisius")
    rows = {r.content: r for r in db.query(ContentRepresentation, segment_id=line.id)}
    assert rows["Dns Petrus Canisius"].machine_confidence == 0.80
    assert rows["Dus Petrus Camsius"].machine_confidence == 0.60
    root, _report = _export(db, doc, "pagexml")
    equivs = root.xpath("//p:TextLine[@id and p:TextEquiv]", namespaces=NS)
    written = [(e.get("conf"), e.findtext("p:Unicode", namespaces=NS))
               for e in next(ln for ln in equivs if ln.xpath(".//p:Unicode[.='Dns Petrus Canisius']", namespaces=NS))
               .xpath("p:TextEquiv", namespaces=NS)]
    # the derived `expanded` twins (#6803) follow the written readings; they are not the file's
    written = [w for w in written if not w[1].startswith("Dominus")]
    assert written == [("0.80", "Dns Petrus Canisius"), ("0.60", "Dus Petrus Camsius")]


def test_alto_word_confidence_survives_a_library(db, tmp_path):
    doc = _import(db, tmp_path, ALTO_PROBE)
    confidences = sorted(r.machine_confidence for r in db.query(ContentRepresentation, document_id=doc.id)
                         if r.machine_confidence is not None)
    assert confidences, "no String@WC was kept"
    root, _ = _export(db, doc, "alto")
    written = sorted(float(s.get("WC")) for s in root.iter("{*}String") if s.get("WC"))
    assert 0.88 in written and 0.95 in written


def test_page_plain_text_is_a_regularised_reading_and_is_written_back_as_plain_text(db, tmp_path):
    page = read_pagexml(PAGE_PROBE.read_bytes())
    line = next(s for s in page.segments if s.ref == "l_b2")
    assert line.readings == [("transcription", "vnd ſo weiter"), ("normalized_text", "und so weiter")]
    doc = _import(db, tmp_path, PAGE_PROBE)
    segment = _line(db, doc, "und so weiter")
    rows = {r.content: r for r in db.query(ContentRepresentation, segment_id=segment.id)}
    assert (rows["und so weiter"].kind, rows["und so weiter"].level) == ("transcription", "regularised")
    root, _ = _export(db, doc, "pagexml")
    equivs = root.xpath("//p:TextLine[p:TextEquiv/p:Unicode='vnd ſo weiter']/p:TextEquiv", namespaces=NS)
    assert len(equivs) == 1
    assert equivs[0].findtext("p:PlainText", namespaces=NS) == "und so weiter"


def _not_imported(result) -> str:
    data = result.result
    return " | ".join(data.get("not_imported") or []) if isinstance(data, dict) else repr(data)


def test_a_page_that_states_a_language_gives_it_to_a_document_that_states_none(db, tmp_path):
    doc = _import(db, tmp_path, PAGE_PROBE)
    assert (doc.language, doc.script) == ("Latin", "Latn")
    assert doc.language_meta and doc.language_meta["source"] == "metadata"


def test_a_document_that_states_a_language_keeps_it(db, tmp_path):
    doc = _import(db, tmp_path, PAGE_PROBE, language="German")
    assert doc.language == "German"


def test_what_the_library_cannot_hold_of_the_page_probe_is_named_on_import(db, tmp_path):
    _doc, result = _import_with_result(db, tmp_path, PAGE_PROBE)
    named = _not_imported(result)
    for what in ("textLineOrder", "named-entity", "reading-order groups", "Comments"):
        assert what in named, (what, named)


def test_a_text_region_type_survives_a_library(db, tmp_path):
    doc = _import(db, tmp_path, PAGE_PROBE)
    assert sorted(s.kind_raw for s in db.query(Segment, document_id=doc.id) if s.kind_raw) == [
        "heading", "marginalia", "paragraph"]
    root, _ = _export(db, doc, "pagexml")
    types = sorted(r.get("type") for r in root.xpath("//p:TextRegion[@type]", namespaces=NS))
    assert types == ["heading", "marginalia", "paragraph"]


def test_a_table_cell_keeps_its_row_and_column_as_a_table_cell_role(db, tmp_path):
    doc = _import(db, tmp_path, PAGE_PROBE)
    root, report = _export(db, doc, "pagexml")
    roles = sorted((r.get("rowIndex"), r.get("columnIndex"))
                   for r in root.xpath("//p:TableCellRole", namespaces=NS))
    assert roles == [("0", "0"), ("0", "1")]
    assert not any("table" in loss.what for loss in report.losses)


def _line_text(db, doc, word: str) -> str:
    for segment in db.query(Segment, document_id=doc.id):
        if segment.kind != "line":
            continue
        for reading in db.query(ContentRepresentation, segment_id=segment.id):
            if word in reading.content:
                return reading.content
    raise AssertionError(word)


def test_a_latin_alto_line_is_not_read_right_to_left_because_the_document_was(db, tmp_path):
    doc = _import(db, tmp_path, ALTO_PROBE, direction="rtl")
    assert _line_text(db, doc, "Petrus") == "Dns Petrus Cani-"


def test_alto_hyphenation_alternatives_and_styles_are_written_back(db, tmp_path):
    doc, result = _import_with_result(db, tmp_path, ALTO_PROBE)
    named = _not_imported(result)
    assert "hyphenated word parts" in named and "named-entity tags" in named
    kinds = {s.kind_raw for s in db.query(Segment, document_id=doc.id)}
    assert "Petrus Canisius" not in kinds
    root, _ = _export(db, doc, "alto")
    strings = {s.get("CONTENT"): s for s in root.iter("{*}String")}
    assert (strings["Cani-"].get("SUBS_TYPE"), strings["Cani-"].get("SUBS_CONTENT")) == ("HypPart1", "Canisius")
    assert strings["sius"].get("SUBS_TYPE") == "HypPart2"
    assert strings["Cani-"].getnext().tag.endswith("HYP")
    assert [a.text for a in strings["Dns"].iter("{*}ALTERNATIVE")] == ["Dominus"]
    assert strings["Dns"].get("STYLEREFS")
    assert root.find(".//{*}TextStyle").get("FONTSTYLE") == "bold"


def test_a_region_keeps_its_text_line_order(db, tmp_path):
    source = tmp_path / "order.page.xml"
    source.write_text(PAGE_PROBE.read_text(encoding="utf-8").replace(
        '<TextRegion id="r_body" type="paragraph"', '<TextRegion id="r_body" textLineOrder="right-to-left" type="paragraph"'),
        encoding="utf-8")
    doc = _import(db, tmp_path, source)
    assert [s.line_progression for s in db.query(Segment, document_id=doc.id) if s.line_progression] == ["rtl"]
    root, _ = _export(db, doc, "pagexml")
    assert root.xpath("//p:TextRegion[@id and @textLineOrder='right-to-left']/@type", namespaces=NS) == ["paragraph"]


def test_what_a_library_cannot_write_back_of_the_page_probe_is_named_on_export(db, tmp_path):
    doc = _import(db, tmp_path, PAGE_PROBE)
    _root, report = _export(db, doc, "pagexml")
    named = " | ".join(loss.what for loss in report.losses)
    for what in ("page textLineOrder", "Comments", "reading-order groups"):
        assert what in named, (what, named)
