"""`source.words.packed-per-line` (#5395, ruled 2026-10-04): Apple Vision's words are kept, stored as one packed row
per line with integer coordinates, and still read back with their boxes.

This file pins the codec and the one shared helper: a line's words packed into the line's own row come back as the
same word rows conversion would have written, `words_of_line` gives a line's packed and real words once each, and a
packed word touched by an action becomes a real row under its lasting id (materialised on touch).
"""

from __future__ import annotations

from datetime import datetime, timezone

import pytest

from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult
from fichero_server.models import Artifact, DocType, Document, FileType, Status
from fichero_server.models.packed_words import (
    PACKED_WORDS_KEY,
    materialize_word,
    pack_line_words,
    packed_word,
    unpack_words,
    words_of_line,
)
from fichero_server.models.segments import Segment, converted_segment_id, rows_from_reads, segments_from_result

pytestmark = pytest.mark.source_model

ARTIFACT_ID = "artifact-vision-1"
#: Conversion stamps every row with the artifact's own time; one fixed time stands for it.
MADE = datetime(2026, 10, 4, tzinfo=timezone.utc)


def vision_block() -> OCRGeometryResult:
    """Two lines and their words, as `from_apple_vision_result` lays them out: the lines first, then every word,
    flat, each with its character span in the result's text. Coordinates on a millionth grid, so a round trip is
    exact; a third, odd word (a polygon of its own) cannot be packed."""
    boxes = [
        OCRGeometryBox(text="Primero dos", bbox=[0.1, 0.1, 0.4, 0.05], level="line", char_start=0, char_end=11,
                       confidence=0.9, page_index=0, provider="apple_vision", source="apple_vision_ocr"),
        OCRGeometryBox(text="Tres", bbox=[0.1, 0.2, 0.2, 0.05], level="line", char_start=12, char_end=16,
                       confidence=0.8, page_index=0, provider="apple_vision", source="apple_vision_ocr"),
        OCRGeometryBox(text="Primero", bbox=[0.100001, 0.1, 0.25, 0.05], level="word", char_start=0, char_end=7,
                       confidence=0.876543, page_index=0, provider="apple_vision", source="apple_vision_ocr"),
        OCRGeometryBox(text="dos", bbox=[0.36, 0.1, 0.14, 0.05], level="word", char_start=8, char_end=11,
                       confidence=None, page_index=0, provider="apple_vision", source="apple_vision_ocr"),
        OCRGeometryBox(text="Tres", bbox=[0.1, 0.2, 0.2, 0.05], level="word", char_start=12, char_end=16,
                       confidence=0.5, page_index=0, provider="apple_vision", source="apple_vision_ocr",
                       metadata={"polygon_px": [[10, 20], [30, 20], [30, 25]], "pixel_frame": {"width": 100,
                                                                                               "height": 100}}),
    ]
    return OCRGeometryResult(provider="apple_vision", model="VNRecognizeTextRequest", text="Primero dos Tres",
                             boxes=boxes)


def converted_rows(block: OCRGeometryResult | None = None) -> list[Segment]:
    _, rows = rows_from_reads(*segments_from_result(
        document_id="doc-1", artifact_id=ARTIFACT_ID, result=block or vision_block(), provider="apple_vision",
        model="VNRecognizeTextRequest", run_id=None, created_at=MADE, artifact_type="transcription",
    ))
    return rows


def by_kind(rows: list[Segment], kind: str) -> list[Segment]:
    return [row for row in rows if row.kind == kind]


class TestPackedIntoTheLine:
    def test_a_lines_words_become_one_entry_list_on_the_line_with_integer_coordinates(self):
        kept = pack_line_words(converted_rows())
        first_line = by_kind(kept, "line")[0]
        entries = first_line.metadata[PACKED_WORDS_KEY]
        assert [entry[0] for entry in entries] == [2, 3], "the first line holds its two words, by box index"
        for entry in entries:
            assert all(isinstance(value, int) for value in entry[1:5]), entry
        assert entries[0][1:5] == [100001, 100000, 250000, 50000]

    def test_the_packed_words_are_no_longer_rows(self):
        kept = pack_line_words(converted_rows())
        assert [row.metadata["box_index"] for row in by_kind(kept, "word")] == [4], \
            "only the word with a polygon of its own stays a row"

    def test_a_word_no_line_holds_stays_a_row(self):
        block = vision_block()
        block.boxes[3] = block.boxes[3].model_copy(update={"char_start": None, "char_end": None})
        kept = pack_line_words(converted_rows(block))
        assert sorted(row.metadata["box_index"] for row in by_kind(kept, "word")) == [3, 4]


class TestUnpackedAsTheSameRows:
    def test_unpacking_gives_back_the_rows_conversion_wrote(self):
        rows = converted_rows()
        written = {row.id: row for row in by_kind(rows, "word")}
        kept = pack_line_words(rows)
        back = [word for line in by_kind(kept, "line") for word in unpack_words(line, ARTIFACT_ID)]
        assert [word.id for word in back] == [converted_segment_id(ARTIFACT_ID, 2), converted_segment_id(ARTIFACT_ID, 3)]
        for word in back:
            assert word.model_dump() == written[word.id].model_dump()

    def test_a_coordinate_off_the_grid_comes_back_within_half_a_millionth(self):
        block = vision_block()
        block.boxes[2] = block.boxes[2].model_copy(update={"bbox": [0.1234567, 0.1, 0.25, 0.05]})
        kept = pack_line_words(converted_rows(block))
        word = unpack_words(by_kind(kept, "line")[0], ARTIFACT_ID)[0]
        assert abs(word.anchor.rect[0] - 0.1234567) <= 5e-7


def _stored_page(db) -> tuple[Document, list[Segment]]:
    doc = Document(name="page.jpg", doc_type=DocType.file, file_type=FileType.image, path="/path/page.jpg",
                   status=Status.completed)
    db.save(doc)
    block = vision_block()
    artifact = Artifact(id=ARTIFACT_ID, document_id=doc.id, artifact_type="transcription", provider="apple_vision",
                        model="VNRecognizeTextRequest", ocr_geometry=block)
    db.save(artifact)
    pass_row, rows = rows_from_reads(*segments_from_result(
        document_id=doc.id, artifact_id=ARTIFACT_ID, result=block, provider="apple_vision",
        model="VNRecognizeTextRequest", run_id=None, created_at=MADE, artifact_type="transcription",
    ))
    db.save(pass_row)
    kept = pack_line_words(rows)
    for row in kept:
        db.save(row)
    return doc, kept


class TestTheOneHelper:
    def test_words_of_line_gives_packed_words_and_real_words_under_the_line(self, db):
        doc, kept = _stored_page(db)
        line = by_kind(kept, "line")[0]
        drawn = Segment(document_id=doc.id, pass_id=line.pass_id, parent_segment_id=line.id, kind="word",
                        anchor=line.anchor.model_copy(update={"granularity": "word"}), bbox_x=0.1, bbox_y=0.1,
                        bbox_w=0.1, bbox_h=0.05, tile="x0y0", doc_kind=f"{doc.id}:word",
                        provenance_kind=line.provenance_kind)
        db.save(drawn)
        ids = [word.id for word in words_of_line(db, line)]
        assert ids == [converted_segment_id(ARTIFACT_ID, 2), converted_segment_id(ARTIFACT_ID, 3), drawn.id]

    def test_a_packed_word_is_found_by_its_lasting_id(self, db):
        doc, _ = _stored_page(db)
        found = packed_word(db, doc.id, converted_segment_id(ARTIFACT_ID, 3))
        assert found is not None
        line, word = found
        assert word.metadata["box_index"] == 3 and line.metadata["box_index"] == 0
        assert packed_word(db, doc.id, converted_segment_id(ARTIFACT_ID, 4)) is None, "a real row is not packed"

    def test_a_touched_word_becomes_a_real_row_once(self, db):
        doc, _ = _stored_page(db)
        word_id = converted_segment_id(ARTIFACT_ID, 2)
        assert db.get(Segment, word_id) is None
        row = materialize_word(db, doc.id, word_id)
        assert db.get(Segment, word_id) == row
        line = db.get(Segment, converted_segment_id(ARTIFACT_ID, 0))
        assert [entry[0] for entry in line.metadata[PACKED_WORDS_KEY]] == [3], "the word left the line's pack"
        assert [word.id for word in words_of_line(db, line)] == [converted_segment_id(ARTIFACT_ID, 3)], \
            "a flat Vision word has no parent: once real it is a row of the pass, not listed twice under the line"
        assert materialize_word(db, doc.id, word_id) == row, "a second touch finds the real row"
