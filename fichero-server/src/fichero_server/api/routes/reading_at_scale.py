"""Reading at scale off the Mac, from the API (#5398 slice 2): start, follow, re-send and stop.

Thin over `fichero_server.remote_read.job`. Starting, re-sending the failed shards and stopping are
audited actions (`reading.start_at_scale`, `reading.resend_failed`, `reading.cancel_at_scale`), none
undoable: a Job that ran on Hugging Face has run, and what it read lands as passes, each removed like
any pass. Following one reads the job row: shard counts, the failed shards with their reasons, and
what landed.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry, started_by_for
from fichero_server.api.auth import action_context
from fichero_server.api.main import get_library_database, get_library_database_for_write
from fichero_server.api.routes.system.recipe_start_models import HfSpend
from fichero_server.db import Database
from fichero_server.models.compute_requests import ReadAtScaleRequest


# The reading subsystem is imported when a request needs it, not at app start (#3950).
def _read_job() -> Any:
    from fichero_server.remote_read import job

    return job


def _refusals() -> tuple[type[Exception], type[Exception]]:
    """(no token, not sendable): the refusals a start answers with 412 and 422."""
    from fichero_server.remote_read.package import NotSendable
    from fichero_server.training.hf_jobs import NoHuggingFaceToken

    return NoHuggingFaceToken, NotSendable

router = APIRouter(prefix="/reading-at-scale")


class ReadingStarted(BaseModel):
    job_id: str
    flavor: str
    price_per_hour_usd: float | None = None


class ReadingDryRunInputs(BaseModel):
    pages: int
    shards: int
    skipped: list[dict[str, str]] = []
    package_bytes: int


class ReadingDryRun(BaseModel):
    """What a start would send and cost; nothing is sent."""

    target: str
    image: str
    script: str
    reader: str
    card: str
    inputs: ReadingDryRunInputs
    flavor: str
    timeout: str
    price_per_hour_usd: float | None = None
    max_in_flight: int
    longest_hours: float
    script_args: list[str]
    sent: bool
    # on a cluster (`compute.hpc.plan-before-send`): where the files go, which, and the exact script that would be submitted
    remote_folder: str | None = None
    staged_files: list[str] = []
    sbatch_script: str | None = None


class RemoteTimes(BaseModel):
    """A remote read's measured times (#6588): null where nothing measured it, never 0."""

    queued_seconds: float | None = None
    run_seconds: float | None = None
    node_hours: float | None = None
    cost_usd: float | None = None


class ReadingJobStatus(BaseModel):
    """A reading run's row: its shards counted, the failed ones with their reasons, what landed."""

    job_id: str
    state: str
    reason: str | None = None
    counts: dict[str, int] = {}
    failed_shards: dict[str, dict[str, Any]] = {}
    package: dict[str, Any] | None = None
    landing: dict[str, int] | None = None
    flavor: str | None = None
    price_per_hour_usd: float | None = None
    step: dict[str, Any] | None = None
    # The Inspector (`activity.remote-under-its-step`): where it runs, how far, each shard, estimate against actual.
    target: str | None = None
    far_state: str | None = None
    shards_done: int = 0
    shards_total: int = 0
    pages_landed: int = 0
    shards: list[dict[str, Any]] = []
    estimate: dict[str, Any] | None = None
    actual: dict[str, Any] | None = None
    # This month's Hugging Face spend against the project's cap (`source.onboard.spend-cap`); null for a cluster run.
    hf_spend: HfSpend | None = None
    # Time queued and time run over its shards, node hours and cost where priced (`activity.resources.everything-measured`).
    times: RemoteTimes | None = None


class ReadingJobParams(BaseModel):
    job_id: str


def _job_change(job_id: str, emit: str, **after: Any) -> ChangeSpec:
    return ChangeSpec(domains=["job"], target_ids=[job_id], after={"job_id": job_id, **after}, emit_type=emit)


@action("reading.start_at_scale", ReadAtScaleRequest, domains=["job"], undoable=False)
def _action_start(db: Database, params: ReadAtScaleRequest, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    if not ctx.is_bootstrap:
        # The action layer checked the ids named; a reading run sends every page UNDER them (`pages_to_read`,
        # the same walk the package makes). One the caller may not read refuses the run (fail closed, #5475).
        from fichero_server.remote_read.package import pages_to_read
        from fichero_server.security import authz

        authz.assert_can_read_every(ctx.actor, ctx.library_path, [p.id for p in pages_to_read(db, params.scope_ids)],
                                    bootstrap=False)
    started = _read_job().start(db, params, started_by=started_by_for(ctx))
    return started, _job_change(started["job_id"], "job.created", kind=_read_job().KIND)


@action("reading.resend_failed", ReadingJobParams, domains=["job"], undoable=False)
def _action_resend(db: Database, params: ReadingJobParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    count = _read_job().resend_failed(db, params.job_id)
    return {"job_id": params.job_id, "resent": count}, _job_change(params.job_id, "job.updated", resent=count)


@action("reading.cancel_at_scale", ReadingJobParams, domains=["job"], undoable=False)
def _action_cancel(db: Database, params: ReadingJobParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    state = _read_job().request_cancel(db, params.job_id)
    return {"job_id": params.job_id, "state": state}, _job_change(params.job_id, "job.updated", state=state)


@action("reading.catch_up", ReadingJobParams, domains=["job"], undoable=False)
def _action_catch_up(db: Database, params: ReadingJobParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    state = _read_job().catch_up(db, params.job_id)
    return {"job_id": params.job_id, "state": state}, _job_change(params.job_id, "job.updated", state=state)


@router.post("", response_model=ReadingStarted, summary="Read pages on Hugging Face Jobs, many shards as one job")
async def start_reading_at_scale(
    request: ReadAtScaleRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ReadingStarted:
    """Queue a `read-at-scale` job: the pages in scope (images here, or IIIF canvases by reference) are
    packed with the reader and Fichero's runner, sent to a private bucket of the person's Hugging Face
    account, read in shards (at most `max_in_flight` at once), and each shard's PAGE files land as new
    passes as it finishes. Refused, with nothing queued, without `pages_may_leave` (403), without a
    Hugging Face token (412), or with a reader that cannot run off this Mac (422)."""
    try:
        result = registry.invoke(db, "reading.start_at_scale", request.model_dump(), ctx)
    except _read_job().PagesMayNotLeave as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except _refusals()[0] as exc:
        raise HTTPException(status_code=412, detail=str(exc)) from exc
    except (_refusals()[1], ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return ReadingStarted(**result.result)


@router.post("/dry-run", response_model=ReadingDryRun, summary="What a read on Hugging Face Jobs would send and cost, with nothing sent or queued")
async def dry_run_reading_at_scale(request: ReadAtScaleRequest, db: Database = Depends(get_library_database_for_write)) -> ReadingDryRun:
    """The same refusals as a start (403 without the yes, 412 without a token, 422 for a reader that cannot go), then the
    image, script, inputs, hardware, time limit, price and longest run. Nothing is queued, sent or spent."""
    try:
        return ReadingDryRun(**_read_job().dry_run(db, request))
    except _read_job().PagesMayNotLeave as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except _refusals()[0] as exc:
        raise HTTPException(status_code=412, detail=str(exc)) from exc
    except (_refusals()[1], ValueError, RuntimeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/jobs/{job_id}", response_model=ReadingJobStatus, summary="A reading run's shards and what landed")
async def reading_job_status(job_id: str, db: Database = Depends(get_library_database)) -> ReadingJobStatus:
    try:
        row = _read_job().status(db, job_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ReadingJobStatus(**{k: v for k, v in row.items() if k in ReadingJobStatus.model_fields})


@router.post("/jobs/{job_id}/resend-failed", summary="Send a reading run's failed shards again, and only those")
async def resend_failed_shards(
    job_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, Any]:
    try:
        return registry.invoke(db, "reading.resend_failed", {"job_id": job_id}, ctx).result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/jobs/{job_id}/cancel", summary="Stop a reading run (cancels its running shards on Hugging Face)")
async def cancel_reading_job(
    job_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, str]:
    try:
        return registry.invoke(db, "reading.cancel_at_scale", {"job_id": job_id}, ctx).result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/jobs/{job_id}/catch-up", summary="Look at the far side now (after the Mac slept); a dropped run carries on")
async def catch_up_reading_job(
    job_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> dict[str, str]:
    try:
        return registry.invoke(db, "reading.catch_up", {"job_id": job_id}, ctx).result
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
