"""The shape of a statement (#7937) and its versions (#7972): evidence spans, roles, modality, polarity, the amount.

`KnowledgeClaim` inherits `StatementShape`; the types and `StatementRevision` live here so `knowledge.py` stays small.
"""

from datetime import datetime
from enum import Enum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from fichero_server.core.timeutil import utc_now


def _new_id() -> str:
    return uuid4().hex


class Modality(str, Enum):
    """How a statement stands to the source (#7937): one value, never mixed into `epistemic_status`."""

    stated = "stated"
    reported = "reported"
    hearsay = "hearsay"
    conditional = "conditional"
    intended = "intended"
    obliged = "obliged"


class Polarity(str, Enum):
    """`denied` is what the source says did not happen; it is not a rejection of the statement."""

    affirmed = "affirmed"
    denied = "denied"


class DateCalendar(str, Enum):
    gregorian = "gregorian"
    julian = "julian"
    hijri = "hijri"
    french_republican = "french_republican"
    regnal = "regnal"
    feast = "feast"
    other = "other"
    unknown = "unknown"


class ReviewVerdict(str, Enum):
    keep = "keep"
    fix = "fix"
    reject = "reject"
    none = "none"


#: The general roles a project's open list starts from (#7937). A role the list lacks is kept in `role_as_written`.
SEED_EVENT_ROLES: tuple[str, ...] = (
    "agent", "object", "recipient", "from", "beneficiary", "before", "witness", "appraiser", "instrument", "place",
)


class EvidenceSpan(BaseModel):
    """The words of the page one part of a statement rests on; the reading is held beside it, never in its place."""

    part: str = Field(description="subject, verb, object, a role key, date, speaker, status, polarity or amount")
    reading_id: str = Field(description="id of the stored text the offsets are in")
    reading_level: str = Field(description="level of that text (e.g. page, line, transcription)")
    char_start: int = Field(ge=0)
    char_end: int = Field(ge=0)
    text: str = Field(description="the slice itself, never edited after it is read")
    matched_by: Literal["exact", "tolerance"] = "exact"
    derived_by: str | None = Field(default=None, description="the rule, model or person that made the reading")

    @model_validator(mode="after")
    def _offsets_ordered(self) -> "EvidenceSpan":
        if self.char_end < self.char_start:
            raise ValueError("a span ends before it starts")
        return self


class AmountPart(BaseModel):
    number: float
    unit_id: str


class Amount(BaseModel):
    """What a source pays or counts: parts of one unit system, the words as written, and the total in the smallest unit."""

    parts: list[AmountPart] = Field(default_factory=list)
    as_written: str = ""
    total_smallest_unit: float | None = None


class SourceOffsets(BaseModel):
    """Where in its source a thing was read: the character offsets (an attribution step names its words this way)."""

    source_char_start: int | None = Field(default=None, ge=0)
    source_char_end: int | None = Field(default=None, ge=0)


class StatementShape(BaseModel):
    """The fields a statement carries beside its triple."""

    # --- the statement's shape (#7937): evidence and reading, roles in an event, modality, denial, the date as written ---
    event_id: str | None = Field(
        default=None, description="Joins the statements of one act with more than two participants; None for a plain triple.")
    role: str | None = Field(default=None, description="The project's role key (SEED_EVENT_ROLES, an open list).")
    role_as_written: str | None = Field(
        default=None, description="The role in the source's words; kept alone, with no `role`, when the list lacks it.")
    listed_as_property: bool = Field(
        default=False, description="A person a source lists among goods: never the thing of a transaction or summed with goods.")
    modality: Modality = Modality.stated
    polarity: Polarity = Polarity.affirmed
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    date_as_written: str | None = None
    calendar: DateCalendar | None = None
    status_as_written: list[EvidenceSpan] = Field(default_factory=list)
    amount: Amount | None = None
    proposed_by: str | None = None
    reviewed_by: str | None = None
    review_verdict: ReviewVerdict | None = None
    review_reason: str | None = None
    evidence_changed: bool = Field(
        default=False,
        description="A span's reading was replaced and the words were not found again: the statement waits for a person (#7972).",
    )

    @model_validator(mode="after")
    def _a_person_listed_as_property_has_a_role(self) -> "StatementShape":
        """The flag is on a role, so there must be one; the chain and the sums read it (`statement_shape.goods_only`)."""
        if self.listed_as_property and not (self.role or self.role_as_written):
            raise ValueError("listed_as_property is a flag on a role: the statement has none")
        return self


class StatementRevision(BaseModel):
    """One change to a statement: the whole earlier shape, who or what changed it, the verdict and the reason (#7972)."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(default_factory=_new_id)
    claim_id: str
    revision_of: str | None = Field(default=None, description="the revision of this statement before this one")
    kind: Literal["extraction", "review", "edit", "merge", "re-extraction", "revert", "reanchor"] = "edit"
    before: dict = Field(description="the statement as it was before the change, whole")
    changed_by: str | None = Field(default=None, description="the person, or the model; none when nobody recorded it")
    changed_by_kind: Literal["model", "person", "process"] | None = None
    model: str | None = None
    prompt_version: str | None = None
    verdict: str | None = None
    reason_code: str | None = None
    reason_text: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
