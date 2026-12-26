"""Entity-match review queue routes (#899 Phase D / #377).

When ``upsert_entity`` lands in the 0.75-0.92 cosine band, it queues
an ``EntityMatchCandidate`` for human review. The reviewer accepts
(merge survivor + candidate) or rejects (labelled negative — fed to
splink/PyKEEN as training data).

Endpoints:
- GET    /api/kg/review/pairs           — list pending pairs
- POST   /api/kg/review/pairs/{id}/accept  — merge candidate into survivor
- POST   /api/kg/review/pairs/{id}/reject  — keep distinct (labelled neg)
- GET    /api/kg/review/labels          — accumulated decisions (for training)
- POST   /api/kg/review/propose         — a model proposes merges, as one job (#8576)
"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from fichero_server.core.timeutil import utc_now

from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.api.auth import request_actor
from fichero_server.api.main import whole_library_reader_only, get_library_database, get_library_database_for_write
from fichero_server.db import Database
from fichero_server.models.knowledge import (
    EntityMatchCandidate,
    KnowledgeEntity,
    PendingMatchMethod,
    PendingMatchState,
)
from fichero_server.models import ReviewListResponse, KGGraphListResponse
from fichero_server.core.off_loop import off_loop

logger = logging.getLogger(__name__)
router = APIRouter(dependencies=[Depends(whole_library_reader_only)], prefix="/kg/review")


# Auto-retrain trigger — every N new labelled decisions kicks off a
# background PyKEEN retrain so predictions stay current as users
# curates. Set to 10 by default; tunable per library if needed.
RETRAIN_EVERY_N_LABELS = 10


#: The retrain as a job kind (#5359): a row in Activity, held by the pause, kept across a quit.
RETRAIN_KIND = "retrain-link-predictor"


def _maybe_trigger_retrain(db: Database) -> None:
    """If we've crossed the next RETRAIN_EVERY_N_LABELS multiple of
    labelled pairs, queue a PyKEEN training run.

    A queued job on the local model lane (#5359; it was a FastAPI background task nobody could see),
    so the accept/reject HTTP response doesn't block on a 30-second train, and a run of decisions
    while one waits is the same job. A failure fails the job, with its reason.
    """
    try:
        decided = [
            c for c in db.query(EntityMatchCandidate)
            if c.state in (PendingMatchState.accepted, PendingMatchState.rejected)
        ]
        if decided and len(decided) % RETRAIN_EVERY_N_LABELS == 0:
            logger.info(
                "review queue: %d labels accumulated — triggering PyKEEN retrain",
                len(decided),
            )
            from fichero_server.execution import jobs

            register_job_kinds()
            jobs.enqueue(db, RETRAIN_KIND, "library")
    except Exception as exc:
        logger.warning("auto-retrain trigger failed: %s", exc)


def _run_retrain(db: Database, _subject: str = "library") -> None:
    """The job: retrain the PyKEEN link predictor. A failure raises, so its row says why."""
    from fichero_server.knowledge.pykeen_predictor import train_model

    stats = train_model(db)
    logger.info(
        "auto-retrain: %s — triples=%s, entities=%s, relations=%s",
        "trained" if stats.get("trained") else "skipped",
        stats.get("triples"),
        stats.get("entities"),
        stats.get("relations"),
    )


def register_job_kinds() -> None:
    from fichero_server.execution import jobs
    from fichero_server.knowledge import merge_proposals

    merge_proposals.register_job_kinds()  # `review.propose`'s job

    if RETRAIN_KIND not in jobs.KINDS:
        jobs.register_kind(RETRAIN_KIND, lambda db, subject: _run_retrain(db, subject), model=None,
                           name="Retrain the link predictor")


class ReviewEvidenceLine(BaseModel):
    """A line one side of a pair was read from (#8576)."""
    entity_id: str
    page: str | None
    excerpt: str


class ReviewPairResponse(BaseModel):
    """One pending pair waiting for a reviewer decision."""
    id: str
    survivor_entity_id: str
    candidate_entity_id: str
    survivor_name: str
    candidate_name: str
    survivor_type: str
    candidate_type: str
    score: float
    method: str
    reason: str | None
    evidence: list[ReviewEvidenceLine] = Field(default_factory=list, description="The lines each side was read from (method `model`).")
    created_at: datetime


class ReviewSummaryResponse(BaseModel):
    """Compact queue status for badge/UI polling."""
    pending_count: int
    has_pending: bool


@router.get(
    "/summary",
    response_model=ReviewSummaryResponse,
    summary="Review queue summary for badge counts",
)
async def review_summary(
    db: Database = Depends(get_library_database),
) -> ReviewSummaryResponse:
    pending_count = len(
        db.query(EntityMatchCandidate, state=PendingMatchState.pending)
    )
    return ReviewSummaryResponse(
        pending_count=pending_count,
        has_pending=pending_count > 0,
    )


@router.get(
    "/pairs",
    response_model=ReviewListResponse,
    summary="List pending entity-match pairs",
)
@off_loop
def list_pairs(
    limit: int = Query(default=50, ge=1, le=500),
    db: Database = Depends(get_library_database),
) -> ReviewListResponse:
    """Return up-to ``limit`` pending pairs, newest first."""
    pending = db.query(EntityMatchCandidate, state=PendingMatchState.pending)
    pending.sort(key=lambda c: c.created_at, reverse=True)
    pending = pending[:limit]

    out: list[ReviewPairResponse] = []
    for cand in pending:
        survivor = db.get(KnowledgeEntity, cand.survivor_entity_id)
        candidate = db.get(KnowledgeEntity, cand.candidate_entity_id)
        if survivor is None or candidate is None:
            # Stale row — entity was deleted out from under it. Skip
            # rather than 500. A cleanup task could prune these later.
            continue
        out.append(ReviewPairResponse(
            id=cand.id,
            survivor_entity_id=cand.survivor_entity_id,
            candidate_entity_id=cand.candidate_entity_id,
            survivor_name=survivor.canonical_name,
            candidate_name=candidate.canonical_name,
            survivor_type=survivor.entity_type.value if hasattr(survivor.entity_type, "value") else str(survivor.entity_type),
            candidate_type=candidate.entity_type.value if hasattr(candidate.entity_type, "value") else str(candidate.entity_type),
            score=cand.score,
            method=cand.method.value if hasattr(cand.method, "value") else str(cand.method),
            reason=cand.reason,
            evidence=cand.evidence,
            created_at=cand.created_at,
        ))
    return ReviewListResponse(items=out, count=len(out))


class GraphCandidateResponse(BaseModel):
    """One graph-context merge proposal — surfaced, not yet queued.

    Comes from co-occurrence neighbourhood overlap (#988): the two
    entities are never directly co-mentioned but share neighbours, so
    they may be the same entity under different surface forms. A human
    promotes a proposal into the review queue via POST /pairs.
    """
    entity_a_id: str
    entity_b_id: str
    name_a: str
    name_b: str
    shared_neighbours: int
    jaccard: float
    already_queued: bool


@router.get(
    "/graph-candidates",
    response_model=KGGraphListResponse,
    summary="Propose entity-merge candidates from co-occurrence overlap",
    description=(
        "Runs the graph-context heuristic (#988) over the full "
        "co-occurrence graph: entities that are never directly "
        "co-mentioned but share a high-Jaccard neighbourhood are "
        "likely the same entity under different surface forms. "
        "Read-only — proposals are not persisted; promote one into "
        "the review queue via POST /api/kg/review/pairs."
    ),
)
async def graph_candidates(
    threshold: float = Query(default=0.5, ge=0.0, le=1.0),
    min_shared: int = Query(default=2, ge=1),
    limit: int = Query(default=50, ge=1, le=500),
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    from fichero_server.knowledge.graph import (
        build_full_cooccurrence,
        graph_context_merge_candidates,
    )

    g = build_full_cooccurrence(db)
    candidates = graph_context_merge_candidates(
        g, threshold=threshold, min_shared=min_shared, top_k=limit,
    )
    if not candidates:
        return KGGraphListResponse(items=[], count=0)

    # Soft-deleted entities still appear as graph nodes — drop any
    # candidate touching one (it was already merged away).
    soft_deleted = {
        e.id for e in db.query(KnowledgeEntity) if e.merged_into_id
    }
    # An unordered-pair lookup so already-decided/pending pairs get
    # flagged regardless of which side is survivor vs candidate.
    queued = {
        frozenset((c.survivor_entity_id, c.candidate_entity_id))
        for c in db.query(EntityMatchCandidate)
    }

    out: list[GraphCandidateResponse] = []
    for cand in candidates:
        if cand.entity_a_id in soft_deleted or cand.entity_b_id in soft_deleted:
            continue
        out.append(GraphCandidateResponse(
            entity_a_id=cand.entity_a_id,
            entity_b_id=cand.entity_b_id,
            name_a=cand.name_a,
            name_b=cand.name_b,
            shared_neighbours=cand.shared_neighbours,
            jaccard=cand.jaccard,
            already_queued=frozenset(
                (cand.entity_a_id, cand.entity_b_id)
            ) in queued,
        ))
    return KGGraphListResponse(items=out, count=len(out))


class AcceptResponse(BaseModel):
    survivor_entity_id: str
    absorbed_entity_id: str
    claims_reassigned: int
    audit_id: str


class AcceptPairParams(BaseModel):
    pair_id: str


def accept_pair_impl(
    db: Database, pair_id: str, actor: str, audit_id: str
) -> tuple[AcceptResponse, dict]:
    """Merge candidate into survivor and close the review row. `audit_id` is the id of the
    calling action's row; returns the response and the merge's record for that row.

    Extracted verbatim from the former bare route body (#4831), with one
    real fix: the merge itself now goes through `merge_entities_impl` --
    the SAME proven algorithm `entity.merge` already uses (reassign claims,
    fold aliases) -- instead of a second,
    hand-rolled copy of that logic. This also means `review.accept`
    inherits a REAL actor on its record for free, where the old code
    hardcoded `created_by="human"` regardless of who or what decided the
    pair (#4843). `pair.decided_by` is `actor` for the same reason.
    """
    pair = db.get(EntityMatchCandidate, pair_id)
    if pair is None:
        raise HTTPException(status_code=404, detail=f"Pair not found: {pair_id}")
    if pair.state != PendingMatchState.pending:
        raise HTTPException(
            status_code=409,
            detail=f"Pair already {pair.state.value} — cannot re-decide",
        )

    survivor = db.get(KnowledgeEntity, pair.survivor_entity_id)
    candidate = db.get(KnowledgeEntity, pair.candidate_entity_id)
    if survivor is None or candidate is None:
        raise HTTPException(
            status_code=410,
            detail="One of the entities in this pair has been deleted",
        )

    from fichero_server.api.routes.kg.entity_curation import (
        EntityMergeRequest,
        merge_entities_impl,
    )

    record, _entity_ids, repointed_claim_ids = merge_entities_impl(
        db,
        EntityMergeRequest(
            absorbing_entity_id=survivor.id,
            absorbed_entity_ids=[candidate.id],
            # The old hand-rolled logic folded the CANDIDATE'S OWN NAME into
            # survivor.aliases too, not just its existing alias list --
            # `merge_entities_impl` only folds `ent.aliases` by itself, so
            # this replicates that one extra behavior explicitly rather than
            # silently dropping it by switching to the shared algorithm.
            merged_aliases=[candidate.canonical_name],
        ),
        actor,
    )

    # Vector cleanup — not part of merge_entities_impl, kept here as before.
    try:
        from fichero_server.knowledge import entity_vectors
        entity_vectors.remove(db=db, entity_id=candidate.id)
        survivor_reloaded = db.get(KnowledgeEntity, survivor.id)
        entity_vectors.index_entity(
            db=db,
            entity_id=survivor.id,
            entity_type=survivor_reloaded.entity_type,
            canonical_name=survivor_reloaded.canonical_name,
            description=survivor_reloaded.description,
        )
    except Exception as exc:
        logger.warning("accept_pair: vector cleanup failed: %s", exc)

    # Close the review row.
    pair.state = PendingMatchState.accepted
    pair.decided_at = utc_now()
    pair.decided_by = actor
    db.save(pair)

    return AcceptResponse(
        survivor_entity_id=survivor.id,
        absorbed_entity_id=candidate.id,
        claims_reassigned=len(repointed_claim_ids),
        audit_id=audit_id,
    ), record


def _invert_accept_pair(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Reverses the ENTITY merge via the same `entity.unmerge` action
    `entity.merge`'s own inverse already uses — the review pair itself is
    deliberately left `accepted` (not reopened to `pending`), the same
    documented scope limit as "undo-of-split does not re-merge": this
    action's audit trail is the merge, and unmerging it is the honest
    inverse of what actually changed the graph."""
    if not after:
        return None
    merge_audit_id = after.get("audit_id") or after.get("entity_merge_audit_id")
    if not merge_audit_id:
        return None
    return ("entity.unmerge", {"audit_id": merge_audit_id})


@action(
    "review.accept",
    AcceptPairParams,
    domains=["entity", "claim"],
    undoable=True,
    invert=_invert_accept_pair,
)
def _action_accept_pair(
    db: Database, params: AcceptPairParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    pair_before = db.get(EntityMatchCandidate, params.pair_id)
    pair_before_snapshot = (
        pair_before.model_dump(mode="json") if pair_before is not None else None
    )
    from uuid import uuid4

    audit_id = uuid4().hex
    result, record = accept_pair_impl(db, params.pair_id, ctx.actor, audit_id)
    spec = ChangeSpec(
        domains=["entity", "claim"],
        target_ids=[result.survivor_entity_id, result.absorbed_entity_id],
        before={"pair": pair_before_snapshot},
        after={
            "audit_id": audit_id,
            "record": record,
            "pair_id": params.pair_id,
        },
        audit_id=audit_id,
        emit_type="entity.merged",
        entity_ids=[result.survivor_entity_id, result.absorbed_entity_id],
    )
    return result.model_dump(mode="json"), spec


@router.post(
    "/pairs/{pair_id}/accept",
    response_model=AcceptResponse,
    summary="Merge candidate into survivor — accept the suggested match",
    description=(
        "Reassigns every claim that referenced the candidate to the "
        "survivor instead, folds candidate.canonical_name + aliases "
        "into survivor.aliases, soft-deletes the candidate via "
        "merged_into_id, drops the candidate's LanceDB vector, and "
        "refreshes the survivor's vector. Writes one action row "
        "for reversibility. (#899 Phase D / #377)"
    ),
)
async def accept_pair(
    pair_id: str,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> AcceptResponse:
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    result = registry.invoke(db, "review.accept", {"pair_id": pair_id}, ctx)
    response = AcceptResponse.model_validate(result.result)
    _maybe_trigger_retrain(db)
    return response


class RejectResponse(BaseModel):
    pair_id: str
    state: str
    labelled_negative_pair: tuple[str, str]


class RestorePairParams(BaseModel):
    """Params for `review.restore_pair` -- a full-row snapshot round-trip,
    the SAME idiom `claim.restore` uses for `claim.patch`'s undo."""

    snapshot: dict


@action("review.restore_pair", RestorePairParams, domains=["entity"], undoable=False)
def _action_restore_pair(
    db: Database, params: RestorePairParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    restored = EntityMatchCandidate.model_validate(params.snapshot)
    db.save(restored)
    spec = ChangeSpec(
        domains=["entity"], target_ids=[restored.id], after={"pair_id": restored.id}
    )
    return {"pair_id": restored.id}, spec


class RejectPairParams(BaseModel):
    pair_id: str


def reject_pair_impl(db: Database, pair_id: str, actor: str) -> RejectResponse:
    """Extracted verbatim from the former bare route body (#4831); `actor`
    (`ctx.actor`) replaces the old hardcoded `decided_by="human"` (#4843)."""
    pair = db.get(EntityMatchCandidate, pair_id)
    if pair is None:
        raise HTTPException(status_code=404, detail=f"Pair not found: {pair_id}")
    if pair.state != PendingMatchState.pending:
        raise HTTPException(
            status_code=409,
            detail=f"Pair already {pair.state.value} — cannot re-decide",
        )
    pair.state = PendingMatchState.rejected
    pair.decided_at = utc_now()
    pair.decided_by = actor
    db.save(pair)
    return RejectResponse(
        pair_id=pair.id,
        state=pair.state.value,
        labelled_negative_pair=(pair.survivor_entity_id, pair.candidate_entity_id),
    )


def _invert_reject_pair(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    if not before:
        return None
    return ("review.restore_pair", {"snapshot": before})


@action(
    "review.reject",
    RejectPairParams,
    domains=["entity"],
    undoable=True,
    invert=_invert_reject_pair,
)
def _action_reject_pair(
    db: Database, params: RejectPairParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    before = db.get(EntityMatchCandidate, params.pair_id)
    before_snapshot = before.model_dump(mode="json") if before is not None else None
    result = reject_pair_impl(db, params.pair_id, ctx.actor)
    after = db.get(EntityMatchCandidate, params.pair_id)
    spec = ChangeSpec(
        domains=["entity"],
        target_ids=[params.pair_id],
        before=before_snapshot,
        after=after.model_dump(mode="json") if after is not None else None,
    )
    return result.model_dump(mode="json"), spec


@router.post(
    "/pairs/{pair_id}/reject",
    response_model=RejectResponse,
    summary="Keep distinct — labels this pair as definitely-different",
    description=(
        "Records the reviewer's decision that survivor and candidate "
        "are NOT the same entity. The labelled negative feeds future "
        "splink / PyKEEN training (#899 Phase D)."
    ),
)
async def reject_pair(
    pair_id: str,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> RejectResponse:
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    result = registry.invoke(db, "review.reject", {"pair_id": pair_id}, ctx)
    _maybe_trigger_retrain(db)
    return RejectResponse.model_validate(result.result)


class LabelRow(BaseModel):
    """One accumulated decision — accepted (positive) or rejected (negative).

    Feeds splink probabilistic linkage and PyKEEN retraining: the
    union of accepted-merge pairs and rejected pairs is the training
    set for future automation.
    """
    pair_id: str
    survivor_entity_id: str
    candidate_entity_id: str
    label: str  # "match" (accepted) or "no_match" (rejected)
    score: float
    method: str
    decided_at: datetime
    decided_by: str | None


@router.get(
    "/labels",
    response_model=KGGraphListResponse,
    summary="Accumulated human-labelled pairs for splink / PyKEEN training",
)
async def list_labels(
    kind: Literal["pair", "name", "statement", "link", "all"] = "pair",
    limit: Annotated[int, Query(ge=1, le=50000)] = 5000,
    offset: Annotated[int, Query(ge=0)] = 0,
    priors: Annotated[bool, Query(description="Return the share of positive labels per kind, maker and category.")] = False,
    db: Database = Depends(get_library_database),
) -> KGGraphListResponse:
    if priors:
        from fichero_server.knowledge.decision_labels import decision_labels, maker_priors

        rows = maker_priors(decision_labels(db, None if kind in ("pair", "all") else kind))
        return KGGraphListResponse(items=rows, count=len(rows))
    if kind != "pair":
        from dataclasses import asdict

        from fichero_server.knowledge.decision_labels import decision_labels

        found = decision_labels(db, None if kind == "all" else kind)
        return KGGraphListResponse(items=[asdict(x) for x in found[offset : offset + limit]], count=len(found))
    rows = db.query(EntityMatchCandidate)
    out: list[LabelRow] = []
    for r in rows:
        if r.state == PendingMatchState.accepted:
            label = "match"
        elif r.state == PendingMatchState.rejected:
            label = "no_match"
        else:
            continue
        out.append(LabelRow(
            pair_id=r.id,
            survivor_entity_id=r.survivor_entity_id,
            candidate_entity_id=r.candidate_entity_id,
            label=label,
            score=r.score,
            method=r.method.value if hasattr(r.method, "value") else str(r.method),
            decided_at=r.decided_at or r.created_at,
            decided_by=r.decided_by,
        ))
    return KGGraphListResponse(items=out, count=len(out))


# Manual queueing — lets the inspector "Suggest merge" button create
# a pair on demand, instead of waiting for the next catalogue run to
# stumble into the same review band.
class ManualPairRequest(BaseModel):
    survivor_entity_id: str
    candidate_entity_id: str
    reason: str | None = None
    #: Who proposes the pair: a person (`manual`) or the variant-spellings check (`name_variant`, `duplicate_name`).
    method: Literal["manual", "name_variant", "duplicate_name"] = "manual"
    score: float = Field(default=0.5, ge=0.0, le=1.0, description="How alike the two are; 0.5 when a person queues it")


def queue_pair_impl(db: Database, request: ManualPairRequest) -> ReviewPairResponse:
    """Extracted verbatim from the former bare route body (#4831). No actor
    field is written by this operation (`score`/`method` are fixed values,
    not attributed), so there is no forgery risk here to fix -- only the
    missing `registry.invoke` call."""
    if request.survivor_entity_id == request.candidate_entity_id:
        raise HTTPException(400, "survivor and candidate must differ")
    survivor = db.get(KnowledgeEntity, request.survivor_entity_id)
    candidate = db.get(KnowledgeEntity, request.candidate_entity_id)
    if survivor is None or candidate is None:
        raise HTTPException(404, "One or both entities not found")

    cand = EntityMatchCandidate(
        survivor_entity_id=survivor.id,
        candidate_entity_id=candidate.id,
        score=request.score,
        method=PendingMatchMethod(request.method),
        reason=request.reason or "manually queued via /api/kg/review/pairs",
    )
    db.save(cand)
    return ReviewPairResponse(
        id=cand.id,
        survivor_entity_id=survivor.id,
        candidate_entity_id=candidate.id,
        survivor_name=survivor.canonical_name,
        candidate_name=candidate.canonical_name,
        survivor_type=survivor.entity_type.value if hasattr(survivor.entity_type, "value") else str(survivor.entity_type),
        candidate_type=candidate.entity_type.value if hasattr(candidate.entity_type, "value") else str(candidate.entity_type),
        score=cand.score,
        method=cand.method.value,
        reason=cand.reason,
        created_at=cand.created_at,
    )


@action(
    "review.queue",
    ManualPairRequest,
    domains=["entity"],
    # A fresh row with no prior state -- true undo is deletion, and no
    # delete action exists for this model yet (same reasoning `review.queue`'s
    # sibling `review.restore_pair` is itself non-undoable: a restore is not
    # meant to be undone into a delete either). Add one if this needs undo.
    undoable=False,
)
def _action_queue_pair(
    db: Database, params: ManualPairRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    result = queue_pair_impl(db, params)
    spec = ChangeSpec(domains=["entity"], target_ids=[result.id], after={"pair_id": result.id})
    return result.model_dump(mode="json"), spec


@router.post(
    "/pairs",
    response_model=ReviewPairResponse,
    summary="Manually queue an entity pair for review",
)
async def queue_pair(
    request: ManualPairRequest,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> ReviewPairResponse:
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    result = registry.invoke(db, "review.queue", request.model_dump(mode="json"), ctx)
    return ReviewPairResponse.model_validate(result.result)


class ProposeMergesRequest(BaseModel):
    provider: str | None = Field(default=None, description="The model's provider; the library's text model when neither is named.")
    model: str | None = Field(default=None, description="The model; the library's text model when neither is named.")
    max_calls: int = Field(default=20, ge=1, le=500, description="At most this many model calls, one per group of names.")


@action("review.propose", ProposeMergesRequest, domains=["job"], undoable=False)
def _action_propose(db: Database, params: ProposeMergesRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.actions.registry import started_by_for
    from fichero_server.knowledge import merge_proposals

    provider, model = params.provider, params.model
    if not (provider and model):
        from fichero_server.db.app import get_app_db

        defaults = get_app_db().get_ai_defaults()
        provider = defaults.get("default_text_provider") or "apple"
        model = defaults.get("default_text_model") or "apple-intelligence"
    started = merge_proposals.start(db, provider=provider, model=model, max_calls=params.max_calls,
                                    started_by=started_by_for(ctx))
    return started, ChangeSpec(domains=["job"], target_ids=[started["job_id"]],
                               after={"job_id": started["job_id"], "kind": merge_proposals.KIND}, emit_type="job.created")


@router.post("/propose", summary="Ask a model which entities are the same, for a person to decide")
async def propose_merges(
    request: ProposeMergesRequest,
    db: Database = Depends(get_library_database_for_write),
    actor: str = Depends(request_actor),
) -> dict[str, str]:
    """Queue one `propose-merges` job: names of one type that cheap signals join are shown to the model in groups, with
    the lines they came from; each pair it says are one entity goes into the review queue (method `model`, its reason, and
    the evidence). Nothing is merged: accept or reject each pair. Through `review.propose`."""
    ctx = ActionContext(actor=actor, library_path=str(Path(db.path).parent))
    return registry.invoke(db, "review.propose", request.model_dump(), ctx).result
