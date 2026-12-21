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
