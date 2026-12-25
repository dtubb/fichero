"""#8270: a PDF added to the project and not yet cut into pages counts as its pages, not as one file.

WHY: the owner's setup sheet said "Pages 1, counted from what was added" for a PDF of more than a hundred pages.
"""
from __future__ import annotations

from PIL import Image

from fichero_server.models import DocType, Document, FileType
from fichero_server.recipes.done import material


def _pdf(path, pages: int) -> None:
    first, *rest = [Image.new("RGB", (40, 40), (250, 250, 250)) for _ in range(pages)]
    first.save(str(path), format="PDF", save_all=True, append_images=rest)


def test_a_pdf_with_no_pages_yet_is_counted_by_its_pages(db, tmp_path):
    path = tmp_path / "book.pdf"
    _pdf(path, 7)
    db.save(Document(name="book.pdf", doc_type=DocType.file, file_type=FileType.pdf, path=str(path)))
    counted = material(db)
    assert counted["pages"] == 7
    assert counted["counted"] == {"pdf-page": 7}
    assert "7 PDF pages = 7 pages" in counted["sentence"]


def test_an_unreadable_pdf_stays_one_file(db, tmp_path):
    path = tmp_path / "broken.pdf"
    path.write_bytes(b"not a pdf")
    db.save(Document(name="broken.pdf", doc_type=DocType.file, file_type=FileType.pdf, path=str(path)))
    assert material(db)["pages"] == 1
