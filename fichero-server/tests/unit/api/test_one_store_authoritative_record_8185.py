"""`source.store.authoritative-record` (#8185, #4919): a segment's shape, kind, parent, order and readings are kept in
the engine's segment records and nowhere else.

A reader's page artifact is an input. Converting the page turns its boxes into segments; once the page is converted
no code reads its segments from the artifact. A conversion that fails leaves the page unconverted, says why, and
writes no part of it.

WHY: while the converted page's words were still read back from the artifact's kept block, the block was a second
home for them. A segment then answered from two records, and an edit to one could leave the page showing the other.

Both cases go through the real paths: the whole-project conversion (`convert_project`, the runner an open starts)
and the segments route the Inspector and the Reader call.
"""

from __future__ import annotations

import pytest

from fichero_server.api.routes.document import segment_conversion
from fichero_server.maintenance import project_conversion as pc
from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult
from fichero_server.models import Artifact, DocType, Document, FileType, Segment, SegmentPass, Status
from fichero_server.models.conversion import ConversionVerdict
from tests.unit.maintenance.test_project_conversion_resume import _snapshot_stub

pytestmark = pytest.mark.source_model


def _page(db) -> tuple[Document, Artifact]:
    """One page with one reader's result: two lines, each with its words."""
    doc = Document(name="folio.jpg", doc_type=DocType.file, file_type=FileType.image, path="/f/folio.jpg",
                   status=Status.completed)
    db.save(doc)
    artifact = Artifact(
        document_id=doc.id, artifact_type="transcription", provider="qwen", content="Anno domini\nquinto die",
        ocr_geometry=OCRGeometryResult(provider="qwen", text="Anno domini\nquinto die", boxes=[
            OCRGeometryBox(text="Anno domini", bbox=[0.1, 0.1, 0.6, 0.05], level="line", char_start=0, char_end=11),
            OCRGeometryBox(text="quinto die", bbox=[0.1, 0.2, 0.5, 0.05], level="line", char_start=12, char_end=22),
        ]),
    )
    db.save(artifact)
    return doc, artifact


def _convert(db, monkeypatch):
    _snapshot_stub(db.path.parent, monkeypatch)
    return pc.convert_project(db, db.path.parent)


def _served(client, doc_id: str) -> list[tuple]:
    body = client.get(f"/api/segments/document/{doc_id}").json()
    return [(s["id"], s["provisional"], s["kind"], s["parent_segment_id"], s["anchor"]["rect"], s["text"])
            for s in body["segments"]]


class TestAFailedConversionWritesNothing:
    def test_the_page_stays_unconverted_says_why_and_its_artifact_is_unchanged(self, client, db, monkeypatch):
        doc, artifact = _page(db)
        before = db.get(Artifact, artifact.id).model_dump()
        served_before = _served(client, doc.id)

        def fail(*_args, **_kwargs):
            raise RuntimeError("box origins could not be written")

        # The last write of a page's conversion: the pass, rows, order and readings are written before it.
        monkeypatch.setattr(segment_conversion, "record_box_origins", fail)
        run = _convert(db, monkeypatch)

        assert run.verdict == ConversionVerdict.completed
        assert [(f.document_id, f.reason) for f in run.failures] == [(doc.id, "box origins could not be written")], \
            "the run says which page did not convert and why"
        assert db.query(SegmentPass, document_id=doc.id) == [] and db.query(Segment, document_id=doc.id) == [], \
            "no part of the page was written"
        assert db.get(Artifact, artifact.id).model_dump() == before, "the artifact is unchanged"
        assert _served(client, doc.id) == served_before, "the page still reads as it did, from its result"


class TestAConvertedPageReadsOnlyItsSegments:
    def test_the_route_answers_from_the_segment_records_not_the_artifacts_boxes(self, client, db, monkeypatch):
        doc, artifact = _page(db)
        run = _convert(db, monkeypatch)
        assert run.failures == [] and run.pages_converted == 1
        served = _served(client, doc.id)
        assert [row[1] for row in served] == [False, False], "converted: real segments, no provisional ones"
        assert [row[5] for row in served] == ["Anno domini", "quinto die"]

        # The artifact's boxes are changed under the converted page. A read that still took anything from them
        # would show it; the segment records are the page's one home.
        kept = db.get(Artifact, artifact.id)
        kept.ocr_geometry.boxes = [box.model_copy(update={"text": "XXXX", "bbox": [0.0, 0.0, 1.0, 1.0]})
                                   for box in kept.ocr_geometry.boxes]
        db.save(kept)

        assert _served(client, doc.id) == served

    def test_a_converted_line_with_no_reading_shows_no_words_rather_than_the_artifacts(self, client, db, monkeypatch):
        from fichero_server.models import ContentRepresentation

        doc, _ = _page(db)
        _convert(db, monkeypatch)
        first = _served(client, doc.id)[0][0]
        for reading in db.query(ContentRepresentation, segment_id=first):
            db.delete(reading)
        assert [row[5] for row in _served(client, doc.id)] == [None, "quinto die"], \
            "the line's words are its readings; the artifact's box is not a second home for them"


def _converted_before_readings(db) -> tuple[Document, list[Segment]]:
    """A page converted the way conversion ran before it wrote readings (slice 8b): rows, no readings. Its first row
    combined both boxes, so its words are the two boxes' joined."""
    from fichero_server.models.segments import rows_from_reads, segments_from_result

    doc, artifact = _page(db)
    pass_row, rows = rows_from_reads(*segments_from_result(
        document_id=doc.id, artifact_id=artifact.id, result=artifact.ocr_geometry, provider=artifact.provider,
        model=artifact.model, run_id=artifact.run_id, created_at=artifact.created_at,
        artifact_type=artifact.artifact_type))
    rows[0].metadata = {**rows[0].metadata, "member_box_indexes": [0, 1]}
    db.save(pass_row)
    db.save_many(rows)
    artifact.geometry_superseded_by_pass_id = pass_row.id
    db.save(artifact)
    return doc, rows


class TestRowsConvertedBeforeReadingsGetThem:
    def test_each_row_gets_its_words_as_a_reading_once(self, client, db):
        from fichero_server.maintenance.converted_readings import record_missing_readings
        from fichero_server.models import ContentRepresentation

        doc, rows = _converted_before_readings(db)
        assert [row[5] for row in _served(client, doc.id)] == [None, None], "no reading: the route shows no words"

        assert record_missing_readings(db) == 2
        readings = {rep.segment_id: rep for rep in db.query(ContentRepresentation, document_id=doc.id)}
        assert readings[rows[0].id].content == "Anno domini\nquinto die", "a combined row: its members' words joined"
        assert readings[rows[1].id].content == "quinto die"
        [artifact] = db.query(Artifact, document_id=doc.id)
        assert {(rep.kind, rep.derived_from_artifact_id) for rep in readings.values()} == {("transcription", artifact.id)}
        assert [row[5] for row in _served(client, doc.id)] == ["Anno domini\nquinto die", "quinto die"]
        assert record_missing_readings(db) == 0, "marked done: a later open reads one setting"

    def test_an_open_records_them(self, client, db, monkeypatch):
        from fichero_server.maintenance import conversion_on_open

        doc, _ = _converted_before_readings(db)
        monkeypatch.setenv("FICHERO_CONVERSION_START_DELAY_SECONDS", "0")
        monkeypatch.setattr("fichero_server.maintenance.project_conversion.convert_project", lambda *_a, **_k: None)
        conversion_on_open._run(db, db.path.parent, __import__("threading").Event())
        assert [row[5] for row in _served(client, doc.id)] == ["Anno domini\nquinto die", "quinto die"]
