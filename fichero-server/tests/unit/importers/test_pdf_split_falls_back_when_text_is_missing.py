"""A splitter that returns pages but NO text has failed too (#4555).

The shipped app extracts kreuzberg's bundled pdfium to
``Data/tmp/kreuzberg-pdfium/`` and dlopens it, which Gatekeeper blocks. When
that happens extraction can still return the right NUMBER of page records with
EMPTY content. The fitz fallback was gated on ``not page_records``, false in
that case, so it never ran: every page was stamped ``is_blank: true``, the PDF
had no searchable text, and per-page transcription had nothing to work from.

The distinction that must be preserved is a genuine SCAN, which also has no
text layer and for which ``is_blank: true`` is the correct answer. Warning on
every scan would train everyone to ignore the warning that matters.
"""
from __future__ import annotations

from _scan_files import scan_rglob
from fichero_server.importers.ingest import _choose_pdf_page_records


def _pages(*texts: str) -> list[dict]:
    return [
        {"page_number": i + 1, "content": text, "is_blank": not text.strip()}
        for i, text in enumerate(texts)
    ]


def test_blank_kreuzberg_pages_fall_back_to_fitz_text():
    """RED before the fix: kreuzberg's records are non-empty, so the old
    ``not page_records`` gate kept them and every page stayed blank."""
    kreuzberg = _pages("", "", "")
    fitz = _pages("Page 1 of 3", "Page 2 of 3", "Page 3 of 3")

    records, reason = _choose_pdf_page_records(kreuzberg, fitz)

    assert records == fitz, "fitz found the text layer; its split must win"
    assert reason is not None, "a silent recovery hides why the first path failed"
    assert "NO text on any of them" in reason
    assert "3/3" in reason


def test_a_real_scan_keeps_its_honest_blank_result():
    """Both extractors finding no text is a fact about the PAGES, not a defect.

    Guards against 'fixing' this by warning on every scan.
    """
    kreuzberg = _pages("", "", "")
    fitz = _pages("", "", "")

    records, reason = _choose_pdf_page_records(kreuzberg, fitz)

    assert records == kreuzberg, (
        "kreuzberg's records may carry per-page artifacts fitz never produced"
    )
    assert reason is None, "nothing failed, so nothing may claim it did"


def test_kreuzberg_text_is_kept_and_fitz_is_not_consulted():
    kreuzberg = _pages("real text", "more text")
    records, reason = _choose_pdf_page_records(kreuzberg, _pages("junk", "junk"))

    assert records == kreuzberg
    assert reason is None


def test_no_pages_at_all_still_falls_back_and_names_the_cause():
    """The pre-existing #2430 behaviour, now carrying kreuzberg's own reason
    rather than a generic one."""
    fitz = _pages("Page 1", "Page 2")

    records, reason = _choose_pdf_page_records(
        [], fitz, "dependency missing (No module named 'kreuzberg')"
    )

    assert records == fitz
    assert reason is not None
    assert "dependency missing" in reason, (
        f"the reason must name WHY kreuzberg produced nothing: {reason!r}"
    )


def test_both_extractors_empty_reports_nothing_usable():
    records, reason = _choose_pdf_page_records([], [])

    assert records == []
    assert reason is None, (
        "the caller already logs the both-failed case loudly (#2430); this "
        "must not double-report it as a fallback"
    )


def test_partial_fitz_recovery_is_reported_with_real_counts():
    """A half-recovered PDF must say so — 'recovered' with 1 of 5 pages is a
    materially different fact from a clean recovery."""
    records, reason = _choose_pdf_page_records(
        _pages("", "", "", "", ""), _pages("", "text", "", "", "")
    )

    assert len(records) == 5
    assert reason is not None
    assert "1/5" in reason, f"expected honest counts in: {reason!r}"


def test_no_engine_module_imports_pymupdf():
    """#4609: no module of the engine imports `fitz` or `pymupdf`."""
    import ast
    from pathlib import Path

    import fichero_server

    root = Path(fichero_server.__file__).parent
    found = set()
    for source in scan_rglob(root, "*.py"):
        for node in ast.walk(ast.parse(source.read_text(encoding="utf-8"))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) else []
            if any(name.split(".")[0] in ("fitz", "pymupdf") for name in names):
                found.add(source.relative_to(root).as_posix())
    assert found == set()


def test_a_pdf_imports_its_pages_text_labels_and_word_boxes_without_pymupdf(tmp_path, monkeypatch):
    """#4609: with Kreuzberg giving nothing, the import's own read of a PDF (page count, each page's text and
    label, the words of the text layer with their boxes) goes through pypdfium2."""
    import sys

    import fichero_server.importers.ingest as ingest
    from fichero_server.models import Artifact, DocType, Document
    from tests.pdf_writer import PdfPage, write_pdf

    path = tmp_path / "labelled.pdf"
    write_pdf(
        path,
        [PdfPage(texts=[(72, 144, body, 12)]) for body in ("Marshall surveyed the river", "Second page of the report")],
        page_labels=[{"startpage": 0, "prefix": "", "style": "r", "firstpagenum": 1}],
    )
    monkeypatch.setitem(sys.modules, "fitz", None)
    monkeypatch.setitem(sys.modules, "pymupdf", None)
    monkeypatch.setattr(ingest, "_kreuzberg_pdf_pages", lambda _path: [])
    saved: list = []

    class FakeDB:
        def save(self, row):
            saved.append(row)

        def get(self, *_args, **_kwargs):
            return None

        def query(self, *_args, **_kwargs):
            return []

    parent = Document(name=path.name, doc_type=DocType.file)
    pages = ingest._create_pdf_page_children(parent, path, FakeDB(), auto_embed=False)

    assert [page.page_content.strip() for page in pages] == ["Marshall surveyed the river", "Second page of the report"]
    assert [page.page_label for page in pages] == ["i", "ii"]
    layers = [row for row in saved if isinstance(row, Artifact) and row.artifact_type == ingest.PDF_TEXT_GEOMETRY_ARTIFACT]
    assert [layer.content for layer in layers] == ["Marshall surveyed the river", "Second page of the report"]
    assert all(len(layer.ocr_geometry.boxes) == len(layer.content.split()) for layer in layers)


def test_a_real_pdf_split_without_kreuzberg_has_the_page_count_and_each_pages_own_text(tmp_path, monkeypatch):
    """#4609: with Kreuzberg yielding nothing, the page children come from pypdfium2 alone: one per page, each with the
    text written on that page."""
    import fichero_server.importers.ingest as ingest
    from fichero_server.db.manager import db_manager
    from fichero_server.models import DocType, Document
    from tests.pdf_writer import PdfPage, write_pdf

    monkeypatch.setenv("FICHERO_SKIP_DEFAULT_WORKFLOWS", "1")
    monkeypatch.setattr(ingest, "_kreuzberg_pdf_pages", lambda _path: [])
    texts = ["Marshall surveyed the river", "The second page names Quibdo", "A third page ends it"]
    pdf = write_pdf(tmp_path / "book.pdf", [PdfPage(texts=[(72, 100, text, 12)]) for text in texts])
    library = tmp_path / "Split.fichero"
    library.mkdir()
    try:
        db = db_manager.get_database(str(library))
        parent = Document(name="book.pdf", doc_type=DocType.file, path=str(pdf))
        db.save(parent)

        children = ingest._create_pdf_page_children(parent, pdf, db)

        assert [child.sequence for child in children] == [1, 2, 3]
        assert [(child.page_content or "").strip() for child in children] == texts
    finally:
        db_manager.close_all()
