"""A run's page becomes segments and the change stream hears of it at once (#7115,
`source.segment.live-during-a-run`, `observable.segments-appear-as-written`).

The engine's own conversion of a page (`convert_new_results`, called by every producer of boxes right after it saves its
result) runs with no request behind it. It must still publish one `segment.converted` event per page, naming the page
and the pass it made, so an open Source pane draws the boxes before the run ends."""

from __future__ import annotations

import fichero_server.api.change_stream as change_stream
import fichero_server.api.main  # noqa: F401  (registers every action)
import pytest
from fichero_server.maintenance.project_conversion import convert_new_results
from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult
from fichero_server.models import Artifact, DocType, Document, FileType, Status
from fichero_server.models.segments import SegmentPass

pytestmark = pytest.mark.source_model


def _page_with_lines(db, name: str) -> Document:
    page = Document(name=name, doc_type=DocType.file, file_type=FileType.image, path=f"/demo/{name}", status=Status.completed)
    db.save(page)
    box = OCRGeometryBox(text="una línea", bbox=[0.1, 0.1, 0.8, 0.06], level="line", confidence=0.9,
                         provider="kraken", model="blla")
    db.save(Artifact(document_id=page.id, artifact_type="regions", provider="kraken", model="blla", content="",
                     ocr_geometry=OCRGeometryResult(provider="kraken", text="", boxes=[box])))
    return page


def test_each_page_a_run_writes_publishes_its_own_segments_event(db, monkeypatch):
    heard: list[dict] = []
    monkeypatch.setattr(change_stream, "emit_change", lambda library_path, **kw: heard.append({"library": library_path, **kw}))

    first, second = _page_with_lines(db, "p1.jpg"), _page_with_lines(db, "p2.jpg")
    assert convert_new_results(db, first.id, run_id="run-1") == "converted"
    assert [e["document_ids"] for e in heard if e["type"] == "segment.converted"] == [[first.id]]
    assert convert_new_results(db, second.id, run_id="run-1") == "converted"

    converted = [e for e in heard if e["type"] == "segment.converted"]
    assert [e["document_ids"] for e in converted] == [[first.id], [second.id]]
    for event, page in zip(converted, (first, second)):
        (made,) = [p.id for p in db.query(SegmentPass, document_id=page.id)]
        assert event["pass_ids"] == [made] and event["run_id"] == "run-1" and event["library"]
