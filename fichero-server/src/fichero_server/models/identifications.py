"""Marks and the identifications made of them (#5329; `undeciphered-scripts.md`, "Marks and identifications").

A **mark** is a shape on a page: a segment, recorded before anyone says what sign it is.
An **identification** is a claim about a mark, with its maker, certainty, sign list and note.
Identifications are only ever added, so one never overwrites another.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from fichero_server.core.timeutil import utc_now
from fichero_server.models.knowledge import ProvenanceKind


def _new_id() -> str:
    return uuid.uuid4().hex


class Mark(BaseModel):
    id: str = Field(default_factory=_new_id)
    #: The segment whose box is the mark's shape. One live mark per segment.
    segment_id: str
    provenance_kind: ProvenanceKind = ProvenanceKind.unknown
    created_by: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


#: What an identification says about a mark. `sign` names a sign; the rest are values in their own right.
IDENTIFICATION_VALUES = ("sign", "unclear", "damaged", "not-a-sign")


class Identification(BaseModel):
    """One claim about a mark. Added, never edited."""

    id: str = Field(default_factory=_new_id)
    mark_id: str
    value: str = "sign"
    #: A declared sign, or a number in an imported list; both None unless `value` is `sign`.
    sign_id: str | None = None
    list_id: str | None = None
    list_number: str | None = None
    certainty: float | None = None
    note: str | None = None
    #: Set by the engine from how the write arrived: a person, or a model (a workflow or an agent).
    maker: str | None = None
    maker_kind: str = "person"
    #: The person who accepted a model's proposal; a person's own identification needs none.
    accepted_by: str | None = None
    #: Set on a lead's adjudication: the campaign whose rival identifications it settles.
    campaign_id: str | None = None
    created_at: datetime = Field(default_factory=utc_now)


class CountingRule(BaseModel):
    """The project's rule for which identification of a mark counts (one record, id `project`)."""

    id: str = "project"
    #: `latest`: the newest counting identification; `maker`: the newest one by `maker`.
    mode: str = "latest"
    maker: str | None = None


def counts(ident: Identification) -> bool:
    """A person's identification counts; a model's only once a person has accepted it."""
    return ident.maker_kind == "person" or ident.accepted_by is not None


def counting_identification(idents: list[Identification], rule: CountingRule) -> Identification | None:
    """The one identification of a mark that the rule counts, or None."""
    live = sorted((i for i in idents if counts(i)), key=lambda i: i.created_at)
    if rule.mode == "maker":
        live = [i for i in live if i.maker == rule.maker]
    return live[-1] if live else None


class AnnotationCampaign(BaseModel):
    """Pages assigned to annotators under a versioned guideline (`decipher.campaign.*`).

    The lead is the creator. Not `models.campaigns.Campaign`, which is a campaign of writing.
    """

    id: str = Field(default_factory=_new_id)
    name: str
    guideline: str
    blind: bool = False
    #: annotator -> the documents (pages) they identify.
    assignments: dict[str, list[str]] = Field(default_factory=dict)
    finished: list[str] = Field(default_factory=list)
    closed_at: datetime | None = None
    created_by: str | None = None
    created_at: datetime = Field(default_factory=utc_now)
