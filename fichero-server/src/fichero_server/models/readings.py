"""Source-model slice 8 — readings on segments, and "which counts" worked
out (spec: ``build-notes-readings-cascade-orders.md``, "Slice 8 — readings on
segments, and 'which counts' worked out"; #4934, #4929, #4932).

WHAT THIS MODULE IS FOR, and why it is not a second store. A reading is a
``ContentRepresentation`` -- the record that already exists in
``models/__init__.py`` -- grown by a handful of optional fields. Nothing here
introduces a rival record for "the text of this line". What lives here is
everything AROUND that record which does not belong on it:

* the **open kinds list** (`source.reading.kinds`): ``kind`` was a closed
  Python enum, so a project could not add "coordinate" or "music" without a
  code change. It becomes a string checked against a per-library vocabulary
  table, following the pattern ``LibraryEntityType`` already set.
* the **choice** a person makes about which reading counts
  (`source.reading.chosen-is-worked-out`) -- ``ReadingChoice``, shaped
  deliberately like slice 6's ``SegmentPassChoice`` because the two are read
  together.
* the **typed refusals** the readings routes owe their callers.

Sits below ``fichero_server.models`` the same way ``anchors.py`` and
``segments.py`` do: it imports ``segments`` (for the provisional-id rule) and
is imported BY ``models/__init__.py``, never the other way round.
"""

from __future__ import annotations

import re
import uuid
from datetime import datetime
from enum import Enum
from functools import lru_cache
from typing import Any

from pydantic import BaseModel, Field, model_validator

from fichero_server.core.timeutil import utc_now
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.segments import LEGACY_READING_ID_PREFIX


def _new_id() -> str:
    """Same minting as every other model (see ``segments.py``)."""
    return uuid.uuid4().hex


# ---------------------------------------------------------------------------
# The kinds list, opened (`source.reading.kinds`)
# ---------------------------------------------------------------------------

#: The kinds that ship. The first seven are EXACTLY what the closed
#: ``ContentRepresentationKind`` enum held, so no stored row changes meaning;
#: the last five are the design's additions (a reading read aloud, a
#: description of a picture, a coordinate written on a map, music, a drawing).
#:
#: "as written / expanded / normalised" are deliberately NOT here: they are
#: ``level``s of a transcription, not kinds of reading, and conflating the two
#: is what made the old enum look closed-by-necessity.
BUILTIN_READING_KINDS: tuple[tuple[str, str], ...] = (
    ("transcription", "Transcription"),
    ("normalized_text", "Normalized text"),
    ("translation", "Translation"),
    ("transliteration", "Transliteration"),
    ("markdown", "Markdown"),
    ("html", "HTML"),
    ("svg", "SVG"),
    ("as_read_aloud", "As read aloud"),
    ("description", "Description"),
    ("coordinate", "Coordinate"),
    # A place on the earth (#5122): a ground control point's world end, stored in WGS 84 with the
    # CRS it arrived in (`models/geo.py`). Its content is checked on write.
    ("world-point", "World point"),
    ("music", "Music"),
    ("drawing", "Drawing"),
    # An archivist's calendar entry for a document (the Regesto preset, #5599): a reading of the
    # whole document, beside its transcription, never over it. Seeded on open like the rest.
    ("regest", "Regest"),
    # The text said again in another style (the Rewrite tool, #5599): concise, formal, simplified. Not
    # a normalised text (that keeps the words and modernises their form) and not a translation.
    ("paraphrase", "Paraphrase"),
)

#: The levels that ship (`source.reading.levels`, ruled 2026-10-10). A level is
#: how far a transcription has been taken from the ink, NOT a kind of reading:
#: an expanded transcription is still a transcription. Checked on write against
#: this library's ``libraryreadinglevels`` rows exactly as kinds are, so a
#: project can add its own; never inferred, so a reading with no level reads
#: back as none rather than as ``as_written``.
#:
#: * graphemic -- letter for letter, letterforms told apart (long s, r rotunda);
#: * as_written -- the letters, abbreviations kept as the scribe wrote them;
#: * expanded -- abbreviations opened (``dha`` -> ``dicha``);
#: * regularised -- u/v, i/j and long s regularised, spelling otherwise kept;
#: * modernised -- spelling and punctuation made modern.
BUILTIN_READING_LEVELS: tuple[tuple[str, str], ...] = (
    ("graphemic", "Graphemic"),
    ("as_written", "As written"),
    ("expanded", "Expanded"),
    ("regularised", "Regularised"),
    ("modernised", "Modernised"),
)

#: The level a reading with none counts beside (`source.reading.counts-per-level`): every reading made
#: before levels were recorded was the line's transcription as read, so it competes with ``as_written``.
BASE_READING_LEVEL = "as_written"

#: Older spellings of a shipped level, read as that level and never made into a level of their own.
#: ``normalised`` was the third shipped level until 2026-10-10 (stored rows keep it and read back as
#: ``regularised``); ``as-written`` is the spelling recipes and the app's setup sheet send
#: (``recipes/seed/spanish-hands/recipe.yaml``, ``RecipeSetupPlanFields.swift``).
READING_LEVEL_ALIASES: dict[str, str] = {
    "normalised": "regularised",
    "normalized": "regularised",
    "regularized": "regularised",
    "modernized": "modernised",
}


def canonical_reading_level(level: str | None) -> str | None:
    """A level as the engine spells it: lower case, ``_`` for ``-`` and spaces, aliases resolved.

    ``"as-written"`` and ``"As written"`` are ``as_written``; ``"normalised"`` is ``regularised``. An
    empty level is no level. Anything else is returned spelled the same way, for the vocabulary check
    to accept or refuse -- never silently made into a new level by a spelling difference.
    """
    if level is None:
        return None
    key = "_".join(level.strip().lower().replace("-", " ").split())
    if not key:
        return None
    return READING_LEVEL_ALIASES.get(key, key)


def counting_level(level: str | None) -> str:
    """The level a reading competes at when "which counts" is worked out: its own, or as written."""
    return canonical_reading_level(level) or BASE_READING_LEVEL


#: Older kinds that are a transcription AT A LEVEL, not a kind of their own
#: (`source.reading.normalized-text-is-a-level`, ruled 2026-10-10): a reading stored under one reads
#: back as ``(kind, level)`` -- its own level kept when it recorded one -- and a write under one is
#: stored as that. The stored row is never rewritten. A filter that asks for the old kind is answered
#: with the readings of the kind at that level (:func:`reading_kind_filter`).
READING_KIND_ALIASES: dict[str, tuple[str, str]] = {
    "normalized_text": ("transcription", "regularised"),
}


def canonical_reading_kind_and_level(kind: str, level: str | None) -> tuple[str, str | None]:
    """A reading's kind and level as the engine reads them: an aliased kind is a transcription at its
    level (its own recorded level wins); any other kind is returned as it is, level untouched.

    THE one read-side mapping: ``ContentRepresentation``, ``ReadingChoice`` and the readings list's
    ``ReadingRead`` call it when they are built, so every list, count and export sees the same shape."""
    alias = READING_KIND_ALIASES.get(kind)
    if alias is None:
        return kind, level
    aliased_kind, aliased_level = alias
    return aliased_kind, canonical_reading_level(level) or aliased_level


def reading_kind_filter(kind: str) -> tuple[str, str | None]:
    """What a ``kind`` filter asks for: ``(kind, None)`` for a kind (every level), or, for an older
    aliased kind (``normalized_text``), the kind at its level -- so an old caller's filter keeps
    finding the readings it found before."""
    alias = READING_KIND_ALIASES.get(kind)
    return alias if alias is not None else (kind, None)


def read_kind_as_level(data: Any, *, has_level: bool = True) -> Any:
    """``mode="before"`` validator body: an aliased kind read as ``(kind, level)`` on a row's dict (a
    record with no level, a ``ReadingChoice``, takes the kind only)."""
    if isinstance(data, dict):
        kind = data.get("kind")
        if isinstance(kind, Enum):
            kind = kind.value
        if isinstance(kind, str) and kind in READING_KIND_ALIASES:
            new_kind, new_level = canonical_reading_kind_and_level(kind, data.get("level"))
            data = {**data, "kind": new_kind}
            if has_level:
                data["level"] = new_level
    return data


class LibraryReadingLevel(BaseModel):
    """One reading level this library allows. Table ``libraryreadinglevels``.

    The same shape and posture as :class:`LibraryReadingKind`: seeded idempotently when a library
    opens with :data:`BUILTIN_READING_LEVELS`, additive only, a builtin never deleted.
    """

    model_config = {"from_attributes": True}

    id: str = Field(default_factory=_new_id)
    #: The value stored in ``ContentRepresentation.level``.
    key: str
    label: str
    builtin: bool = False
    created_at: datetime = Field(default_factory=utc_now)


class UnknownReadingLevel(ValueError):
    """Raised when a write names a level this library does not have; names the allowed list."""

    def __init__(self, level: str, allowed: list[str]) -> None:
        self.level = level
        self.allowed = allowed
        super().__init__(
            f"unknown reading level {level!r}; this library allows: "
            + ", ".join(sorted(allowed))
        )


def reading_levels(db: Any) -> list[str]:
    """Every level key this library allows: the table, or the shipped keys when it is empty."""
    rows = db.query(LibraryReadingLevel)
    keys = [row.key for row in rows if row.key]
    if keys:
        return keys
    return [key for key, _label in BUILTIN_READING_LEVELS]


def assert_known_reading_level(db: Any, level: str | None) -> str | None:
    """The level a write should store, or :class:`UnknownReadingLevel`.

    `source.reading.levels`. ``None`` is allowed (a level is never inferred). The level is spelled the
    engine's way first (:func:`canonical_reading_level`), so ``as-written`` is ``as_written`` and
    ``normalised`` is ``regularised``. Checked on write only, like kinds: a stored row under a level
    since withdrawn still reads back.
    """
    canonical = canonical_reading_level(level)
    if canonical is None:
        return None
    allowed = reading_levels(db)
    if canonical not in allowed:
        raise UnknownReadingLevel(level or "", allowed)
    return canonical


class LibraryReadingKind(BaseModel):
    """One kind of reading this library allows. Table ``libraryreadingkinds``.

    Seeded idempotently when a library opens (``Database.
    _seed_builtin_reading_kinds``) with :data:`BUILTIN_READING_KINDS`.

    ponytail: seeded through the same ``query``/``save`` pattern
    ``_seed_builtin_node_classes`` uses rather than raw SQL in
    ``db/migrations/schema.py`` as the build notes suggested -- the table is a
    pydantic model, so ``_ensure_table`` already creates it at open, and a
    hand-written ``CREATE TABLE`` beside it would be a SECOND definition of
    one table: the exact duplication this programme exists to remove. If a
    library ever needs the table before any model is registered, that is when
    the schema.py function earns its place.
    """

    model_config = {"from_attributes": True}

    id: str = Field(default_factory=_new_id)
    #: The value stored in ``ContentRepresentation.kind``.
    key: str
    label: str
    #: True for the shipped twelve; False for a kind a project added. A
    #: builtin is never deleted, so a library that drops a project kind still
    #: reads every row it ever wrote.
    builtin: bool = False
    created_at: datetime = Field(default_factory=utc_now)


class UnknownReadingKind(ValueError):
    """Raised when a write names a kind this library does not have.

    Names the allowed list in the message: a caller that guessed "transcript"
    instead of "transcription" should not have to read the source to find
    out, and a project that MEANT to add a kind is told plainly that adding it
    is a thing it can do.
    """

    def __init__(self, kind: str, allowed: list[str]) -> None:
        self.kind = kind
        self.allowed = allowed
        super().__init__(
            f"unknown reading kind {kind!r}; this library allows: "
            + ", ".join(sorted(allowed))
        )


def reading_kinds(db: Any) -> list[str]:
    """Every kind key this library allows.

    Reads the table, never :data:`BUILTIN_READING_KINDS` -- a project's added
    kinds are as real as the shipped ones, and a reader that fell back to the
    constant would silently refuse them. Falls back to the shipped keys ONLY
    when the table is empty (a library opened by code older than the seed),
    so a read never refuses everything because a seed did not run.
    """
    rows = db.query(LibraryReadingKind)
    keys = [row.key for row in rows if row.key]
    if keys:
        return keys
    return [key for key, _label in BUILTIN_READING_KINDS]


def assert_known_reading_kind(db: Any, kind: str) -> None:
    """Refuse a kind outside this library's vocabulary.

    `source.reading.kinds`. Called on every write; never on a read, because a
    row stored under a kind since removed from the vocabulary must still read
    back (the test for that is the point of opening the list at all).
    """
    allowed = reading_kinds(db)
    if kind not in allowed:
        raise UnknownReadingKind(kind, allowed)


# ---------------------------------------------------------------------------
# Provisional readings (the read seam; `source.seam.provisional-ids-refused`)
# ---------------------------------------------------------------------------


def legacy_reading_id(artifact_id: str) -> str:
    """The provisional id of the reading that still lives in an artifact.

    Readings are where segments were before slice 1: every transcription and
    translation the engine makes today is an ``Artifact`` row, and nothing in
    the engine has ever created a ``ContentRepresentation``. So the readings
    call answers from BOTH stores and the caller cannot tell which it got --
    and a provisional id, like a provisional segment id, is refused on every
    write, because it names a run's output, not a record somebody can correct
    in place.
    """
    return f"{LEGACY_READING_ID_PREFIX}{artifact_id}"


def legacy_reading_segment_id(artifact_id: str, box_index: int) -> str:
    """The provisional id of one line's stretch of an artifact's text."""
    return f"{LEGACY_READING_ID_PREFIX}{artifact_id}:{box_index}"


def artifact_id_for_provisional_reading(reading_id: str) -> str | None:
    """The artifact behind a provisional reading id, or None if not one."""
    if not reading_id.startswith(LEGACY_READING_ID_PREFIX):
        return None
    rest = reading_id[len(LEGACY_READING_ID_PREFIX) :]
    return rest.split(":", 1)[0] or None


# ---------------------------------------------------------------------------
# "Which counts" — the record of a person's choice
# ---------------------------------------------------------------------------


class ReadingOrigin(BaseModel):
    """Which readers proposed a person's reading, when the person chose it from their candidates (#8492,
    `source.disagree.pick-a-candidate-with-its-origin-and-the-word-as-written`). Table ``readingorigins``: one row per such
    reading, naming the readers (`model#run`, as the disagreement route names them); who chose it and when are the
    reading's own ``created_by`` and ``created_at``. A reading the person typed has none."""

    id: str = Field(default_factory=_new_id)
    document_id: str
    representation_id: str
    proposed_by: list[str]
    created_at: datetime = Field(default_factory=utc_now)


class ReadingChoice(BaseModel):
    """"This is the reading that counts" -- a person's choice, recorded.

    Table ``readingchoices``. The SAME shape as slice 6's
    ``SegmentPassChoice``, on purpose: rows are never deleted, and a later
    choice supersedes an earlier one by stamping ``superseded_at``, so the
    history of what a historian decided stays readable.

    One choice is per (segment, kind): choosing which translation counts says
    nothing about which transcription does.

    NOTHING ELSE about counting is stored. The project rule, the dates and
    the makers are all read at the moment the question is asked
    (:func:`resolve_counting`), so flipping a project from strict to relaxed
    rewrites no row -- which is the test that proves it.
    """

    model_config = {"from_attributes": True}

    id: str = Field(default_factory=_new_id)
    document_id: str
    segment_id: str
    #: Which kind of reading this choice is about.
    kind: str
    representation_id: str
    #: Who chose it. A choice is always a person's -- see
    #: :class:`ChoiceNeedsAPerson`.
    chosen_by: str | None = None
    chosen_at: datetime = Field(default_factory=utc_now)
    #: Set when a later choice replaces this one. Never deleted.
    superseded_at: datetime | None = None

    @model_validator(mode="before")
    @classmethod
    def _older_kind_read_as_level(cls, data: Any) -> Any:
        """A choice stored under ``normalized_text`` is a choice of a transcription
        (`source.reading.normalized-text-is-a-level`): it names its reading, whose level it counts at."""
        return read_kind_as_level(data, has_level=False)


class ReadingAnchorMismatch(ValueError):
    """Raised when a reading's anchor cannot belong to its segment.

    A reading may carry its own anchor (a stretch of a line, a word inside
    it); it may not carry one that points at a different document or a
    different page than the segment it reads, because then two records
    disagree about where one piece of text is.
    """

    def __init__(self, representation_id: str | None, reason: str) -> None:
        self.reason = reason
        named = representation_id or "reading"
        super().__init__(f"{named}: anchor does not match its segment ({reason})")


class ChoiceNeedsAPerson(ValueError):
    """Raised when something other than a person tries to choose a reading.

    `source.reading.chosen-is-worked-out`: a machine produces candidates, it
    does not decide which one the record is. A workflow or an agent asking to
    choose is a bug in the caller, not a policy to soften -- the machine's
    answer is already shown, labelled, under the strict rule.
    """

    def __init__(self, what: str, provenance_kind: str) -> None:
        self.provenance_kind = provenance_kind
        super().__init__(
            f"{what} may only be chosen by a person; this call arrived as "
            f"{provenance_kind!r}"
        )


# ---------------------------------------------------------------------------
# "Which counts", worked out — never a stored flag
# ---------------------------------------------------------------------------
#
# TWO QUESTIONS, TWO FUNCTIONS, and they must not be folded into one:
#
#   "which READING of this line counts?"  -> resolve_counting
#   "which PASS is the person working on?" -> resolve_working_pass
#
# Showing a pass says NOTHING about who made its parts
# (`source.reading.machine-is-labelled`). A curated pass on top does not make
# its machine-made segments or readings a person's: each still carries its own
# `provenance_kind`, and in a strict project each machine reading is still
# reported unchosen until a person chooses it. One function answering both
# questions would lose exactly that distinction, which is why there are two.
#
# NOTHING about either answer is stored except a person's choices, so flipping
# a project from strict to relaxed rewrites no row. The test that asserts zero
# writes across a flip is the one that proves this design, not a comment.


class ProjectRecordRule(str, Enum):
    """How a project decides what the record is.

    `source.reading.chosen-follows-project-rule`. A NEW PROJECT IS STRICT: the
    cautious answer is the safe default for an edition, and a project that
    wants the newest machine pass to count says so deliberately.
    """

    #: Only a person chooses what counts. A machine's reading is shown,
    #: labelled, and is not the record.
    strict = "strict"
    #: The newest counts, and a person's outranks a machine's.
    relaxed = "relaxed"


class CountingBasis(str, Enum):
    """WHY a reading was returned -- the part a caller must show.

    A caller that only reads ``representation_id`` and drops the basis turns
    "a machine guessed this, nobody has checked it" into "this is the text",
    which is the single worst thing this programme could ship.
    """

    #: A person chose it, and that choice stands.
    chosen = "chosen"
    #: Nobody chose; this is the newest reading a person made.
    newest_human = "newest-human"
    #: Nobody chose; a person CORRECTED another reading and this is the correction (#5175). It
    #: outranks the reading it corrects, and a correction of it outranks it in turn -- the
    #: person's judgement over that reading. Independent readings stay equal alternatives.
    correction = "correction"
    #: Nobody chose; this is the newest reading and a machine made it. In a
    #: strict project it is SHOWN, LABELLED, and is not the record.
    newest_machine_unchosen = "newest-machine-unchosen"
    #: Nothing counts. Either there is no reading at all, or -- in a strict
    #: project -- people have recorded readings that disagree, and a date is
    #: not an argument for preferring one historian over another
    #: (`source.reading.equal-alternatives`).
    none = "none"


class ReadingCandidate(BaseModel):
    """One reading offered to :func:`resolve_counting`.

    A flat, store-agnostic shape ON PURPOSE: a candidate is either a real
    ``ContentRepresentation`` row or a provisional reading still living in an
    ``Artifact``, and the counting rule must not be able to tell, or it would
    quietly prefer one store over the other.
    """

    representation_id: str
    kind: str
    #: Who made it. Only ``human`` is a person: ``agent`` is a surface, not a
    #: principal (#4869), and a machine acting through an agent surface is
    #: still a machine.
    provenance_kind: ProvenanceKind
    created_at: datetime
    #: Withdrawn by ``representation.retract``. The row stays; it stops
    #: counting.
    retracted: bool = False
    #: True for a `legacy-reading:` candidate read out of an artifact.
    provisional: bool = False
    #: The reading this one explicitly corrects (#5175), if any.
    corrects_representation_id: str | None = None
    #: The file's reading on a pass a person marked ground truth (#5513): the file made it, a person
    #: vouches for it, so it counts as a person's and is not labelled machine.
    vouched_by_a_person: bool = False
    #: A machine reading a person confirmed (their newest `check.verdict` on it), or one tied from a page
    #: reading a person confirmed or marked reviewed (#5558). It outranks every unchecked machine reading.
    checked: bool = False
    #: The measured CER of this reading's reader ON THIS PROJECT (the evaluation entries on its model's
    #: card whose pages are this project's: the bake-off, #5558), or None when it was never measured here.
    #: Never invented: an unmeasured reader is never ranked by score.
    reader_cer: float | None = None

    @property
    def by_a_person(self) -> bool:
        return self.provenance_kind is ProvenanceKind.human or self.vouched_by_a_person


class CountingAnswer(BaseModel):
    """Which reading counts, and why."""

    representation_id: str | None = None
    basis: CountingBasis = CountingBasis.none
    #: True whenever the reading returned was made by a machine -- including
    #: when a person CHOSE a machine's reading, because choosing it does not
    #: make a person its author (`source.reading.machine-is-labelled`).
    labelled_machine: bool = False


def _newest_first(rows: list[ReadingCandidate]) -> list[ReadingCandidate]:
    """Newest first, ties broken by id so the answer is deterministic.

    Two readings saved in the same transaction share a timestamp to the
    microsecond often enough that "whichever the database handed back first"
    would make this function's answer depend on row order. It must not.
    """
    return sorted(rows, key=lambda row: (row.created_at, row.representation_id), reverse=True)


def resolve_counting(
    project_rule: ProjectRecordRule,
    choices: list[ReadingChoice],
    candidates: list[ReadingCandidate],
) -> CountingAnswer:
    """Which reading of one kind counts (`source.reading.chosen-is-worked-out`).

    PURE: it reads its three arguments and nothing else -- no database, no
    clock, no settings. That is what makes "changing the project's rule
    rewrites nothing" true rather than aspirational, and it is why the truth
    table can be tested without a library at all.

    The rule, in order:

    1. **A live human choice wins, in any project.** A superseded choice does
       not; a choice naming a reading that has since been retracted, or that
       is not among the candidates, does not either -- it is skipped, not
       honoured, because pointing at something withdrawn is not a decision.
    2. **Relaxed project, no choice:** the newest counts, and a person's
       outranks a machine's however new the machine's is.
    3. **Strict project, no choice:** only a person chooses what counts. With
       ONE person's reading and no other, that reading is the answer. With
       SEVERAL people's readings the answer is ``none``
       (`source.reading.equal-alternatives`): two historians reading a line
       differently is the case this whole model exists to record, and settling
       it by timestamp would be the machine making an editorial decision.
       With only machines' readings the newest is returned, labelled, with
       basis ``newest-machine-unchosen`` -- shown, not the record.

    Whenever a machine's reading is the answer (rules 2 and 3), WHICH machine
    reading is `_best_machines_first`'s (#5558): a checked one, then the one
    whose reader measured better on this project, then the newest; the date
    only breaks ties.

    READING OF THE SPEC, stated because two sentences of the build notes pull
    against each other: "the newest reading is returned with basis
    newest-machine-unchosen (or newest-human)" and, for
    `.equal-alternatives`, "the counting answer is `none` until one is
    chosen". They reconcile only if a strict project withholds an answer when
    PEOPLE disagree, which is also the only reading under which "in a strict
    project only a person chooses the reading that counts" means anything.
    That is what is built.
    """
    live_choices = _newest_choices(choices)
    usable = [row for row in candidates if not row.retracted]
    if not usable:
        return CountingAnswer()

    by_id = {row.representation_id: row for row in usable}
    for choice in live_choices:
        chosen = by_id.get(choice.representation_id)
        if chosen is not None:
            return CountingAnswer(
                representation_id=chosen.representation_id,
                basis=CountingBasis.chosen,
                labelled_machine=not chosen.by_a_person,
            )

    # A PERSON'S correction retires the reading it corrects (#5175). Without this a person
    # correcting an imported line made the file's reading and theirs equal alternatives, and in a
    # strict project nothing counted: the line's text vanished. A chain retires every link but the
    # last; a withdrawn correction (retracted, ⌘Z) retires nothing, so the corrected reading is
    # back. A machine's "correction" retires nothing: a machine's reading is never the record
    # over a reading it disagrees with.
    corrected = {
        row.corrects_representation_id for row in usable
        if row.by_a_person and row.corrects_representation_id in by_id
    }
    if corrected:
        usable = [row for row in usable if row.representation_id not in corrected]
        answer = _uncorrected_answer(project_rule, usable)
        counted = by_id.get(answer.representation_id or "")
        if counted is not None and counted.by_a_person and counted.corrects_representation_id in by_id:
            answer = answer.model_copy(update={"basis": CountingBasis.correction})
        return answer
    return _uncorrected_answer(project_rule, usable)


def _uncorrected_answer(project_rule: ProjectRecordRule, usable: list[ReadingCandidate]) -> CountingAnswer:
    """`resolve_counting`'s rules 2 and 3, over readings no person has corrected."""

    people = _newest_first([row for row in usable if row.by_a_person])
    machines = _best_machines_first([row for row in usable if not row.by_a_person])

    if project_rule is ProjectRecordRule.relaxed:
        if people:
            return CountingAnswer(
                representation_id=people[0].representation_id,
                basis=CountingBasis.newest_human,
            )
        return CountingAnswer(
            representation_id=machines[0].representation_id,
            basis=CountingBasis.newest_machine_unchosen,
            labelled_machine=True,
        )

    if len(people) > 1:
        return CountingAnswer()
    if people:
        return CountingAnswer(
            representation_id=people[0].representation_id,
            basis=CountingBasis.newest_human,
        )
    return CountingAnswer(
        representation_id=machines[0].representation_id,
        basis=CountingBasis.newest_machine_unchosen,
        labelled_machine=True,
    )


#: Readers within this much CER of each other are tied on accuracy: the bake-off's own band
#: (`recipes.bakeoff.BAND`, one point), so the counting rule never ranks what the bake-off calls a tie.
MEASURED_BAND = 0.01


def _best_machines_first(rows: list[ReadingCandidate]) -> list[ReadingCandidate]:
    """Machine readings, the one that counts first (#5558): an older reading never counts while a better
    one exists.

    1. A CHECKED reading (a person confirmed it, or it was tied from a page reading a person confirmed or
       marked reviewed) outranks every unchecked one.
    2. Among the rest, a reading whose reader was MEASURED worse on this project than another reading's
       reader (by more than `MEASURED_BAND` of CER) is set aside. Only measured readers are compared: a
       reader never measured here is never ranked by a score it does not have.
    3. The newest of what is left; the date only breaks ties. With no scores at all this is the newest,
       exactly as before.
    """
    checked = [row for row in rows if row.checked]
    pool = checked or rows
    scores = [row.reader_cer for row in pool if row.reader_cer is not None]
    if scores:
        best = min(scores)
        pool = [row for row in pool if row.reader_cer is None or row.reader_cer <= best + MEASURED_BAND + 1e-12]
    first = _newest_first(pool)
    chosen = {row.representation_id for row in first}
    return first + _newest_first([row for row in rows if row.representation_id not in chosen])


def _newest_choices(choices: list[ReadingChoice]) -> list[ReadingChoice]:
    """Live choices, newest first. A superseded row is history, not a vote."""
    live = [row for row in choices if row.superseded_at is None]
    return sorted(live, key=lambda row: (row.chosen_at, row.id), reverse=True)


# ---------------------------------------------------------------------------
# Which pass the person is working on
# ---------------------------------------------------------------------------


class PassBasis(str, Enum):
    """WHY a pass was returned."""

    #: A person chose it.
    chosen = "chosen"
    #: Nobody chose; a person made this pass, or drew at least one segment in
    #: it. THE 2026-09-03 CASE: this is what stops a newer machine run hiding
    #: a region somebody drew by hand.
    human_touched = "human-touched"
    #: RETIRED (ruled 2026-10-04, #5443): an import has no rank of its own, so nothing answers
    #: this any more. Kept so the wire's vocabulary does not change under a stored or cached answer.
    imported = "imported"
    #: Nobody chose and nobody has touched any pass; this one came from the
    #: file's own text layer, which is at least the author's own words.
    text_layer = "text-layer"
    #: Nobody chose; this is simply the newest, and a machine made it. Strict
    #: project: shown, labelled unchosen, never the record.
    newest_machine_unchosen = "newest-machine-unchosen"
    #: Relaxed project: the newest machine pass counts outright.
    newest = "newest"
    #: There is no pass.
    none = "none"


#: The maker of a pass that came in from a synced folder (#4952): a file's edit carries no author.
OUTSIDE_FICHERO = "edited outside Fichero"
#: Who brought in a file that arrived in a synced folder (#4952): an ordinary import, by the folder.
FROM_SYNCED_FOLDER = "synced folder"


class PassCandidate(BaseModel):
    """One pass offered to :func:`resolve_working_pass`.

    ``has_human_segment`` IS THE WHOLE POINT of this shape. A pass's own maker
    is not enough: a machine run that a historian then corrected by hand is,
    in every way that matters to the person looking at it, theirs. The caller
    must therefore work out "does any segment of this pass carry
    ``provenance_kind=human``" and pass it in; this function never reads a
    pass's maker alone, and it cannot, because it has nothing else to read.
    """

    pass_id: str
    provenance_kind: ProvenanceKind
    #: True when ANY segment in this pass was made by a person.
    has_human_segment: bool = False
    #: True when this pass was read out of the file's own embedded text layer
    #: rather than produced by a recogniser.
    from_text_layer: bool = False
    #: True for a pass that came in from a synced folder, edited outside Fichero (#4952): it is
    #: never the working pass until a person chooses it (`source.sync.outside-edits-are-passes`).
    waits_to_be_chosen: bool = False
    #: True for a run's result whose boxes have not yet become a pass (an unconverted result, served
    #: as a provisional pass). It counts only when a person corrected it, or when the page has no
    #: pass at all (#5463, #5467): newest by date, it would otherwise take the page from its real
    #: passes while nobody has looked at it.
    unconverted: bool = False
    #: Why this machine read cannot be the page's text by default, or None (#5654 item 2,
    #: :func:`doubtful_read`): it ranks after every sound machine pass, never out.
    doubtful: str | None = None
    #: True for a pass of words (no lines) on a page that also has a pass of read lines (#5648, ruled
    #: 2026-10-17): it ranks after every sound pass of lines, never out, and leads where it is all there is.
    words_beside_read_lines: bool = False
    created_at: datetime

    @property
    def touched_by_a_person(self) -> bool:
        return self.provenance_kind is ProvenanceKind.human or self.has_human_segment


#: The most characters a page's text can plausibly hold (#5654 item 2): about twice the densest
#: printed page (a broadsheet newspaper page holds some 50,000-60,000). A machine read past it is
#: noise (the demo's Apple Vision regions read of one manuscript page: 250,355 characters).
PAGE_TEXT_BOUND = 100_000
TOO_LONG_FOR_A_PAGE = "longer than a page can hold"
NOT_THE_PAGES_SCRIPT = "mostly letters of another script than the page's"


def doubtful_read(text: str | None, scripts: Any = ()) -> str | None:
    """Why a machine read cannot be the working text when nobody chose it, or None (#5654 item 2).

    Two plain tests, both on positive evidence: its text is longer than any page holds
    (`PAGE_TEXT_BOUND`), or most of its letters are of a script the page is not written in
    (`scripts`: the project's and the page's scripts, as ISO 15924 codes; no test without them,
    and none for a script the letters cannot tell apart, such as `Jpan`). A read with no text is
    not doubted: a page's lines may carry words tied to them since."""
    from fichero_server.llm.language_policy import (
        _script_codes_by_first_word,
        script_of_text,
    )

    if not text:
        return None
    if len(text) > PAGE_TEXT_BOUND:
        return TOO_LONG_FOR_A_PAGE
    expected = {_detectable_script(code, _script_codes_by_first_word()) for code in scripts or () if code}
    if not expected or None in expected:
        return None
    found = script_of_text(text[:4000])
    return NOT_THE_PAGES_SCRIPT if found is not None and found not in expected else None


def _detectable_script(code: str, table: dict[str, str]) -> str | None:
    """The code `script_of_text` answers for letters of `code` ("Latf" Fraktur -> "Latn"), or None
    when no letter answers it ("Jpan" mixes Han and kana; "Zyyy" is no script)."""
    from fichero_server.formats.pagexml import _schema_vocabularies

    name = _schema_vocabularies()[1].get(code, "").split(" - ", 1)[-1].strip()
    found = code if code in table.values() else (
        table.get(re.split(r"[\s,(]", name, maxsplit=1)[0].lower()) if name else None)
    return found if found in _letter_scripts() else None


@lru_cache(maxsize=1)
def _letter_scripts() -> frozenset[str]:
    """Every code `script_of_text` can answer: a script some Unicode letter's name starts with.
    Worked out once, from the stdlib's own names (the same signal `script_of_text` reads)."""
    import unicodedata

    from fichero_server.llm.language_policy import _script_codes_by_first_word

    table = _script_codes_by_first_word()
    words = {unicodedata.name(chr(cp), " ").split(" ", 1)[0].lower()
             for cp in range(0x30000) if chr(cp).isalpha()}
    return frozenset(table[word] for word in words if word in table)


class PassAnswer(BaseModel):
    """Which pass is the working one, and why."""

    pass_id: str | None = None
    basis: PassBasis = PassBasis.none


def resolve_working_pass(
    project_rule: ProjectRecordRule,
    pass_choices: list[Any],
    passes_with_makers: list[PassCandidate],
) -> PassAnswer:
    """Which pass the Reader, search and export use (`source.pass.working`).

    PURE, like :func:`resolve_counting`, and deliberately NOT the same
    function: this ranking is the APP'S EXISTING ONE, ruled 2026-09-03 after a
    region somebody had drawn vanished behind a newer machine run. Working it
    out in the engine means the app's ranking can read this answer and delete
    its own copy, so the two can no longer disagree about which pass is shown.

    The order: a live human choice; then a pass a person made or touched; then a pass from the
    file's own text layer; then the newest. An import has no rank of its own (ruled 2026-10-04,
    #5443): it is ranked by date like any pass no person touched.

    A pass edited outside Fichero (a synced folder's file, #4952) is passed over by every tier
    but a choice: an outside edit never takes the record by itself.

    Among the passes nobody touched, a doubtful machine read (:func:`doubtful_read`, #5654: longer
    than a page holds, or mostly another script's letters) comes after every sound one: newest
    still wins, among the sound reads first.

    An unconverted result (a run's boxes not yet made a pass) is a candidate only when a person
    corrected it or the page has no pass at all (#5467). THIS is the one place a page's working
    pass is decided: every route that names one (segments, text, Order, export) asks it, through
    `segment_readings.working_pass`, and keeps no ranking of its own.

    The project rule does NOT withhold a pass -- the Reader has to show
    something -- it decides what the answer MEANS. In a strict project the
    ranked machine pass comes back as ``newest-machine-unchosen``: shown,
    labelled, not the record until a person makes it so
    (`source.pass.working-follows-project-rule`). In a relaxed project the
    same pass comes back as ``newest`` and counts.

    ``pass_choices`` takes ``SegmentPassChoice`` rows (slice 6 already writes
    them); typed loosely to keep this module below the one that defines them.

    The answer is the head of :func:`rank_passes`, the ONE ranking, which the drawn pass
    (:func:`resolve_drawn_pass`) walks too.
    """
    ranked = rank_passes(project_rule, pass_choices, passes_with_makers)
    return ranked[0] if ranked else PassAnswer()


def rank_passes(
    project_rule: ProjectRecordRule,
    pass_choices: list[Any],
    passes_with_makers: list[PassCandidate],
) -> list[PassAnswer]:
    """Every pass of a page in the working-pass order (`source.pass.working`): the first is the
    working pass (see :func:`resolve_working_pass` for the order and why), the rest follow by the
    same tiers, each newest first. A pass the ladder passes over -- an untouched unconverted result
    beside real passes, an outside edit waiting to be chosen -- comes last, not out: it can still be
    the pass the image draws when nothing above it has shapes (#5467). Only the head's basis is
    the working basis; the others' say which tier placed them."""
    if not passes_with_makers:
        return []

    def newest_first(rows: list[PassCandidate]) -> list[PassCandidate]:
        return sorted(rows, key=lambda row: (row.created_at, row.pass_id), reverse=True)

    ranked: list[PassAnswer] = []
    live = [row for row in pass_choices if getattr(row, "superseded_at", None) is None]
    live.sort(key=lambda row: (row.chosen_at, row.id), reverse=True)
    by_id = {row.pass_id: row for row in passes_with_makers}
    for choice in live:
        if choice.pass_id in by_id:
            ranked.append(PassAnswer(pass_id=choice.pass_id, basis=PassBasis.chosen))
            break

    # An unconverted result counts only when a person corrected it, or when the page has no pass at
    # all (#5467: this rule lived in the segments route alone, so the Preview and the text could name
    # different passes for the same page).
    eligible = passes_with_makers
    if any(not row.unconverted for row in eligible):
        eligible = [row for row in eligible if not row.unconverted or row.touched_by_a_person]

    # A pass that waits to be chosen ranks only when there is nothing else to show.
    eligible = [row for row in eligible if not row.waits_to_be_chosen] or eligible

    # An import has NO rank of its own (ruled 2026-10-04, #5443): it is just the first pass, ranked
    # by date with the rest. An "imported" tier here kept a geometry-free TEI draft the working pass
    # of 358 of 374 Mosquera pages, over every later run.
    machine = PassBasis.newest if project_rule is ProjectRecordRule.relaxed else PassBasis.newest_machine_unchosen
    touched = [row for row in eligible if row.touched_by_a_person]
    text_layer = [row for row in eligible if not row.touched_by_a_person and row.from_text_layer]
    rest = [row for row in eligible if not row.touched_by_a_person and not row.from_text_layer]
    # A doubtful machine read (#5654 item 2: longer than a page holds, or another script's letters) ranks
    # after every sound one, newest first, so a newer noisy pass never takes a page from a reader's pass.
    sound, doubtful = [row for row in rest if not row.doubtful], [row for row in rest if row.doubtful]
    # A pass of words never takes the page from a pass of read lines (#5648): words come after the sound lines.
    words = [row for row in sound if row.words_beside_read_lines]
    sound = [row for row in sound if not row.words_beside_read_lines]
    eligible_ids = {row.pass_id for row in eligible}
    passed_over = [row for row in passes_with_makers if row.pass_id not in eligible_ids]
    chosen_id = ranked[0].pass_id if ranked else None
    for rows, basis in (
        (touched, PassBasis.human_touched), (text_layer, PassBasis.text_layer), (sound, machine),
        (words, machine), (doubtful, machine), (passed_over, machine),
    ):
        ranked += [PassAnswer(pass_id=row.pass_id, basis=basis) for row in newest_first(rows) if row.pass_id != chosen_id]
    return ranked


def resolve_drawn_pass(ranked: list[PassAnswer], passes_with_shapes: set[str]) -> str | None:
    """The pass the image draws (`ui.preview.draws-a-pass-with-shapes`, #5443, #5467): the working
    pass when it has shapes, else the next pass in the SAME ranking (:func:`rank_passes`) that has
    them; None when no pass has any. A pass "has shapes" when one of its segments has a place on the
    image -- not `shape: unstated` (a file that gave no place, kept on a whole-page box only because
    a segment must sit somewhere) and not an empty box. The working pass stays the page's text
    either way; this only says whose boxes are drawn, so the app keeps no ranking of its own."""
    return next((answer.pass_id for answer in ranked if answer.pass_id in passes_with_shapes), None)


def project_record_rule(db: Any) -> ProjectRecordRule:
    """This project's rule for what the record is: the saved recipe's `defaults.record_rule` (`strict` or `relaxed`),
    else strict. ONE call, so every caller follows (`source.project.record-rule`).

    A NEW PROJECT IS STRICT (`source.reading.chosen-follows-project-rule`): the cautious answer is the safe default
    for an edition. Anything that is not exactly `relaxed` (no recipe, no value, a word nobody knows, a project folder
    that cannot be read) is strict: a failure to read the rule never loosens it.
    """
    try:
        from pathlib import Path

        from fichero_server.recipes.project import saved_record_rule

        value = saved_record_rule(Path(db.path).parent)
    except Exception:  # noqa: BLE001 -- unreadable means the cautious rule
        return ProjectRecordRule.strict
    return ProjectRecordRule.relaxed if value == ProjectRecordRule.relaxed.value else ProjectRecordRule.strict


# ---------------------------------------------------------------------------
# A stretch of a reading (`source.reading.stretch-names-its-reading`)
# ---------------------------------------------------------------------------


class PlacedStretch(BaseModel):
    """Where a stretch of text sits after the reading beneath it changed."""

    representation_id: str | None = None
    char_start: int | None = None
    char_end: int | None = None
    placed: bool = False
    #: Why it could not be placed, in words a person can act on. None when it
    #: was placed.
    reason: str | None = None


def replace_stretch(
    *,
    old_text: str,
    char_start: int,
    char_end: int,
    new_text: str,
    new_representation_id: str,
) -> PlacedStretch:
    """Carry a stretch over to a new reading of the same line, or report it
    unplaced.

    NEVER RE-MEASURED BY POSITION ALONE, and this is the whole behaviour. A
    mark on characters 12 to 18 of one transcription lands on entirely
    different words in a transcription that expanded three abbreviations
    earlier in the line; keeping the offsets would silently move somebody's
    annotation onto text they never read. So the CHARACTERS are matched, and
    only when they occur EXACTLY ONCE: twice is ambiguous, and choosing the
    first would be a guess dressed as an answer.

    An unplaced pointer is REPORTED, not dropped and not repaired. Somebody has
    to look at it, and the only honest thing the engine can do is say so.
    """
    if not 0 <= char_start < char_end <= len(old_text):
        return PlacedStretch(
            reason=(
                f"the stretch {char_start}..{char_end} is not inside the old reading "
                f"(length {len(old_text)})"
            )
        )
    needle = old_text[char_start:char_end]
    occurrences = new_text.count(needle)
    if occurrences == 0:
        return PlacedStretch(reason=f"{needle!r} does not appear in the new reading")
    if occurrences > 1:
        return PlacedStretch(
            reason=f"{needle!r} appears {occurrences} times in the new reading; ambiguous"
        )
    found = new_text.index(needle)
    return PlacedStretch(
        representation_id=new_representation_id,
        char_start=found,
        char_end=found + len(needle),
        placed=True,
    )
