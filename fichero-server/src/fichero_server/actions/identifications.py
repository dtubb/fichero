"""The audited actions behind marks and identifications (`api/routes/document/sign_marks.py` is the read surface; #5329)."""

from __future__ import annotations

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.core.timeutil import utc_now
from fichero_server.actions.provenance_kind import provenance_kind_from_ctx
from fichero_server.actions.registry import ActionContext, ChangeSpec, action
from fichero_server.db import Database
from fichero_server.models import Segment
from fichero_server.models.identifications import (
    IDENTIFICATION_VALUES,
    AnnotationCampaign,
    CountingRule,
    Identification,
    Mark,
)
from fichero_server.models.knowledge import ProvenanceKind
from fichero_server.models.signs import DeclaredSign, SignList
from fichero_server.models.segments import assert_not_provisional


class MarkRecordParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    segment_id: str


@action("mark.record", MarkRecordParams, domains=["sign"], undoable=False)
def _action_mark_record(db: Database, params: MarkRecordParams, ctx: ActionContext):
    """Record a segment as a mark, with no identification (`decipher.mark.before-sign`)."""
    assert_not_provisional(params.segment_id, what="segment_id")
    if db.get(Segment, params.segment_id) is None:
        raise HTTPException(status_code=404, detail=f"Segment not found: {params.segment_id}")
    if db.query_fields(Mark, ["id"], segment_id=params.segment_id):
        raise HTTPException(status_code=409, detail=f"Segment {params.segment_id} is already a mark")
    mark = Mark(segment_id=params.segment_id, provenance_kind=provenance_kind_from_ctx(ctx),
                created_by=ctx.actor or None)
    db.save(mark)
    spec = ChangeSpec(domains=["sign"], target_ids=[mark.id], before=None,
                      after={"mark_id": mark.id}, emit_type="mark.recorded")
    return {"mark_id": mark.id}, spec


class MarkIdentifyParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mark_id: str
    value: str = "sign"
    sign_id: str | None = None
    list_id: str | None = None
    list_number: str | None = None
    certainty: float | None = Field(default=None, ge=0, le=1)
    #: Capped: it goes into the audit chain, which nothing can purge.
    note: str | None = Field(default=None, max_length=500)


def _refuse(detail: str):
    raise HTTPException(status_code=422, detail=detail)


def _identification_from(db: Database, params: MarkIdentifyParams, ctx: ActionContext, campaign_id: str | None = None):
    """Check and save one identification; it never replaces another."""
    if db.get(Mark, params.mark_id) is None:
        raise HTTPException(status_code=404, detail=f"Mark not found: {params.mark_id}")
    if params.value not in IDENTIFICATION_VALUES:
        _refuse(f"value is one of {', '.join(IDENTIFICATION_VALUES)}, not {params.value!r}")
    names_sign = params.sign_id is not None or params.list_id is not None or params.list_number is not None
    if params.value != "sign":
        if names_sign:
            _refuse(f"{params.value!r} names no sign")
    elif params.sign_id is not None:
        if db.get(DeclaredSign, params.sign_id) is None:
            raise HTTPException(status_code=404, detail=f"Sign not found: {params.sign_id}")
    elif params.list_id is not None and params.list_number is not None:
        lst = db.get(SignList, params.list_id)
        if lst is None:
            raise HTTPException(status_code=404, detail=f"Sign list not found: {params.list_id}")
        if params.list_number not in {e["number"] for e in lst.entries}:
            _refuse(f"{lst.name!r} has no number {params.list_number!r}")
    else:
        _refuse("a sign identification names a sign_id, or a list_id with its list_number")
    kind = provenance_kind_from_ctx(ctx)
    ident = Identification(
        mark_id=params.mark_id, value=params.value, sign_id=params.sign_id, list_id=params.list_id,
        list_number=params.list_number, certainty=params.certainty, note=params.note,
        maker=ctx.actor or None, maker_kind="person" if kind == ProvenanceKind.human else "model",
        campaign_id=campaign_id,
    )
    db.save(ident)
    spec = ChangeSpec(domains=["sign"], target_ids=[ident.id], before=None,
                      after={"identification_id": ident.id, "mark_id": ident.mark_id, "value": ident.value},
                      emit_type="mark.identified")
    return {"identification_id": ident.id}, spec


@action("mark.identify", MarkIdentifyParams, domains=["sign"], undoable=False)
def _action_mark_identify(db: Database, params: MarkIdentifyParams, ctx: ActionContext):
    """Add an identification to a mark; it never replaces another (`decipher.ident.is-a-judgement`)."""
    return _identification_from(db, params, ctx)


class IdentificationIdParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    identification_id: str


@action("mark.identification.accept", IdentificationIdParams, domains=["sign"], undoable=False)
def _action_identification_accept(db: Database, params: IdentificationIdParams, ctx: ActionContext):
    """A person accepts a model's proposal, so it counts (`decipher.ident.counting-rule`)."""
    if provenance_kind_from_ctx(ctx) != ProvenanceKind.human:
        raise HTTPException(status_code=403, detail="only a person accepts a machine proposal")
    ident = db.get(Identification, params.identification_id)
    if ident is None:
        raise HTTPException(status_code=404, detail=f"Identification not found: {params.identification_id}")
    ident.accepted_by = ctx.actor
    db.save(ident)
    spec = ChangeSpec(domains=["sign"], target_ids=[ident.id], before=None,
                      after={"identification_id": ident.id, "accepted_by": ctx.actor},
                      emit_type="mark.identification.accepted")
    return {"identification_id": ident.id}, spec


class MarkRuleParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: str
    maker: str | None = None


@action("mark.rule.set", MarkRuleParams, domains=["sign"], undoable=False)
def _action_mark_rule_set(db: Database, params: MarkRuleParams, ctx: ActionContext):
    """Set which identification counts for a mark (`decipher.ident.counting-rule`)."""
    if params.mode not in ("latest", "maker"):
        _refuse(f"mode is latest or maker, not {params.mode!r}")
    if params.mode == "maker" and not params.maker:
        _refuse("the maker rule names its maker")
    before = db.get(CountingRule, "project")
    rule = CountingRule(mode=params.mode, maker=params.maker if params.mode == "maker" else None)
    db.save(rule)
    spec = ChangeSpec(domains=["sign"], target_ids=[rule.id],
                      before=before.model_dump() if before else None,
                      after=rule.model_dump(), emit_type="mark.rule.set")
    return {"mode": rule.mode, "maker": rule.maker}, spec


class CampaignCreateParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    guideline: str = Field(min_length=1, max_length=200)
    blind: bool = False
    assignments: dict[str, list[str]]


def _campaign(db: Database, campaign_id: str) -> AnnotationCampaign:
    campaign = db.get(AnnotationCampaign, campaign_id)
    if campaign is None:
        raise HTTPException(status_code=404, detail=f"Campaign not found: {campaign_id}")
    return campaign


def _lead_only(campaign: AnnotationCampaign, ctx: ActionContext) -> None:
    if provenance_kind_from_ctx(ctx) != ProvenanceKind.human or ctx.actor != campaign.created_by:
        raise HTTPException(status_code=403, detail="only the campaign's lead does this")


@action("campaign.annotation.create", CampaignCreateParams, domains=["sign"], undoable=False)
def _action_campaign_create(db: Database, params: CampaignCreateParams, ctx: ActionContext):
    """Assign pages to annotators under a guideline version (`decipher.campaign.blind`)."""
    if provenance_kind_from_ctx(ctx) != ProvenanceKind.human:
        raise HTTPException(status_code=403, detail="a person leads a campaign")
    if not params.assignments:
        _refuse("a campaign assigns pages to at least one annotator")
    from fichero_server.models import Document

    for pages in params.assignments.values():
        for page in pages:
            if db.get(Document, page) is None:
                raise HTTPException(status_code=404, detail=f"Page not found: {page}")
    campaign = AnnotationCampaign(name=params.name, guideline=params.guideline, blind=params.blind,
                                  assignments=params.assignments, created_by=ctx.actor or None)
    db.save(campaign)
    spec = ChangeSpec(domains=["sign"], target_ids=[campaign.id], before=None,
                      after=campaign.model_dump(mode="json"), emit_type="campaign.annotation.created")
    return {"campaign_id": campaign.id}, spec


class CampaignIdParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    campaign_id: str


@action("campaign.annotation.finish", CampaignIdParams, domains=["sign"], undoable=False)
def _action_campaign_finish(db: Database, params: CampaignIdParams, ctx: ActionContext):
    """An annotator says their pages are done."""
    campaign = _campaign(db, params.campaign_id)
    if ctx.actor not in campaign.assignments:
        raise HTTPException(status_code=403, detail="only an assigned annotator finishes their pages")
    if ctx.actor not in campaign.finished:
        campaign.finished = [*campaign.finished, ctx.actor]
        db.save(campaign)
    spec = ChangeSpec(domains=["sign"], target_ids=[campaign.id], before=None,
                      after={"finished": campaign.finished}, emit_type="campaign.annotation.finished")
    return {"finished": campaign.finished}, spec


@action("campaign.annotation.close", CampaignIdParams, domains=["sign"], undoable=False)
def _action_campaign_close(db: Database, params: CampaignIdParams, ctx: ActionContext):
    """The lead closes the campaign; a blind one then shows every identification."""
    campaign = _campaign(db, params.campaign_id)
    _lead_only(campaign, ctx)
    if campaign.closed_at is None:
        campaign.closed_at = utc_now()
        db.save(campaign)
    spec = ChangeSpec(domains=["sign"], target_ids=[campaign.id], before=None,
                      after={"closed": True}, emit_type="campaign.annotation.closed")
    return {"closed": True}, spec


class AdjudicateParams(MarkIdentifyParams):
    campaign_id: str


@action("campaign.annotation.adjudicate", AdjudicateParams, domains=["sign"], undoable=False)
def _action_campaign_adjudicate(db: Database, params: AdjudicateParams, ctx: ActionContext):
    """The lead settles rival identifications: the decision is one more identification, made by the lead."""
    _lead_only(_campaign(db, params.campaign_id), ctx)
    return _identification_from(db, params, ctx, campaign_id=params.campaign_id)
