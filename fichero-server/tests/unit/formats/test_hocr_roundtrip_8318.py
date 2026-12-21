"""hOCR round trip: text, confidence, language and direction survive (#8318)."""

from __future__ import annotations

from pathlib import Path

import pytest

from fichero_server.formats import read_page, write_page
from fichero_server.formats.harness import PageSegment, SourcePage

pytestmark = pytest.mark.source_model

PROBE = Path(__file__).parent / "fixtures" / "probe_rich.hocr.html"


def _words(page: SourcePage) -> dict[str, PageSegment]:
    return {s.readings[0][1]: s for s in page.segments if s.kind == "word"}


def test_non_ascii_text_is_read_as_utf8_without_a_charset():
    words = _words(read_page("hocr", PROBE.read_bytes()))
    assert "שלום" in words and "עולם" in words
    assert "ſo" in words


@pytest.mark.parametrize("text", ["שלום עולם", "مرحبا", "Ἀθῆναι", "ſo", "日本語"])
def test_scripts_survive_with_no_and_with_a_declared_charset(text):
    body = f'<div class="ocr_page" title="bbox 0 0 100 100"><span class="ocrx_word" title="bbox 1 1 9 9">{text}</span></div>'
    plain = f"<html><head></head><body>{body}</body></html>".encode()
    declared = f'<html><head><meta charset="utf-8"></head><body>{body}</body></html>'.encode()
    latin = f'<html><head><meta charset="iso-8859-1"></head><body>{body}</body></html>'.encode("latin-1", "xmlcharrefreplace")
    for data in (plain, declared, latin):
        words = _words(read_page("hocr", data))
        assert text in words


def test_declared_charset_is_honoured():
    data = '<html><head><meta charset="iso-8859-1"></head><body><div class="ocr_page" title="bbox 0 0 9 9"><span class="ocrx_word" title="bbox 1 1 2 2">café</span></div></body></html>'.encode("latin-1")
    assert "café" in _words(read_page("hocr", data))


def test_confidence_direction_and_language_are_read():
    page = read_page("hocr", PROBE.read_bytes())
    assert page.language == "la"
    words = _words(page)
    assert words["Dns"].reading_confidence == pytest.approx(0.88)
    hebrew_par = next(s for s in page.segments if s.direction == "rtl")
    assert hebrew_par.language == "he"


def test_export_writes_lang_dir_and_confidence():
    out = write_page("hocr", read_page("hocr", PROBE.read_bytes()))
    data = out[0] if isinstance(out, tuple) else out
    again = read_page("hocr", data)
    assert again.language == "la"
    assert _words(again)["Dns"].reading_confidence == pytest.approx(0.88)
    assert any(s.direction == "rtl" and s.language == "he" for s in again.segments)
    assert "שלום" in _words(again)


@pytest.mark.parametrize("wconf", ["9a", "nan", "inf", "-5", "101", ""])
def test_a_malformed_or_non_finite_x_wconf_is_skipped_not_fatal(wconf):
    data = f'<html><body><div class="ocr_page" title="bbox 0 0 9 9"><span class="ocrx_word" title="bbox 1 1 2 2; x_wconf {wconf}">a</span></div></body></html>'.encode()
    assert _words(read_page("hocr", data))["a"].reading_confidence is None
