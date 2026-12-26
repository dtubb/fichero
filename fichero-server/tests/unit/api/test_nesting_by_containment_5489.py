"""A converted result nests by containment (`source.model.one-line-pass`, #5489; the ruled design: word in line in
region, the regions a model found kept). Kraken names each line's region; Apple's lines and words and a vision model's
boxes come flat, and are nested here by where they sit; a word nested in its line is still packed onto it (manager
ruling 2026-12-24)."""
from __future__ import annotations

from fichero_server.media.ocr_geometry import OCRGeometryBox, OCRGeometryResult
from fichero_server.models import Artifact, DocType, Document, FileType, Status
from tests.unit.api.test_one_store_authoritative_record_8185 import _convert


def _page(db, boxes: list[OCRGeometryBox], provider: str) -> Document:
    doc = Document(name="folio.jpg", doc_type=DocType.file, file_type=FileType.image, path="/f/folio.jpg",
                   status=Status.completed)
    db.save(doc)
    text = "\n".join(b.text for b in boxes if b.level == "line")
    db.save(Artifact(document_id=doc.id, artifact_type="transcription", provider=provider, content=text,
                     ocr_geometry=OCRGeometryResult(provider=provider, text=text, boxes=boxes)))
    return doc


def _tree(client, doc_id: str) -> dict:
    """Each served segment by its rectangle: (kind, the rectangle of its parent or None)."""
    served = client.get(f"/api/segments/document/{doc_id}").json()["segments"]
    rect = {s["id"]: tuple(round(v, 3) for v in s["anchor"]["rect"]) for s in served}
    return {rect[s["id"]]: (s["kind"], rect.get(s["parent_segment_id"])) for s in served}


REGION, BELOW = (0.05, 0.05, 0.9, 0.4), (0.1, 0.6, 0.5, 0.05)
FIRST, SECOND = (0.1, 0.1, 0.6, 0.05), (0.1, 0.2, 0.5, 0.05)


def _vlm_boxes() -> list[OCRGeometryBox]:
    """A vision model's boxes: one region, two lines in it and one below it, no parent named."""
    return [OCRGeometryBox(text="", bbox=list(REGION), level="region"),
            OCRGeometryBox(text="Anno domini", bbox=list(FIRST), level="line"),
            OCRGeometryBox(text="quinto die", bbox=list(SECOND), level="line"),
            OCRGeometryBox(text="f. 4", bbox=list(BELOW), level="line")]


class TestAFlatResultIsNestedByWhereItsBoxesSit:
    def test_a_vision_model_s_lines_sit_in_its_region_before_and_after_conversion(self, client, db, monkeypatch):
        doc = _page(db, _vlm_boxes(), "qwen")
        expected = {REGION: ("region", None), FIRST: ("line", REGION), SECOND: ("line", REGION), BELOW: ("line", None)}
        assert _tree(client, doc.id) == expected, "the provisional page nests"
        assert _convert(db, monkeypatch).pages_converted == 1
        assert _tree(client, doc.id) == expected, "the converted rows keep it"

    def test_apple_s_words_sit_in_their_lines_and_are_still_packed(self, client, db, monkeypatch):
        """Manager ruling 2026-12-24 (sm-1.3b (a)): word in line in region; packing keeps the line as a packed
        word's parent and gives it back on unpack."""
        from fichero_server.db.read_expanders import plain_reads
        from fichero_server.models import Segment
        from fichero_server.models.packed_words import PACKED_WORDS_KEY, words_of_line

        words = [(0.1, 0.1, 0.25, 0.05), (0.4, 0.1, 0.3, 0.05), (0.1, 0.2, 0.3, 0.05)]
        doc = _page(db, [OCRGeometryBox(text="Anno domini", bbox=list(FIRST), level="line", char_start=0, char_end=11),
                         OCRGeometryBox(text="quinto die", bbox=list(SECOND), level="line", char_start=12, char_end=22),
                         *[OCRGeometryBox(text=t, bbox=list(b), level="word", char_start=s, char_end=e)
                           for t, b, (s, e) in zip(["Anno", "domini", "quinto"], words, [(0, 4), (5, 11), (12, 18)])]],
                    "apple_vision")
        expected = {FIRST: ("line", None), SECOND: ("line", None),
                    words[0]: ("word", FIRST), words[1]: ("word", FIRST), words[2]: ("word", SECOND)}
        assert _tree(client, doc.id) == expected, "the provisional page nests its words"
        assert _convert(db, monkeypatch).pages_converted == 1
        assert _tree(client, doc.id) == expected, "the converted rows keep it"
        with plain_reads():
            stored = [s for s in db.query(Segment, document_id=doc.id) if s.deleted_at is None]
        assert {s.kind for s in stored} == {"line"}, "the words are packed onto their lines, no row of their own"
        first = next(s for s in stored if round(s.anchor.rect[1], 3) == FIRST[1])
        assert len(first.metadata[PACKED_WORDS_KEY]) == 2
        children = db.query(Segment, parent_segment_id=first.id)
        assert sorted(round(c.anchor.rect[0], 3) for c in children) == [0.1, 0.4], "found by their parent, once each"
        assert [w.parent_segment_id for w in words_of_line(db, first)] == [first.id, first.id]

    def test_a_parent_the_model_named_stands_and_a_box_half_outside_everything_stays_flat(self, client, db):
        other = (0.05, 0.5, 0.9, 0.45)
        boxes = [OCRGeometryBox(text="", bbox=list(REGION), level="region"),
                 OCRGeometryBox(text="", bbox=list(other), level="region"),
                 # named by the model into the second region, though it lies in the first
                 OCRGeometryBox(text="Anno domini", bbox=list(FIRST), level="line", metadata={"parent_box_index": 1}),
                 # mostly in neither: across the two regions' gap and off the right edge of both
                 OCRGeometryBox(text="astride", bbox=[0.8, 0.4, 0.19, 0.12], level="line")]
        tree = _tree(client, _page(db, boxes, "kraken").id)
        assert tree[FIRST] == ("line", other)
        assert tree[(0.8, 0.4, 0.19, 0.12)] == ("line", None)
