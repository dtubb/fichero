"""``media/pdf_text.py`` and ``media/pdf_render.py`` read a PDF without PyMuPDF (#4609, `importer.no-agpl-pdf-dependency`).

Real PDFs written by ``tests/pdf_writer.py``; nothing is mocked. No network, no model.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

from fichero_server.media.pdf_render import PdfPages, PdfRenderError
from fichero_server.media.pdf_text import PdfFile
from tests.pdf_writer import PdfPage, pdf_bytes, write_pdf


def _words_of(path: Path, index: int = 0):
    with PdfPages(path) as pdf:
        return (*pdf.size(index), pdf.rotation(index), pdf.words(index))


def test_the_page_count_and_each_pages_text_are_read(tmp_path: Path):
    path = write_pdf(tmp_path / "two.pdf", [PdfPage(texts=[(72, 100, "alpha beta")]), ""])
    with PdfFile(path) as doc:
        assert doc.page_count == 2
    with PdfPages(path) as pdf:
        assert pdf.text(0).split() == ["alpha", "beta"]
        assert pdf.text(1) == ""


def test_the_info_dictionary_is_read_and_a_missing_key_is_empty(tmp_path: Path):
    path = write_pdf(tmp_path / "info.pdf", [""], info={"Title": "Atrato", "Author": "Ana"})
    with PdfFile(path) as doc:
        info = doc.metadata()
    assert info["Title"] == "Atrato"
    assert info["Author"] == "Ana"
    assert info["Subject"] == ""


def test_the_outline_keeps_levels_and_pages_in_document_order(tmp_path: Path):
    path = write_pdf(
        tmp_path / "outline.pdf",
        [""] * 4,
        toc=[[1, "One", 1], [2, "One.a", 2], [1, "Two", 3], [2, "Two.a", 4]],
    )
    with PdfFile(path) as doc:
        assert doc.outline() == [(1, "One", 1), (2, "One.a", 2), (1, "Two", 3), (2, "Two.a", 4)]


def test_a_file_without_page_labels_gives_each_page_an_empty_label(tmp_path: Path):
    with PdfPages(write_pdf(tmp_path / "plain.pdf", [""] * 3)) as pdf:
        assert pdf.label(2) == ""


def test_page_labels_are_read_with_their_prefix_and_style(tmp_path: Path):
    path = write_pdf(tmp_path / "labels.pdf", [""] * 3, page_labels=[{"startpage": 0, "style": "r"}])
    with PdfPages(path) as pdf:
        assert [pdf.label(i) for i in range(3)] == ["i", "ii", "iii"]


def test_a_word_is_boxed_where_it_was_drawn_measured_from_the_top_left(tmp_path: Path):
    width, height, rotation, words = _words_of(write_pdf(tmp_path / "w.pdf", [PdfPage(texts=[(72, 144, "Marshall surveyed")])]))
    assert (round(width), round(height), rotation) == (595, 842, 0)
    assert [word[4] for word in words] == ["Marshall", "surveyed"]
    x0, y0, x1, y1 = words[0][:4]
    assert x0 == pytest.approx(72, abs=1.5)
    assert 120 < y0 < y1 <= 150, "the baseline is at 144 from the top, so the box sits just above it"
    assert words[1][0] > x1, "the second word starts right of the first"


def test_a_rotated_page_reports_its_displayed_size_and_unrotated_word_boxes(tmp_path: Path):
    upright = _words_of(write_pdf(tmp_path / "r0.pdf", [PdfPage(texts=[(72, 144, "Choco river")], size=(400, 600))]))
    turned = _words_of(write_pdf(tmp_path / "r90.pdf", [PdfPage(texts=[(72, 144, "Choco river")], size=(400, 600), rotation=90)]))
    assert (round(upright[0]), round(upright[1]), upright[2]) == (400, 600, 0)
    assert (round(turned[0]), round(turned[1]), turned[2]) == (600, 400, 90), "size is the displayed, rotated page"
    assert turned[3] == upright[3], "word boxes stay in the unrotated frame"


def test_a_page_with_no_text_layer_has_no_words(tmp_path: Path):
    assert _words_of(write_pdf(tmp_path / "scan.pdf", [""]))[3] == []


def test_a_file_that_is_not_a_pdf_raises(tmp_path: Path):
    path = tmp_path / "not.pdf"
    path.write_bytes(b"this is not a pdf")
    with pytest.raises(PdfRenderError):
        PdfFile(path)


def test_a_password_protected_file_raises_rather_than_reading_nothing(tmp_path: Path):
    path = write_pdf(tmp_path / "locked.pdf", [""], user_password="secret")
    with pytest.raises(ValueError, match="needs a password"):
        PdfFile(path)


def test_a_bookmark_pointing_past_the_last_page_is_left_out_of_the_outline(tmp_path: Path):
    data = pdf_bytes(["", ""], toc=[[1, "Real", 1], [1, "Gone", 2]])
    # Drop the second page from the page tree; "Gone" still points at its object. The cut is padded with spaces so
    # every object keeps its offset in the cross-reference table.
    kids = re.search(rb"/Kids \[(\d+) 0 R \d+ 0 R\] /Count 2", data)
    cut = b"/Kids [%s 0 R] /Count 1" % kids[1]
    gone = tmp_path / "dangling-cut.pdf"
    gone.write_bytes(data.replace(kids[0], cut.ljust(len(kids[0]))))
    with PdfFile(gone) as doc:
        assert [row[1] for row in doc.outline()] == ["Real"]


def test_the_metadata_outline_and_headings_are_read_without_pypdf(tmp_path: Path, monkeypatch):
    """pypdfium2 alone reads the page count, the info dictionary, the outline and a page's large heading (#4609):
    neither pypdf nor PyMuPDF is importable."""
    from fichero_server.workflows.tools.split_chapters import ChapterRange, detect_chapter_ranges

    for name in ("pypdf", "fitz", "pymupdf"):
        monkeypatch.setitem(sys.modules, name, None)
    path = write_pdf(tmp_path / "book.pdf", [""] * 3, toc=[[1, "One", 1], [2, "One.a", 2]], info={"Title": "Atrato"})
    with PdfFile(path) as doc:
        assert (doc.page_count, doc.metadata()["Title"], doc.outline()) == (3, "Atrato", [(1, "One", 1), (2, "One.a", 2)])
    headed = write_pdf(tmp_path / "headed.pdf", [
        PdfPage(texts=[(72, 72, heading, 24)] * bool(heading)
                + [(72, 300 + 20 * row, f"body line {row} of the page", 11) for row in range(4)])
        for heading in ("The Beginning", None)
    ])
    assert detect_chapter_ranges(headed) == [ChapterRange("The Beginning", 1, 2, "large_heading")]
