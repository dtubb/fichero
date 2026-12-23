"""A line's words kept as one packed row (`source.words.packed-per-line`, #5395, ruled 2026-10-04).

Apple Vision returns every word of a page as a flat box beside its line. Stored one row per word, a photo's words cost
about 2 MB; packed, they are one list on their line's row, each word an entry of integer coordinates. A packed word is
still a segment with its lasting id: `unpack_words` gives it back as the row conversion would have written, and the
`expand_*` functions below are `Segment`'s read expander (`db/read_expanders.py`), so every `Database` read returns
packed words as if they were rows. A stored row with the same id always wins over the packed entry, so saving an
unpacked word makes it a real row; `materialize_word` does that before an action touches one, and takes the entry
off the line.

Only a word that unpacks to exactly the row it was is packed: a word with a shape, a baseline, a label or a note of its
own, a parent, or a maker other than its line's, stays a row. Coordinates are millionths of the page, the tolerance
anchors are matched at (`_ANCHOR_TOLERANCE`), so a coordinate moves by half a millionth at most.
"""

from __future__ import annotations

from typing import Any

from fichero_server.db.read_expanders import plain_reads
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.segments import Segment, bbox_and_tile_from_anchor

#: The line row's metadata key holding its words: one entry per word,
#: ``[id, box_index, x, y, w, h, char_start, char_end, confidence]``, coordinates in `UNIT`ths of the page.
PACKED_WORDS_KEY = "packed_words"
UNIT = 1_000_000
#: What a packable word's metadata may hold: the two keys conversion writes on every row.
_CONVERSION_KEYS = {"box_index", "page_index"}
#: Fields a packable word must leave at their defaults, so unpacking gives back the same row.
_UNSET_FIELDS = ("parent_segment_id", "kind_raw", "baseline", "language", "script", "language_meta", "script_meta",
                 "direction", "direction_meta", "line_progression", "orientation", "ground_truth_by",
                 "ground_truth_at", "deleted_at", "deleted_by")
#: The lines that pack words, deleted or not: a Vision word never belonged to its line, so it outlives it.
_PACKING_LINES_SQL = "kind = 'line' AND CAST(metadata AS VARCHAR) LIKE '%\"packed_words\"%'"
#: The one line packing a given word id (bound as ``%"<id>"%``).
_LINE_PACKING_ID_SQL = "kind = 'line' AND CAST(metadata AS VARCHAR) LIKE $needle"
#: Filters that scope the search for packing lines; any other filter is applied to the unpacked words.
_SCOPES = ("document_id", "pass_id")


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
            [row.id, row.metadata["box_index"], x, y, w, h, row.anchor.char_start, row.anchor.char_end, row.confidence])
    return [row.model_copy(update={"metadata": {**row.metadata, PACKED_WORDS_KEY: packed[row.id]}})
            if row.id in packed else row for row in kept]


def unpack_words(line: Segment) -> list[Segment]:
    """The line's packed words as the rows conversion would have written for them, in packed order."""
    words = []
    for word_id, box_index, x, y, w, h, start, end, confidence in line.metadata.get(PACKED_WORDS_KEY, []):
        anchor = _bare_anchor(line.anchor, [x / UNIT, y / UNIT, w / UNIT, h / UNIT], start, end)
        bbox_x, bbox_y, bbox_w, bbox_h, tile = bbox_and_tile_from_anchor(anchor)
        metadata: dict[str, Any] = {"box_index": box_index}
        if "page_index" in line.metadata:
            metadata["page_index"] = line.metadata["page_index"]
        words.append(Segment(
            id=word_id, document_id=line.document_id, pass_id=line.pass_id, kind="word", anchor=anchor,
            bbox_x=bbox_x, bbox_y=bbox_y, bbox_w=bbox_w, bbox_h=bbox_h, tile=tile, doc_kind=f"{line.document_id}:word",
            confidence=confidence, provenance_kind=line.provenance_kind, created_by=line.created_by,
            created_at=line.created_at, updated_at=line.updated_at, metadata=metadata,
        ))
    return words


def _not_stored(db: Any, words: list[Segment]) -> list[Segment]:
    """The words no stored row (live or deleted) has taken the id of: a stored row wins."""
    if not words:
        return []
    with plain_reads():
        stored = {row.id for row in db.query_in(Segment, "id", [word.id for word in words])}
    return [word for word in words if word.id not in stored]


def _matches(word: Segment, filters: dict[str, Any]) -> bool:
    return all(getattr(word, key) in value if isinstance(value, (set, frozenset)) else getattr(word, key) == value
               for key, value in filters.items())


def _packed_matching(db: Any, filters: dict[str, Any]) -> list[Segment]:
    """Every packed, not-stored word the filters (scalars, or sets of allowed values) select."""
    if filters.get("kind", "word") != "word" and not (isinstance(filters.get("kind"), set) and "word" in filters["kind"]):
        return []
    scopes: list[dict[str, Any]] = [{}]
    for key in _SCOPES:
        value = filters.get(key)
        values = value if isinstance(value, (set, frozenset)) else ([] if value is None else [value])
        if values:
            scopes = [{**scope, key: one} for scope in scopes for one in values]
    with plain_reads():
        lines = [line for scope in scopes for line in db._query_where(Segment, _PACKING_LINES_SQL, {}, **scope)]
    return _not_stored(db, [word for line in lines for word in unpack_words(line) if _matches(word, filters)])


def expand_get(db: Any, found: Segment | None, segment_id: str) -> Segment | None:
    """A miss on `db.get(Segment, id)`: the packed word by that id, if a line holds one."""
    if found is not None:
        return found
    lines = db._query_where(Segment, _LINE_PACKING_ID_SQL, {"needle": f'%"{segment_id}"%'})
    words = [word for line in lines for word in unpack_words(line) if word.id == segment_id]
    return words[0] if words else None


def expand_query(db: Any, found: list[Segment], filters: dict[str, Any]) -> list[Segment]:
    return found + _packed_matching(db, filters)


def expand_query_where(db: Any, found: list[Segment], filters: dict[str, Any]) -> list[Segment]:
    return found + _packed_matching(db, filters)


def expand_query_in(db: Any, found: list[Segment], asked: tuple[str, list[Any]]) -> list[Segment]:
    column, values = asked
    if column != "id":
        return found + _packed_matching(db, {column: set(values)})
    have = {row.id for row in found}
    # ponytail: one search of the line metadata per missing id; a batch search when a caller asks for many.
    return found + [word for value in values if value not in have and (word := expand_get(db, None, value))]


def expand_count(db: Any, found: int, filters: dict[str, Any]) -> int:
    return found + len(_packed_matching(db, filters))


def words_of_line(db: Any, line: Segment) -> list[Segment]:
    """THE read of a line's words: its packed words, then its live word rows, each once."""
    real = [row for row in db.query(Segment, parent_segment_id=line.id) if row.kind == "word" and row.deleted_at is None]
    return _not_stored(db, unpack_words(line)) + real


def materialize_word(db: Any, segment_id: str) -> Segment | None:
    """Make a packed word a real row before an action touches it, and take its entry off the line. A word that is
    already a row is returned as it is; None when there is no segment by that id."""
    with plain_reads():
        if (row := db.get(Segment, segment_id)) is not None:
            return row
        lines = db._query_where(Segment, _LINE_PACKING_ID_SQL, {"needle": f'%"{segment_id}"%'})
    for line in lines:
        for word in unpack_words(line):
            if word.id == segment_id:
                db.save(word)
                left = [entry for entry in line.metadata[PACKED_WORDS_KEY] if entry[0] != segment_id]
                metadata = {key: value for key, value in line.metadata.items() if key != PACKED_WORDS_KEY}
                db.save(line.model_copy(update={"metadata": {**metadata, PACKED_WORDS_KEY: left} if left else metadata}))
                return word
    return None
