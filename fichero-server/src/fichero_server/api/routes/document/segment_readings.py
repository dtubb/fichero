"""Source-model slice 8 (#4934, #4929, #4932) — the ONE read of a segment's
readings, answering from both stores.

Spec: `build-notes-readings-cascade-orders.md`, "Slice 8", sections "Where
readings actually live today" and "Routes".

THE PROBLEM, stated plainly because it decides the whole shape of this file.
`ContentRepresentation` is a well-made record for a reading, and until this
slice NOTHING IN THE ENGINE EVER CREATED ONE. Every transcription, translation
and cleaned text a workflow makes is an ``Artifact`` row. So a naive slice 8
would start writing readings into the representation table and leave the
engine with TWO stores of readings — the exact fault this programme exists to
remove.

So readings get what segments got in slices 1 and 6: **one read seam, then
writers move one at a time.** This module is that seam. It answers with real
``ContentRepresentation`` rows AND with *provisional readings* read out of
artifacts, and a caller cannot tell which it got. A provisional reading's id
is ``legacy-reading:<artifact_id>:<box_index>`` and is refused on every write
(``assert_not_provisional``), because it names a run's output, not a record
somebody can correct in place.

**Nothing copies artifact text into readings, ever, in bulk.** A person
correcting a provisional reading writes ONE real reading naming the artifact
it came from (``derived_from_artifact_id``). Workflow tools move to writing
readings tool by tool, in later slices, each in its own commit, and an
artifact stays the record of a *run's output*.

Its own module, with the same ``/segments`` prefix as `segments.py` and
`segment_pictures.py`, so it reads as one resource to every client — the
pattern slice 7 set.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from collections.abc import Mapping
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator

from fichero_server.knowledge._common import stated_confidence
from fichero_server.actions.registry import ActionContext, registry
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.core.single_flight import single_flight
from fichero_server.db import Database
from fichero_server.llm.read_guard import read_flag_of
from fichero_server.llm.language_policy import (
    DIRECTION_ALTERNATING,
    DIRECTION_FOLLOWS_BASELINE,
    STATUS_UNKNOWN,
    first_strong_direction,
    resolve_direction,
    stated_direction_source,
)
from fichero_server.models import Artifact, ContentRepresentation, Document
from fichero_server.models.source_declarations import project_facts
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.readings import (
    BASE_READING_LEVEL,
    BUILTIN_READING_LEVELS,
    ChoiceNeedsAPerson,
    CountingAnswer,
    PassAnswer,
    PassBasis,
    OUTSIDE_FICHERO,
    PassCandidate,
    ReadingAnchorMismatch,
    ReadingCandidate,
    ReadingChoice,
    UnknownReadingKind,
    UnknownReadingLevel,
    canonical_reading_level,
    counting_level,
    doubtful_read,
    legacy_reading_segment_id,
    read_kind_as_level,
    reading_kind_filter,
    project_record_rule,
    reading_kinds,
    resolve_counting,
    rank_passes,
    resolve_working_pass,
)
from fichero_server.models.segments import (
    LEGACY_ID_PREFIX,
    ProvisionalSegmentIdError,
    Segment,
    SegmentPass,
    SegmentPassChoice,
    SegmentRead,
    derive_pass_provenance_kind,
    primary_live_segment_id,
    resolve_segment,
)
from fichero_server.core.off_loop import off_loop

router = APIRouter(prefix="/segments")


BandName = Literal["trusted", "likely", "unsure", "not read"]


class ReadingWordBand(BaseModel):
    """One word of a reading: where it is in `content` (`start` to `end`), its raw figure, its probability and its band."""

    text: str
    start: int
    end: int
    raw: float
    probability: float
    band: BandName


class ReadingBandBound(BaseModel):
    """A band and the lowest probability in it."""

    band: BandName
    lowest: float


class ReadingBands(BaseModel):
    """A reading's words with their calibrated probability and band (`hands.calib.four-bands-in-the-reader`), worked
    out at read time through the newest fit on the reader's card. The reading's own figures are not changed."""

    calibrated: bool
    #: When not calibrated, a reason code the app words: `not_calibrated` or `no_character_confidences`.
    why: str | None = None
    words: list[ReadingWordBand] = Field(default_factory=list)
    fitted_at: str | None = None
    ece: float | None = None
    method: str | None = None
    small_sample: bool = False
    bounds: list[ReadingBandBound] = Field(default_factory=list)


class ReadingRead(BaseModel):
    """One reading, read either from the representation table or from an
    artifact. The caller cannot tell which — `source.one-store`."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    #: True when this reading still lives in an ``Artifact`` row. Its id is
    #: refused on every write path.
    provisional: bool
    document_id: str
    segment_id: str | None = None
    kind: str
    content: str
    language: str | None = None
    script: str | None = None
    level: str | None = None
    #: Who made it — engine-set for a real row, derived from the artifact's
    #: provider and model for a provisional one. Never a trusting default.
    provenance_kind: ProvenanceKind
    #: WHICH person or agent (`source.reading.author-and-guideline`). For a
    #: provisional reading it is the artifact's provider: the run's own name is
    #: the only author that text has.
    created_by: str | None = None
    machine_confidence: float | None = None
    char_confidences: list[float] | None = None
    char_positions: list[float] | None = None
    #: Set only on the readings list, for a reading with character confidences.
    bands: ReadingBands | None = None
    read_from_rendition_id: str | None = None
    guideline: str | None = None
    corrects_representation_id: str | None = None
    derived_from_representation_id: str | None = None
    #: The artifact a provisional reading was read out of, or that a real
    #: reading corrects.
    derived_from_artifact_id: str | None = None
    pair_id: str | None = None
    pair_role: str | None = None
    #: Who read it, and in which run (`source.inspector.reading-says-who-read-it`): the model and
    #: provider the pass recorded, the run's thread id and the workflow it ran in (its name).
    producer_model: str | None = None
    producer_provider: str | None = None
    producer_run_id: str | None = None
    producer_step: str | None = None
    #: Withdrawn (`representation.retract`). The row stays; it stops counting.
    retracted: bool = False
    source_anchor: SourceAnchor | None = None
    created_at: datetime

    @model_validator(mode="before")
    @classmethod
    def _older_kind_read_as_level(cls, data: Any) -> Any:
        """A provisional reading out of a ``normalized_text`` artifact reads as a transcription at
        level regularised, like a stored row (`source.reading.normalized-text-is-a-level`)."""
        return read_kind_as_level(data)


class ReadingListResponse(BaseModel):
    """A segment's readings AND which one counts, in one answer.

    The counting answer rides on the list DELIBERATELY: a client that had to
    make a second call for it would render the list first, and the first frame
    a person sees would show a machine's guess with no label on it.
    """

    items: list[ReadingRead]
    count: int
    #: Per kind, because "which translation counts" and "which transcription
    #: counts" are separate questions (`source.reading.chosen-is-worked-out`).
    counting: dict[str, CountingAnswer]


def _as_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ProvisionalSegmentIdError):
        return HTTPException(422, str(exc))
    if isinstance(exc, (UnknownReadingKind, UnknownReadingLevel, ReadingAnchorMismatch)):
        return HTTPException(422, str(exc))
    if isinstance(exc, ChoiceNeedsAPerson):
        return HTTPException(403, str(exc))
    if isinstance(exc, LookupError):
        return HTTPException(404, str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(422, str(exc))
    return HTTPException(500, str(exc))


def _artifact_and_box(
    db: Database, segment_id: str, artifact_memo: dict[str, Artifact | None] | None = None
) -> tuple[Artifact | None, int | None]:
    """The artifact a segment's words still live in, and this segment's box in
    it — or ``(None, None)`` when there is no such block.

    Two shapes, one answer:

    * a PROVISIONAL segment id (``legacy:<artifact_id>:<n>``) names the
      artifact and the position outright;
    * a REAL row belongs to a pass, the pass names the artifact it was
      converted from, and the row recorded its own position at conversion
      (``metadata["box_index"]``). A row made from scratch recorded none, and
      correctly has no provisional reading.
    """
    def artifact(artifact_id: str) -> Artifact | None:
        # A page's lines all read the SAME artifact, and hydrating it parses every box's JSON. One
        # fetch per derivation, not one per line (#5077: the refresh made this quadratic).
        if artifact_memo is None:
            return db.get(Artifact, artifact_id)
        if artifact_id not in artifact_memo:
            artifact_memo[artifact_id] = db.get(Artifact, artifact_id)
        return artifact_memo[artifact_id]

    if segment_id.startswith(LEGACY_ID_PREFIX):
        body = segment_id[len(LEGACY_ID_PREFIX) :]
        artifact_id, _, tail = body.rpartition(":")
        if not artifact_id or not tail.isdigit():
            return None, None
        return artifact(artifact_id), int(tail)

    row = db.get(Segment, segment_id)
    if row is None:
        return None, None
    box_index = row.metadata.get("box_index")
    if not isinstance(box_index, int) or isinstance(box_index, bool):
        return None, None
    pass_row = db.get(SegmentPass, row.pass_id)
    if pass_row is None or not pass_row.source_artifact_id:
        return None, None
    return artifact(pass_row.source_artifact_id), box_index


def without_provisional_twins(items: list[ReadingRead]) -> list[ReadingRead]:
    """One listing per reading (`source.recipe.one-reading-a-line`, #6085): a provisional reading whose
    stored twin (same artifact, kind and content, not taken back) is also listed says the line twice, so
    it is dropped here and every client gets one row. The twin has the stored reading's words but not its
    date (the artifact's, not the row's), so what counts CAN change: where the twin was the newest machine
    reading, the counted words are now the next reading's, because the stored reading is the one ranked
    (#5558; `test_6085_one_listing.py`). A counting twin is no longer kept. A choice only ever names a
    stored reading.
    """
    stored = {
        (i.derived_from_artifact_id, i.kind, i.content)
        for i in items
        if not i.provisional and not i.retracted and i.derived_from_artifact_id is not None
    }
    if not stored:
        return items
    return [i for i in items if not (i.provisional and (i.derived_from_artifact_id, i.kind, i.content) in stored)]


def provisional_readings(
    db: Database,
    segment_id: str,
    *,
    allowed_kinds: list[str] | None = None,
    artifact_memo: dict[str, Artifact | None] | None = None,
    located: tuple[Artifact | None, int | None] | None = None,
) -> list[ReadingRead]:
    """This segment's readings that still live in an artifact.

    `located` is the `(artifact, box_index)` a caller that already holds the row has worked out
    (`_readings_for_live_rows`), so a whole page does not look every row up again.

    Offered ONLY when the artifact's own type is a reading kind this library
    knows: ``entities``, ``grouping`` and ``segmentation`` artifacts are
    outputs of a run, not readings of a line, and offering them as readings
    would be a lie about what they are.

    The text is the artifact's ``content`` sliced by the box's character span
    when the box carries one (#4309 keeps that link explicit), and the box's
    own ``text`` otherwise. Both come from the KEPT block, never from the live
    projection: the character spans index the artifact's own ``content``
    string, so reading them off an edited projection would slice the wrong
    text. raw-geometry-ok — this is the record of what the machine produced,
    which is exactly what a provisional reading reports.
    """
    artifact, box_index = located if located is not None else _artifact_and_box(db, segment_id, artifact_memo)
    if artifact is None or box_index is None:
        return []
    kinds = allowed_kinds if allowed_kinds is not None else reading_kinds(db)
    if artifact.artifact_type not in kinds:
        return []
    block = artifact.ocr_geometry  # raw-geometry-ok: see the docstring
    if block is None or not (0 <= box_index < len(block.boxes)):
        return []
    box = block.boxes[box_index]

    text: str | None = None
    if (
        box.char_start is not None
        and box.char_end is not None
        and artifact.content
        and box.char_end > box.char_start
    ):
        text = artifact.content[box.char_start : box.char_end]
    if not text:
        text = box.text or None
    if not text:
        return []

    return [
        ReadingRead(
            id=legacy_reading_segment_id(artifact.id, box_index),
            provisional=True,
            document_id=artifact.document_id,
            segment_id=segment_id,
            kind=artifact.artifact_type,
            content=text,
            provenance_kind=derive_pass_provenance_kind(
                provider=box.provider or artifact.provider,
                model=box.model or artifact.model,
            ),
            created_by=box.provider or artifact.provider,
            machine_confidence=box.confidence,
            derived_from_artifact_id=artifact.id,
            producer_model=box.model or artifact.model,
            producer_provider=box.provider or artifact.provider,
            producer_run_id=artifact.run_id,
            created_at=artifact.created_at,
        )
    ]


def _reading_read_from_row(row: ContentRepresentation) -> ReadingRead:
    return ReadingRead(
        id=row.id,
        provisional=False,
        document_id=row.document_id,
        segment_id=row.segment_id,
        kind=row.kind,
        content=row.content,
        language=row.language,
        script=row.script,
        # `normalised` (the old third level) reads back as `regularised`, the level it means; the row
        # itself is never rewritten (`source.reading.levels`).
        level=canonical_reading_level(row.level),
        # A row written before this slice has no recorded maker, and saying
        # `unknown` is the truth about it -- never `human`, which is the
        # defect #4868/#4869 exist to stop.
        provenance_kind=row.provenance_kind or ProvenanceKind.unknown,
        created_by=row.created_by,
        machine_confidence=row.machine_confidence,
        char_confidences=row.char_confidences,
        char_positions=row.char_positions,
        read_from_rendition_id=row.read_from_rendition_id,
        guideline=row.guideline,
        corrects_representation_id=row.corrects_representation_id,
        derived_from_representation_id=row.derived_from_representation_id,
        derived_from_artifact_id=row.derived_from_artifact_id,
        pair_id=row.pair_id,
        pair_role=row.pair_role,
        producer_model=row.producer_model,
        producer_run_id=row.producer_run_id,
        retracted=row.retracted_at is not None,
        source_anchor=row.source_anchor,
        created_at=row.created_at,
    )


def readings_of_segment(
    db: Database, segment_id: str, *, artifact_memo: dict[str, Artifact | None] | None = None,
    with_provisional_twins: bool = False,
) -> list[ReadingRead]:
    """Every reading of one segment, from BOTH stores.

    One listing per reading (#6085): a provisional reading whose stored twin is also listed is dropped
    (`without_provisional_twins`). `with_provisional_twins=True` keeps it, for a caller that looks a
    reading up by id: a verdict recorded on the line's reading before conversion is keyed by the
    provisional id, which conversion does not carry over, and a new editorial span may still name that
    id (it is accepted and kept, though not drawn).

    A real segment is resolved first (`resolve_segment`), so a reading written
    against an id that has since been merged away is still found under the
    segment that id now means -- an id never moves, and a reference to it must
    never dead-end.
    """
    live_id = segment_id
    if not segment_id.startswith(LEGACY_ID_PREFIX):
        resolved = resolve_segment(db, segment_id)
        live_id = primary_live_segment_id(resolved) or segment_id

    rows = list(db.query(ContentRepresentation, segment_id=live_id))
    if live_id != segment_id:
        rows.extend(db.query(ContentRepresentation, segment_id=segment_id))
    seen: set[str] = set()
    items: list[ReadingRead] = []
    for row in rows:
        if row.id in seen:
            continue
        seen.add(row.id)
        items.append(_reading_read_from_row(row))
    items.extend(provisional_readings(db, live_id, artifact_memo=artifact_memo))
    return items if with_provisional_twins else without_provisional_twins(items)


def _document_readings(db: Database, document_id: str) -> list[ContentRepresentation]:
    """Every stored reading of a document, loaded ONCE per derivation (slice 12, #4940).

    `_text_bearing_rows` needs them for their segment ids and `_readings_for_live_rows` for
    their content. Each used to query them itself, so every reading was hydrated twice: on the
    Cherokee page (3,910 words) the second load was most of the derivation's time.
    """
    return list(db.query(ContentRepresentation, document_id=document_id))


def _text_bearing_rows(
    db: Database,
    document_id: str,
    pass_id: str,
    *,
    readings: list[ContentRepresentation] | None = None,
) -> list[Segment]:
    """The rows of `pass_id` that can have a reading -- the only rows `document_text` uses.

    `readings` is the document's stored readings when the caller has them already
    (`_document_readings`); omitted, they are loaded here.

    A row has a reading when a stored reading names it, or -- in a pass converted from a
    machine artifact -- when it recorded its box in that artifact (`metadata["box_index"]`,
    the provisional reading's key). Every other row is skipped by the derivation anyway, so it
    is not loaded: the ids come from the readings table and one SQL scan, and only those rows
    are hydrated. The same rows, in the same order, as loading the whole pass
    (`TestTheTextIsDerivedFromTheLinesThatCarryIt`).
    """
    if readings is None:
        readings = _document_readings(db, document_id)
    ids = {rep_row.segment_id for rep_row in readings if rep_row.segment_id}
    pass_row = db.get(SegmentPass, pass_id)
    if pass_row is not None and pass_row.source_artifact_id:
        ids.update(db.segment_ids_with_box_index(pass_id))
    if not ids:
        return []
    return [row for row in db.query_in(Segment, "id", sorted(ids)) if row.pass_id == pass_id]


def counting_texts(db: Database, rows: list[Segment], kind: str = "transcription") -> dict[str, str]:
    """Each row's counting reading's text (`counting_readings`)."""
    return {segment_id: reading.content for segment_id, reading in counting_readings(db, rows, kind).items()}


def _counting_at_level(level: str) -> Any:
    """`counting_of_kind_filter`, narrowed to the answer at `level`."""
    def answer(db: Database, segment_id: str, items: list[ReadingRead], kind: str, **kwargs: Any) -> CountingAnswer | None:
        return counting_by_kind_and_level(db, segment_id, items, **kwargs).get((reading_kind_filter(kind)[0], counting_level(level)))
    return answer


def counting_answers(
    db: Database, rows: list[Segment] | list[SegmentRead], kind: str = "transcription", level: str | None = None,
) -> dict[str, tuple[ReadingRead, CountingAnswer | None]]:
    """Each row's COUNTING reading AND why it counts, for a row with any reading of `kind` (#6451). Where NONE counts the answer is
    None and the reading is the newest person's (else the newest), so a label can name it ("N readings, none chosen").

    `level` asks for the reading that counts AT that level (`counting_by_kind_and_level`) instead of the kind's: a row with no
    reading at the level has no answer (#7112).

    `counting_readings` is this, narrowed to the rows where one counts. By segment id, for a list of rows at once (#5139).

    What a segment list hands back as `text`: the same answer the page's text uses for that
    segment (`counting_by_kind`, the project's rule, a person's choice), so a list row and the
    page can never disagree. ONE readings query and one choices query for the whole list, by
    segment id (indexed) -- not a request per segment, which is what a caller had to do before,
    and not a whole document's readings for one page of a library listing. A row with no
    reading of `kind` is absent.

    A row whose words still live in its result -- a provisional row (`SegmentRead` with a ``legacy:`` id) or a converted
    row that recorded its box -- also counts those words (`provisional_readings`), as the page text does
    (`_readings_for_live_rows`), so a row names the same reading, basis and reader before its page converts and after
    (`source.convert.half-done-reads-the-same`, #8025).
    """
    ids = [row.id for row in rows]
    if not ids:
        return {}
    by_segment: dict[str, list[ReadingRead]] = {}
    rep_rows: dict[str, list[ContentRepresentation]] = {}
    for rep_row in db.query_in(ContentRepresentation, "segment_id", ids):
        rep_rows.setdefault(rep_row.segment_id, []).append(rep_row)
        if matches_kind_filter(rep_row, kind):
            by_segment.setdefault(rep_row.segment_id, []).append(_reading_read_from_row(rep_row))
    kinds: list[str] | None = None
    artifact_memo: dict[str, Artifact | None] = {}
    passes: dict[str, SegmentPass | None] = {}
    for row in rows:
        located = _result_box_of(db, row, passes, artifact_memo)
        if located[0] is None:
            continue
        # Looked up only for a row with result words: a page of stored rows alone never reads the kinds table (#8025).
        kinds = reading_kinds(db) if kinds is None else kinds
        found = [
            i for i in provisional_readings(db, row.id, allowed_kinds=kinds, located=located) if matches_kind_filter(i, kind)
        ]
        if found:
            by_segment[row.id] = without_provisional_twins(by_segment.get(row.id, []) + found)
    if not by_segment:
        return {}
    rule = project_record_rule(db)
    choices: dict[str, list[ReadingChoice]] = {}
    for choice in db.query_in(ReadingChoice, "segment_id", list(by_segment)):
        choices.setdefault(choice.segment_id, []).append(choice)
    texts: dict[str, tuple[ReadingRead, CountingAnswer | None]] = {}
    pass_of = {row.id: row.pass_id for row in rows}
    rows_by_id = {row.id: row for row in rows}   # the rows this list holds: never read again one by one
    # Every line's retired words (#5190) worked out at once, before the loop: line by line it was four queries a line.
    want_kind, _want_level = reading_kind_filter(kind)
    parent_ids = {
        row.parent_segment_id for segment_id in by_segment
        if (row := rows_by_id.get(segment_id)) is not None and row.kind == "word" and row.parent_segment_id
    }
    parents = [rows_by_id[i] for i in parent_ids if i in rows_by_id]
    if missing := [i for i in parent_ids if i not in rows_by_id]:
        parents += db.query_in(Segment, "id", missing)
    retired_memo: dict[tuple[str, str], set[str]] = {(row.id, want_kind): set() for row in parents if row.kind != "line"}
    for line_id, by_word in retired_word_readings_of_lines(
        db, [row for row in parents if row.kind == "line"], want_kind, rule, rep_rows=rep_rows,
    ).items():
        retired_memo[(line_id, want_kind)] = set().union(*by_word.values())
    marked = ground_truth_pass_ids(db, pass_of.values())
    measures = ReadingMeasures(db)
    for segment_id, items in by_segment.items():
        counted = (counting_of_kind_filter if level is None else _counting_at_level(level))(
            db, segment_id, items, kind, rule=rule, choices=choices.get(segment_id, []),
            retired_memo=retired_memo, on_ground_truth=pass_of.get(segment_id) in marked, measures=measures,
            segment=rows_by_id[segment_id],
        )
        if counted is not None and counted.representation_id is not None:
            texts[segment_id] = (next(i for i in items if i.id == counted.representation_id), counted)
        else:
            people = [i for i in items if i.provenance_kind == ProvenanceKind.human]
            texts[segment_id] = (max(people or items, key=lambda i: (i.created_at, i.id)), None)
    return texts


def counting_readings(
    db: Database, rows: list[Segment], kind: str = "transcription", level: str | None = None,
) -> dict[str, ReadingRead]:
    """Each row's COUNTING reading of `kind`, at `level` when given (see `counting_answers`); a row where none counts is absent."""
    return {
        segment_id: reading
        for segment_id, (reading, answer) in counting_answers(db, rows, kind, level).items() if answer is not None
    }


def counting_readings_of_every_kind(db: Database, rows: list[Segment]) -> dict[str, dict[str, ReadingRead]]:
    """Each row's counting reading of EVERY kind this library has, by segment id then kind: `counting_readings` once per kind,
    so the queries are the kinds' and not the rows' (`segments._counting_readings` is the one-row form)."""
    from fichero_server.models.readings import reading_kinds

    by_segment: dict[str, dict[str, ReadingRead]] = {}
    for kind in reading_kinds(db):
        for segment_id, reading in counting_readings(db, rows, kind).items():
            by_segment.setdefault(segment_id, {})[kind] = reading
    return by_segment


def _readings_for_live_rows(
    db: Database,
    rows: list[Segment],
    document_id: str,
    artifact_memo: dict[str, Artifact | None],
    *,
    readings: list[ContentRepresentation] | None = None,
) -> dict[str, list[ReadingRead]]:
    """`readings_of_segment` for every row of a page at once -- the SAME items, in the same order.

    Slice 12 (#4940): deriving a 20,000-segment page took ~14.5 s, and every text-changing undo
    pays it. `readings_of_segment` is the right call for ONE id that may have moved; for a page's
    LIVE rows already in hand it re-walked forwarding for ids that are by definition themselves,
    ran one representation query and one `reading_kinds` query per row, and fetched each row and
    its pass again for the provisional half. Here: one representation query for the document,
    the kinds once, each pass once, no forwarding walk.
    """
    by_segment: dict[str, list[ReadingRead]] = {row.id: [] for row in rows}
    if readings is None:
        readings = _document_readings(db, document_id)
    for rep_row in readings:
        if rep_row.segment_id in by_segment:
            by_segment[rep_row.segment_id].append(_reading_read_from_row(rep_row))
    kinds = reading_kinds(db)
    passes: dict[str, SegmentPass | None] = {}
    for row in rows:
        located = _result_box_of(db, row, passes, artifact_memo)
        if located[1] is None:
            continue
        by_segment[row.id].extend(provisional_readings(db, row.id, allowed_kinds=kinds, located=located))
        by_segment[row.id] = without_provisional_twins(by_segment[row.id])
    return by_segment


def _result_box_of(
    db: Database,
    row: Segment | SegmentRead,
    passes: dict[str, SegmentPass | None],
    artifact_memo: dict[str, Artifact | None],
) -> tuple[Artifact | None, int | None]:
    """`_artifact_and_box` for a row already in hand: each pass and artifact fetched once per caller (`passes`, `artifact_memo`),
    never the row again. A provisional row's id names both; a converted row recorded its box (`metadata["box_index"]`).
    A result of another document has no box here (#4958): its words are never this row's."""
    if row.id.startswith(LEGACY_ID_PREFIX):
        artifact, box_index = _artifact_and_box(db, row.id, artifact_memo)
        return (artifact, box_index) if artifact is not None and artifact.document_id == row.document_id else (None, None)
    box_index = row.metadata.get("box_index")
    if not isinstance(box_index, int) or isinstance(box_index, bool):
        return None, None
    if row.pass_id not in passes:
        passes[row.pass_id] = db.get(SegmentPass, row.pass_id)
    pass_row = passes[row.pass_id]
    if pass_row is None or not pass_row.source_artifact_id:
        return None, None
    if pass_row.source_artifact_id not in artifact_memo:
        artifact_memo[pass_row.source_artifact_id] = db.get(Artifact, pass_row.source_artifact_id)
    artifact = artifact_memo[pass_row.source_artifact_id]
    return (artifact, box_index) if artifact is not None and artifact.document_id == row.document_id else (None, None)


class ReadingMeasures:
    """What ranks one machine reading over another (#5558), looked up once per caller and memoised: whether
    a person checked it, and its reader's measured CER on this project. A caller counting a whole page
    hands one in, so the verdicts are read once and each reader's card once, not once per line.

    * **Checked.** The reading's own standing verdict (`check.verdict`; a person's outranks a model's, then the newest) is a person's confirm; or it was made
      from a page reading (`derived_from_artifact_id`, the tie) a person confirmed (their newest verdict on
      it) or marked reviewed, and its own standing verdict is not a reject (a doubtful tied stretch stays
      doubtful).
    * **Measured.** The reader is the page result it was read in (`derived_from_artifact_id`: its provider
      and model), its CER the newest evaluation on that model's card scored on this project's pages
      (`evaluation.measured_here`: the bake-off). A cloud reader is not measured yet (the evaluation has no
      remote target), so it is never ranked by score.
    """

    def __init__(self, db: Database) -> None:
        self.db = db
        self._verdicts: dict[str, Any] | None = None
        self._artifacts: dict[str, tuple[bool, float | None]] = {}
        self._scores: dict[tuple[str, str], float | None] = {}

    def _newest_verdicts(self) -> dict[str, Any]:
        """The standing reading verdict per target (a person's over a model's, `checking.verdicts.standing`), and the
        newest a PERSON gave (keyed `person:<id>`)."""
        if self._verdicts is None:
            from fichero_server.checking.verdicts import standing
            from fichero_server.models.checking import CheckVerdict

            newest: dict[str, Any] = {}
            for v in sorted(self.db.query(CheckVerdict, layer="readings"), key=standing):
                newest[v.target_id] = v
                if v.trust == "person":
                    newest[f"person:{v.target_id}"] = v
            self._verdicts = newest
        return self._verdicts

    def _score(self, model: str, reader: str) -> float | None:
        if (model, reader) not in self._scores:
            from fichero_server.training.evaluation import measured_here

            self._scores[(model, reader)] = measured_here(self.db, model, reader)
        return self._scores[(model, reader)]

    def _of_artifact(self, artifact_id: str) -> tuple[bool, float | None]:
        if artifact_id not in self._artifacts:
            artifact = self.db.get(Artifact, artifact_id)
            if artifact is None:
                self._artifacts[artifact_id] = (False, None)
            else:
                said = self._newest_verdicts().get(f"person:{artifact_id}")
                checked = bool(artifact.reviewed) or (said is not None and said.verdict == "confirm")
                reader = "kraken" if artifact.provider == "kraken" else "vision"
                score = self._score(artifact.model, reader) if artifact.model and artifact.provider != "human" else None
                self._artifacts[artifact_id] = (checked, score)
        return self._artifacts[artifact_id]

    def of(self, item: ReadingRead) -> dict[str, Any]:
        """`checked` and `reader_cer` for one machine reading; nothing for a person's (they outrank both)."""
        if item.provenance_kind is ProvenanceKind.human or item.provisional:
            return {}
        verdicts = self._newest_verdicts()
        own = verdicts.get(item.id)
        own_person = verdicts.get(f"person:{item.id}")
        checked, score = self._of_artifact(item.derived_from_artifact_id) if item.derived_from_artifact_id else (False, None)
        if own_person is not None and own_person.verdict == "confirm":
            checked = True
        elif own is not None and own.verdict == "reject":
            checked = False
        return {"checked": checked, "reader_cer": score}


def _candidate(
    item: ReadingRead, on_ground_truth: bool = False, measures: ReadingMeasures | None = None,
) -> ReadingCandidate:
    """`on_ground_truth`: the reading's segment is on a pass a person marked ground truth (#5513), so the
    FILE's reading there is vouched for by a person. Only the file's: a machine's reading added to such a
    pass later is still a machine's. `measures`: what ranks machine readings (#5558); without it they
    rank by date alone."""
    return ReadingCandidate(
        representation_id=item.id,
        kind=item.kind,
        provenance_kind=item.provenance_kind,
        created_at=item.created_at,
        retracted=item.retracted,
        provisional=item.provisional,
        corrects_representation_id=item.corrects_representation_id,
        vouched_by_a_person=on_ground_truth and item.provenance_kind is ProvenanceKind.external_import,
        **(measures.of(item) if measures is not None else {}),
    )


def ground_truth_pass_ids(db: Database, pass_ids: Any) -> set[str]:
    """Which of these passes a person marked ground truth (#5513): one `get` per distinct pass, so a
    caller counting a whole page asks once per pass, not once per line."""
    marked: set[str] = set()
    for pass_id in set(pass_ids):
        if pass_id and not pass_id.startswith(LEGACY_ID_PREFIX):
            row = db.get(SegmentPass, pass_id)
            if row is not None and row.ground_truth:
                marked.add(pass_id)
    return marked


def segment_on_ground_truth(db: Database, segment_id: str) -> bool:
    """Whether one segment lies on a pass a person marked ground truth (#5513)."""
    if segment_id.startswith(LEGACY_ID_PREFIX):
        return False
    row = db.get(Segment, segment_id)
    return row is not None and bool(ground_truth_pass_ids(db, [row.pass_id]))


def retired_word_readings(db: Database, line: Segment, kind: str, rule: Any) -> dict[str, set[str]]:
    """The word readings a person's edit of ``line`` took out, by word segment id (#5190, ruled 2026-09-28).

    `source.textedit.retiring-is-part-of-the-edit`: worked out at read time from the line's
    COUNTING reading, never written. Only a person's line reading retires anything (a machine's is
    never the record over a reading it disagrees with, #5175), and only readings older than it
    ("retired" names the readings that existed when the line was edited; a word given a reading
    afterwards counts). ⌘Z retracts the line reading, so this answers nothing retired and the words
    count again with nothing about them written.
    """
    return retired_word_readings_of_lines(db, [line], kind, rule)[line.id]


def retired_word_readings_of_lines(
    db: Database, lines: list[Segment], kind: str, rule: Any, *,
    rep_rows: Mapping[str, list[ContentRepresentation]] | None = None,
) -> dict[str, dict[str, set[str]]]:
    """`retired_word_readings` for every line of a page at once, by line id: the words, the readings, the choices and each
    pass's as-written order are read once for all of them. Line by line it was four queries a line (484 of a 121-line page's
    862 queries, perf-optimize 2026-11-27). `rep_rows` are the stored readings a caller already holds, by segment id; the
    rows of any segment not in it are read here."""
    if not lines:
        return {}
    words_by_line: dict[str, list[Segment]] = {}
    for row in db.query_in(Segment, "parent_segment_id", [line.id for line in lines]):
        if row.kind == "word" and row.deleted_at is None:
            words_by_line.setdefault(row.parent_segment_id, []).append(row)
    everything = [*lines, *(word for words in words_by_line.values() for word in words)]
    held = dict(rep_rows or {})
    if missing := [row.id for row in everything if row.id not in held]:
        for rep_row in db.query_in(ContentRepresentation, "segment_id", missing):
            held.setdefault(rep_row.segment_id, []).append(rep_row)
    # `document_id` is not read when `readings=` is given, so one call serves every document's rows.
    readings = _readings_for_live_rows(
        db, everything, lines[0].document_id, {},
        readings=[rep_row for row in everything for rep_row in held.get(row.id, [])],
    )
    choices: dict[str, list[ReadingChoice]] = {}
    for choice in db.query_in(ReadingChoice, "segment_id", [row.id for row in everything]):
        if choice.kind == kind:
            choices.setdefault(choice.segment_id, []).append(choice)
    sequences: dict[str, dict[str, int] | None] = {}
    out: dict[str, dict[str, set[str]]] = {}
    for line in lines:
        if line.pass_id not in sequences:
            sequences[line.pass_id] = _as_written_sequence(db, line.pass_id)
        out[line.id] = _retired_by_word(
            line, words_by_line.get(line.id, []), readings, choices, sequences[line.pass_id], kind, rule,
        )
    return out


def _retired_by_word(
    line: Segment, siblings: list[Segment], readings: Mapping[str, list[ReadingRead]],
    choices: Mapping[str, list[ReadingChoice]], sequence: dict[str, int] | None, kind: str, rule: Any,
) -> dict[str, set[str]]:
    """`retired_word_readings` for one line, from readings and choices (of `kind`) already in hand, by segment id."""
    # The line AS WRITTEN (`source.reading.counts-per-level`): a person's expanded or regularised reading
    # of the line is not an edit of what it says, so it retires no word.
    line_items = [
        i for i in readings.get(line.id, [])
        if i.kind == kind and counting_level(i.level) == BASE_READING_LEVEL
    ]
    if not line_items:
        return {}
    by_id = {i.id: i for i in line_items}
    counted = by_id.get(resolve_counting(rule, choices.get(line.id, []), [_candidate(i) for i in line_items]).representation_id or "")
    if counted is None or counted.provenance_kind is not ProvenanceKind.human:
        return {}
    chain: list[str] = []
    node, seen = counted, set()
    while node is not None and node.id not in seen:   # the corrections it builds on, oldest first
        chain.append(node.content)
        seen.add(node.id)
        node = by_id.get(node.corrects_representation_id or "")
    chain.reverse()

    # The words in the order the page reads them, each with what counted before the edit.
    siblings = list(siblings)
    if sequence is not None and all(row.id in sequence for row in siblings):
        siblings.sort(key=lambda row: (sequence[row.id], row.id))
    else:
        siblings.sort(key=_segment_order_key)
    words: list[tuple[str, str]] = []
    older_by_word: dict[str, list[ReadingRead]] = {}
    for row in siblings:
        older = [
            i for i in readings.get(row.id, [])
            if i.kind == kind and counting_level(i.level) == BASE_READING_LEVEL
            and i.created_at < counted.created_at
        ]
        if not older:
            continue
        older_by_word[row.id] = older
        answer = resolve_counting(rule, choices.get(row.id, []), [_candidate(i) for i in older])
        text = next((i.content for i in older if i.id == answer.representation_id), None)
        if text:
            words.append((row.id, text))
    from fichero_server.models.word_spans import words_that_leave  # lazy: app-import budget (#3950)

    return {
        word_id: {reading.id for reading in older_by_word.get(word_id, [])}
        for word_id in words_that_leave(words, chain)
    }


def retired_readings_of(
    db: Database, segment_id: str, kind: str, rule: Any, memo: dict[tuple[str, str], set[str]],
    segment: Segment | None = None,
) -> set[str]:
    """The readings of ``segment_id`` (a word) its line's edit retired; empty for anything else.
    ``memo`` holds each line's answer, so a list or an export works a line out once. ``segment`` is the
    row, for a caller that holds it already."""
    segment = segment or db.get(Segment, segment_id)
    if segment is None or segment.kind != "word" or not segment.parent_segment_id:
        return set()
    if (segment.parent_segment_id, kind) not in memo:
        line = db.get(Segment, segment.parent_segment_id)
        by_word = retired_word_readings(db, line, kind, rule) if line is not None and line.kind == "line" else {}
        memo[(segment.parent_segment_id, kind)] = set().union(*by_word.values())
    return memo[(segment.parent_segment_id, kind)]


def counting_by_kind_and_level(
    db: Database,
    segment_id: str,
    items: list[ReadingRead],
    *,
    rule: Any = None,
    choices: list[ReadingChoice] | None = None,
    retired_memo: dict[tuple[str, str], set[str]] | None = None,
    lines_read_by_a_person_skip_their_words: bool = False,
    on_ground_truth: bool | None = None,
    measures: ReadingMeasures | None = None,
    segment: Segment | None = None,
) -> dict[tuple[str, str], CountingAnswer]:
    """The counting answer for each (kind, level) present, worked out fresh (`source.reading.counts-per-level`).

    A level is how far a transcription was taken from the ink, so the readings of one kind compete only
    with the readings AT THEIR LEVEL: a person's expanded reading of a line never replaces its as-written
    one, and a person's as-written correction never retires an expanded one. A reading with no level
    competes at ``as_written`` (`readings.counting_level`). A choice counts at the level of the reading it
    names; a correction retires only a reading at its own level.

    Nothing about it is stored (`source.reading.chosen-is-worked-out`), so
    this is computed on every read rather than cached: a cache would be a
    second, stale copy of exactly the fact this design refuses to store.
    """
    # `rule` and `choices` may be handed in by a caller deriving a whole page, which fetches them
    # ONCE (slice 12: one choice query per line was most of a dense page's remaining cost). The
    # answer is the same either way -- it is still worked out fresh, never stored.
    if rule is None:
        rule = project_record_rule(db)
    if choices is None:
        choices = list(db.query(ReadingChoice, segment_id=segment_id))
    # On a pass a person marked ground truth, the file's readings count as a person's (#5513). A caller
    # deriving a whole page says so per pass (`ground_truth_pass_ids`); otherwise it is looked up here.
    if on_ground_truth is None:
        on_ground_truth = segment_on_ground_truth(db, segment_id)
    # A word a person's edit of its line took out does not count (#5190). The page's own
    # derivation passes `lines_read_by_a_person_skip_their_words`: it never reads the words under
    # a line a person read, so it cannot meet a retired word, and a dense page skips the lookup.
    memo = retired_memo if retired_memo is not None else {}
    # Which machine reading counts is ranked by checking and measured score (#5558). A caller counting a
    # whole page hands one `measures` in; otherwise this segment's are looked up here.
    # They are looked up only where they can change the answer: two or more machine readings at a level.
    answers: dict[tuple[str, str], CountingAnswer] = {}
    retired_of_kind: dict[str, set[str]] = {}
    for kind, level in sorted({(item.kind, counting_level(item.level)) for item in items}):
        if kind not in retired_of_kind:
            retired_of_kind[kind] = (
                set() if lines_read_by_a_person_skip_their_words
                else retired_readings_of(db, segment_id, kind, rule, memo, segment)
            )
        retired = retired_of_kind[kind]
        at_level = [item for item in items if item.kind == kind and counting_level(item.level) == level]
        ranked = None
        if sum(item.provenance_kind is not ProvenanceKind.human and not item.provisional for item in at_level) > 1:
            if measures is None:
                measures = ReadingMeasures(db)
            ranked = measures
        answers[(kind, level)] = resolve_counting(
            rule,
            # A choice names its reading, and `resolve_counting` skips one whose reading is not among
            # these candidates, so a choice made at another level never decides this one.
            [row for row in choices if row.kind == kind],
            [
                _candidate(item, on_ground_truth, ranked).model_copy(update={"retracted": True})
                if item.id in retired else _candidate(item, on_ground_truth, ranked)
                for item in at_level
            ],
        )
    return answers


def _level_rank(level: str) -> tuple[bool, int, str]:
    """``as_written`` first, then the shipped levels in order, then a project's own by name."""
    order = [key for key, _label in BUILTIN_READING_LEVELS]
    return (level != BASE_READING_LEVEL, order.index(level) if level in order else len(order), level)


def counting_by_kind(
    db: Database,
    segment_id: str,
    items: list[ReadingRead],
    **kwargs: Any,
) -> dict[str, CountingAnswer]:
    """The counting answer for each kind present: the one at ``as_written`` (a reading with no level
    included) when the kind has readings there, else at the first level it has (`_level_rank`).

    What the page's text, segment lists, the readings list and export read (`source.reading.counts-per-level`),
    so an expanded or regularised reading of a line never stands in for what the line says as written.
    `counting_by_kind_and_level` has every level's answer."""
    answers: dict[str, CountingAnswer] = {}
    by_level = counting_by_kind_and_level(db, segment_id, items, **kwargs)
    for (kind, _level), answer in sorted(by_level.items(), key=lambda pair: (pair[0][0], _level_rank(pair[0][1]))):
        answers.setdefault(kind, answer)
    return answers


def matches_kind_filter(item: Any, kind: str) -> bool:
    """Whether a reading (a row or a `ReadingRead`) is one a ``kind`` filter asks for: of that kind, or,
    for an older aliased kind (``normalized_text``), of the kind it aliases at its level
    (`source.reading.normalized-text-is-a-level`), so an old caller's filter still finds them."""
    want_kind, want_level = reading_kind_filter(kind)
    return item.kind == want_kind and (want_level is None or counting_level(item.level) == want_level)


def counting_of_kind_filter(
    db: Database, segment_id: str, items: list[ReadingRead], kind: str, **kwargs: Any,
) -> CountingAnswer | None:
    """The counting answer a ``kind`` filter asks for: the kind's (`counting_by_kind`), or, for an older
    aliased kind, the answer at its level (`counting_by_kind_and_level`) -- counted beside the line as
    written, never over it."""
    want_kind, want_level = reading_kind_filter(kind)
    if want_level is None:
        return counting_by_kind(db, segment_id, items, **kwargs).get(want_kind)
    return counting_by_kind_and_level(db, segment_id, items, **kwargs).get((want_kind, want_level))


def text_for_names(db: Database, document_id: str, text: str) -> str:
    """The text names and statements are read from (#5651, `source.reading.abbreviation-markup-parsed`).

    Each line's EXPANDED reading where it has one that counts, else its as-written text with the corpus's
    abbreviation markup read (`formats.abbreviation_markup`): ``dha$.dicha`` reaches spaCy as ``dicha``,
    never as markup. `text` is the page's text (`Document.page_content`); it is what is read, markup
    parsed, when no line of the page has an expanded reading -- and a page with neither markup nor
    expanded readings is read exactly as before.
    """
    from fichero_server.formats.abbreviation_markup import expanded, expanded_text, has_markup

    readings = [
        row for row in _document_readings(db, document_id)
        if row.segment_id and row.retracted_at is None and counting_level(row.level) == "expanded"
    ]
    if not readings:
        return expanded_text(text)
    answer = working_pass(db, document_id)
    if answer.pass_id is None or is_unconverted_pass(answer.pass_id):
        return expanded_text(text)
    rows = ordered_lines(db, answer.pass_id)
    by_segment = _readings_for_live_rows(db, rows, document_id, {})
    rule = project_record_rule(db)
    choices: dict[str, list[ReadingChoice]] = {}
    for choice in db.query_in(ReadingChoice, "segment_id", [row.id for row in rows]):
        choices.setdefault(choice.segment_id, []).append(choice)
    marked = has_markup(text)
    lines: list[str] = []
    for row in rows:
        items = by_segment.get(row.id, [])
        if not items:
            continue
        by_level = counting_by_kind_and_level(db, row.id, items, rule=rule, choices=choices.get(row.id, []))
        content = {item.id: item.content for item in items}
        opened = by_level.get(("transcription", "expanded"))
        if opened is not None and opened.representation_id in content:
            lines.append(content[opened.representation_id])
            continue
        levels = [level for kind, level in by_level if kind == "transcription"]
        written = by_level[("transcription", min(levels, key=_level_rank))] if levels else None
        if written is not None and written.representation_id in content:
            line = content[written.representation_id]
            lines.append(expanded(line, marked=marked or has_markup(line)))
    return "\n".join(lines) if lines else expanded_text(text)


def _say_who_read(db: Database, items: list[ReadingRead]) -> None:
    """Fill each reading's provider and step from the artifact and run it came from (`source.inspector.reading-says-who-read-it`)."""
    artifacts: dict[str, Artifact | None] = {}
    steps: dict[str, str | None] = {}
    for item in items:
        art_id = item.derived_from_artifact_id
        if art_id and item.producer_provider is None:
            if art_id not in artifacts:
                artifacts[art_id] = db.get(Artifact, art_id)
            art = artifacts[art_id]
            if art is not None:
                item.producer_provider = art.provider
                item.producer_model = item.producer_model or art.model
                item.producer_run_id = item.producer_run_id or art.run_id
        run_id = item.producer_run_id
        if run_id:
            if run_id not in steps:
                from fichero_server.db.activity_records import run_workflow_name

                steps[run_id] = run_workflow_name(db, run_id)
            item.producer_step = steps[run_id]


def _put_bands(items: list[ReadingRead]) -> None:
    """Each Kraken reading with character confidences gets its words' bands from its reader's newest fit. A reading by
    another provider gets none: a card is looked up only for a Kraken reader's name."""
    from fichero_server.training import calibration

    fits: dict[str, dict[str, Any] | None] = {}
    for item in items:
        if not item.char_confidences or item.producer_provider != "kraken":
            continue
        model = item.producer_model or ""
        if model not in fits:
            fits[model] = calibration.latest_word_fit(model)
        item.bands = ReadingBands(**calibration.word_bands(item.content, item.char_confidences, fits[model]))


@router.get("/{segment_id}/readings", response_model=ReadingListResponse)
async def list_segment_readings(
    segment_id: str,
    kind: Optional[str] = Query(None, description="Restrict to one reading kind"),
    db: Database = Depends(get_library_database),
) -> ReadingListResponse:
    """`GET /api/segments/{segment_id}/readings` — a segment's readings, with
    the counting answer for each kind.

    A READ, so a provisional segment id is accepted here: asking what a line
    says must work before anybody has edited the page.
    """
    try:
        items = readings_of_segment(db, segment_id)
    except Exception as exc:
        raise _as_http_error(exc) from exc
    _say_who_read(db, items)
    await off_loop(_put_bands)(items)  # one card file read per reader
    counting = counting_by_kind(db, segment_id, items)
    if kind is not None:
        # An older kind (`normalized_text`) is answered as the kind at its level, keyed by the kind
        # asked for, so an old caller reads what it read before (`source.reading.normalized-text-is-a-level`).
        answer = (counting_of_kind_filter(db, segment_id, items, kind) if reading_kind_filter(kind)[1]
                  else counting.get(kind))
        items = [item for item in items if matches_kind_filter(item, kind)]
        counting = {kind: answer} if answer is not None else {}
    items = sorted(items, key=lambda item: item.created_at, reverse=True)  # newest first (`source.editor.content-listed-newest-first-in-the-pane`)
    return ReadingListResponse(items=items, count=len(items), counting=counting)


class ReadingChoiceBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str = Field(description='The kind of reading chosen (e.g. transcription).')
    representation_id: str = Field(description='The reading to make the one that counts.')
    expected_counting_id: Optional[str] = Field(None, description=(
        "The reading that counted when you looked. When another counts now, the choice is refused (409, naming it) "
        "and nothing is written. Unset: no check."))


@router.post("/{segment_id}/readings/choice")
async def choose_segment_reading(
    segment_id: str,
    payload: ReadingChoiceBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, Any]:
    """`POST /api/segments/{segment_id}/readings/choice` — record which
    reading counts. Only a person may (`ChoiceNeedsAPerson`, 403)."""
    try:
        result = registry.invoke(
            db,
            "reading.choose",
            {"segment_id": segment_id, **payload.model_dump(exclude_none=True)},
            ctx,
        )
    except HTTPException:
        raise  # the stale 409 carries its own detail
    except Exception as exc:
        raise _as_http_error(exc) from exc
    return result.result


class ReadingGroundTruthBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ground_truth: bool = Field(description="True marks the reading ground truth; false unmarks it.")


class ReadingGroundTruthResponse(BaseModel):
    segment_id: str
    reading_ids: list[str]
    audit_id: str | None = None


@router.put("/{segment_id}/readings/{reading_id}/ground-truth", response_model=ReadingGroundTruthResponse)
async def set_reading_ground_truth(
    segment_id: str,
    reading_id: str,
    payload: ReadingGroundTruthBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ReadingGroundTruthResponse:
    """`PUT /api/segments/{segment_id}/readings/{reading_id}/ground-truth` — mark a reading as the segment's ground
    truth for its kind and level, or unmark it (#4947). Only a person may (`ChoiceNeedsAPerson`, 403). Audited and
    undoable; answers the segment and the reading ids marked after the call."""
    try:
        result = registry.invoke(
            db, "reading.ground_truth",
            {"segment_id": segment_id, "reading_id": reading_id, "ground_truth": payload.ground_truth}, ctx,
        )
    except Exception as exc:
        raise _as_http_error(exc) from exc
    return ReadingGroundTruthResponse(**result.result, audit_id=result.audit_id)


class LineCorrectionBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, description="The line's corrected text.")
    kind: str = Field("transcription", description="The kind of reading corrected.")
    expected_counting_id: Optional[str] = Field(None, description=(
        "The reading that counted when you read the line. When another counts now, the correction is "
        "refused (409, naming it) and nothing is written. Unset: the one that counts now."))
    corrects_representation_id: Optional[str] = Field(None, description=(
        "The reading of this line to correct, at ITS level and kind (a compared reading, `source.editor."
        "compare-two-to-four-readings-with-the-line-picture-and-edit-in-line`). Unset: the one that counts now."))


@router.post("/{segment_id}/correct", response_model=ContentRepresentation)
async def correct_segment_line(
    segment_id: str,
    payload: LineCorrectionBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ContentRepresentation:
    """Correct a line: the segment and its new text, nothing more (#5499, `source.reading.correct-a-line`).

    One `representation.create` -- the action every correction is -- with the document, the reading it
    corrects (the one that counts now, or the artifact text a provisional one still lives in) and the
    compare-and-set worked out here. Audited and undoable as that action is; who corrected it is the caller,
    so a person's correction is a person's reading and counts over a machine's. The answer is the reading; the
    line's outline, which the correction did not change, is not repeated in it (#5697): the segment has it."""
    from fichero_server.api.routes.document.content_representations import _live_segment  # noqa: PLC0415

    try:
        segment = _live_segment(db, segment_id)  # a provisional id refused, a merged-away one followed
        segment_id = segment.id
        items = readings_of_segment(db, segment_id)
        kind, level = payload.kind, None
        chosen = None
        if payload.corrects_representation_id is not None:
            chosen = next((item for item in items if item.id == payload.corrects_representation_id), None)
            if chosen is None:
                raise HTTPException(status_code=404, detail="That reading is not a reading of this line.")
            kind, level = chosen.kind, chosen.level
        current = counting_by_kind_and_level(db, segment_id, items).get((kind, counting_level(level)))
        counting_id = current.representation_id if current is not None else None
        counted = chosen or next((item for item in items if item.id == counting_id), None)
        params: dict[str, Any] = {
            "document_id": segment.document_id,
            "segment_id": segment_id,
            "kind": kind,
            "content": payload.text,
            "expected_counting_id": payload.expected_counting_id or counting_id,
        }
        if level is not None:
            params["level"] = level
        if counted is not None and counted.provisional:
            params["derived_from_artifact_id"] = counted.derived_from_artifact_id
        elif counted is not None:
            params["corrects_representation_id"] = counted.id
        if params["expected_counting_id"] is None:
            params.pop("expected_counting_id")
        result = registry.invoke(db, "representation.create", params, ctx)
    except HTTPException:
        raise  # the stale 409 carries its own detail
    except Exception as exc:
        raise _as_http_error(exc) from exc
    made = ContentRepresentation.model_validate(result.result)
    made.source_anchor = made.source_anchor.model_copy(update={"polygon": None, "shapes": None})
    return made


# ===========================================================================
# A page's text is WORKED OUT (`source.point.text-is-derived`)
#
# Today's `Document.page_content` and an artifact's `content` are NOT
# rewritten and are not touched here. Consumers move to this call one by one,
# each in its own commit — the same discipline as the segment seam. A page's
# text having ONE derivation, from the working pass and each line's counting
# reading, is what makes "the text somebody sees" and "the readings somebody
# recorded" the same thing rather than two stores drifting apart.
# ===========================================================================

#: Passes read out of a file's own text layer (`importers/ingest.py`'s
#: `PDF_TEXT_GEOMETRY_ARTIFACT`). Not a recogniser's guess: the words the file
#: was made with. That is why `resolve_working_pass` ranks one above a newer
#: machine pass.
TEXT_LAYER_ARTIFACT_TYPE = "text_geometry"


class DerivedTextSpan(BaseModel):
    """Where one segment's reading sits in the derived text.

    The spans are the point of the whole answer: text with no way back to the
    line and the reading it came from is a wall of words, and every later
    feature -- a mark on a phrase, a search hit, an export -- needs the way
    back.
    """

    segment_id: str
    representation_id: str | None = None
    start: int
    end: int


class TextBlock(BaseModel):
    """One directional run of the derived text (`source.textedit.reader-shows-segments`,
    #5001): a maximal, in-order stretch of spans sharing the same region AND the same
    resolved direction. A block boundary is a DIRECTION CHANGE, not a direction value --
    a whole-page `rtl` region is one block; a boustrophedon region, where each line's own
    stated direction alternates, is one block PER LINE, because there is no shared
    orientation two alternating lines can be laid out under at once.

    `alternating` and `follows-baseline` are per-segment values with no single orientation
    of their own (`languages-scripts-signs.md`'s six-value list), so a segment resolving to
    either NEVER merges with a neighbour even when the neighbour resolves to the same
    non-orientable value -- there is nothing to share a block under.
    """

    #: The line's parent region, or None for a line with no region parent.
    region_segment_id: str | None
    #: The resolved direction shared by every span in this block, or None when the first
    #: span's own direction could not be resolved at all (`STATUS_UNKNOWN`).
    direction: str | None
    #: Which rung of the cascade decided it (`source.dir.per-segment`'s own cascade) --
    #: never invented, so a reader can tell a stated direction from a derived one.
    direction_level: str | None
    spans: list[DerivedTextSpan]
    #: This block's own slice of the derived text (a subrange of `DerivedText.text`), so
    #: a block can be rendered on its own without re-slicing by hand.
    text: str


class OmittedSegment(BaseModel):
    """A segment a named order names and the text does not contain, and WHY.

    Before this existed (#5090) every such segment was dropped by one
    `if sid in by_id`, and four different things looked identical: a line
    somebody deleted, furniture the caller asked to leave out, a segment of
    ANOTHER pass -- which is how a cross-pass flow reads, and is the bug -- and
    an id naming nothing at all. The first two are correct and expected; the
    third silently shortens a transcription, which is the worst failure this
    programme has, because nothing looks wrong.

    So the reason is reported rather than the omission being hidden. A caller
    that sees `other_pass` knows a continuation is missing; one that sees
    `deleted` knows the text is complete.
    """

    segment_id: str
    #: `deleted`, `furniture`, `other_pass` or `unknown`.
    reason: str
    #: For `other_pass`, the pass that actually holds the segment, so a caller
    #: can go and read it. `None` for every other reason.
    pass_id: str | None = None


class DerivedText(BaseModel):
    text: str
    spans: list[DerivedTextSpan]
    #: The pass the text was read from, and why that pass.
    pass_id: str | None = None
    pass_basis: str
    kind: str
    #: The named reading order the CALLER asked for, or `None`. With `None` the text follows the
    #: pass's own `as-written` order when that order holds every line (so a line a person moved
    #: reads where they put it, Q5), and the file's / box order otherwise -- which, for an import,
    #: is the same sequence until something is moved.
    order: str | None = None
    #: Segments the named order names that this text does not contain, each with
    #: its reason (#5090). Always empty for box order, which names nothing it
    #: cannot read.
    omitted: list[OmittedSegment] = []
    #: One entry per directional run (#5001's `reader-shows-segments`). Always present,
    #: never re-derived by a second caller: the SAME spans this text already carries,
    #: grouped, so the two can never disagree about what the page contains.
    blocks: list[TextBlock] = []


def georeferences(pass_row: Any) -> bool:
    """A georeferencing pass (#5122): one with a transformation type. Its working pass is
    chosen among its own kind; a text pass's among text passes."""
    return getattr(pass_row, "transformation", None) is not None


#: Audit actors whose writes are not a person's: the engine, a run, an import, the in-app agent.
_NOT_A_PERSON = frozenset({"", "system", "workflow", "import", "chat"})


def artifacts_a_person_worked_on(db: Database, artifact_ids: Any) -> set[str]:
    """Which of these results hold a PERSON's work in the older format (#5222, the SACRED rule).

    Before the page model, a person's correction lived on the result itself: made by a person
    (`provider` "user" or "human"), marked reviewed, or its text corrected through
    `artifact.update`. Converted, such a result's pass must rank as a person's -- above every
    machine pass, never replaced by a newer run -- exactly as a pass holding a human segment does.

    ponytail: the audit check scans this library's `artifact.update` rows once per call (they are
    manual corrections, so few); index them by target if a library ever holds many.
    """
    from fichero_server.models import ActionAudit

    ids = {i for i in artifact_ids if i}
    if not ids:
        return set()
    worked = {
        a.id for a in db.query_in(Artifact, "id", list(ids))
        if (a.provider or "").lower() in ("user", "human") or a.reviewed
    }
    rest = ids - worked
    if rest:
        for row in db.query(ActionAudit, action_name="artifact.update"):
            if row.undone or (row.actor or "") in _NOT_A_PERSON:
                continue
            if ((row.params or {}).get("patch") or {}).get("content") is None:
                continue
            worked |= rest.intersection(row.target_ids or [])
    return worked


def _pass_candidates(
    db: Database, document_id: str, georeferencing: bool = False, texts: dict[str, str] | None = None,
) -> list[PassCandidate]:
    """Every live pass of a document, with what the ranking needs to know.

    `has_human_segment` is worked out HERE and passed in, because
    `resolve_working_pass` must never read a pass's maker alone: a machine run
    a historian corrected by hand is theirs, and only its segments say so.

    `texts`, when given, is filled with each pass's source result's text, by pass id: what
    `_judged_candidates` judges a machine read by (#5654), read from the result already loaded here.
    """
    candidates: list[PassCandidate] = []
    pass_rows = list(db.query(SegmentPass, document_id=document_id))
    corrected = artifacts_a_person_worked_on(db, (p.source_artifact_id for p in pass_rows if p.deleted_at is None))
    # A deleted result's signals were kept on its pass (#5066).
    corrected |= {p.source_artifact_id for p in pass_rows if p.source_holds_a_persons_work}
    for pass_row in pass_rows:
        if pass_row.deleted_at is not None:
            continue
        if georeferences(pass_row) != georeferencing:
            # TWO ROLES, ranked apart (#5122): a georeferencing pass holds control points and a
            # mask, no text. Ranked with the text passes, an imported georeference (the imported
            # tier) outranked a machine transcription and the page's text went blank.
            continue
        # ONLY the human rows are fetched: the question is "does this pass hold a person's
        # segment", and hydrating every row of a 20,000-segment import to ask it made the
        # working-pass check cost seconds (#5086, found measuring a dense import).
        # A COUNT, not the rows: an imported pass is all human rows, and loading 20,000 of them to
        # ask "is there one?" was half of a dense page's derivation (slice 12).
        # A pass a person marked ground truth is theirs (#5513, `made_by_a_person`): no count needed.
        human_live = 1 if pass_row.ground_truth else db.count(
            Segment, pass_id=pass_row.id, provenance_kind=ProvenanceKind.human.value, deleted_at=None,
        )
        from_text_layer = False
        flagged = False
        if pass_row.source_artifact_id:
            artifact = db.get(Artifact, pass_row.source_artifact_id)
            # The result's own type, or the type kept on the pass when the result was deleted (#5066).
            source_type = artifact.artifact_type if artifact is not None else pass_row.source_artifact_type
            from_text_layer = source_type == TEXT_LAYER_ARTIFACT_TYPE
            # A read the checker flagged (#5522) is never the working pass until a person chooses it.
            flagged = artifact is not None and read_flag_of(artifact) is not None
            if texts is not None and artifact is not None and isinstance(artifact.content, str):
                texts[pass_row.id] = artifact.content
        candidates.append(
            PassCandidate(
                pass_id=pass_row.id,
                provenance_kind=pass_row.provenance_kind,
                # A result a person corrected in the older format counts as a person's (#5222).
                has_human_segment=human_live > 0 or pass_row.source_artifact_id in corrected,
                from_text_layer=from_text_layer,
                waits_to_be_chosen=pass_row.actor == OUTSIDE_FICHERO or flagged,  # #4952, #5522
                created_at=pass_row.created_at,
            )
        )
    _mark_words_beside_read_lines(db, candidates)
    return candidates


def _mark_words_beside_read_lines(db: Database, candidates: list[PassCandidate]) -> None:
    """Mark a pass of words (no lines) when the page also has a pass of lines that carry readings (#5648). Two
    counts per pass; the readings are looked up only on a page that has a pass of words."""
    from fichero_server.models import ContentRepresentation

    def count(pass_id: str, kind: str) -> int:
        return db.count(Segment, pass_id=pass_id, kind=kind, deleted_at=None)

    words = [c for c in candidates if count(c.pass_id, "word") and not count(c.pass_id, "line")]
    if not words:
        return
    for candidate in candidates:
        if candidate in words:
            continue
        line_ids = [row.id for row in ordered_lines(db, candidate.pass_id)]
        if line_ids and db.query_in(ContentRepresentation, "segment_id", line_ids):
            for word_pass in words:
                word_pass.words_beside_read_lines = True
            return


#: The unconverted results of a page: those with boxes and no conversion marker. A constant, as
#: `Database._query_where` requires; the converted ones (most, on a page anyone has opened) are
#: never hydrated, so asking costs nothing on a 20,000-box page.
_UNCONVERTED_RESULT_SQL = "ocr_geometry IS NOT NULL AND geometry_superseded_by_pass_id IS NULL"


def _unconverted_candidates(
    db: Database, document_id: str, texts: dict[str, str] | None = None,
) -> list[PassCandidate]:
    """Each unconverted result of a page as the provisional pass the segments route serves for it,
    judged as the ranking needs: touched by a person when a person made it, drew a box in it
    (`_box_is_hand_drawn`, the same signal its served segments carry) or corrected it (#5222).
    `texts` as in `_pass_candidates`."""
    from datetime import timezone

    from fichero_server.models.segments import _box_is_hand_drawn, legacy_pass_id

    results = [
        a for a in db._query_where(Artifact, _UNCONVERTED_RESULT_SQL, {}, document_id=document_id)
        if a.ocr_geometry is not None  # raw-geometry-ok: unconverted only; its block is its only geometry
    ]
    corrected = artifacts_a_person_worked_on(db, (a.id for a in results))
    if texts is not None:
        texts.update({legacy_pass_id(a.id): a.content for a in results if isinstance(a.content, str)})
    return [
        PassCandidate(
            pass_id=legacy_pass_id(a.id),
            provenance_kind=derive_pass_provenance_kind(provider=a.provider, model=a.model),
            has_human_segment=a.id in corrected or any(_box_is_hand_drawn(b) for b in a.ocr_geometry.boxes),  # raw-geometry-ok: unconverted only
            from_text_layer=a.artifact_type == TEXT_LAYER_ARTIFACT_TYPE,
            # A flagged read (#5522) waits for a person to choose it, like an outside edit.
            waits_to_be_chosen=read_flag_of(a) is not None,
            unconverted=True,
            created_at=a.created_at or datetime.min.replace(tzinfo=timezone.utc),
        )
        for a in results
    ]


def _project_scripts(db: Database) -> set[str]:
    """The scripts this project's setup names (`scripts`), and its languages' usual scripts
    (`recipes.names.usual_script`): what a page's machine read is expected to be written in (#5654).
    Empty for a project never set up, or one whose setup cannot be read."""
    from pathlib import Path

    import yaml

    from fichero_server.recipes.names import usual_script
    from fichero_server.recipes.project import read_project_setup

    try:
        answers = read_project_setup(Path(str(db.path)).parent)["answers"]
    except (OSError, ValueError, yaml.YAMLError):
        return set()
    if not isinstance(answers, dict):
        return set()
    named = {str(code) for code in answers.get("scripts") or [] if code}
    usual = {usual_script(str(tag)) for tag in answers.get("languages") or [] if tag}
    return {code for code in named | usual if code}


def _judged_candidates(db: Database, document_id: str) -> list[PassCandidate]:
    """A page's real passes and unconverted results, each machine read nobody touched judged by
    `doubtful_read` (#5654 item 2) when the page has more than one: so a newer read longer than a page
    holds, or mostly another script's letters (the demo's Apple Vision regions read: 250,355
    characters, Cyrillic), never takes the page from a sound one. One machine read is never judged:
    it is the page's only machine text either way."""
    texts: dict[str, str] = {}
    candidates = _pass_candidates(db, document_id, texts=texts) + _unconverted_candidates(db, document_id, texts=texts)
    machine = [row for row in candidates if not row.touched_by_a_person and not row.from_text_layer]
    if len(machine) > 1:
        scripts = _project_scripts(db)
        for row in machine:
            row.doubtful = doubtful_read(texts.get(row.pass_id), scripts)
    return candidates


def working_pass(db: Database, document_id: str) -> PassAnswer:
    """The page's working pass and why (`source.pass.working`, #5467): THE one answer the segments
    route, the page's text, the Order list, the text cache and export all read. Its real passes and
    its unconverted results are offered together; `resolve_working_pass` decides."""
    return resolve_working_pass(
        project_record_rule(db),
        list(db.query(SegmentPassChoice, document_id=document_id)),
        _judged_candidates(db, document_id),
    )


def ranked_passes(db: Database, document_id: str) -> list[PassAnswer]:
    """The page's passes in the working-pass order, the working pass first: the same candidates
    `working_pass` offers, through the same ranking (`rank_passes`)."""
    return rank_passes(
        project_record_rule(db),
        list(db.query(SegmentPassChoice, document_id=document_id)),
        _judged_candidates(db, document_id),
    )


def passes_with_shapes(db: Database, document_id: str) -> set[str]:
    """The page's passes, real or an unconverted result's provisional one, that have a box to draw
    (`ui.preview.draws-a-pass-with-shapes`): a box with size and no `shape: unstated`."""
    from fichero_server.models.segments import legacy_pass_id

    shaped = db.pass_ids_with_shapes(document_id)
    for result in db._query_where(Artifact, _UNCONVERTED_RESULT_SQL, {}, document_id=document_id):
        boxes = result.ocr_geometry.boxes if result.ocr_geometry is not None else []  # raw-geometry-ok: unconverted only
        if any((b.bbox[2] > 0 or b.bbox[3] > 0) and b.metadata.get("shape") != "unstated" for b in boxes):
            shaped.add(legacy_pass_id(result.id))
    return shaped


def is_unconverted_pass(pass_id: str | None) -> bool:
    """True for a provisional pass: an unconverted result, whose words have no rows to derive from."""
    return pass_id is not None and pass_id.startswith(LEGACY_ID_PREFIX)


def ordered_lines(db: Database, pass_id: str) -> list[Segment]:
    """A pass's live lines in its reading order: its `as-written` order when that holds every line, else
    the box order (`_segment_order_key`), the same rule the page's text is derived by. What a reader reads
    in turn (`llm.working_lines`, #5487)."""
    rows = [row for row in db.query(Segment, pass_id=pass_id) if row.deleted_at is None and row.kind == "line"]
    sequence = _as_written_sequence(db, pass_id)
    if sequence is not None and rows and all(row.id in sequence for row in rows):
        return sorted(rows, key=lambda row: (sequence[row.id], row.id))
    return sorted(rows, key=_segment_order_key)


def _as_written_sequence(db: Database, pass_id: str) -> dict[str, int] | None:
    """Each segment's place when the pass's `as-written` order is walked depth first, each level
    by position (a block, then its lines, then their words), or None when the pass has no such
    order. One query for the order's entries, read as four columns, not hydrated rows."""
    from fichero_server.api.routes.document.reading_orders import as_written_order

    order = as_written_order(db, pass_id)
    if order is None:
        return None
    children: dict[str | None, list[tuple[float, str, str]]] = {}
    for entry_id, segment_id, parent_id, position in db.reading_order_entry_rows(order.id):
        children.setdefault(parent_id, []).append((position, entry_id, segment_id))
    sequence: dict[str, int] = {}
    pending: list[tuple[float, str, str]] = sorted(children.get(None, []), reverse=True)
    while pending:
        _position, entry_id, segment_id = pending.pop()
        sequence.setdefault(segment_id, len(sequence))
        pending.extend(sorted(children.get(entry_id, []), reverse=True))
    return sequence


def _segment_order_key(row: Segment) -> tuple:
    """Box order: the position a converted row recorded, then its place down and
    ACROSS the page, then its id.

    ponytail: box order, not a named reading order. Named orders are slice 10
    (`source.order.named-multiple`); until one exists, inventing an ordering
    cleverer than "the order the boxes came in" would be the engine guessing
    at a scholarly decision. `DerivedText.order` reports `None` so a caller is
    never told a named order was used when none was.

    `bbox_x` is in the key, and its absence was a DEFECT (found 2026-09-26 while
    grounding slice 10): without it, two segments on the same line -- identical
    `bbox_y`, no `box_index`, which is every hand-drawn word on one line -- fell
    through to `row.id`, a random uuid. The words of a line came out in uuid
    order. `media/ocr_geometry.py::reading_order` sorts boxes top-then-LEFT for
    exactly this reason; this key now matches it, which is also what makes
    slice 10's `as-written` order able to agree with both.

    `row.id` stays as the LAST resort so the sort is total and stable, never as
    a meaningful position (#4921: a random uuid is not an order).
    """
    for key in ("box_index", "file_position"):
        # `box_index`: a converted row's box. `file_position`: an imported row's place in its
        # file (#5137) -- the FILE's order wins over geometry, which interleaves columns and
        # scrambles vertical text. A pass has one or the other, never both.
        recorded = row.metadata.get(key)
        if isinstance(recorded, int) and not isinstance(recorded, bool):
            return (0, recorded, 0.0, 0.0, row.id)
    return (1, 0, row.bbox_y, row.bbox_x, row.id)


#: `producer_tool` of a line reading joined from its words (#5433), so it can be told from a reading
#: the file gave the line itself.
LINE_FROM_WORDS = "line-from-its-words"


def _x_centre(row: Segment) -> float | None:
    anchor = row.anchor
    if anchor is not None and anchor.rect:
        return anchor.rect[0] + anchor.rect[2] / 2
    if anchor is not None and anchor.polygon:
        return sum(point[0] for point in anchor.polygon) / len(anchor.polygon)
    return None


#: Lines composed per unit of work (#5433). An archive of ~80,000 pages is ~2M lines: each chunk is
#: a handful of batched queries and ONE transaction, so a quit mid-way loses at most a chunk, and the
#: next open carries on from what is still unread.
LINE_CHUNK = 2000


def compose_line_readings(
    db: Database, *, pass_id: str | None = None, should_stop: Any = None, chunk: int | None = None,
) -> int:
    """Give every line with no reading of a kind its words have that reading, joined from its words
    (#5433, `source.reading.line-from-its-words`). Returns how many readings were written.

    Word readings retire in favour of line readings (ruled 2026-09-28), and a file that gives text
    only to its words (ABBYY/docWorks ALTO, hOCR, PAGE `Word/TextEquiv`) left every line "No
    reading". THE ONE PATH for the import (`write_page_into_library`, its pass) and the conversion on
    open (`conversion_on_open`, the whole library, `should_stop` checked between chunks). A line with
    any reading of that kind is never a candidate, so running it again writes nothing, and a run
    stopped between chunks resumes at the next open for free.
    """
    size = chunk or LINE_CHUNK
    after: tuple[str, str] | None = None
    written = 0
    while not (should_stop is not None and should_stop()):
        rows = db.unread_lines_with_read_words(pass_id, after=after, limit=size)
        if not rows:
            break
        with db.transaction():
            composed = _line_readings_for(db, [(line_id, kind) for _pass, line_id, kind in rows])
            if composed:
                db.save_many(composed)
        written += len(composed)
        after = (rows[-1][0], rows[-1][1])
        if len({line_id for _pass, line_id, _kind in rows}) < size:
            break
    return written


def _line_readings_for(db: Database, pairs: list[tuple[str, str]]) -> list[ContentRepresentation]:
    """The readings for one chunk of `(line_id, kind)`, NOT saved. Batched: the lines, their words,
    the words' readings and their choices are one `query_in` each, grouped here.

    The line's reading is its words' COUNTING readings joined with a space, in the order the page
    reads them (the pass's `as-written` order, else box order, as `retired_word_readings` walks
    them); a right-to-left line is joined right to left across the page, whichever way the file
    listed its words. No word of a candidate line can be retired (#5190 retires words only under a
    person's LINE reading, and these lines have none), so the counting answer needs no retirement.
    """
    line_ids = sorted({line_id for line_id, _kind in pairs})
    lines = {row.id: row for row in db.query_in(Segment, "id", line_ids)}
    words_of: dict[str, list[Segment]] = {}
    for row in db.query_in(Segment, "parent_segment_id", line_ids):
        if row.kind == "word" and row.deleted_at is None:
            words_of.setdefault(row.parent_segment_id, []).append(row)
    word_ids = [row.id for rows in words_of.values() for row in rows]
    readings_of: dict[tuple[str, str], list[ContentRepresentation]] = {}
    for reading in db.query_in(ContentRepresentation, "segment_id", word_ids):
        readings_of.setdefault((reading.segment_id, reading.kind), []).append(reading)
    choices_of: dict[tuple[str, str], list[ReadingChoice]] = {}
    for choice in db.query_in(ReadingChoice, "segment_id", word_ids):
        choices_of.setdefault((choice.segment_id, choice.kind), []).append(choice)
    rule = project_record_rule(db)
    sequences: dict[str, dict[str, int] | None] = {}
    documents: dict[str, tuple[Any, dict[str, Any]]] = {}

    composed: list[ContentRepresentation] = []
    for line_id, kind in pairs:
        line = lines.get(line_id)
        if line is None:
            continue
        words = list(words_of.get(line_id, []))
        if line.pass_id not in sequences:
            sequences[line.pass_id] = _as_written_sequence(db, line.pass_id)
        sequence = sequences[line.pass_id]
        if sequence is not None and all(row.id in sequence for row in words):
            words.sort(key=lambda row: (sequence[row.id], row.id))
        else:
            words.sort(key=_segment_order_key)
        texts: dict[str, ContentRepresentation] = {}
        for row in words:
            items = readings_of.get((row.id, kind), [])
            if not items:
                continue
            # The word at the level `counting_by_kind` answers for (as written, else its first level).
            level = min((counting_level(i.level) for i in items), key=_level_rank)
            items = [i for i in items if counting_level(i.level) == level]
            answer = resolve_counting(
                rule, choices_of.get((row.id, kind), []), [_candidate(_reading_read_from_row(i)) for i in items],
            )
            counted = next((i for i in items if i.id == answer.representation_id), None)
            if counted is not None and counted.content:
                texts[row.id] = counted
        words = [row for row in words if row.id in texts]
        if not words:
            continue
        if line.document_id not in documents:
            document = db.get(Document, line.document_id)
            documents[line.document_id] = (document, direction_rungs(db, document))
        document, rungs = documents[line.document_id]
        direction, _level = _direction_of(line, document, " ".join(texts[row.id].content for row in words), None, rungs)
        centres = [_x_centre(row) for row in words]
        if direction == "rtl" and None not in centres:
            words = [row for _centre, row in sorted(zip(centres, words), key=lambda pair: -pair[0])]
        made_by = {texts[row.id].provenance_kind for row in words}
        # The words' maker when they agree, and never a person's: nobody typed this line.
        provenance = made_by.pop() if len(made_by) == 1 else ProvenanceKind.unknown
        if provenance is ProvenanceKind.human:
            provenance = ProvenanceKind.unknown
        composed.append(ContentRepresentation(
            document_id=line.document_id,
            segment_id=line.id,
            kind=kind,
            content=" ".join(texts[row.id].content for row in words),
            language=line.language,
            script=line.script,
            source_anchor=SourceAnchor(document_id=line.document_id, granularity="line"),
            provenance_kind=provenance,
            created_by=texts[words[0].id].created_by,
            producer_tool=LINE_FROM_WORDS,
        ))
    return composed


def _why_omitted(
    db: Database, segment_id: str, pass_id: str, *, include_furniture: bool
) -> OmittedSegment:
    """Why a segment a named order names is not in the derived text.

    Four answers, and telling them apart is the whole point (#5090): `deleted`
    and `furniture` are the text being correct, `other_pass` is a cross-pass
    flow's continuation going missing, and `unknown` is an order naming an id
    that never existed -- which would be a bug in whatever wrote the entry.

    One indexed lookup per omitted segment, and the list is normally empty; this
    costs nothing on the ordinary path.
    """
    row = db.get(Segment, segment_id)
    if row is None:
        return OmittedSegment(segment_id=segment_id, reason="unknown")
    if row.pass_id != pass_id:
        # The cross-pass flow. Reported WITH the pass that holds it, because a
        # caller that wants the continuation needs somewhere to go.
        return OmittedSegment(
            segment_id=segment_id, reason="other_pass", pass_id=row.pass_id
        )
    if row.deleted_at is not None:
        return OmittedSegment(segment_id=segment_id, reason="deleted")
    if row.is_furniture and not include_furniture:
        return OmittedSegment(segment_id=segment_id, reason="furniture")
    # On the pass, live, not furniture, and still not in the rows: that should be
    # impossible, and guessing a reason would be worse than admitting it.
    return OmittedSegment(segment_id=segment_id, reason="unknown")


#: WHICH DERIVATION wrote a cached page text (`page_text_cache.DERIVATION_STAMP`). Bump it in the
#: same commit as any change to what `document_text` produces, and re-pin the digest below.
#:
#: Why a number and not "the cache is refreshed when something changes": #5148 changed the
#: derivation (a region's own text stopped doubling its lines), and every page cached before the
#: fix kept the doubled text, because nothing on those pages changed. A changed derivation under
#: an unchanged stamp is exactly that bug; a bumped stamp makes the next read re-derive the page,
#: once. 1: before stamping. 2: text once (#5148) and direction from line shapes (#5147).
#: 3: the stored line map carried each line's direction (#5147); since #5171 the Reader resolves
#: it at render, and the map stores none again -- 3 stays, a bump is never undone.
#: 4: a line with no direction of its own (digits) takes its neighbours' (#5172).
#: 5: the stored line map carries each line's counting reading, `representation_id` (#5154).
#: 6: a line with no letters takes its BLOCK's direction, else its page's (#5172, as ruled).
#: 7: a person's correction outranks the reading it corrects (#5175).
#: 8: a georeferencing pass is never the page's text pass (#5122, maps C1).
#: 9: a direction stated on the page's source (file/folder) reaches its lines (#5172).
#: 10: ...and the project's, the last stated rung (#5172, one order for every caller).
#: 11: a line a person read reads from their reading, not its imported words, and the words under
#:     it are not read twice (#5224); a person's older-format correction ranks as a person's (#5222).
#: 12: the cache also keeps the page's STANDING text, deletions left out, for search (#5179); the
#:     derivation itself is unchanged, the bump re-derives every page once so each gains it.
#: 13: a checked or better-measured machine reading counts over a newer rough one (#5558), so a page's
#:     text can change; the bump re-derives every page once.
#: 14: a reading stored under `normalized_text` reads as a transcription at level regularised (#5653,
#:     `source.reading.normalized-text-is-a-level`): on a line with no as-written reading it is now the
#:     line's transcription, and a person's makes the line read from itself; the bump re-derives once.
#: 15: what search reads beside the page's text opens a corpus's abbreviation markup (`dha$.dicha` is searched
#:     as `dicha`, #5651); the derivation itself is unchanged, the bump re-derives every page once (a page
#:     with no markup gains only the stamp, and is not re-embedded).
#: 16: a pass of words never takes the page from a pass of read lines (#5648); that changed which text a page
#:     comes out as and shipped without a bump, so pages cached before it re-derive once (#5778).
#: 17: a provisional reading whose stored twin is also listed is no longer listed (#6085), so where the twin
#:     was the newest machine reading the counted words are the next reading's; the bump re-derives every page once.
#: 18: a person's check verdict on a machine reading outranks a model's whatever the order (#6327), and `checked`
#:     (which ranks machine readings, 13) reads the standing verdict, so where a model's later verdict used to
#:     decide `checked` the counted reading can differ; the bump re-derives every page once.
DERIVATION_VERSION = 19
#: sha256 of the derivation's source (`derivation_source_digest`), pinned beside the version so a
#: change to the code without a bump fails `test_derivation_version.py`.
#: Re-pinned without a bump for #5467: the working pass is read through `working_pass`; a page
#: whose working pass is a real pass derives the same text, and one whose working pass is an
#: unconverted result derives nothing the cache stores (`page_text_cache._derives_text`).
#: Re-pinned without a bump for #5522: a pass whose result the read checker flagged waits to be
#: chosen. No result carried a flag before #5522, so no cached page's text changes.
#: Bumped to 19 for #6665: a page read in a named order that nests its lines under a region's entry came back
#: with empty text; `document_text` now walks the whole order, so those pages derive their text and are re-read once.
DERIVATION_SOURCE_SHA256 = "828bae121d778ce274dfd1d9b61d7786c0d11ba37af82662c214eff27ae04fb5"


def derivation_source_digest() -> str:
    """sha256 over the source of the functions that decide a page's derived text."""
    import hashlib
    import inspect

    functions = (
        document_text, _text_bearing_rows, _readings_for_live_rows, _document_readings,
        _segment_order_key, direction_rungs, _direction_of, _lines_are_vertical,
        _has_no_direction_of_its_own, settle_neutral_directions,
    )
    return hashlib.sha256("\n".join(inspect.getsource(f) for f in functions).encode()).hexdigest()


def direction_rungs(db: Database, document: Any) -> dict[str, Any]:
    """The rungs ABOVE the page a line's direction can come from -- its source (the nearest file or
    folder stating one) and the project -- read once per page. The ONE place every caller of the
    cascade gets them (the derivation, the Reader's line map, the resolve route, the split cut), so
    no two of them walk a different order (#5172: region, page, source, project)."""
    return {
        "source": stated_direction_source(lambda i: db.get(Document, i), document),
        "project": project_facts(db),
    }


def _direction_of(
    row: Segment, document: Any, text: str | None, lines_are_vertical: bool | None = None,
    rungs: dict[str, Any] | None = None,
) -> tuple[str | None, str | None]:
    """A span's direction and the rung that said so. With nothing stated anywhere, the text's own
    characters decide (#5137: Syriac and Hebrew lines came out `ltr`), and for a script that may
    be vertical, the page's line shapes (#5147)."""
    resolved = resolve_direction(
        segment=row, document=document, text=text,
        lines_are_vertical=lines_are_vertical, **(rungs or {}),
    )
    return (resolved.language if resolved.status != STATUS_UNKNOWN else None), resolved.level


def _has_no_direction_of_its_own(text: str | None, level: str | None) -> bool:
    """A text nothing stated a direction for and that has no strongly directional character: a
    folio number, a year, a line of punctuation (#5172). The cascade can only ASSUME `ltr` for it."""
    return level is None and bool((text or "").strip()) and first_strong_direction(text) is None


def settle_neutral_directions(
    directions: list[str | None],
    neutral: list[bool],
    blocks: list[str | None],
    sizes: list[int],
) -> tuple[list[str | None], list[str | None]]:
    """Each neutral line takes its BLOCK's direction, else its PAGE's (#5172, ruled 2026-09-28):
    the direction most of the other lines' characters have, in its region, else on the page.
    `1773` heads a Persian block (under three English notes and nine Persian lines) and is
    `rtl`; `2` alone in a numbering zone on a Syriac folio takes the page's `rtl`. Digits have no
    direction of their own (Unicode bidi: EN/AN are weak); the text around them has one. Returns
    the directions and, per line, where an inherited one came from ("block" / "page") or None.
    Shared by the derivation and the Reader's render, so the two cannot disagree."""

    def dominant(indexes: list[int]) -> str | None:
        weight: dict[str, int] = {}
        for i in indexes:
            if not neutral[i] and directions[i]:
                weight[directions[i]] = weight.get(directions[i], 0) + sizes[i]
        return max(weight, key=lambda d: weight[d]) if weight else None

    everything = list(range(len(directions)))
    page = dominant(everything)
    out, basis = list(directions), [None] * len(directions)
    for index in everything:
        if not neutral[index]:
            continue
        block = dominant([i for i in everything if blocks[i] == blocks[index]]) if blocks[index] else None
        chosen, where = (block, "block") if block else (page, "page")
        if chosen:
            out[index], basis[index] = chosen, where
    return out, basis


def _lines_are_vertical(rows: list[Segment], document: Any) -> bool | None:
    """Whether this page's lines are columns (`lines_are_columns`), measured in the page's pixels
    when its size is known. Lines with no shape of their own -- `shape: unstated`, or placed only
    by their page's TEI zone -- are not measured: their box is not the line's."""
    from fichero_server.formats.tei import PAGE_ZONE
    from fichero_server.llm.language_policy import lines_are_columns

    metadata = getattr(document, "metadata", None) or {}
    width = metadata.get("width") if isinstance(metadata.get("width"), (int, float)) else 1
    height = metadata.get("height") if isinstance(metadata.get("height"), (int, float)) else 1
    boxes: list[tuple[float, float]] = []
    for row in rows:
        if row.kind != "line" or row.anchor is None or not row.anchor.rect:
            continue
        meta = row.metadata or {}
        if meta.get("shape") == "unstated" or (meta.get("foreign") or {}).get(PAGE_ZONE):
            continue
        _x, _y, w, h = row.anchor.rect
        boxes.append((w * width, h * height))
    return lines_are_columns(boxes)


def document_text(
    db: Database,
    document_id: str,
    *,
    pass_id: str | None = None,
    order: str | None = None,
    kind: str = "transcription",
    include_furniture: bool = False,
) -> DerivedText:
    """A page's text, worked out from its working pass and each line's
    counting reading (`source.point.text-is-derived`).

    Furniture -- a running head, a folio number, a catchword -- is LEFT OUT by
    default. It is on the page and it is properly a segment, but it is not the
    text of the document, and a search or an export that silently included it
    would put the page number in the middle of a sentence.
    """
    ordered_segment_ids: list[str] | None = None
    named_order = None
    if order is not None:
        # Slice 10 (#4930): the page's text follows a NAMED order. `order` is an
        # order's id, and it must belong to the pass being read -- a text
        # assembled from one pass's readings in another pass's order would be a
        # sentence nobody wrote.
        from fichero_server.api.routes.document.reading_orders import (
            order_for_text,
            segment_ids_in_reading_sequence,
        )

        named_order = order_for_text(db, order)
        ordered_segment_ids = segment_ids_in_reading_sequence(db, named_order.id)
    if pass_id is not None:
        candidates = _pass_candidates(db, document_id)
        answer = PassAnswer(pass_id=pass_id, basis=PassBasis.chosen)
        # A pass NAMED is read whatever its kind: the working-pass rule ranks text passes only, but
        # a georeferencing pass named by its id (its export, #5122) is still a pass of this page.
        named = db.get(SegmentPass, pass_id)
        if named is not None and named.document_id == document_id and named.deleted_at is None and georeferences(named):
            candidates = [*candidates, *_pass_candidates(db, document_id, georeferencing=True)]
        if not any(row.pass_id == pass_id for row in candidates):
            raise LookupError(f"Pass not found on document {document_id}: {pass_id}")
    else:
        answer = working_pass(db, document_id)
    if answer.pass_id is None or is_unconverted_pass(answer.pass_id):
        # No pass, or an unconverted result: nothing to derive from yet (its words become rows when
        # it converts), so the text is empty and the page's stored text stands. The pass is still
        # NAMED, so every surface names the same working pass (#5467).
        return DerivedText(
            text="", spans=[], pass_id=answer.pass_id, pass_basis=answer.basis.value, kind=kind,
            order=order,
        )

    if named_order is not None and named_order.pass_id != answer.pass_id:
        from fichero_server.models.reading_orders import OrderIsOfAnotherPass

        # This comment used to CLAIM the invariant and nothing enforced it: an
        # order of another pass produced an empty text, and (before #5090) an
        # empty text with no explanation. Writing the refusals down for the api
        # reference is what found it. A flow is no exception here -- a flow
        # belongs to the pass it was made on and continues onto others.
        raise OrderIsOfAnotherPass(named_order.id, named_order.pass_id, answer.pass_id)

    # Loaded once and handed to both readers below (#4940): each used to load them itself.
    document_readings = _document_readings(db, document_id)
    rows = [
        row
        for row in (
            # The default order needs only the rows that can CARRY text (slice 12, #4940): on a
            # 20,000-shape page ~2.9 s of 3.3 s was loading every character and word just to
            # skip it for having no reading. A named order still needs every row, because it
            # must say why each id it names is missing.
            _text_bearing_rows(db, document_id, answer.pass_id, readings=document_readings)
            if ordered_segment_ids is None
            else db.query(Segment, pass_id=answer.pass_id)
        )
        if row.deleted_at is None and (include_furniture or not row.is_furniture)
    ]
    omitted: list[OmittedSegment] = []
    if ordered_segment_ids is None:
        # The pass's `as-written` order decides, when it holds every line that carries text (Q5:
        # a line moved in the order reads where it was moved to). It is built from the same file
        # position as `_segment_order_key` (format.import, #5137), so until a person moves
        # something the two are the same sequence and the text is byte-identical. A line the
        # order does not hold means the order cannot speak for the page, and the old rule decides
        # the WHOLE page -- never a mix of two orders.
        sequence = _as_written_sequence(db, answer.pass_id)
        if sequence is not None and rows and all(row.id in sequence for row in rows):
            rows.sort(key=lambda row: (sequence[row.id], row.id))
        else:
            rows.sort(key=_segment_order_key)
    else:
        # The NAMED order's sequence. Segments the order does not mention are LEFT
        # OUT rather than appended: an order is a claim about what reads and in
        # what sequence, and appending the rest would silently add text the order
        # does not claim.
        #
        # A segment the order NAMES and the pass does not hold is a different
        # matter, and it used to fall through the same `if sid in by_id` with no
        # trace (#5090). It is still left out -- reading another pass's readings
        # needs a decision about what `pass_id` and the `page_content` cache then
        # mean -- but it is now named and explained, so a deleted line and a
        # missing cross-pass continuation stop looking the same.
        by_id = {row.id: row for row in rows}
        omitted = [
            _why_omitted(db, sid, answer.pass_id, include_furniture=include_furniture)
            for sid in ordered_segment_ids
            if sid not in by_id
        ]
        rows = [by_id[sid] for sid in ordered_segment_ids if sid in by_id]

    # ponytail: one readings read per line, each an indexed lookup
    # (`idx_contentrepresentations_segment_id`,
    # `idx_readingchoices_segment_id`). For a fifty-line folio that is fifty
    # small queries, not a scan. If a whole-PROJECT derivation ever needs
    # this, the upgrade is one batched read per pass
    # (`query_in(ContentRepresentation, "segment_id", ids)`) feeding the same
    # pure counting function -- not a cache of the answer, which this design
    # deliberately does not store.
    document = db.get(Document, document_id)
    rungs = direction_rungs(db, document)   # source and project, once per page (#5172)
    # Non-orientable per-segment values (`languages-scripts-signs.md`'s six-value list):
    # neither describes ONE orientation a block could be laid out under, so a segment
    # resolving to either always starts (and ends) its own block.
    _NON_ORIENTABLE = {DIRECTION_ALTERNATING, DIRECTION_FOLLOWS_BASELINE}

    artifact_memo: dict[str, Artifact | None] = {}
    pieces: list[str] = []
    spans: list[DerivedTextSpan] = []
    # (region_segment_id, direction, direction_level, span) for every span this text
    # carries, IN ORDER -- the same order `blocks` groups by; built alongside `spans`
    # rather than re-walked from them, so the two can never read the page differently.
    span_directions: list[tuple[str | None, str | None, str | None, DerivedTextSpan]] = []
    span_neutral: list[bool] = []   # #5172: a span with no direction of its own
    cursor = 0
    page_readings = _readings_for_live_rows(
        db, rows, document_id, artifact_memo, readings=document_readings
    )
    # EACH CHARACTER ONCE (#5148). PAGE XML carries text at every level: a region's own
    # TextEquiv is usually its lines joined. Reading both put the page's text on the page twice
    # -- line by line, then again as one paragraph (the Chinese table of contents). A row whose
    # children carry text of this kind is a rival reading of those children, not more of the
    # page: the finest level that has text is the page's text, and the coarser reading stays a
    # reading of its own segment (readings route, export), just not a second copy here.
    carrying = {row.id for row in rows if any(matches_kind_filter(item, kind) for item in page_readings[row.id])}
    read_through_children = {
        row.parent_segment_id for row in rows if row.id in carrying and row.parent_segment_id
    }
    # A LINE A PERSON READ reads from itself (#5224, `source.textedit.an-edited-line-reads-from-itself`).
    # Typing in the Reader on a line read through its words saves a person's line reading; read
    # through the words, the page never showed it. Once a person has read a segment of this kind,
    # the segment is read from its own reading and everything under it is skipped (each
    # character once, as above), so the words stay readings of their own segments.
    reads_itself = {
        row.id for row in rows
        if any(matches_kind_filter(item, kind) and item.provenance_kind is ProvenanceKind.human
               for item in page_readings[row.id])
    }
    read_through_children -= reads_itself
    parent_of = {row.id: row.parent_segment_id for row in rows}

    def _under_a_line_read_by_a_person(row_id: str) -> bool:
        seen: set[str] = set()
        parent = parent_of.get(row_id)
        while parent and parent not in seen:
            if parent in reads_itself:
                return True
            seen.add(parent)
            parent = parent_of.get(parent)
        return False

    # Once per page: are its lines columns? Only asked of a text whose script may be vertical.
    vertical = _lines_are_vertical(rows, document)
    record_rule = project_record_rule(db)
    choices_by_segment: dict[str, list[ReadingChoice]] = {}
    for choice in db.query_in(ReadingChoice, "segment_id", [row.id for row in rows]):
        choices_by_segment.setdefault(choice.segment_id, []).append(choice)
    marked = ground_truth_pass_ids(db, (row.pass_id for row in rows))
    measures = ReadingMeasures(db)
    for row in rows:
        items = [item for item in page_readings[row.id] if matches_kind_filter(item, kind)]
        if not items or row.id in read_through_children or _under_a_line_read_by_a_person(row.id):
            continue
        # An older kind (`normalized_text`) is read as the kind at its level (`matches_kind_filter`).
        counted = counting_of_kind_filter(
            db, row.id, items, kind, rule=record_rule, choices=choices_by_segment.get(row.id, []),
            lines_read_by_a_person_skip_their_words=True, on_ground_truth=row.pass_id in marked,
            measures=measures,
        )
        if counted is None or counted.representation_id is None:
            # The line HAS readings and none of them counts (a strict project
            # where people disagree). Leaving a hole would be a lie about the
            # page; so would picking one. The span records the gap.
            span = DerivedTextSpan(
                segment_id=row.id, representation_id=None, start=cursor, end=cursor
            )
            direction, direction_level = _direction_of(row, document, None, vertical, rungs)
            spans.append(span)
            span_directions.append((row.parent_segment_id, direction, direction_level, span))
            span_neutral.append(False)
            continue
        text = next(
            item.content for item in items if item.id == counted.representation_id
        )
        direction, direction_level = _direction_of(row, document, text, vertical, rungs)
        start = cursor
        pieces.append(text)
        cursor += len(text)
        span = DerivedTextSpan(
            segment_id=row.id,
            representation_id=counted.representation_id,
            start=start,
            end=cursor,
        )
        spans.append(span)
        span_directions.append((row.parent_segment_id, direction, direction_level, span))
        span_neutral.append(_has_no_direction_of_its_own(text, direction_level))
        cursor += 1  # the separator below

    joined = " ".join(pieces)

    settled, _basis = settle_neutral_directions(
        [d for _r, d, _l, _s in span_directions], span_neutral,
        [r for r, _d, _l, _s in span_directions], [sp.end - sp.start for _r, _d, _l, sp in span_directions],
    )
    span_directions = [(r, d, ln, sp) for (r, _d, ln, sp), d in zip(span_directions, settled)]
    blocks: list[TextBlock] = []
    for region_id, direction, direction_level, span in span_directions:
        non_orientable = direction in _NON_ORIENTABLE
        joins_previous = (
            blocks
            and not non_orientable
            and blocks[-1].region_segment_id == region_id
            and blocks[-1].direction == direction
            and blocks[-1].direction not in _NON_ORIENTABLE
        )
        if joins_previous:
            blocks[-1].spans.append(span)
        else:
            blocks.append(
                TextBlock(
                    region_segment_id=region_id,
                    direction=direction,
                    direction_level=direction_level,
                    spans=[span],
                    text="",
                )
            )
    for block in blocks:
        block.text = joined[block.spans[0].start:block.spans[-1].end]

    return DerivedText(
        text=joined,
        spans=spans,
        pass_id=answer.pass_id,
        pass_basis=answer.basis.value,
        kind=kind,
        omitted=omitted,
        # Which order produced this text: the named one when asked for, `None` for
        # box order. Never a name the caller did not ask for -- a reader told an
        # order was used when it was not cannot check anything.
        order=order,
        blocks=blocks,
    )


_text_slot: asyncio.Semaphore | None = None
_text_slot_loop: asyncio.AbstractEventLoop | None = None


def _text_semaphore() -> asyncio.Semaphore:
    """One text derivation at a time, taken BEFORE a worker thread is: a GET waiting its turn holds no thread, so the
    default executor stays free for what else needs it (auth's device lookup)."""
    global _text_slot, _text_slot_loop
    loop = asyncio.get_running_loop()
    if _text_slot is None or _text_slot_loop is not loop:
        _text_slot, _text_slot_loop = asyncio.Semaphore(1), loop
    return _text_slot


@single_flight
async def _shared_text(*, db: Database, document_id: str, pass_id: Optional[str], order: Optional[str],
                       kind: str, include_furniture: bool) -> "DerivedText":
    """Callers asking for the same page's text at once share ONE derivation (`single_flight`). It is numpy and DuckDB
    work that holds the GIL: three at once beside a Kraken read starved the read (r1's profile,
    `activity.read.page-read-once`), so they take turns."""
    async with _text_semaphore():
        return await asyncio.to_thread(
            document_text, db, document_id,
            pass_id=pass_id, order=order, kind=kind, include_furniture=include_furniture,
        )


@router.get("/document/{document_id}/text", response_model=DerivedText)
async def get_document_text(
    document_id: str,
    pass_id: Optional[str] = Query(None, description="Read a named pass instead of the working one"),
    order: Optional[str] = Query(
        None,
        description=(
            "Follow a named reading order (its id). Omit for box order, which is "
            "what the answer's `order: null` reports."
        ),
    ),
    kind: str = Query("transcription", description="Which kind of reading to join"),
    include_furniture: bool = Query(
        False, description="Include running heads, folio numbers and catchwords"
    ),
    db: Database = Depends(get_library_database),
) -> DerivedText:
    """`GET /api/segments/document/{document_id}/text` — the page's derived
    text and the spans that point back at the readings it came from.

    With `order`, the text follows that named order (`source.order.named-multiple`
    reaching the text, slice 10): a commentary order and an as-written order over
    the same page give different texts, which is the whole point of naming them.
    """
    try:
        # Off the event loop, once at a time, and shared by callers asking for the same text (see `_shared_text`).
        return await _shared_text(
            db=db, document_id=document_id, pass_id=pass_id, order=order, kind=kind,
            include_furniture=include_furniture,
        )
    except Exception as exc:
        raise _as_http_error(exc) from exc


# ---------------------------------------------------------------------------
# What is said about a segment (#4932; `source.statement.on-segment`, `both-ways`; the Inspector's
# 5.7, statements half). A claim or an entity's supporting source points at a segment through its
# anchor's lasting segment id (`source.point.anchor-names-its-segment`); this read gathers them from
# the segment's own page: the page's claims whose own anchor or a supporting source names it, and
# the entities citing the page one of whose supporting sources names it (a MENTION). Read-only,
# worked out on every call. Not covered: a claim on an unconverted page that points by its
# rectangle alone. Here, not in a module of its own, to keep the app's import budget (#3950).
# ---------------------------------------------------------------------------

class ClaimOnSegment(BaseModel):
    claim_id: str
    text: str
    curation_state: str
    confidence: float | None
    #: "anchor" when the claim's own anchor names the segment; "support" when one of its supporting
    #: sources does.
    via: str
    excerpt: Optional[str] = None
    #: Where on the line's reading its words are, when the anchor says.
    char_start: Optional[int] = None
    char_end: Optional[int] = None


class MentionOnSegment(BaseModel):
    entity_id: str
    name: str
    entity_type: str
    #: What the supporting source quotes, when it does.
    excerpt: Optional[str] = None
    #: The mention's span of the page text: what names it to correct it
    #: (`POST /api/entities/{entity_id}/mentions/repoint` and `/respan`, #5602).
    source_char_start: Optional[int] = None
    source_char_end: Optional[int] = None
    #: Its span within the line's reading, to mark it on the line.
    char_start: Optional[int] = None
    char_end: Optional[int] = None
    #: True when a person placed or fixed this mention; a later run leaves it as it is.
    corrected_by_person: bool = False


class SegmentStatementsResponse(BaseModel):
    segment_id: str
    claims: list[ClaimOnSegment]
    mentions: list[MentionOnSegment]


def _names(anchor: Any, segment_id: str) -> bool:
    return anchor is not None and getattr(anchor, "segment_id", None) == segment_id


@router.get("/{segment_id}/statements", response_model=SegmentStatementsResponse)
@off_loop
def segment_statements(
    segment_id: str, db: Database = Depends(get_library_database)
) -> SegmentStatementsResponse:
    """From a segment, what is said about it (`source.statement.both-ways`)."""
    from fichero_server.api.routes.document.segments import _assert_not_provisional_http
    from fichero_server.models import Segment
    from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

    _assert_not_provisional_http(segment_id, what="segment_id")
    segment = db.get(Segment, segment_id)
    if segment is None or segment.deleted_at is not None:
        raise HTTPException(status_code=404, detail=f"Segment not found: {segment_id}")

    claims: list[ClaimOnSegment] = []
    for claim in db.query(KnowledgeClaim, source_document_id=segment.document_id):
        via = excerpt = anchor = None
        if _names(claim.source_anchor, segment_id):
            via, excerpt, anchor = "anchor", claim.source_excerpt, claim.source_anchor
        else:
            support = next((s for s in claim.source_supports if _names(s.source_anchor, segment_id)), None)
            if support is not None:
                via, excerpt, anchor = "support", support.source_excerpt, support.source_anchor
        if via:
            claims.append(ClaimOnSegment(
                claim_id=claim.id, text=claim.text, curation_state=claim.curation_state.value,
                confidence=stated_confidence(claim.confidence, claim.confidence_source), via=via, excerpt=excerpt,
                char_start=anchor.char_start, char_end=anchor.char_end,
            ))

    mentions: list[MentionOnSegment] = []
    for entity in db.query_json_list_intersects(KnowledgeEntity, "source_document_ids", [segment.document_id]):
        if entity.merged_into_id is not None:
            continue  # a merged entity speaks through the one it was merged into
        for support in entity.source_supports:
            if not _names(support.source_anchor, segment_id):
                continue
            mentions.append(MentionOnSegment(
                entity_id=entity.id, name=entity.canonical_name, entity_type=entity.entity_type.value,
                excerpt=support.source_excerpt, source_char_start=support.source_char_start,
                source_char_end=support.source_char_end, char_start=support.source_anchor.char_start,
                char_end=support.source_anchor.char_end,
                corrected_by_person=bool((support.model_extra or {}).get("mention_corrected_by")),
            ))

    claims.sort(key=lambda c: (c.via != "anchor", c.text))
    mentions.sort(key=lambda m: (m.name, m.char_start if m.char_start is not None else -1))
    return SegmentStatementsResponse(segment_id=segment_id, claims=claims, mentions=mentions)
