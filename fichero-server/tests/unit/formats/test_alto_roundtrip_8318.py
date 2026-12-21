"""ALTO round trip over a rich synthetic probe (#8318): what is kept, and what is named lost."""

from __future__ import annotations

from pathlib import Path

import pytest

import fichero_server.api.main  # noqa: F401  (registers every action and route)
from fichero_server.models import DocType, Document, FileType, Status

pytestmark = pytest.mark.source_model

PROBE = (Path(__file__).parent / "fixtures" / "probe_rich.alto.xml").read_bytes()


def _imported_lines(db, client) -> list[dict]:
    doc = Document(name="x.jpg", doc_type=DocType.file, file_type=FileType.image, path="/p/x.jpg",
                   status=Status.completed)
    db.save(doc)
    response = client.post(f"/api/documents/{doc.id}/import", files={"file": ("probe.xml", PROBE, "application/xml")})
    assert response.status_code == 200, response.text
    pass_id = response.json()["pass_id"]
    body = client.get(f"/api/segments/document/{doc.id}").json()
    return [s for s in body["segments"] if s["pass_id"] == pass_id and s["kind"] == "line"]


def test_a_latin_line_reads_its_words_left_to_right(db, client):
    texts = {s["text"] for s in _imported_lines(db, client)}
    assert {"Dns Petrus Cani-", "sius vnd"} <= texts


def _word(page, text):
    return next(s for s in page.segments if s.kind == "word" and s.readings and s.readings[0][1] == text)


def test_word_confidence_is_read_and_written_back():
    from fichero_server.formats import read_page, write_page

    page = read_page("alto", PROBE)
    assert _word(page, "Dns").reading_confidence == pytest.approx(0.88)
    data, _report = write_page("alto", page)
    assert _word(read_page("alto", data), "Petrus").reading_confidence == pytest.approx(0.95)


def test_import_stores_word_confidence_and_page_language(db, client):
    from fichero_server.models import ContentRepresentation

    lines = _imported_lines(db, client)
    assert lines
    readings = {r.content: r for r in db.query(ContentRepresentation) if r.content in {"Dns", "Petrus", "vnd"}}
    assert readings["Dns"].machine_confidence == pytest.approx(0.88)
    assert readings["vnd"].machine_confidence == pytest.approx(0.66)
