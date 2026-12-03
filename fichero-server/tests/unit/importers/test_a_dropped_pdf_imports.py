"""A dropped PDF becomes a document whose text is searchable (#2386, `importer.pdf-import-from-link-and-drop`).

WHY: the maintainer reported that a PDF did not import by drag and drop. A copy drop reaches the engine as an
upload (`POST /api/documents/import`), a link drop as a path (`POST /api/ingest/file`), and neither route had a
test with a real PDF: every other case sends a missing path or bytes that are not a PDF. If this regresses, the
most common research file lands as nothing, or as a row without its text.
"""

from __future__ import annotations

from pathlib import Path

import fichero_server.api.main  # noqa: F401  (registers every action)
from fichero_server.models import Document

WORDS = ["vendió Juan una casa en Andagoya", "la mina de platino del río Condoto"]


def _pdf(path: Path) -> Path:
    import fitz

    pdf = fitz.open()
    for words in WORDS:
        pdf.new_page().insert_text((72, 144), words, fontsize=12)
    pdf.save(str(path))
    return path


def _text_of(db, document: dict) -> str:
    """The document's own text and its pages', as search reads them."""
    rows = [db.get(Document, document["id"]), *db.query(Document, parent_id=document["id"])]
    return "\n".join(row.page_content or "" for row in rows if row is not None)


def test_a_pdf_dropped_as_a_copy_is_a_document_with_its_text(db, client, tmp_path):
    source = _pdf(tmp_path / "Escritura 172.pdf")

    with source.open("rb") as handle:
        response = client.post("/api/documents/import", files={"file": (source.name, handle, "application/pdf")})

    assert response.status_code == 200, response.text
    document = response.json()
    assert document["name"] == "Escritura 172.pdf"
    assert document["file_type"] == "pdf", document["file_type"]
    text = _text_of(db, document)
    assert all(words in text for words in WORDS), f"both pages' words must be stored, got {text!r}"


def test_a_pdf_dropped_as_a_link_is_a_document_with_its_text(db, client, tmp_path):
    source = _pdf(tmp_path / "Escritura 173.pdf")

    response = client.post("/api/ingest/file", json={"path": str(source), "mode": "link"})

    assert response.status_code == 200, response.text
    document = response.json()
    assert document["name"] == "Escritura 173.pdf"
    assert document["file_type"] == "pdf", document["file_type"]
    text = _text_of(db, document)
    assert all(words in text for words in WORDS), f"both pages' words must be stored, got {text!r}"

