"""Importing a PDF again removes the library copy of the interrupted import it replaces (#9508).

A crash between a copy's page batches leaves the parent row marked `pages_incomplete` and its copy under the library's
files/. The next import of the same source must remove that copy with the row, or each interrupted COPY leaves one
orphan file behind.
"""

from __future__ import annotations

from fichero_server.importers.pdf_split import save_pdf_parent
from fichero_server.models import Document, DocType, FileType


def test_a_replaced_incomplete_pdf_import_removes_its_library_copy(db, tmp_path):
    source = tmp_path / "book.pdf"
    source.write_bytes(b"%PDF-1.4 stand-in")
    copy = db.path.parent / "files" / "ab" / "stale-9508_book.pdf"
    copy.parent.mkdir(parents=True)
    copy.write_bytes(b"%PDF-1.4 stand-in")

    stale = Document(
        id="stale-9508",
        name="book.pdf",
        doc_type=DocType.file,
        file_type=FileType.pdf,
        path="files/ab/stale-9508_book.pdf",
        metadata={"ingest_mode": "copy", "pages_incomplete": True, "source_path": str(source)},
    )
    db.save(stale)

    fresh = Document(
        id="fresh-9508",
        name="book.pdf",
        doc_type=DocType.file,
        file_type=FileType.pdf,
        metadata={"ingest_mode": "copy", "source_path": str(source)},
    )
    save_pdf_parent(db, fresh, source)

    assert db.get_committed(Document, "stale-9508") is None, "the interrupted row was not replaced"
    assert not copy.exists(), "the interrupted import's library copy was left on disk"


def test_an_interrupted_row_never_removes_a_file_outside_the_library_copies(db, tmp_path):
    """Only a copy under the library's files/ goes with an interrupted row; another file in the package stays (#9508)."""
    source = tmp_path / "book.pdf"
    source.write_bytes(b"%PDF-1.4 stand-in")
    stray = db.path.parent / "stray-9508.txt"
    stray.write_bytes(b"not a copy")

    stale = Document(
        id="stale-9508-b",
        name="book.pdf",
        doc_type=DocType.file,
        file_type=FileType.pdf,
        path="stray-9508.txt",
        metadata={"ingest_mode": "copy", "pages_incomplete": True, "source_path": str(source)},
    )
    db.save(stale)

    fresh = Document(
        id="fresh-9508-b",
        name="book.pdf",
        doc_type=DocType.file,
        file_type=FileType.pdf,
        metadata={"ingest_mode": "copy", "source_path": str(source)},
    )
    save_pdf_parent(db, fresh, source)

    assert db.get_committed(Document, "stale-9508-b") is None, "the interrupted row was not replaced"
    assert stray.read_bytes() == b"not a copy", "a file outside the library's files/ was removed with the row"
