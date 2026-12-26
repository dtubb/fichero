"""TEI notes and word choices, hOCR encoding and page origin, PAGE whitespace readings (#8184)."""

from __future__ import annotations

import pytest

from fichero_server.formats import read_page, write_page

pytestmark = pytest.mark.source_model

TEI = (
    '<TEI xmlns="http://www.tei-c.org/ns/1.0"><teiHeader/><text><body><div><p>{}</p></div></body></text></TEI>'
)

#: Latin (MUFI long s, abbreviation), RTL, no-space, an abugida (Devanagari).
FAMILIES = [
    ("Petrus", "illegible", " filius Johannis"),
    ("ſancti", "NB", " ꝑ"),
    ("مرحبا", "ملاحظة", " بالعالم"),
    ("甲", "注", "乙"),
    ("राम", "टिप्पणी", "कथा"),
]


def _lines(data: str):
    page = read_page("tei", TEI.format(data).encode())
    return [r[1] for s in page.segments if s.kind == "line" for r in s.readings[:1]], page


@pytest.mark.parametrize(("before", "note", "after"), FAMILIES)
def test_text_after_an_editorial_note_survives(before, note, after):
    texts, _ = _lines(f"<lb/>{before}<note>{note}</note>{after}")
    assert texts == [(before + after).strip()]


@pytest.mark.parametrize(("before", "note", "after"), FAMILIES)
def test_a_note_inside_a_word_is_not_transcription(before, note, after):
    inside, _ = _lines(f"<lb/><w>{before}<note>{note}</note>{after.strip()}</w>")
    outside, _ = _lines(f"<lb/>{before}<note>{note}</note>{after.strip()}")
    assert inside == outside
    assert note not in inside[0]


@pytest.mark.parametrize(("abbr", "expan"), [("dñs", "dominus"), ("ſcī", "ſancti"), ("كتب", "كتاب"), ("राम्", "रामः")])
def test_a_choice_in_a_word_keeps_its_other_side(abbr, expan):
    def kept(body):
        texts, page = _lines(f"<lb/>{body}")
        records = [r for s in page.segments for r in s.foreign.get("tei-choice", [])]
        return texts, records

    bare = f"<choice><abbr>{abbr}</abbr><expan>{expan}</expan></choice>"
    bare_texts, bare_records = kept(bare)
    word_texts, word_records = kept(f"<w>{bare}</w>")
    nested_texts, nested_records = kept(f"<w><hi>{bare}</hi></w>")
    assert bare_records and expan in str(bare_records)
    assert word_texts == bare_texts == nested_texts == [abbr]
    assert len(word_records) == len(nested_records) == len(bare_records)
    assert expan in str(word_records) and expan in str(nested_records)


def _hocr(text: str, head: str = "", origin=(0, 0)) -> bytes:
    ox, oy = origin
    return (
        f'<html><head>{head}</head><body><div class="ocr_page" title="bbox {ox} {oy} {ox + 200} {oy + 200}">'
        f'<span class="ocrx_word" title="bbox {ox + 10} {oy + 20} {ox + 40} {oy + 40}">{text}</span></div></body></html>'
    ).encode()


@pytest.mark.parametrize("text", ["漢字", "مرحبا", "ſancti ꝑ", "राम"])
def test_undeclared_utf8_hocr_reads_like_declared(text):
    def word(data):
        return next(s for s in read_page("hocr", data).segments if s.kind == "word").readings[0][1]

    assert word(_hocr(text)) == word(_hocr(text, '<meta charset="utf-8">')) == text


def test_hocr_boxes_do_not_depend_on_the_page_origin():
    def rect(origin):
        page = read_page("hocr", _hocr("x", origin=origin))
        return next(s for s in page.segments if s.kind == "word").rect

    assert rect((0, 0)) == pytest.approx([0.05, 0.10, 0.15, 0.10])
    assert rect((100, 200)) == pytest.approx(rect((0, 0)))
    assert rect((7, 3)) == pytest.approx(rect((0, 0)))


@pytest.mark.parametrize("text", ["　", " ", " 　  "])
def test_pagexml_whitespace_reading_round_trips(text):
    src = read_page("hocr", _hocr("x"))
    word = next(s for s in src.segments if s.kind == "word")
    word.readings = [("transcription", text)]
    word.reading_confidences = [None]
    data, _ = write_page("pagexml", src)
    back = read_page("pagexml", data)
    readings = [r[1] for s in back.segments for r in s.readings]
    assert text in readings
