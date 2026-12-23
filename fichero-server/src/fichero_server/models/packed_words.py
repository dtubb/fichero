"""A line's words kept as one packed row (`source.words.packed-per-line`, #5395, ruled 2026-10-04).

Apple Vision returns every word of a page as a flat box beside its line. Stored one row per word, a photo's words cost
about 2 MB; packed, they are one list on their line's row, each word an entry of integer coordinates. A packed word is
still a segment with its lasting id: `unpack_words` gives it back as the row conversion would have written, every
reader that wants a line's words goes through `words_of_line`, and an action that touches one word first makes it a
real row with `materialize_word` (materialised on touch).

Only a word that unpacks to exactly the row it was is packed: a word with a shape, a baseline, a label or a note of its
own, a parent, or a maker other than its line's, stays a row. Coordinates are millionths of the page, the tolerance
anchors are matched at (`_ANCHOR_TOLERANCE`), so a coordinate moves by half a millionth at most.
"""

from __future__ import annotations

from typing import Any

from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.segments import Segment, SegmentPass, bbox_and_tile_from_anchor, converted_segment_id

#: The line row's metadata key holding its words: one entry per word,
#: ``[box_index, x, y, w, h, char_start, char_end, confidence]``, coordinates in `UNIT`ths of the page.
PACKED_WORDS_KEY = "packed_words"
UNIT = 1_000_000
#: What a packable word's metadata may hold: the two keys conversion writes on every row.
_CONVERSION_KEYS = {"box_index", "page_index"}
#: Fields a packable word must leave at their defaults, so unpacking gives back the same row.
_UNSET_FIELDS = ("parent_segment_id", "kind_raw", "baseline", "language", "script", "language_meta", "script_meta",
                 "direction", "direction_meta", "line_progression", "orientation", "ground_truth_by",
                 "ground_truth_at", "deleted_at", "deleted_by")


def _packable(word: Segment, line: Segment) -> bool:
    anchor = word.anchor
    return (
        word.kind == "word" and word.version == 1 and not word.is_furniture and word.mark_state == "none"
        and all(getattr(word, name) is None for name in _UNSET_FIELDS)
        and set(word.metadata) <= _CONVERSION_KEYS and word.metadata.get("page_index") == line.metadata.get("page_index")
        and anchor.rect is not None and anchor.model_dump(exclude={"rect", "char_start", "char_end"}) == _bare_anchor(
            line.anchor, None, None, None).model_dump(exclude={"rect", "char_start", "char_end"})
        and (word.pass_id, word.provenance_kind, word.created_by, word.created_at, word.updated_at)
        == (line.pass_id, line.provenance_kind, line.created_by, line.created_at, line.updated_at)
    )


def _bare_anchor(line_anchor: SourceAnchor, rect: list[float] | None, start: int | None, end: int | None) -> SourceAnchor:
    return SourceAnchor(document_id=line_anchor.document_id, rendition_id=line_anchor.rendition_id, rect=rect,
                        char_start=start, char_end=end, granularity="word")


def _line_holding(word: Segment, lines: list[Segment]) -> Segment | None:
    """The one line whose character span holds the word's; None when the word has no span or no single line holds it.
    ponytail: Vision always gives both spans; a word with none could be placed by its box inside the line's."""
    start, end = word.anchor.char_start, word.anchor.char_end
    if start is None or end is None:
        return None
    holding = [line for line in lines if line.anchor.char_start is not None and line.anchor.char_end is not None
               and line.anchor.char_start <= start and end <= line.anchor.char_end]
    return holding[0] if len(holding) == 1 else None


def pack_line_words(rows: list[Segment]) -> list[Segment]:
    """One pass's converted rows with each packable word moved onto its line's row; the rest are returned as they came."""
    lines = [row for row in rows if row.kind == "line"]
    packed: dict[str, list[list[Any]]] = {}
    kept: list[Segment] = []
    for row in rows:
        line = _line_holding(row, lines) if row.kind == "word" else None
        if line is None or not _packable(row, line):
            kept.append(row)
            continue
        x, y, w, h = (round(value * UNIT) for value in row.anchor.rect)
        packed.setdefault(line.id, []).append(
            [row.metadata["box_index"], x, y, w, h, row.anchor.char_start, row.anchor.char_end, row.confidence])
    return [row.model_copy(update={"metadata": {**row.metadata, PACKED_WORDS_KEY: packed[row.id]}})
            if row.id in packed else row for row in kept]


def unpack_words(line: Segment, artifact_id: str) -> list[Segment]:
    """The line's packed words as the rows conversion would have written for them, in packed order."""
    words = []
    for box_index, x, y, w, h, start, end, confidence in line.metadata.get(PACKED_WORDS_KEY, []):
        anchor = _bare_anchor(line.anchor, [x / UNIT, y / UNIT, w / UNIT, h / UNIT], start, end)
        bbox_x, bbox_y, bbox_w, bbox_h, tile = bbox_and_tile_from_anchor(anchor)
        metadata: dict[str, Any] = {"box_index": box_index}
        if "page_index" in line.metadata:
            metadata["page_index"] = line.metadata["page_index"]
        words.append(Segment(
            id=converted_segment_id(artifact_id, box_index), document_id=line.document_id, pass_id=line.pass_id,
            kind="word", anchor=anchor, bbox_x=bbox_x, bbox_y=bbox_y, bbox_w=bbox_w, bbox_h=bbox_h, tile=tile,
            doc_kind=f"{line.document_id}:word", confidence=confidence, provenance_kind=line.provenance_kind,
            created_by=line.created_by, created_at=line.created_at, updated_at=line.updated_at, metadata=metadata,
        ))
    return words


def _artifact_of(db: Any, line: Segment) -> str:
    pass_row = db.get(SegmentPass, line.pass_id)
    if pass_row is None or not pass_row.source_artifact_id:
        raise ValueError(f"line {line.id} packs words but its pass {line.pass_id!r} names no source artifact")
    return pass_row.source_artifact_id


def words_of_line(db: Any, line: Segment) -> list[Segment]:
    """THE read of a line's words: its packed words, then its live word rows, each once."""
    real = [row for row in db.query(Segment, parent_segment_id=line.id) if row.kind == "word" and row.deleted_at is None]
    if not line.metadata.get(PACKED_WORDS_KEY):
        return real
    return unpack_words(line, _artifact_of(db, line)) + real


def packed_word(db: Any, document_id: str, segment_id: str) -> tuple[Segment, Segment] | None:
    """``(line, word)`` for a word packed on one of the page's lines, by the word's lasting id; None when no line packs it."""
    for line in db.query(Segment, document_id=document_id, kind="line"):
        if line.deleted_at is None and line.metadata.get(PACKED_WORDS_KEY):
            for word in unpack_words(line, _artifact_of(db, line)):
                if word.id == segment_id:
                    return line, word
    return None


def materialize_word(db: Any, document_id: str, segment_id: str) -> Segment | None:
    """Make a packed word a real row before an action touches it, and take it off its line's pack. A word that is
    already a row is returned as it is; None when the page has no segment by that id."""
    if (row := db.get(Segment, segment_id)) is not None:
        return row
    found = packed_word(db, document_id, segment_id)
    if found is None:
        return None
    line, word = found
    db.save(word)
    left = [entry for entry in line.metadata[PACKED_WORDS_KEY] if entry[0] != word.metadata["box_index"]]
    metadata = {key: value for key, value in line.metadata.items() if key != PACKED_WORDS_KEY}
    db.save(line.model_copy(update={"metadata": {**metadata, PACKED_WORDS_KEY: left} if left else metadata}))
    return word
