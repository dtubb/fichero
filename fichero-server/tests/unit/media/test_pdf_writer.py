"""The tests' own PDF writer (#4609): a test builds its PDF with `tests.pdf_writer`, not with PyMuPDF.

Each case reads the written file back through the engine's readers (`PdfPages` and `PdfFile`, both pypdfium2).
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from _scan_files import scan_rglob
from fichero_server.media.pdf_render import PdfPages, PdfRenderError
from fichero_server.media.pdf_text import PdfFile
from tests.pdf_writer import PdfAnnotation, PdfPage, pdf_bytes, write_pdf

def _imports_pymupdf(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module or ""]
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("importorskip", "import_module"):
            names = [arg.value for arg in node.args[:1] if isinstance(arg, ast.Constant) and isinstance(arg.value, str)]
        else:
            continue
        if any(name.split(".")[0] in ("fitz", "pymupdf") for name in names):
            return True
    return False


def test_no_test_file_imports_pymupdf():
    """A test file that imports `fitz` or `pymupdf` fails here (#4609)."""
    root = Path(__file__).resolve().parents[2]
    found = {
        source.relative_to(root).as_posix()
        for source in scan_rglob(root, "*.py")
        if _imports_pymupdf(ast.parse(source.read_text(encoding="utf-8")))
    }
    assert found == set()


def test_each_string_is_a_page_with_that_text(tmp_path):
    path = write_pdf(tmp_path / "two.pdf", ["First page (one)", "Second \\ page\nits second line"])
    with PdfPages(path) as pdf:
        assert pdf.count == 2
        assert pdf.size(0) == (595.0, 842.0)
        assert pdf.text(0).strip() == "First page (one)"
        assert pdf.text(1).split() == ["Second", "\\", "page", "its", "second", "line"]


def test_an_empty_string_is_a_page_without_text(tmp_path):
    with PdfPages(write_pdf(tmp_path / "blank.pdf", ["", ""])) as pdf:
        assert pdf.count == 2 and pdf.text(0).strip() == ""


def test_a_page_has_its_size_its_turn_and_its_text_where_it_is_put(tmp_path):
    page = PdfPage(texts=[(20, 40, "upper"), (20, 100, "lower", 24)], size=(120, 160), rotation=90, fill=(1, 0.85, 0.85))
    with PdfPages(write_pdf(tmp_path / "placed.pdf", [page])) as pdf:
        assert pdf.rotation(0) == 90
        assert pdf.size(0) == (160.0, 120.0)  # as the reader gives it: the size of the turned page
        assert sorted(pdf.text(0).split()) == ["lower", "upper"]


def test_text_is_placed_from_the_top_left_at_its_baseline(tmp_path):
    with PdfPages(write_pdf(tmp_path / "at.pdf", [PdfPage(texts=[(72, 144, "Marshall")], size=(300, 400))])) as pdf:
        [(x0, y0, x1, y1, word)] = pdf.words(0)
    assert word == "Marshall"
    assert 71 <= x0 <= 74 and y0 < 144 <= y1 + 3 and y1 - y0 < 16


def test_page_labels_the_outline_and_the_info_dictionary_are_written(tmp_path):
    path = write_pdf(
        tmp_path / "book.pdf",
        ["", "", "", ""],
        page_labels=[{"startpage": 0, "prefix": "Front ", "style": "D", "firstpagenum": 1}],
        toc=[[1, "Chapter 1", 1], [2, "Section 1.1", 2], [1, "Capítulo 2", 3]],
        info={"Title": "A Title", "Author": "Jane Doe"},
    )
    with PdfPages(path) as pdf:
        assert [pdf.label(index) for index in range(4)] == ["Front 1", "Front 2", "Front 3", "Front 4"]
    with PdfFile(path) as pdf:
        assert pdf.outline() == [(1, "Chapter 1", 1), (2, "Section 1.1", 2), (1, "Capítulo 2", 3)]
        assert pdf.metadata()["Title"] == "A Title" and pdf.metadata()["Author"] == "Jane Doe"


def test_annotations_are_written_with_their_marked_rectangle_words_and_colour(tmp_path):
    page = PdfPage(size=(500, 1000), annotations=[
        PdfAnnotation("Highlight", (50, 90, 250, 110), contents="key passage", author="A Reader", color=(0, 1, 0)),
        PdfAnnotation("StrikeOut", (50, 190, 250, 210)),
        PdfAnnotation("Text", (400, 500, 420, 520), contents="check this date"),
    ])
    with PdfPages(write_pdf(tmp_path / "marked.pdf", [page, ""])) as pdf:
        [highlight, strike, note], none = pdf.annotations()
    assert highlight == ("Highlight", (50, 90, 250, 110), [(50, 90, 250, 110)], "key passage", "A Reader", "", (0, 255, 0))
    assert strike == ("StrikeOut", (50, 190, 250, 210), [(50, 190, 250, 210)], "", "", "", None)
    assert note == ("Text", (400, 500, 420, 520), [], "check this date", "", "", None)
    assert none == []


def test_the_bytes_are_the_file(tmp_path):
    data = pdf_bytes(["One"])
    assert data.startswith(b"%PDF-1.4\n") and data.rstrip().endswith(b"%%EOF")
    (tmp_path / "bytes.pdf").write_bytes(data)
    with PdfPages(tmp_path / "bytes.pdf") as pdf:
        assert pdf.text(0).strip() == "One"


def test_a_rectangle_is_filled_where_it_is_put(tmp_path):
    page = PdfPage(size=(200, 100), rects=[(10, 10, 60, 40, (1, 0, 0))])
    with PdfPages(write_pdf(tmp_path / "box.pdf", [page])) as pdf:
        image = pdf.render(0, 1.0)
    assert image.getpixel((30, 25)) == (255, 0, 0)
    assert image.getpixel((100, 70)) == (255, 255, 255)


def test_text_given_a_turn_runs_up_the_page_from_its_point(tmp_path):
    page = PdfPage(texts=[(100, 300, "upward", 12, 90)], size=(400, 600))
    with PdfPages(write_pdf(tmp_path / "turned.pdf", [page])) as pdf:
        [(x0, y0, x1, y1, word)] = pdf.words(0)
    assert word == "upward"
    assert y1 - y0 > x1 - x0  # taller than wide: it runs along the page's height
    assert y1 == pytest.approx(300, abs=1.5) and x0 < 100 <= x1 + 4


def test_upward_text_runs_up_the_unrotated_page(tmp_path):
    page = PdfPage(texts=[(100, 300, "Marshall", 11, 90)], size=(400, 600))
    with PdfPages(write_pdf(tmp_path / "up.pdf", [page])) as pdf:
        [(x0, y0, x1, y1, word)] = pdf.words(0)
    assert word == "Marshall"
    assert y1 - y0 > x1 - x0, "the word's box is taller than wide"
    assert y1 == pytest.approx(300, abs=1), "it starts at its y and runs up the page"
    assert x0 < 100 < x1 and 100 - x0 > x1 - 100, "the baseline is at its x, the letters stand left of it"


def test_a_box_is_filled_where_it_is_put_from_the_top_left(tmp_path):
    page = PdfPage(size=(100, 100), rects=[(10, 10, 60, 40, (1, 0, 0))])
    with PdfPages(write_pdf(tmp_path / "box.pdf", [page])) as pdf:
        image = pdf.render(0, 1.0)
    assert image.getpixel((30, 20)) == (255, 0, 0)
    assert image.getpixel((30, 80)) == (255, 255, 255)


def test_a_user_password_locks_the_file_and_an_empty_one_opens_it(tmp_path):
    with pytest.raises(PdfRenderError):
        PdfPages(write_pdf(tmp_path / "locked.pdf", ["secret page"], user_password="user"))
    with PdfPages(write_pdf(tmp_path / "open.pdf", ["open page"], user_password="")) as pdf:
        assert pdf.text(0).strip() == "open page"


def test_a_pdf_encrypted_with_an_empty_user_password_opens_and_reads(tmp_path):
    path = write_pdf(tmp_path / "sealed.pdf", ["Sealed"], user_password="")
    data = path.read_bytes()
    assert b"/AESV3" in data and b"Sealed" not in data
    with PdfPages(path) as pdf:
        assert pdf.text(0).strip() == "Sealed"


def test_a_pdf_encrypted_with_a_user_password_opens_only_with_a_password(tmp_path):
    import pypdfium2

    from fichero_server.core.pdfium_lock import PDFIUM_LOCK

    path = write_pdf(tmp_path / "locked.pdf", ["Locked"], user_password="user", owner_password="owner")
    with pytest.raises(PdfRenderError):
        PdfPages(path)
    for password in ("user", "owner"):
        with PDFIUM_LOCK:
            pdf = pypdfium2.PdfDocument(str(path), password=password)
            try:
                assert pdf[0].get_textpage().get_text_range().strip() == "Locked"
            finally:
                pdf.close()


def test_an_encrypted_pdf_with_a_string_outside_its_pages_is_refused():
    with pytest.raises(ValueError, match="encrypt"):
        pdf_bytes([""], info={"Title": "A Title"}, user_password="")
