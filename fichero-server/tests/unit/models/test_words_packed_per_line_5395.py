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
    save_packed,
    unpack_words,
    words_of_line,
)
from fichero_server.db.read_expanders import plain_reads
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
        assert [entry[:2] for entry in entries] == [[converted_segment_id(ARTIFACT_ID, 2), 2],
                                                    [converted_segment_id(ARTIFACT_ID, 3), 3]], \
            "the first line holds its two words, by lasting id and box index"
        for entry in entries:
            assert all(isinstance(value, int) for value in entry[2:6]), entry
        assert entries[0][2:6] == [100001, 100000, 250000, 50000]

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
        back = [word for line in by_kind(kept, "line") for word in unpack_words(line)]
        assert [word.id for word in back] == [converted_segment_id(ARTIFACT_ID, 2), converted_segment_id(ARTIFACT_ID, 3)]
        for word in back:
            assert word.model_dump() == written[word.id].model_dump()

    def test_a_coordinate_off_the_grid_comes_back_within_half_a_millionth(self):
        block = vision_block()
        block.boxes[2] = block.boxes[2].model_copy(update={"bbox": [0.1234567, 0.1, 0.25, 0.05]})
        kept = pack_line_words(converted_rows(block))
        word = unpack_words(by_kind(kept, "line")[0])[0]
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
    return doc, save_packed(db, rows)


class TestTheOneHelper:
    def test_words_of_line_gives_packed_words_and_real_words_under_the_line(self, db):
        doc, kept = _stored_page(db)
        line = by_kind(kept, "line")[0]
        drawn = _drawn_word(doc, line)
        db.save(drawn)
        ids = [word.id for word in words_of_line(db, line)]
        assert ids == [converted_segment_id(ARTIFACT_ID, 2), converted_segment_id(ARTIFACT_ID, 3), drawn.id]

    def test_a_touched_word_becomes_a_real_row_once(self, db):
        _stored_page(db)
        word_id = converted_segment_id(ARTIFACT_ID, 2)
        with plain_reads():
            assert db.get(Segment, word_id) is None, "packed, not stored"
        row = materialize_word(db, word_id)
        with plain_reads():
            assert db.get(Segment, word_id) == row
        line = db.get(Segment, converted_segment_id(ARTIFACT_ID, 0))
        assert [entry[0] for entry in line.metadata[PACKED_WORDS_KEY]] == [converted_segment_id(ARTIFACT_ID, 3)], \
            "the word left the line's pack"
        assert materialize_word(db, word_id) == row, "a second touch finds the real row"
        assert materialize_word(db, "no-such-segment") is None


def _drawn_word(doc: Document, line: Segment) -> Segment:
    return Segment(document_id=doc.id, pass_id=line.pass_id, parent_segment_id=line.id, kind="word",
                   anchor=line.anchor.model_copy(update={"granularity": "word"}), bbox_x=0.1, bbox_y=0.1, bbox_w=0.1,
                   bbox_h=0.05, tile="x0y0", doc_kind=f"{doc.id}:word", provenance_kind=line.provenance_kind)


PACKED = [converted_segment_id(ARTIFACT_ID, 2), converted_segment_id(ARTIFACT_ID, 3)]


class TestEveryReadSeesPackedWords:
    """`Database`'s read expander for `Segment` (`db/read_expanders.py`): each read path returns packed words."""

    def test_get(self, db):
        _stored_page(db)
        word = db.get(Segment, PACKED[1])
        assert word is not None and word.kind == "word" and word.metadata["box_index"] == 3

    def test_query_by_pass_and_by_page(self, db):
        doc, kept = _stored_page(db)
        by_pass = {row.id for row in db.query(Segment, pass_id=kept[0].pass_id)}
        by_page_words = {row.id for row in db.query(Segment, document_id=doc.id, kind="word")}
        assert set(PACKED) <= by_pass and set(PACKED) <= by_page_words
        assert not set(PACKED) & {row.id for row in db.query(Segment, document_id=doc.id, kind="line")}
        # A word nested in its line is packed with its line as its parent (manager ruling 2026-12-24, #5489).
        children = [row.id for row in db.query(Segment, parent_segment_id=kept[0].id)]
        assert set(PACKED) <= set(children) and len(children) == len(set(children)), "found by their line, once each"

    def test_query_in_by_id_and_by_pass(self, db):
        _, kept = _stored_page(db)
        assert [row.id for row in db.query_in(Segment, "id", [PACKED[0]])] == [PACKED[0]]
        assert set(PACKED) <= {row.id for row in db.query_in(Segment, "pass_id", [kept[0].pass_id])}

    def test_query_where(self, db):
        _, kept = _stored_page(db)
        found = db._query_where(Segment, "bbox_w >= 0", {}, pass_id=kept[0].pass_id, kind="word")
        assert set(PACKED) <= {row.id for row in found}

    def test_count(self, db):
        _, kept = _stored_page(db)
        assert db.count(Segment, pass_id=kept[0].pass_id, kind="word", deleted_at=None) == 3
        assert db.count(Segment, pass_id=kept[0].pass_id, deleted_at=None) == 5

    def test_a_stored_row_wins_over_the_packed_entry(self, db):
        _, kept = _stored_page(db)
        word = db.get(Segment, PACKED[0])
        db.save(word.model_copy(update={"confidence": 0.1, "version": 2}))
        rows = [row for row in db.query(Segment, pass_id=kept[0].pass_id) if row.id == PACKED[0]]
        assert [row.confidence for row in rows] == [0.1], "the stored row, once, never the packed copy beside it"
        assert db.get(Segment, PACKED[0]).confidence == 0.1

    def test_a_deleted_stored_row_is_not_brought_back_by_its_packed_entry(self, db):
        _, kept = _stored_page(db)
        word = db.get(Segment, PACKED[0])
        db.save(word.model_copy(update={"deleted_at": MADE}))
        live = {row.id for row in db.query(Segment, pass_id=kept[0].pass_id, deleted_at=None)}
        assert PACKED[0] not in live and PACKED[1] in live


def _vision_page(db) -> Document:
    doc = Document(name="photo.jpg", doc_type=DocType.file, file_type=FileType.image, path="/path/photo.jpg",
                   status=Status.completed)
    db.save(doc)
    db.save(Artifact(document_id=doc.id, artifact_type="transcription", provider="apple_vision",
                     model="VNRecognizeTextRequest", ocr_geometry=vision_block()))
    return doc


#: What any conversion changes in the route's answer, packed or not: the new ids, the record's version and
#: time, how its reading is counted, and the two keys conversion stores on every row.
_CONVERSION_FIELDS = ("id", "pass_id", "provisional", "version", "updated_at", "read_by", "counting_basis")


def _seen(client, doc_id: str) -> list[dict]:
    """What the app is given for the page, less what every conversion changes."""
    response = client.get(f"/api/segments/document/{doc_id}")
    assert response.status_code == 200, response.text
    segments = response.json()["segments"]
    place = {segment["id"]: segment["box_index"] for segment in segments}  # a parent by its place: its id changes too
    return sorted(({**{k: v for k, v in segment.items() if k not in _CONVERSION_FIELDS},
                    "parent_segment_id": place.get(segment["parent_segment_id"], segment["parent_segment_id"]),
                    "metadata": {k: v for k, v in segment["metadata"].items() if k not in ("box_index", "page_index")}}
                   for segment in segments), key=lambda segment: segment["box_index"])


class TestConversionPacksTheWords:
    """Through the real action (`segment.convert_and_edit`) and the real segments route."""

    def _convert(self, db, doc):
        from fichero_server.actions.registry import ActionContext, registry

        registry.invoke(db, "segment.convert_and_edit", {"document_id": doc.id},
                        ActionContext(actor="historian", library_path=None, is_bootstrap=True))

    def test_a_converted_vision_page_reads_as_it_did(self, client, db):
        doc = _vision_page(db)
        before = _seen(client, doc.id)
        self._convert(db, doc)
        after = _seen(client, doc.id)
        assert [segment["kind"] for segment in after] == ["line", "line", "word", "word", "word"]
        assert after == before, "the packed words, and the lines that hold them, read as before"

    def test_the_packed_words_have_no_row_of_their_own(self, client, db):
        doc = _vision_page(db)
        self._convert(db, doc)
        with plain_reads():
            stored = db.query(Segment, document_id=doc.id)
        assert sorted(row.kind for row in stored) == ["line", "line", "word"], \
            "two lines carry the two packable words; the word with a polygon of its own stays a row"
        assert sum(len(row.metadata.get(PACKED_WORDS_KEY, [])) for row in stored) == 2
        assert db.count(Segment, document_id=doc.id, kind="word", deleted_at=None) == 3


class TestFoundByItsIndexRow:
    """A packed word is found by its id through its `PackedWord` row (one read by primary key)."""

    def test_each_packed_word_has_one_index_row_naming_its_line(self, db):
        from fichero_server.models.packed_words import PackedWord

        _, kept = _stored_page(db)
        first_line = by_kind(kept, "line")[0]
        assert {(row.id, row.line_id) for row in db.query_in(PackedWord, "id", PACKED)} == {
            (PACKED[0], first_line.id), (PACKED[1], first_line.id)}

    def test_without_its_index_row_a_packed_word_is_not_found_by_id(self, db):
        from fichero_server.models.packed_words import PackedWord

        _stored_page(db)
        db.delete(db.get(PackedWord, PACKED[0]))
        assert db.get(Segment, PACKED[0]) is None, "the lookup reads the index row, never the lines' metadata"

    def test_a_materialised_word_leaves_the_index(self, db):
        from fichero_server.models.packed_words import PackedWord

        _stored_page(db)
        materialize_word(db, PACKED[0])
        assert db.get(PackedWord, PACKED[0]) is None and db.get(PackedWord, PACKED[1]) is not None


class TestALibraryPackedBeforeTheIndex:
    """A library whose words were packed before `PackedWord` existed gets its index rows once, when it opens: its packed
    words are found by id again, and a second open adds nothing (the review of sm-0.4, checklist item 7)."""

    @staticmethod
    def _packed_before_the_index(tmp_path):
        from fichero_server.db import Database
        from fichero_server.models.packed_words import PackedWord

        package = tmp_path / "Old.fichero"
        package.mkdir()
        db = Database(package / "fichero.duckdb")
        _stored_page(db)
        for place in db.query_in(PackedWord, "id", PACKED):
            db.delete(place)
        assert db.get(Segment, PACKED[0]) is None, "the old library: packed words with no index row"
        db.close()
        return package

    def test_opening_builds_the_missing_index_rows_once(self, tmp_path):
        from fichero_server.db.manager import DatabaseManager
        from fichero_server.models.packed_words import PackedWord

        package = self._packed_before_the_index(tmp_path)
        manager = DatabaseManager()
        try:
            db = manager.get_database(package)
            assert db.get(Segment, PACKED[0]) is not None and db.get(Segment, PACKED[1]) is not None
            line_id = converted_segment_id(ARTIFACT_ID, 0)
            assert {(row.id, row.line_id) for row in db.query_in(PackedWord, "id", PACKED)} == {
                (PACKED[0], line_id), (PACKED[1], line_id)}
            manager.close_all()
            db = manager.get_database(package)
            assert db.execute_fetchone("SELECT count(*) FROM packedwords")[0] == 2, "a second open adds nothing"
        finally:
            manager.close_all()

    def test_the_backfill_saves_only_missing_rows_and_marks_itself_done(self, db):
        from fichero_server.models.packed_words import PackedWord, backfill_packed_word_index

        _stored_page(db)
        db.delete(db.get(PackedWord, PACKED[1]))
        db.execute("DELETE FROM librarysettings WHERE id = 'packed_word_index_backfilled'")  # opened before the backfill
        assert backfill_packed_word_index(db) == 1
        assert db.get(PackedWord, PACKED[1]) is not None
        assert backfill_packed_word_index(db) == 0, "marked done: the second call reads one setting"
