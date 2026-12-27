"""#8594: a reading scored against ground truth that is page text (an imported transcription), not checked lines.
Through `GET /api/documents/{id}/compare-readers`, the route the CLI, the MCP and the app read."""
from __future__ import annotations

import unicodedata

from fichero_server.models import ContentRepresentation
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import SegmentPass
from tests.unit.api.test_where_the_readers_disagree_5665 import _lines, _page, _read, _segment

TRUTH = "Yten dixo el testigo que vido"


def _with_imported_page_text(db, truth=TRUTH, reading="Yten dixo el testigo que vido"):
    page, pass_row = _page(db)
    for line, text in zip(_lines(db, page, pass_row, 2), (reading.split(" que")[0], "que" + reading.split(" que")[1]),
                          strict=True):
        _read(db, page, line, text)
    imported = SegmentPass(document_id=page.id, name="imported", provenance_kind=ProvenanceKind.external_import,
                           import_format="plain-text")
    db.save(imported)
    block = _segment(db, page, imported, [0.0, 0.0, 1.0, 1.0])
    db.save(ContentRepresentation(document_id=page.id, segment_id=block.id, kind="transcription", content=truth,
                                  source_anchor=block.anchor, provenance_kind=ProvenanceKind.external_import))
    return page


def _score(client, page_id):
    r = client.get(f"/api/documents/{page_id}/compare-readers")
    assert r.status_code == 200, r.text
    return r.json()["page_score"]


def test_page_text_ground_truth_gives_a_page_level_cer(db, client):
    page = _with_imported_page_text(db, reading="Yten dixo el testigo que vide")
    score = _score(client, page.id)
    assert score["level"] == "page-level"
    [row] = score["readers"]
    assert 0 < row["cer"] < 0.1 and row["wer"] is not None


def test_nfc_and_nfd_ground_truth_score_the_same(db, client):
    nfc = unicodedata.normalize("NFC", "Yten dixo el testigo qué vido")
    nfd = unicodedata.normalize("NFD", nfc)
    a = _score(client, _with_imported_page_text(db, truth=nfc, reading=nfd).id)["readers"][0]
    assert a["cer"] == 0.0 and a["wer"] == 0.0
