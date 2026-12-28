"""A PDF page's segments come from its own text layer, with no model run.

Spec: docs/contributor_manual/specs/ui/segment-editor.md -- `segment-editor.pdf.segments-from-the-text-layer` (where the
artifact is missing the engine reads the PDF again; a page with no text layer gets no segments and says so in one line;
re-running never duplicates). Engine half: `POST /api/segments/document/{doc_id}/text-layer`. Real PDFs built here.
"""

from __future__ import annotations

import pytest

from fichero_server.models import Artifact, DocType, Document, FileType, Segment

pytestmark = pytest.mark.source_model

WORDS = "Marshall surveyed the Choco river in 1842"


def _pdf(tmp_path, text: str | None):
    path = tmp_path / ("letter.pdf" if text else "scan.pdf")
    from tests.pdf_writer import PdfPage, write_pdf

    return write_pdf(path, [PdfPage(texts=[(72, 144, text, 12)] if text else [])])


def _page_of(db, path):
    parent = Document(name=path.name, doc_type=DocType.file, file_type=FileType.pdf, path=str(path))
    db.save(parent)
    page = Document(name=f"{path.name} - Page 1", doc_type=DocType.page, file_type=FileType.pdf, parent_id=parent.id,
                    sequence=1, metadata={"pdf_parent_id": parent.id, "page_number": 1})
    db.save(page)
    return page


def _layer(client, page):
    response = client.post(f"/api/segments/document/{page.id}/text-layer")
    assert response.status_code == 200, response.text
    return response.json()


def _live(db, page):
    return [row for row in db.query(Segment, document_id=page.id) if row.deleted_at is None]


def test_a_page_with_no_saved_geometry_reads_the_pdf_again_and_gets_its_words_as_segments(db, client, tmp_path):
    page = _page_of(db, _pdf(tmp_path, WORDS))
    assert not db.query(Artifact, document_id=page.id)

    answer = _layer(client, page)

    assert answer["pass_id"] and answer["made"] is True
    [artifact] = db.query(Artifact, document_id=page.id, artifact_type="text_geometry")
    rows = _live(db, page)
    assert rows and {row.pass_id for row in rows} == {answer["pass_id"]}
    assert all(0.0 <= row.bbox_x <= 1.0 and 0.0 <= row.bbox_y <= 1.0 for row in rows)
    assert artifact.geometry_superseded_by_pass_id == answer["pass_id"]


def test_running_it_again_keeps_the_set_and_adds_nothing(db, client, tmp_path):
    page = _page_of(db, _pdf(tmp_path, WORDS))
    first = _layer(client, page)
    count = len(_live(db, page))

    again = _layer(client, page)

    assert again == {"pass_id": first["pass_id"], "made": False, "said": None}
    assert len(_live(db, page)) == count
    assert len(db.query(Artifact, document_id=page.id, artifact_type="text_geometry")) == 1


def test_a_scan_gets_no_segments_and_says_so_in_one_line(db, client, tmp_path):
    page = _page_of(db, _pdf(tmp_path, None))

    answer = _layer(client, page)

    assert answer == {"pass_id": None, "made": False,
                      "said": "No text layer on this page; find lines to make segments"}
    assert _live(db, page) == []


def test_a_page_that_is_not_from_a_pdf_is_refused(db, client):
    photo = Document(name="folio.jpg", doc_type=DocType.file, file_type=FileType.image, path="/path/folio.jpg")
    db.save(photo)

    response = client.post(f"/api/segments/document/{photo.id}/text-layer")

    assert response.status_code == 422
    assert "not a page of a PDF" in response.json()["detail"]


def test_the_pdf_is_read_again_without_pymupdf(db, client, tmp_path, monkeypatch):
    """#4609: the route's own read of the text layer goes through pypdfium2."""
    import sys

    page = _page_of(db, _pdf(tmp_path, WORDS))
    monkeypatch.setitem(sys.modules, "fitz", None)
    monkeypatch.setitem(sys.modules, "pymupdf", None)

    answer = _layer(client, page)

    assert answer["pass_id"] and answer["made"] is True
    [artifact] = db.query(Artifact, document_id=page.id, artifact_type="text_geometry")
    assert artifact.content == WORDS


def test_no_engine_module_imports_pymupdf_and_the_lock_does_not_carry_it():
    """#4609: PyMuPDF (AGPL) is not read by any engine module and is not locked."""
    import re
    from pathlib import Path

    from _scan_files import scan_rglob

    server = Path(__file__).resolve().parents[3]
    imports = re.compile(r"^\s*(?:import|from)\s+(?:fitz|pymupdf)\b", re.MULTILINE)
    offenders = [str(path.relative_to(server)) for path in scan_rglob(server / "src", "*.py")
                 if imports.search(path.read_text(encoding="utf-8"))]
    assert offenders == []
    lock = (server / "uv.lock").read_text(encoding="utf-8")
    assert 'name = "pymupdf"' not in lock.lower()
    assert "pymupdf" not in (server / "pyproject.toml").read_text(encoding="utf-8").lower()
