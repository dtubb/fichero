"""Source-model slice 10 (#4931) — one typed link record, and one vocabulary.

Spec: ``segments-and-geometry.md`` (``source.link.typed``), which holds the former build note's "Slice 10 → One typed-link
record".

WHAT THIS IS FOR. Four records already hold "this thing relates to that thing":
``NoteLink`` (notes), ``SpatialConnection`` and ``CanvasItem`` of kind link (the
canvas), and ``PredictionLink`` (a value inside a prediction's metadata). Each
carries its own word list. **This slice makes the ONE record and puts SEGMENTS on
it; it does not move the other four** -- each convergence is its own later slice
with its own tests and owner.

THE VOCABULARY IS SEEDED FROM EVERY SET THAT ALREADY HOLDS THE IDEA, with the
overlap collapsed to one key each (ruled 2026-09-26). Not a second list beside
the existing ones: a record built to remove four vocabularies must not ship a
fifth that disagrees with the one two records already share. Two consequences
that are easy to get wrong and are therefore pinned by tests:

* the four words that exist in both take ``ClaimRelationType``'s spelling --
  where a plan and stored data disagree about a spelling, **the stored data
  wins**, because changing stored data means a migration and changing a plan
  means editing a line;
* ``derives_from``, never ``derived_from``. Two keys one letter apart are worse
  than two unrelated keys: a query for one silently misses the other and looks
  like an answer.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Literal

from pydantic import BaseModel, Field

from fichero_server.core.timeutil import utc_now
from fichero_server.models.knowledge import ClaimRelationType, ProvenanceKind


def _new_id() -> str:
    return uuid.uuid4().hex


class LinkEndKind(str, Enum):
    """What a link's end IS. `segment` is the only one this slice writes; the
    others are listed because the record is the one record and a reader needs to
    know what it will eventually hold."""

    segment = "segment"
    note = "note"
    document = "document"
    claim = "claim"
    canvas_item = "canvas_item"
    #: A knowledge-graph entity (#5123/#5122 maps D): a place segment `names` its place entity.
    entity = "entity"
    #: A URI outside this library -- a gazetteer's place (`same_as`), in its canonical form.
    uri = "uri"


#: The words the KG already stores, reused rather than re-spelled. Read from the
#: enum at import so the two can never drift: adding a relation to
#: `ClaimRelationType` adds it here, which is the point of sharing one ontology.
KG_LINK_TYPES: tuple[str, ...] = tuple(value.value for value in ClaimRelationType)

#: The manuscript-facing relations the KG has no equivalent for. These are the
#: reason this vocabulary is larger than the KG's and not merely a copy: a gloss
#: is not a citation, and a catchword continuing onto the next page is neither.
#:
#: `inverse_label` matters because a link is reachable from both ends and the
#: sentence reads differently from each: A *glosses* B, B *is glossed by* A.
SOURCE_LINK_TYPES: tuple[tuple[str, str, str], ...] = (
    ("glosses", "Glosses", "Is glossed by"),
    ("comments_on", "Comments on", "Is commented on by"),
    ("answers", "Answers", "Is answered by"),
    ("quotes", "Quotes", "Is quoted by"),
    ("expands", "Expands", "Is expanded by"),
    ("reorders", "Reorders", "Is reordered by"),
    ("marks", "Marks", "Is marked by"),
    ("captions", "Captions", "Is captioned by"),
    ("labels", "Labels", "Is labelled by"),
    ("continues", "Continues", "Is continued by"),
    ("translates", "Translates", "Is translated by"),
    ("same_as", "Same as", "Same as"),
    # A person's "this entity is NOT that gazetteer place" (maps D4, `source.geo.gazetteer-candidates`):
    # owl:differentFrom, so a rejected candidate is remembered, with its maker, and not offered again.
    ("different_from", "Different from", "Different from"),
    ("names", "Names", "Is named by"),
    ("interprets", "Interprets", "Is interpreted by"),
    # A ground control point controls the mask it georeferences (#5122): a sheet with two maps has
    # two masks, each with its own GCPs, tied by this link rather than by being drawn inside it.
    ("controls", "Controls", "Is controlled by"),
)

#: The eight relations the archive's board adds (`canvas-organize.link.archival-types`, #4639). Replies,
#: duplicates, translations and "came after" are not here: they are `answers`, `duplicate_of`, `translates`
#: and `follows` already. `joins` reads the same from both ends.
ARCHIVAL_LINK_TYPES: tuple[tuple[str, str, str], ...] = (
    ("joins", "Joins", "Joins"),
    ("verso_of", "Is the verso of", "Is the recto of"),
    ("encloses", "Encloses", "Is enclosed in"),
    ("copy_of", "Is a copy of", "Has the copy"),
    ("draft_of", "Is a draft of", "Has the draft"),
    ("stacked_on", "Lay on", "Lay under"),
    ("belongs_in", "Belongs in", "Has misfiled"),
    ("member_of", "Is a member of", "Has the member"),
)

#: What each archival type may join, by what the end IS: `page`, `file`, `group`, `folder` (a document of
#: that `DocType`) or `set` (a canvas item of kind set). `(from ends, to ends)`. A type absent here fits any
#: end, as before. Kept as data so the first open question's answer (a set, or a folder) is one line.
ARCHIVAL_END_RULES: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "joins": (frozenset({"page", "file"}), frozenset({"page", "file"})),
    "verso_of": (frozenset({"page", "file"}), frozenset({"page", "file"})),
    "stacked_on": (frozenset({"page", "file"}), frozenset({"page", "file"})),
    "encloses": (frozenset({"page", "file", "group"}), frozenset({"page", "file", "group"})),
    "copy_of": (frozenset({"page", "file", "group"}), frozenset({"page", "file", "group"})),
    "draft_of": (frozenset({"page", "file", "group"}), frozenset({"page", "file", "group"})),
    "belongs_in": (frozenset({"page", "file", "group"}), frozenset({"group", "folder", "set"})),
    "member_of": (frozenset({"page", "file", "group", "folder"}), frozenset({"set"})),
}

#: The words the four existing records use that the KG does NOT have. `follows`,
#: `refines`, `supports` and `contradicts` are deliberately absent: they are in
#: `ClaimRelationType` already, and listing them here would be the duplication
#: this seeding exists to avoid.
#:
#: `next_logical` is `PredictionLink`'s word for what `follows` means, and `free`
#: is `NoteLink`'s "no particular relation" default -- both kept so no stored row
#: loses its word when those records converge.
LEGACY_LINK_TYPES: tuple[tuple[str, str, str], ...] = (
    ("next_logical", "Next", "Previous"),
    ("free", "Related", "Related"),
)

#: Words a reader may type or a legacy row may hold that mean a key already in
#: the vocabulary. **A DISPLAY ALIAS, not a key** (ruled 2026-09-26): `references`
#: became `cites` because nothing in the engine or the app ever treated the two
#: differently as link types -- and because `references` already means two other
#: things here, the `references` table and the `Reference` model, so keeping it as
#: a third would put three unrelated ideas behind one word.
#:
#: A historian may well distinguish a work referred to in passing from one
#: formally cited. If that distinction is wanted, it is a DISPLAY distinction over
#: this one relation -- a second label, not a second key -- and nothing here
#: forecloses it.
LINK_TYPE_ALIASES: dict[str, str] = {
    "references": "cites",
    "derived_from": "derives_from",
}


def builtin_link_types() -> tuple[tuple[str, str, str], ...]:
    """Every key this library ships, from every set that already holds the idea.

    ONE list, assembled once, with the overlap collapsed: a key present in the
    KG's vocabulary is not repeated by the source or legacy lists. The KG's own
    labels are derived from its keys rather than restated, because the KG is where
    that word's meaning already lives.
    """
    seen: set[str] = set()
    rows: list[tuple[str, str, str]] = []
    for key in KG_LINK_TYPES:
        if key in seen:
            continue
        seen.add(key)
        label = key.replace("_", " ").capitalize()
        rows.append((key, label, f"Is {key.replace('_', ' ')} of"))
    for key, label, inverse in SOURCE_LINK_TYPES + ARCHIVAL_LINK_TYPES + LEGACY_LINK_TYPES:
        if key in seen:
            continue
        seen.add(key)
        rows.append((key, label, inverse))
    return tuple(rows)


class LinkEvidence(BaseModel):
    """Who or what says a link is so (`canvas-organize.link.evidence`): one row of a link's evidence.

    Stored inside the link's own row, so evidence cannot outlive or part from its link.
    """

    #: `person`, `recognizer` or `model`.
    source_kind: Literal["person", "recognizer", "model", "unknown"] = "person"
    #: The person, the recognizer's name, or the model.
    source: str = Field(default="", max_length=200)
    method_version: str | None = Field(default=None, max_length=100)
    score: float | None = Field(default=None, ge=0, le=1)
    #: A SHORT reason, never source text: it lands in the audit chain.
    reason: str | None = Field(default=None, max_length=500)
    #: Where on each end the evidence points (a torn edge, a hole, a line of text).
    from_segment_id: str | None = Field(default=None, max_length=64)
    to_segment_id: str | None = Field(default=None, max_length=64)


class LibraryLinkType(BaseModel):
    """One link type this library allows. Table ``librarylinktypes``.

    The same shape as ``LibraryReadingKind``: seeded idempotently on open,
    additive only, never deleted -- a link stored under a type later withdrawn
    must still read back.
    """

    model_config = {"from_attributes": True}

    id: str = Field(default_factory=_new_id)
    key: str
    label: str
    #: How the relation reads from the OTHER end. A link is reachable from both
    #: ends, and "A glosses B" read backwards is "B is glossed by A", not
    #: "B glosses A".
    inverse_label: str
    builtin: bool = False
    created_at: datetime = Field(default_factory=utc_now)


class TypedLink(BaseModel):
    """One typed relation between two things. Table ``typedlinks``."""

    id: str = Field(default_factory=_new_id)
    from_kind: str = LinkEndKind.segment.value
    from_id: str
    to_kind: str = LinkEndKind.segment.value
    to_id: str
    #: A key from this library's `librarylinktypes`.
    link_type: str
    #: False for a symmetric relation (`same_as`), where "from" and "to" carry no
    #: meaning and a reader must not be shown a direction that says nothing.
    directed: bool = True
    #: Engine-set from `ctx` (#4868/#4869).
    provenance_kind: ProvenanceKind
    created_by: str | None = None
    certainty: float | None = None
    #: A SHORT reason, never source text: this lands in the tamper-evident audit
    #: chain, which nothing can purge.
    note: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
    #: Who or what says so; a link made by hand has one row naming its person.
    evidence: list[LinkEvidence] = Field(default_factory=list)
    #: Soft delete, so a withdrawn link is still auditable.
    deleted_at: datetime | None = None


# ---------------------------------------------------------------------------
# Typed refusals
# ---------------------------------------------------------------------------


class UnknownLinkType(ValueError):
    """Raised when a write names a link type this library does not have.

    Resolves an alias in the message when the caller sent one, because
    "`references` is not a link type" is unhelpful when the answer is "it is
    called `cites` here".
    """

    def __init__(self, link_type: str, allowed: list[str]) -> None:
        self.link_type = link_type
        self.allowed = allowed
        alias = LINK_TYPE_ALIASES.get(link_type)
        hint = f"; {link_type!r} is a display alias for {alias!r}" if alias else ""
        super().__init__(
            f"unknown link type {link_type!r}{hint}. This library allows: "
            + ", ".join(sorted(allowed))
        )


class LinkNeedsTwoEnds(ValueError):
    """Raised when a link points at itself.

    A segment related to itself is either a mistake or a statement about the
    record rather than the source; either way it is not a link, and storing one
    would make "everything related to this" include the thing itself forever.
    """

    def __init__(self, end_id: str) -> None:
        self.end_id = end_id
        super().__init__(f"a link needs two different ends; both are {end_id}")


def resolve_link_type(link_type: str) -> str:
    """The key a caller's word means, resolving a display alias.

    One place, so the alias cannot be honoured by some writers and refused by
    others -- which is how an alias becomes a second key.
    """
    return LINK_TYPE_ALIASES.get(link_type, link_type)
