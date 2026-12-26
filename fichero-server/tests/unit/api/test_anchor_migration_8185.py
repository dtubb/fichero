"""`source.builds-on-the-anchor` (#8185): the other ways of saying "where" are retired onto `SourceAnchor`.

The box half (manager ruling 2026-12-24): a reader's box, addressed by `OCRGeometryBox`'s own place in its artifact's
block, is retired by conversion. Afterwards each box is a segment whose `SourceAnchor` holds the box's rectangle, its
words are a reading on that segment, and no live record is addressed by a box. The kept block stays as history and as
the source of the pass's text.

WHY: a box address is a position in a blob (a `legacy:` id); a record pointing at one points at something that does
not last.

Through the real paths: the whole-project conversion an open starts (`convert_project`) and the segments route.
"""

from __future__ import annotations

import pytest

from fichero_server.models import Artifact, ContentRepresentation, Segment
from tests.unit.api.test_one_store_authoritative_record_8185 import _convert, _page

pytestmark = pytest.mark.source_model


def _live(client, db, doc_id: str) -> dict:
    """What the page answers: the served segments, and every reading on it with the record it names."""
    body = client.get(f"/api/segments/document/{doc_id}").json()
    readings = sorted((r.segment_id, r.content) for r in db.query(ContentRepresentation, document_id=doc_id)
                      if r.retracted_at is None)
    return {"segments": [(s["id"], s["provisional"], s["anchor"]["rect"], s["text"]) for s in body["segments"]],
            "readings": readings}


class TestABoxIsRetiredByConversion:
    def test_after_conversion_no_live_record_is_addressed_by_a_box_and_a_second_run_and_a_reopen_change_nothing(
            self, client, db, test_package, monkeypatch):
        from fichero_server.db.manager import db_manager

        doc, artifact = _page(db)
        boxes = [(b.bbox, b.text) for b in artifact.ocr_geometry.boxes]
        served = _live(client, db, doc.id)["segments"]
        assert served and all(s[1] and s[0].startswith("legacy:") for s in served), "before: the page is its boxes"

        assert _convert(db, monkeypatch).pages_converted == 1
        after = _live(client, db, doc.id)
        rows = {r.id: r for r in db.query(Segment, document_id=doc.id) if r.deleted_at is None}
        assert [s[1] for s in after["segments"]] == [False, False], "no box is served"
        assert not any(s[0].startswith("legacy:") for s in after["segments"])
        assert [(rows[s[0]].anchor.rect, s[3]) for s in after["segments"]] == boxes, \
            "each box is a segment whose anchor holds its rectangle, and its words"
        assert all(segment_id in rows for segment_id, _ in after["readings"]), "every reading names a live segment"
        assert sorted(text for _, text in after["readings"]) == sorted(text for _, text in boxes)
        assert db.get(Artifact, artifact.id).ocr_geometry.boxes, "the kept block stays, as history"

        assert _convert(db, monkeypatch) is None, "a second run finds nothing to convert"
        assert _live(client, db, doc.id) == after, "a second run changes nothing"
        db_manager.close_database(test_package)
        reopened = db_manager.get_database(test_package)
        assert _live(client, reopened, doc.id) == after, "a reopened library answers the same"
