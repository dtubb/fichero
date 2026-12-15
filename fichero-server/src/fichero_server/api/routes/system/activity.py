"""
Activity Tracking API Routes.

Endpoints for monitoring workflow and batch activity:
- Query historical activities
- Real-time activity streaming via SSE (the ONE live transport — see the
  tombstone where /ws used to be)
- Activity statistics and metrics

NOTE: All activity data is stored per-library in the library's database file.
Routes require the X-Fichero-Library-Path header.
"""

import asyncio
import os
import functools
import re
import json
import logging
from datetime import datetime, timedelta, timezone
from fichero_server.core.timeutil import utc_now
from fichero_server.security.revocation import end_on_revoke
from fichero_server.core.single_flight import single_flight
from pathlib import Path
from typing import Any, Literal, Optional
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
)
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.api.auth import action_context
from fichero_server.api.errors import ErrorDetail
from fichero_server.api.change_stream import CHANGE_ID_LISTS, ChangeEvent, _change_hub
from fichero_server.api.main import get_library_database, get_library_database_for_write, run_check
from fichero_server.api.routes.auth.accounts import _require_authenticated_or_bootstrap, _require_owner_or_bootstrap
from fichero_server.actions.registry import ActionContext, ChangeSpec, action, registry
from fichero_server.db import Database, committed
from fichero_server.db.app import AppDatabase
from fichero_server.api.routes.ai.hpc import HpcClusterListResponse
from fichero_server.api.routes.ai.provider_keys import ProviderAccountResponse
from fichero_server.api.routes.ai.providers import ProviderCatalogListResponse, ProviderListResponse, get_app_database
from fichero_server.workflows.activity import (
    Activity,
    ActivityFilter,
    ActivityLevel,
    ActivityStats,
    ActivityType,
    get_activity_tracker,
)
from fichero_server.models import ActivityListResponse
from fichero_server.api.routes.system.bug_report import BugReport, BugReportRequest
from fichero_server.llm.failure import RunFailure
from fichero_server.workflows.run_account import RunAccount
from fichero_server.recipes.run_view import RecipeRunStep, RecipeRunSummary, StepTiming

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/activity", tags=["activity"])
_KEEPALIVE_TIMEOUT = 10.0


def _parse_iso_to_naive_utc(value: str) -> datetime:
    """Parse ISO-8601 timestamps and normalize to naive UTC for DuckDB."""
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is not None:
        dt = dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


# Pydantic models for API


class ActivityResponse(BaseModel):
    """Response model for an activity event."""

    id: str
    type: str
    level: str
    timestamp: str
    message: str
    workflow_id: Optional[str] = None
    batch_id: Optional[str] = None
    thread_id: Optional[str] = None
    node_id: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    duration_ms: Optional[float] = None
    error: Optional[str] = None

    @classmethod
    def from_activity(cls, activity: Activity) -> "ActivityResponse":
        # Convert metadata values to strings for Swift client compatibility
        string_metadata = {
            k: str(v) if v is not None else None for k, v in activity.metadata.items()
        }
        return cls(
            id=activity.id,
            type=activity.type.value,
            level=activity.level.value,
            timestamp=activity.timestamp.isoformat(),
            message=activity.message,
            workflow_id=activity.workflow_id,
            batch_id=activity.batch_id,
            thread_id=activity.thread_id,
            node_id=activity.node_id,
            metadata=string_metadata,
            duration_ms=activity.duration_ms,
            error=activity.error,
        )


def _change_event_to_activity_response(event: ChangeEvent) -> ActivityResponse:
    # Iterates the one declared tuple (source-model slice 2, #4920) instead
    # of naming each id list here by hand -- this is the fold's own
    # serialization site, what Swift's `init?(activityMetadata:)` decodes,
    # and it used to be a second hardcoded list nothing kept in sync with
    # `_emit`'s (agent-work/source-model/recon-slice-2.md).
    id_list_metadata = {name: json.dumps(getattr(event, name)) for name in CHANGE_ID_LISTS}
    return ActivityResponse(
        id=f"change-{event.event_id or uuid4().hex}",
        type=ActivityType.SYSTEM_INFO.value,
        level=ActivityLevel.INFO.value,
        timestamp=event.ts,
        message=f"{event.type} changed",
        metadata={
            "change_type": event.type,
            "actor": event.actor,
            "run_id": event.run_id,
            "origin_window": event.origin_window,
            "origin_user": event.origin_user,
            "ts": event.ts,
            **({"row_kind": event.row_kind} if event.row_kind else {}),
            "change_metadata": json.dumps(event.metadata),
            **id_list_metadata,
        },
    )


class RemoteRunRow(BaseModel):
    target: Optional[str] = None
    far_state: str
    shards: str
    pages_landed: int = 0
    offers: list[str] = Field(default_factory=list)


class BackgroundJob(BaseModel):
    """One live background job (a running derivative/embed queue, …).

    First-class so the Activity UI can show the user WHAT is consuming compute
    and how far along it is ([[user-machine-always-useful]] FIX 2).
    """

    id: str
    task_type: str  # derivatives | workflow
    name: str
    library: str = ""
    current: int
    total: int
    percent: float
    state: str  # running | stalled | failed | paused | waiting (a queued job)
    # For a failed job (e.g. a Kraken run when the runtime/model isn't installed),
    # the actionable reason — so the user sees WHY, not just that it stopped.
    reason: Optional[str] = None
    # The job this one belongs to: a page's step (whose own parent is its run), #5353. A step's row id is its
    # run's id and the step's name, "<run id>:<step name>" (the id every step row has been written under); look
    # it up as any job, or look up `run_id`.
    parent_id: Optional[str] = None
    # The workflow run a page's work is for (#5615): its thread id, a job id `GET /api/activity/jobs/{id}`
    # reads; null for a row that is not under a run.
    run_id: Optional[str] = None
    # A workflow run's account (#5555): `current`/`total` are its pages done and in all.
    account: Optional[RunAccount] = None
    # What the row offers (#5615): "Resume" for a job set aside after its interruptions, done by
    # `POST /api/activity/jobs/{id}/retry`, which carries it on from where it was; null when nothing.
    offer: Optional[str] = None
    # When a failed job failed (ISO 8601, UTC), so a list of errors can say when each happened rather than guess;
    # null for any job that has not failed, and cleared when it is retried.
    failed_at: Optional[datetime] = None
    # When a job that has ended ended (ISO 8601, UTC): done, failed, stopped or interrupted; null while it is waiting,
    # running or paused. The window's DONE TODAY goes by it (`activity.window.done-today`, #5960).
    finished_at: Optional[datetime] = None
    # Who started it: the person, plus the paired Mac when it came from another one ("alice on Alice's Mac",
    # `sharing.remote-run-in-host-activity`, #5732); "automatic" for work the app queued itself.
    started_by: Optional[str] = None
    # A run sent to another place (a cluster, Hugging Face Jobs), under the recipe step that sent it
    # (`activity.remote-under-its-step`): target, far-side state, shards done of total, pages landed, and what the
    # row offers (Cancel, Retry failed shards, Catch up). Null for any other row.
    remote: Optional[RemoteRunRow] = None
    # Where Activity puts the row (`activity.window.history-group`): "live" is the run going now and the queues
    # beside it, shown at the top; "earlier" is a run that is stopped, interrupted, failed or old, folded below.
    # The list is already in this order.
    group: Literal["live", "earlier"] = "live"
    # Why a failed workflow run failed, what to do, and the buttons for it (`run.fail.run-carries-its-failure`, #6354): the engine's
    # one table, beside `reason`'s words (which are unchanged). Null for a row that has not failed or a failure from an engine
    # before this.
    failure: Optional[RunFailure] = None
    # What ran on what (`activity.pane.row-says-what-ran-on-what`, #6441): the pages or files the row runs over, the
    # recipe's stages with each one's state and counts (a recipe run), and the model or provider of the stage running now.
    ran_on: Optional["RanOn"] = None
    stages: Optional[list["StageCount"]] = None
    model: Optional[str] = None
    # Cost (`activity.pane.cost-per-row-and-totals`, #6441): the cloud dollars spent so far, null for local work or no priced
    # call; and, while it runs, the estimate to finish at the run's own pace (spent per page done times the pages left).
    cost_usd: Optional[float] = None
    cost_estimate_usd: Optional[float] = None
    # Where it runs and on which lane (`activity.window.toolbar-tabs`, the Where tab, #6588): this Mac, another Mac, the
    # cloud or a cluster; null for a row the engine cannot place.
    runs_on: Optional[Literal["this-mac", "other-mac", "cloud", "cluster"]] = None
    lane: Optional[str] = None
    # What blocks this row (`activity.pane.blocked-under-its-blocker`, #6593): the id of the job it waits on (a model's
    # download) or a typed need ("model:embeddings:<id>") when no job supplies it. A blocked row is never picked by the lane;
    # the app draws it under its blocker. Null for any row that is not blocked.
    blocked_by: Optional[str] = None
    # Its waiting jobs ranked for the page in view (`activity.foreground.one-glyph-not-words`, #6442); 0 for none.
    in_view: int = 0


class RanOn(BaseModel):
    """What a row runs over: `pages` or `page` with a count; a name when the engine knows one (a folder's)."""

    kind: str
    count: int = 0
    name: Optional[str] = None


#: A row in one of these states has ended: stopped, interrupted, failed or done.
_ENDED_STATES = ("failed", "cancelled", "done", "interrupted", "stopped", "completed")
#: The kinds that are a run of their own (a workflow, a batch, a recipe run, a try): the live block.
_RUN_TASK_TYPES = ("workflow", "batch", "run-a-recipe", "try-a-stage")


def order_for_activity(jobs: "list[BackgroundJob]") -> "list[BackgroundJob]":
    """Every row ranked by its state (`activity.window.history-group`, `activity.window.next-in-run-order`; #5839, #5851):
    a live run first, then the queues beside it, then whatever has ended (a stopped, interrupted or failed run, batch,
    recipe run, try or queue row), folded as History. Each keeps the order it came in (a run list is newest first).
    Marks each row's `group`."""
    def rank(job: "BackgroundJob") -> int:
        if job.state in _ENDED_STATES:
            return 2
        return 0 if job.task_type in _RUN_TASK_TYPES else 1

    for job in jobs:
        job.group = "earlier" if rank(job) == 2 else "live"
    return sorted(jobs, key=rank)  # stable


def _lane_of(kind: str) -> Optional[str]:
    """The lane a stored job's kind runs on (`execution.jobs.KINDS`), or None for a kind not registered."""
    from fichero_server.execution import jobs as job_queue

    registered = job_queue.KINDS.get(kind)
    return registered.lane if registered is not None else None


def _runs_on(kind: str, remote: Any, cost_usd: Optional[float]) -> str:
    """Where a listed row runs (the Where tab, #6588): a remote read is a cluster, whether its target is Hugging Face Jobs or a
    Slurm cluster (the app names the place from the row's `remote.target`); any other remote-lane kind and any priced call
    (even at $0) is the cloud, a call to a cloud model provider; everything else this Mac."""
    from fichero_server.remote_read import job as read_job

    if kind == read_job.KIND:
        return "cluster"
    if _lane_of(kind) == "remote" or cost_usd is not None:
        return "cloud"
    return "this-mac"


def _run_failure(run: Any) -> Any:
    """A failed run's failure: the one its record kept, else for a run interrupted (the engine stopped, its project closed)
    the `interrupted` kind, so its row says why and offers Retry rather than a bare red X (#6588)."""
    from fichero_server.workflows.run_account import CLOSED_PREFIX, INTERRUPTED_PREFIX

    if getattr(run, "failure", None):
        return run.failure
    if (getattr(run, "error", None) or "").startswith((INTERRUPTED_PREFIX, CLOSED_PREFIX)):
        from fichero_server.llm import failure as failure_mod

        return failure_mod.of_kind("interrupted")
    return None


def _run_runs_on(db: Database, thread_id: str) -> Optional[str]:
    """Where a workflow run runs (the Where tab, #6588): where its page jobs ran. A cluster when any page's job is on the
    remote lane (sent to Hugging Face Jobs or a cluster), else the cloud when one made a call to a provider (its recorded
    `usage` place), else this Mac; None before any page job."""
    from fichero_server.execution import jobs as job_queue

    rows = job_queue.page_jobs_of_run(db, thread_id)
    if not rows:
        return None
    if any(_lane_of(kind) == "remote" for kind, _detail in rows):
        return "cluster"
    for _kind, detail in rows:
        try:
            usage = (json.loads(detail) if detail else {}).get("usage") or []
        except (TypeError, ValueError):
            usage = []
        if any(isinstance(call, dict) and call.get("place") == "provider" for call in usage):
            return "cloud"
    return "this-mac"


def _remote_row(db, row: dict) -> "RemoteRunRow | None":
    """The summary a remote run's row shows; nothing for any other kind of job."""
    from fichero_server.remote_read import job as read_job

    if row["kind"] != read_job.KIND:
        return None
    try:
        return RemoteRunRow(**read_job.remote_row(read_job.status(db, row["id"])))
    except Exception as exc:  # noqa: BLE001 -- the row still shows, without its summary
        logger.warning("list_background_jobs: no remote summary for %s: %s", row["id"], exc)
        return None


class HeldModel(BaseModel):
    """A model the engine holds in memory (`models_held`, #6129)."""

    name: str
    kind: str = Field(description="what holds it: the search embedder, Kraken")
    memory_bytes: Optional[int] = Field(default=None, description=(
        "its resident size when it has a process of its own; null when it lives inside the engine's memory or is unknown"))


class MachineState(BaseModel):
    """This Mac's state, as the throttle reads it (`activity.popover.summary`, #5415)."""

    # None when the level cannot be read (not macOS, a sandbox refusal).
    memory_pressure: Optional[Literal["normal", "warn", "critical"]] = None
    thermal_state: Optional[Literal["nominal", "fair", "serious", "critical"]] = None
    # On battery power or in Low Power Mode.
    on_battery: bool = False
    # The person touched keyboard or mouse in the last 30 seconds.
    in_use: bool = False
    # Why heavy local work is held back right now, in words; None when it may go ahead.
    why_wait: Optional[str] = None
    # The models the engine itself holds in memory now, with what each takes (#6129): what it could hand back when memory is tight.
    models_held: list[HeldModel] = Field(default_factory=list)
    # This Mac is writing memory to disk NOW (pages written out or swap grown over the last minute): `recipes-run.memory.hold-when-paging`.
    paging: bool = False


def _run_finished_at(status: str, completed_at: Any) -> Optional[datetime]:
    """When a run that has ended ended: its `completed_at` for EVERY ended status (done, failed, stopped, not run), null
    while it runs or is paused (`activity.window.done-today`, #5960). The list shows only running, paused and failed runs
    today; a done or stopped one reads its end the same way if the list is widened."""
    return None if status in ("running", "paused", "waiting", "") else _utc(completed_at)


def _utc(value: Any) -> Optional[datetime]:
    """A stored time as an aware UTC datetime (the jobs table keeps naive UTC); None stays None."""
    if value is None:
        return None
    from fichero_server.core.timeutil import ensure_utc

    return ensure_utc(value)


class QueueSummary(BaseModel):
    """The whole queue in one line (`activity.window.queue-summary`, #5839)."""

    done: int
    left: int
    seconds_left: Optional[int] = Field(default=None, description=(
        "about how long is left, from the measured time per item; absent when nothing queued has been measured"))


class QueuedItem(BaseModel):
    id: str
    subject: str
    state: str
    reason: Optional[str] = None
    # The file it works on, by name (`activity.pane.children-are-what-it-works-on`, #6599); null for a subject that is no
    # document.
    name: Optional[str] = None


class QueuedItemListResponse(BaseModel):
    items: list[QueuedItem]
    count: int


class StageCount(BaseModel):
    """One Set Up stage of a live block (`activity.summary.stage-counts`, #5960), so the bar is drawn from the list read."""

    stage: str = Field(description="Set Up's stage id")
    title: str
    state: str = Field(description="done, partial, running, waiting, skipped, failed or not run")
    done: int = 0
    failed: int = 0
    total: int = 0
    in_flight: list[str] = Field(default_factory=list, description="the files it is on now, by name (an import's stage)")


BackgroundJob.model_rebuild()  # `stages` names StageCount, defined here


class LiveBlock(BaseModel):
    """What is working right now (`activity.window.live-block`, `activity.popover.same-summary`; #5839, #5851, #5852):
    the recipe, the stage it is in and the workflow that stage runs, with the pages done, failed and left."""

    id: str = Field(description="the run's row id: the recipe run, or a workflow run outside any recipe")
    recipe: Optional[str] = Field(None, description="null for a workflow run started on its own")
    stage: Optional[str] = Field(None, description="what the running stage does, in words")
    workflow: Optional[str] = None
    state: str
    reason: Optional[str] = Field(None, description="what it waits for, when it waits (a waiting block looks waiting)")
    done: int = 0
    failed: int = 0
    left: int = 0
    total: int = 0
    folders_done: Optional[int] = None
    folders_total: Optional[int] = None
    model: Optional[str] = Field(None, description="the model the running stage uses, by its own name; null when unknown")
    where: Optional[str] = Field(None, description=(
        "where it runs in words: 'on this Mac', 'on your own machine', 'on a cluster' or 'in the cloud'; null when unknown "
        "(`activity.summary.where-and-model`, #5960)"))
    stages: list[StageCount] = Field(default_factory=list, description=(
        "the run's stages in Set Up's order with their state and pages (`activity.summary.stage-counts`, #5960); empty for a workflow run "
        "outside a recipe"))
    seconds_left: Optional[float] = Field(None, description="the running stage's time left; null until it has done a page (#5960)")
    eta_basis: Optional[str] = Field(None, description="what `seconds_left` rests on: \"this run's pace\" (`activity.summary.eta-basis`)")
    failure: Optional[RunFailure] = Field(None, description=(
        "a recipe run parked on a step whose run paused for a cause (no credit, a refused key, a rate limit, memory): that "
        "run's failure, named for the stage, with what to do and the buttons; null for any other block"))
    cost_usd: Optional[float] = Field(None, description=(
        "the run's cloud calls in dollars so far, from its stages' usage; null when unpriced (`activity.summary.cost-so-far`)"))


class BackgroundLine(BaseModel):
    """One kind of background work and its total (`activity.window.background-group`, #5851)."""

    kind: str
    name: str
    state: str
    reason: Optional[str] = None
    done: int = 0
    total: int = 0
    seconds_left: Optional[float] = Field(None, description=(
        "the items left at the kind's median time per item; null when none of the kind is measured (`activity.summary.eta-basis`, #5960)"))
    eta_basis: Optional[str] = Field(None, description='what `seconds_left` rests on: "the last 50 of this kind"')


class UpNextItem(BaseModel):
    """One piece of work not yet started (`activity.summary.up-next`, #5960), in the order the lanes will take it."""

    id: str
    name: str
    stage: Optional[str] = Field(None, description="Set Up's stage it belongs to, by title; null for work that is none")
    after: Optional[str] = Field(None, description="what it follows, when it waits for an earlier stage ('Read')")
    why: str = Field(description="what it waits for, in words")
    run_id: Optional[str] = Field(None, description=(
        "the recipe run (its job id) a stage line belongs to, so an app names the run without parsing `id`; null for work that "
        "is a row of its own"))


class ActivitySummary(BaseModel):
    """The ONE engine summary the window and the toolbar popover both read (`activity.popover.same-summary`, #5852):
    the live blocks, the background group, and how many ended runs are folded into History."""

    live: list[LiveBlock] = Field(default_factory=list)
    background: list[BackgroundLine] = Field(default_factory=list)
    history: int = 0
    up_next: list[UpNextItem] = Field(default_factory=list, description=(
        "work not yet started, in lane order, each with what it waits for (`activity.summary.up-next`, #5960)"))
    controls: Literal["pause", "play", "none"] = Field(default="none", description=(
        "what the window's Play/Pause button shows (`activity.window.run-controls`, #6588): play while Pause All holds work "
        "(Play continues it), pause while anything runs or waits, none when neither"))
    stoppable: int = Field(default=0, description="how many pieces of work Stop All would stop: running, waiting and paused")


_LIVE_STATES = ("running", "waiting", "paused")


def is_live_recipe_run(job: "BackgroundJob") -> bool:
    """A recipe run that is working, waiting or paused: the summary's live block stands for it."""
    return job.task_type == "run-a-recipe" and job.state in _LIVE_STATES


#: What a background line's time left rests on when the kind has no pace of its own yet (`activity.summary.eta-basis`).
KIND_PACE_BASIS = "the last 50 of this kind"


def background_lines(jobs: "list[BackgroundJob]", per_item: Optional[dict[str, float]] = None) -> list[BackgroundLine]:
    """One line per kind of work nobody runs as a run of their own, with its total; none for an ended row. `per_item`: the kind's
    median seconds an item took (`jobs.seconds_per_item`), which gives a running line its time left."""
    per_item = per_item or {}
    lines = []
    for j in jobs:
        if j.task_type in _RUN_TASK_TYPES or j.state not in _LIVE_STATES:
            continue
        pace, left = per_item.get(j.task_type), max(0, j.total - j.current)
        lines.append(BackgroundLine(kind=j.task_type, name=j.name, state=j.state, reason=j.reason, done=j.current, total=j.total,
                                    seconds_left=round(pace * left, 1) if pace and left else None,
                                    eta_basis=KIND_PACE_BASIS if pace and left else None))
    return lines


def workflow_block(job: "BackgroundJob", model: Optional[str] = None, where: Optional[str] = None) -> LiveBlock:
    """A workflow run outside any recipe, from its account."""
    account = job.account
    return LiveBlock(
        model=model, where=where, id=job.id, workflow=job.name, state=job.state, reason=job.reason if job.state != "running" else
        (account.waiting_reason if account else None), done=account.pages_done if account else 0,
        failed=account.pages_failed if account else 0, left=account.pages_left if account else 0,
        total=account.pages_total if account else 0)


def recipe_block(job: "BackgroundJob", status: dict[str, Any], workflow_name: Optional[str],
                 model: Optional[str] = None, where: Optional[str] = None, per_item: Optional[dict[str, float]] = None) -> LiveBlock:
    """A recipe run: its recipe, the stage running now and the workflow of that stage, the pages of that stage's account."""
    steps = status.get("steps") or []
    running = next((st for st in steps if st.get("state") == "running"), None) \
        or next((st for st in steps if st.get("state") in ("waiting", "paused")), None)
    from fichero_server.recipes import live_stages

    seconds_left, eta_basis = live_stages.eta(status, per_item)
    account = (running or {}).get("account")
    waiting = status.get("reason") if status.get("state") == "waiting" else status.get("waiting_for")
    if job.reason:
        waiting = job.reason  # the row's own words, the one derivation (`_recipe_state`): the block and the tree say the same, as the row did
    return LiveBlock(
        stages=[StageCount(**row) for row in live_stages.stage_counts(status)], seconds_left=seconds_left, eta_basis=eta_basis,
        cost_usd=live_stages.cost_so_far(status),
        id=job.id, recipe=job.name, stage=(running or {}).get("doing"), workflow=workflow_name, state=job.state,
        reason=waiting, done=account.pages_done if account else 0, failed=account.pages_failed if account else 0,
        left=account.pages_left if account else 0, total=account.pages_total if account else 0,
        folders_done=status.get("folders_done"), folders_total=status.get("folders_total"), model=model, where=where,
        failure=status.get("paused_failure"))


#: The model and place of a stage run, kept a few seconds: the summary is polled every second or two and each read is the
#: stage run's whole job tree. By (library, run): (monotonic time read, (model, where)).
_WHERE_AND_MODEL: dict[tuple[str, str], tuple[float, tuple[Optional[str], Optional[str]]]] = {}
_WHERE_AND_MODEL_SECONDS = 10.0


async def _stage_where_and_model(db: Database, run_id: str) -> tuple[Optional[str], Optional[str]]:
    """The model and the place of one stage run, from its job rows (`activity.summary.where-and-model`, #5960); nothing
    known when the rows cannot be read, so the block stands without them. Read at most once in ten seconds for a run.

    ponytail: a time window over the narrow read (`jobs.model_and_places`): the answer (which model, which place) moves
    slowly; a count kept on the run's row as its calls are recorded would need no read of the pages' rows at all."""
    import time

    from fichero_server.api.routes.system.activity_pages import where_and_model
    from fichero_server.execution import jobs as job_queue

    key, now = (str(db.path), run_id), time.monotonic()
    held = _WHERE_AND_MODEL.get(key)
    if held is not None and now - held[0] < _WHERE_AND_MODEL_SECONDS:
        return held[1]
    try:
        # The narrow read, not the run's tree: the tree of a run of many pages does not fit DuckDB's memory floor (#7088).
        found = await asyncio.to_thread(job_queue.model_and_places, db, run_id)
        answer = where_and_model(found) if found else (None, None)
    except Exception as exc:  # noqa: BLE001 -- said in the log
        logger.warning("activity summary: no job rows for %s: %s", run_id, exc)
        return None, None  # not kept: the next poll asks again
    for stale in [k for k, (read, _) in _WHERE_AND_MODEL.items() if now - read >= _WHERE_AND_MODEL_SECONDS]:
        del _WHERE_AND_MODEL[stale]
    _WHERE_AND_MODEL[key] = (now, answer)
    return answer


async def live_blocks(db: Database, jobs: "list[BackgroundJob]",
                      statuses: "dict[str, dict[str, Any]] | None" = None) -> list[LiveBlock]:
    """The live recipe runs first, then the workflow runs that belong to no recipe (a recipe's stage is its block's)."""
    blocks: list[LiveBlock] = []
    owned: set[str] = set()
    for job in jobs:
        if job.task_type != "run-a-recipe" or job.state not in _LIVE_STATES:
            continue
        if job.id.startswith(("waiting:", "paused:")):
            # A kind's queue row (`jobs.snapshot`) stands for many runs and is no run: its status is its own row's (#6745).
            blocks.append(LiveBlock(id=job.id, recipe=job.name, state=job.state, reason=job.reason))
            continue
        try:
            # The status the list already read for this row (one derivation per poll); read here only for a row without
            status = (statuses or {}).get(job.id)
            if status is None:
                _state, _reason, status = await _recipe_state(db, job.id)
        except Exception as exc:  # noqa: BLE001 -- the block stands without its stage; said in the log
            logger.warning("activity summary: no status for recipe run %s: %s", job.id, exc)
            blocks.append(LiveBlock(id=job.id, recipe=job.name, state=job.state, reason=job.reason))
            continue
        owned.update(st["child_id"] for st in status.get("steps", []) if st.get("child_id"))
        running = next((st for st in status.get("steps", []) if st.get("state") == "running" and st.get("child_id")), None)
        run = None
        if running:
            try:  # the block stands without its workflow's name when the run store cannot be read
                run = await get_activity_tracker(str(db.path)).store.get_workflow_run(running["child_id"])
            except Exception as exc:  # noqa: BLE001 -- said in the log
                logger.warning("activity summary: no workflow run %s: %s", running["child_id"], exc)
                run = None  # the block stands without its workflow's name
        model, where = await _stage_where_and_model(db, running["child_id"]) if running else (None, None)
        from fichero_server.execution import jobs as job_queue

        page_kinds = sorted({st["job"] for st in status.get("steps", []) if st.get("state") == "running" and st.get("job")})
        per_item = await asyncio.to_thread(
            lambda: {k: p for k in page_kinds if (p := job_queue.seconds_per_item(db, k)) is not None})
        blocks.append(recipe_block(job, status, run.workflow_name if run else None, model, where, per_item))
    for j in jobs:
        if j.task_type == "workflow" and j.state in _LIVE_STATES and j.id not in owned:
            blocks.append(workflow_block(j, *await _stage_where_and_model(db, j.id)))
    return blocks


#: The work a recipe run causes for its own pages, which waits on the model lanes: embedding (the Search stage's), tying text
#: to lines, the NLP draft, and the import's derivative queue. With a recipe run live they are the run's, shown in its row and
#: Details, never top-level Up Next rows that read as if they ran before or beside Read (#6126).
_FOLLOW_ON_KINDS = frozenset({"thumbnail", "embed", "embed-knowledge", "nlp-draft", "tie-text-to-lines", "derivatives"})


def up_next(jobs: "list[BackgroundJob]", statuses: "dict[str, dict[str, Any]] | None" = None) -> list[UpNextItem]:
    """The work not yet started, in the order of the ordered list: each waiting row with what it waits for, and, under a
    recipe run that is going, each of its stages not yet started with the stage before it as `after` (a field of the run's
    steps, never read out of a sentence). A page's row under a run is the run's, not a line."""
    from fichero_server.recipes.stages import stage_of

    items = []
    going = any(j.task_type == "run-a-recipe" and j.state in ("running", "paused") for j in jobs)  # a queued run has caused nothing yet
    for job in jobs:
        if job.parent_id or job.group != "live":
            continue
        if going and job.task_type in _FOLLOW_ON_KINDS:
            continue
        if job.state == "waiting":
            stage = stage_of(job.task_type)
            items.append(UpNextItem(id=job.id, name=job.name, stage=stage.title if stage else None, after=None,
                                    why=job.reason or "in the queue"))
        elif job.task_type == "run-a-recipe" and job.state in ("running", "paused"):
            items.extend(_stages_not_started(job, (statuses or {}).get(job.id)))
    return items


def _stages_not_started(job: "BackgroundJob", status: "dict[str, Any] | None") -> list[UpNextItem]:
    """A going recipe run's stages that have not started, each after the stage before it."""
    from fichero_server.recipes.stages import stage_of

    steps = (status or {}).get("steps") or []
    items = []
    for index, step in enumerate(steps):
        if step.get("state") != "waiting" or index == 0:
            continue
        before = steps[index - 1]
        stage = stage_of(step.get("job") or (step.get("steps") or [""])[0])
        after_stage = stage_of(before.get("job") or (before.get("steps") or [""])[0])
        after = after_stage.title if after_stage else before.get("doing")
        items.append(UpNextItem(id=f"{job.id}:{step.get('child_id') or index}", name=stage.title if stage else job.name, run_id=job.id,
                                stage=stage.title if stage else None, after=after,
                                why=step.get("why") or (f"after {after}" if after else "in the queue")))
    return items


async def activity_summary(db: Database, jobs: "list[BackgroundJob]",
                           statuses: "dict[str, dict[str, Any]] | None" = None) -> ActivitySummary:
    """THE summary (`activity.popover.same-summary`): built once per poll from the ordered job list, so the popover and
    the window can only agree."""
    from fichero_server.execution import jobs as job_queue

    kinds = sorted({j.task_type for j in jobs if j.task_type not in _RUN_TASK_TYPES and j.state in _LIVE_STATES})
    paces = await asyncio.to_thread(lambda: {k: p for k in kinds if (p := job_queue.seconds_per_item(db, k)) is not None})
    held = await asyncio.to_thread(job_queue.held_count, db)
    top = [j for j in jobs if not j.parent_id and j.group == "live"]
    going = any(j.state in ("running", "waiting") for j in top)
    return ActivitySummary(live=await live_blocks(db, jobs, statuses), background=background_lines(jobs, paces),
                           history=sum(1 for j in jobs if j.group == "earlier"), up_next=up_next(jobs, statuses),
                           controls="play" if held else "pause" if going else "none",
                           stoppable=sum(1 for j in top if j.state in _LIVE_STATES))


class BackgroundJobsResponse(BaseModel):
    """Snapshot of running background jobs + rough process CPU usage."""

    jobs: list[BackgroundJob] = Field(default_factory=list)
    count: int
    # Process CPU% since the last poll (100 == one core busy; can exceed 100 on
    # multiple cores). None on the very first poll (no interval yet) or if the
    # sample is unavailable. Per-job attribution is intentionally not attempted.
    process_cpu_percent: Optional[float] = None
    # The engine's memory (bytes), with its child processes, and average power since the last poll (watts) from the OS (#5358);
    # None off macOS or on the first poll. Per-job and GPU/Neural Engine attribution are not measured.
    process_memory_bytes: Optional[int] = None
    process_energy_watts: Optional[float] = None
    cpu_count: int
    # Pause Background Work is on (`activity.pause.global`): nothing that runs by itself starts.
    paused: bool = False
    # How background work runs (`activity.mode.start-stop`, #5621): automatic (the throttle holds heavy work
    # while the Mac is in use or on battery), started (those holds lifted until set back), or paused.
    mode: Literal["automatic", "started", "paused"] = "automatic"
    # This Mac's memory, heat, power and use, and why heavy work waits (#5415).
    machine: MachineState
    # Done, left and about how long: the whole queue (`activity.window.queue-summary`); absent when nothing is queued.
    summary: Optional[QueueSummary] = None
    # The ONE summary the window and the popover read (`activity.popover.same-summary`, #5852).
    activity: Optional[ActivitySummary] = None


class TreeReader(BaseModel):
    """One reader of a reading stage, as the Activity row names it (#6134): `sentence` is the text to show as it stands."""

    material: Optional[str] = None
    card_id: Optional[str] = None
    note: Optional[str] = None
    runs_on: Optional[str] = None
    sentence: Optional[str] = None
    model: Optional[str] = None
    pages: int = 0
    state: Optional[str] = None


class TreeTool(BaseModel):
    """One Tool a page ran (`activity.run.tree-steps-pages-tools`, #7118): a model call, as its record says it."""

    tool: Optional[str] = Field(None, description="the tool's name in its step (\"Read Lines\"); null when the call did not record one")
    model: Optional[str] = None
    model_origin: Optional[Literal["teacher", "distilled", "fine-tuned", "shipped"]] = Field(
        None, description="what kind of model ran; null when the call did not record it")
    error_rate: Optional[float] = Field(None, description="the model's measured error (CER, or the job's measure); null when it has none")
    error_measure: Optional[str] = Field(None, description="what `error_rate` measures (\"CER\")")
    seconds: Optional[float] = None
    tokens: int = 0
    cost_usd: Optional[float] = Field(None, description="null unless the call is priced")
    cost_estimated: bool = Field(False, description="`cost_usd` is a price-list figure, not the provider's own charge (#7331)")
    place: Optional[str] = None


class JobTree(BaseModel):
    """A job and everything under it: a run, its steps, their pages (`activity.jobs-are-a-tree`)."""

    id: str
    kind: str
    name: str
    subject: str
    # A page's document and what a person calls it (#5560, #5561): its file name (SM_NPQ_C01_004.jpg), not
    # its id; null for a run or a step, and for work on no file.
    document_id: Optional[str] = None
    display_name: Optional[str] = None
    # The multi-page file a page is a page of, and its name (#6441): the pane lists that file once, its pages under it;
    # null for a run, a step, and a page whose document is a file of its own.
    file_id: Optional[str] = None
    file_name: Optional[str] = None
    model: Optional[str] = None
    state: str
    reason: Optional[str] = None
    parent_id: Optional[str] = None
    # The details view's record (#5561): when it started and ended, as the engine recorded them (ISO 8601,
    # UTC); null when it has not started or not ended. Never filled with "now".
    started_at: Optional[str] = None
    finished_at: Optional[str] = None
    # Who or what started it ("automatic", "schedule:...", "read-again:<run>"; "workflow" for a run's own
    # rows), as the job row has it.
    started_by: Optional[str] = None
    # What a running row works on now, by name: its running child, and what that one works on.
    working_on: Optional[str] = None
    done: int = Field(description="pages (or other leaf jobs) under this one that are done")
    total: int = Field(description="pages (or other leaf jobs) under this one in all")
    failed: int = Field(0, description="pages (or other leaf jobs) under this one that failed; each says why")
    seconds: Optional[float] = Field(None, description="how long it took, start to finish (or until now)")
    tokens: int = Field(0, description="the model tokens used under this one")
    cost_usd: Optional[float] = Field(
        None, description="what its model calls cost, from the vendored price list; null unless every one is priced")
    cost_estimated: bool = Field(False, description=(
        "`cost_usd` includes a price-list figure, not only the provider's own charge: shown as \"estimated\" (#7331)"))
    unpriced_models: list[str] = Field(default_factory=list, description="models under it the price list does not know")
    places: dict[str, int] = Field(default_factory=dict, description=(
        "where the model calls under this one ran, and how many went to each place: this_mac, own_machine, "
        "provider (`ai.where.row-names-the-place`, #5582)"))
    # A workflow run's account (#5555): its status shows the same one. Its pages are what `done`,
    # `total` and `failed` count on the run's own node.
    account: Optional[RunAccount] = None
    # A recipe run's stage row (#6215): its timing, a batch's own when the stage ran over batches (each batch's job is a
    # row); null on any other row. The run status's `stages[].timing` holds the same figures.
    timing: Optional[StepTiming] = None
    # A recipe run's stages (#5576): every card of the run in order, those not started yet and those not run
    # included, each workflow stage with its run's account; null on any other job.
    stages: Optional[list[RecipeRunStep]] = None
    # The readers of a reading stage (#6134): on a recipe run's child that is a stage's main run, each reader the stage used by
    # kind of material (card id, name, where it runs, the sentence to show); empty on any other row.
    # The same readers are in the run status's `stages[].readers`, which the Activity stage row draws; this copy is for the tree view.
    readers: list[TreeReader] = Field(default_factory=list)
    # A recipe run that has ended: what it made (#5577, GET /api/recipes/project/runs/{id}/summary).
    summary: Optional[RecipeRunSummary] = None
    summary_unavailable: Optional[str] = Field(None, description=(
        "why `summary` is null for a recipe run that has ended: the summary could not be built just now (the rest of the tree "
        "is whole, and a later read tries again); null when the summary is there or the run has not ended"))
    target: Optional[str] = Field(None, description=(
        "what a run or step works on: its one file by name, else \"N files\"; null when it has no file (#7224, #7118)"))
    items: int = Field(0, description="the distinct files under a run or step (#7224, #7118)")
    steps_done: int = Field(0, description="a run's steps that are done (#7224, #7118)")
    steps_total: int = Field(0, description="a run's steps in all (#7224, #7118)")
    tools: list[TreeTool] = Field(default_factory=list, description=(
        "a page's Tools, the model calls it ran, in order (`activity.run.tree-steps-pages-tools`, #7118); empty on a run and a step"))
    children: list["JobTree"] = Field(default_factory=list)
    children_omitted: int = Field(0, description=(
        "children left out because the tree was asked for to a `depth`; this row's counts still include them"))


class BackgroundPauseRequest(BaseModel):
    paused: bool = Field(description="true pauses all background work; false resumes it")


class BackgroundModeRequest(BaseModel):
    mode: Literal["automatic", "started", "paused"] = Field(description=(
        "automatic: heavy work waits while the Mac is in use or on battery; started: it goes ahead anyway "
        "(memory and heat still hold it) until set back; paused: nothing that runs by itself starts"))


class BackgroundModeResponse(BaseModel):
    mode: Literal["automatic", "started", "paused"]


class BackgroundPauseResponse(BaseModel):
    paused: bool


class CleanupResponse(BaseModel):
    deleted: int
    older_than: str


class ActivityCleanupParams(BaseModel):
    days: int = Field(ge=1, le=365)


class ActivityDeleteParams(BaseModel):
    activity_id: str = Field(min_length=1)


class ActivityDeleteResponse(BaseModel):
    deleted: int
    activity_id: str


class ActivityStatsResponse(BaseModel):
    """Response model for activity statistics."""

    total_activities: int
    activities_by_type: dict[str, int]
    activities_by_level: dict[str, int]
    error_count: int
    warning_count: int
    avg_workflow_duration_ms: Optional[float] = None
    success_rate: float
    period_start: str
    period_end: str

    @classmethod
    def from_stats(cls, stats: ActivityStats) -> "ActivityStatsResponse":
        return cls(
            total_activities=stats.total_activities,
            activities_by_type=stats.activities_by_type,
            activities_by_level=stats.activities_by_level,
            error_count=stats.error_count,
            warning_count=stats.warning_count,
            avg_workflow_duration_ms=stats.avg_workflow_duration_ms,
            success_rate=stats.success_rate,
            period_start=stats.period_start.isoformat(),
            period_end=stats.period_end.isoformat(),
        )


# API Endpoints


@router.get("", response_model=ActivityListResponse)
async def list_activities(
    db: Database = Depends(get_library_database),
    types: Optional[str] = Query(None, description="Comma-separated activity types"),
    levels: Optional[str] = Query(
        None, description="Comma-separated levels (info,warning,error)"
    ),
    workflow_id: Optional[str] = None,
    batch_id: Optional[str] = None,
    thread_id: Optional[str] = None,
    since: Optional[str] = Query(None, description="ISO datetime string"),
    until: Optional[str] = Query(None, description="ISO datetime string"),
    search: Optional[str] = Query(None, description="Search in message text"),
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[ActivityResponse]:
    """
    Query historical activities with filtering.

    Supports filtering by type, level, workflow/batch/thread IDs, time range,
    and full-text search in messages.
    """
    tracker = get_activity_tracker(str(db.path))

    # Parse types
    type_list = None
    if types:
        try:
            type_list = [ActivityType(t.strip()) for t in types.split(",")]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid activity type: {e}")

    # Parse levels
    level_list = None
    if levels:
        try:
            level_list = [ActivityLevel(lvl.strip()) for lvl in levels.split(",")]
        except ValueError as e:
            raise HTTPException(status_code=400, detail=f"Invalid activity level: {e}")

    # Parse timestamps (handle ISO8601 with Z suffix)
    since_dt = None
    until_dt = None
    if since:
        try:
            since_dt = _parse_iso_to_naive_utc(since)
        except ValueError:
            raise HTTPException(
                status_code=400, detail="Invalid 'since' datetime format"
            )
    if until:
        try:
            until_dt = _parse_iso_to_naive_utc(until)
        except ValueError:
            raise HTTPException(
                status_code=400, detail="Invalid 'until' datetime format"
            )

    filter = ActivityFilter(
        types=type_list,
        levels=level_list,
        workflow_id=workflow_id,
        batch_id=batch_id,
        thread_id=thread_id,
        since=since_dt,
        until=until_dt,
        search=search,
        limit=limit,
        offset=offset,
    )

    activities = await tracker.query(filter)
    items = [ActivityResponse.from_activity(a) for a in activities]
    return ActivityListResponse(items=items, count=len(items))


@router.get("/recent", response_model=ActivityListResponse)
async def get_recent_activities(
    db: Database = Depends(get_library_database),
    limit: int = Query(50, ge=1, le=200),
) -> list[ActivityResponse]:
    """
    Get recent activities from memory buffer.

    This is faster than querying the database and useful for
    real-time dashboards.
    """
    tracker = get_activity_tracker(str(db.path))
    activities = tracker.get_recent(limit)
    return ActivityListResponse(items=[ActivityResponse.from_activity(a) for a in activities], count=len(activities))


def _reads_committed(route):
    """The poll's every read, on its worker threads too, is of what was committed: under a held writer it answers
    at once with what it has (#6178)."""
    @functools.wraps(route)
    async def answer(*args, **kwargs):
        with committed(kwargs.get("db")):
            return await route(*args, **kwargs)

    return answer


class ItemStates(BaseModel):
    """Which documents have work running or failed now (`activity.indicators.one-source`, #7119)."""

    items: dict[str, Literal["running", "failed"]] = Field(
        description="document id → `running` (the engine has work running on it, or on something under it) or `failed`; "
        "a document not listed has nothing running or failed")


@router.get("/item-states", response_model=ItemStates)
@single_flight
@_reads_committed
async def get_item_states(db: Database = Depends(get_library_database)) -> ItemStates:
    """The one source every "working" indicator reads (#7119): the job tree's page rows, a folder rolling up its contents."""
    from fichero_server.execution import jobs as job_queue

    return ItemStates(items=await asyncio.to_thread(job_queue.item_states, db))


@router.get("/jobs", response_model=BackgroundJobsResponse)
@single_flight
@_reads_committed
async def list_background_jobs(
    db: Database = Depends(get_library_database),
    archived: bool = Query(False, description="the ARCHIVED rows instead (Show Archived, `activity.pane.archive-old-runs`)"),
) -> BackgroundJobsResponse:
    """The SINGLE source of running background jobs, so every activity surface
    (toolbar popover AND full viewer) agrees (FIX 3). Merges:

    - the derivative/embed queue (embedding + importing/processing), from the
      live in-memory progress map; and
    - workflow runs (Kraken Detect Regions / HTR, transcription, …) that are
      RUNNING or recently FAILED — with the failure reason, so a run that died
      on "Kraken not installed" shows a clear FAILED entry instead of vanishing.

    Read-only and cheap (a point-in-time read + recent-run query + one CPU
    sample), so the UI can poll it without adding load of its own. Per-library,
    matching the rest of /activity.
    """
    from pathlib import Path as _Path

    from fichero_server.core.background_compute import (
        host_cpu_count,
        process_cpu_percent,
        process_energy_watts,
        process_tree_rusage,
    )
    from fichero_server.execution import throttle
    from fichero_server.importers import derivatives
    from fichero_server.importers.derivatives import background_jobs_snapshot

    library = str(_Path(db.path).parent)
    jobs = [BackgroundJob(**job) for job in background_jobs_snapshot(library)]
    if jobs:
        # The import's progress row waits when none of its stages runs, and says for what, as any
        # waiting row does (`activity.waiting-says-why`, #5606: it sat at 100 of 406 with no reason).
        from fichero_server.execution import jobs as job_queue

        # Off the loop (#5843): the read waits on the database's transaction gate behind a write.
        held = await asyncio.to_thread(
            job_queue.waiting_reason_of,
            db, [derivatives.THUMBNAIL_KIND, derivatives.EMBED_KIND, derivatives.NLP_KIND])
        if held:
            for job in jobs:
                job.state, job.reason = "waiting", held
        # Its children are the stages it holds, each with its count and the files it is on now (#6588).
        stages = await asyncio.to_thread(derivatives.stages_now, db, library)
        for job in jobs:
            job.stages = [StageCount(**stage) for stage in stages]

    # Workflow runs that are running, paused or recently failed. A completed run is not a
    # "job" the user needs to watch; a running, paused or failed one is.
    try:
        tracker = get_activity_tracker(str(db.path))
        runs = await tracker.store.list_workflow_runs(limit=50)
        from fichero_server.workflows.run_account import run_account
        from fichero_server.execution.jobs import paused_failure

        # A failed run whose pages were read again by a newer run (Retry, or Read Again) is that run's now: one
        # row, not two (`activity.retry.one-row`).
        from fichero_server.execution.jobs import read_again_runs

        read_again = await asyncio.to_thread(read_again_runs, db)
        for run in runs:
            status = (run.status or "").lower()
            if status == "failed" and run.thread_id in read_again:
                continue
            # A paused run is listed too (#5357): it waits for its Resume, after a relaunch as before.
            if status not in ("running", "paused", "failed"):
                continue
            # The run's account, the one its status shows (#5555): its pages done and in all, not the
            # saved timeline's last event (which read "total 0" for a fanned-out run).
            # A run whose account cannot be read still shows, with its own state and reason: a failed
            # run must never vanish from the list (FIX 3).
            try:
                account = await run_account(db, run.thread_id, run=run)
            except Exception as exc:  # noqa: BLE001 -- the row stands without its account; said in the log
                logger.warning("list_background_jobs: no account for run %s: %s", run.thread_id, exc)
                account = None
            current = account.pages_done if account else 0
            total = account.pages_total if account else 0
            # Its pages done, whatever its state: a failed run with no page done is at 0, not 100 (#5615).
            percent = current * 100.0 / total if total else 0.0
            jobs.append(
                BackgroundJob(
                    id=run.thread_id,
                    task_type="workflow",
                    name=run.workflow_name or "Workflow",
                    library=library,
                    current=current,
                    total=total,
                    percent=round(percent, 1),
                    state=status,
                    # A run paused by a cause, not a person (its project closed, #6596; the app quit), says which.
                    reason=(run.error or None) if status == "failed" or (status == "paused" and run.error)
                    else (account.waiting_reason if account else None),
                    account=account,
                    # A run without its end time still lists, with its reason: never vanish over a timestamp.
                    failed_at=_utc(getattr(run, "completed_at", None)) if status == "failed" else None,
                    finished_at=_run_finished_at(status, getattr(run, "completed_at", None)),
                    failure=_run_failure(run) if status == "failed" else (
                        (run.failure or await asyncio.to_thread(paused_failure, db, run.thread_id, run.error))
                        if status == "paused" else None),
                    runs_on=await asyncio.to_thread(_run_runs_on, db, run.thread_id),
                )
            )
    except Exception as exc:  # never let the jobs list fail over the workflow half
        logger.warning("list_background_jobs: workflow-run merge failed: %s", exc)

    # Queued jobs (the one job model, #5353): running, waiting (one row per kind, `total` = how
    # many wait) and recently failed, with why.
    from fichero_server.execution import jobs as job_queue

    from fichero_server.recipes.runner import KIND as RECIPE_KIND

    from fichero_server.recipes import runner as recipe_runner

    # Once per poll: the summary reads this one too. Off the loop (#5843): the reads wait on the transaction gate.
    listed = await asyncio.to_thread(job_queue.snapshot, db, archived=archived)
    recipe_statuses: dict[str, dict[str, Any]] = {}  # each live recipe run's status, read once for the list and the summary
    for row in listed:
        state, reason = row["state"], row["reason"]
        name, current, total = job_queue.kind_name(row["kind"]), 0, row["count"]
        if row.get("done"):  # one row for a whole kind of work: "12 of 41" (#5839)
            current, total = row["done"], row["done"] + row["count"]
        if row["kind"] == RECIPE_KIND and row["count"] == 1:
            # A recipe run's row says what its tree says, from the one place (#5606). A run whose stages
            # cannot be read still shows, with its row's own state and reason (FIX 3).
            try:
                state, reason, status = await _recipe_state(db, row["id"])
                recipe_statuses[row["id"]] = status
                current = _recipe_pages_done(status)
            except Exception as exc:  # noqa: BLE001 -- the row stands, and says its stages could not be read
                logger.warning("list_background_jobs: no status for recipe run %s: %s", row["id"], exc)
                reason = f"{reason or state}; its stages could not be read: {exc}"
            # Named by its recipe, with the pages it runs over (#5615), never its kind's id.
            name, pages = await asyncio.to_thread(recipe_runner.name_and_pages, db, row["id"])  # a database read
            total = pages if pages is not None else 0
            if row["id"] in recipe_statuses:
                total = _recipe_pages_in_all(recipe_statuses[row["id"]], total)
        # What ran on what (`activity.pane.row-says-what-ran-on-what`): the stages' trail and the model for a recipe run; the
        # count of pages for any row (a group row stands for many).
        stages = model = cost = estimate = None
        if row["id"] in recipe_statuses:
            from fichero_server.recipes import live_stages

            status = recipe_statuses[row["id"]]
            stages = [StageCount(**st) for st in live_stages.stage_counts(status)]
            _where, model = await _stage_where_and_model(db, row["id"])
            cost = live_stages.cost_so_far(status)
            estimate = _cost_estimate(cost, stages, state)
        elif row["count"] == 1:
            cost = await asyncio.to_thread(_job_cost, db, row["id"])  # a job of its own: its cloud calls' dollars, else null
            # Named as its tree names it, by its kind's own words when it has them (a kept export's folder and pages, #6588).
            name = await asyncio.to_thread(job_queue.listed_name, db, row["id"]) or name
        ran_on = RanOn(kind="pages" if total != 1 else "page", count=total)
        jobs.append(
            BackgroundJob(
                id=row["id"],
                task_type=row["kind"],
                name=name,
                library=library,
                current=min(current, total) if total else current,
                total=total,
                # What is done, whatever its state: a failed row with nothing done is at 0, not 100 (#5615).
                percent=(_recipe_bar_percent(recipe_statuses[row["id"]], row["id"]) if row["id"] in recipe_statuses
                         else round(current * 100.0 / total, 1) if total and current else 0.0),
                state=state,
                reason=reason,
                parent_id=row.get("parent_id"),
                run_id=row.get("run_id"),
                offer=job_queue.offer_for(row["kind"], state, reason),
                failed_at=_utc(row.get("failed_at")) if state == "failed" else None,
                finished_at=_utc(row.get("finished_at")),
                started_by=row.get("started_by"),
                blocked_by=row.get("blocked_by"), in_view=row.get("in_view", 0),
                remote=(remote := await asyncio.to_thread(_remote_row, db, row)),  # a database read
                ran_on=ran_on, stages=stages, model=model, cost_usd=cost, cost_estimate_usd=estimate,
                runs_on=_runs_on(row["kind"], remote, cost), lane=_lane_of(row["kind"]),
                # A row paused for a cause a person removes carries its fix, as a failed run does (#6588).
                failure=(await asyncio.to_thread(job_queue.paused_failure, db, row["id"], reason)
                         if state == "paused" and row["count"] == 1
                         else await asyncio.to_thread(job_queue.failed_failure, reason, row.get("detail")) if state == "failed" and row["count"] == 1 else None),
            )
        )

    # A workflow a recipe runs for one of its stages (Transcribe HTR for Read) is shown inside the recipe's row, not as a
    # second top-level row (#6125): its job is under the recipe run, or its status names it as a stage's run.
    owned: set[str] = set()
    for run_id, run_status in recipe_statuses.items():
        owned.update(st["child_id"] for st in run_status.get("steps", []) if st.get("child_id"))
        owned |= _run_ids_under(await asyncio.to_thread(job_queue.tree, db, run_id))  # off the loop (#5843)
    jobs = [j for j in jobs if not (j.task_type == "workflow" and j.id in owned)]

    # Off the loop (Fable review #2): the tree walk and the machine readings run subprocesses (ps, pmset).
    usage = await asyncio.to_thread(process_tree_rusage)  # once per poll, shared by memory and energy (#5358)
    jobs = order_for_activity(jobs)
    # The summary names every live run as a block; a run that is a live block is not also a row of the list
    # (`activity.summary.one-row-per-run-in-list`, #5960): the list is the queue, the background kinds and History.
    summary = await activity_summary(db, jobs, recipe_statuses)
    jobs = [j for j in jobs if not is_live_recipe_run(j)]
    return BackgroundJobsResponse(
        jobs=jobs,
        count=len(jobs),
        process_cpu_percent=process_cpu_percent(),
        process_memory_bytes=(usage or {}).get("memory_bytes"),
        process_energy_watts=process_energy_watts(usage),
        cpu_count=host_cpu_count(),
        paused=job_queue.is_paused(),
        mode=job_queue.mode(),
        machine=MachineState(**await asyncio.to_thread(throttle.machine_state)),
        summary=await asyncio.to_thread(_queue_summary, db, listed),
        activity=summary,
    )


def _queue_summary(db: Database, listed: list[dict[str, Any]]) -> Optional[QueueSummary]:
    from fichero_server.execution import jobs as job_queue

    said = job_queue.queue_summary(db, listed)
    return QueueSummary(**said) if said else None


@router.get("/jobs/kind/{kind}/items", response_model=QueuedItemListResponse)
async def list_queued_items(
    kind: str,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Database = Depends(get_library_database),
) -> QueuedItemListResponse:
    """The pages of one kind's row (`activity.window.expands-to-pages`, #5839): its queued jobs, each a line, in the
    order the lane will pick them, running first."""
    from fichero_server.execution import jobs as job_queue

    items = await asyncio.to_thread(job_queue.items_of_kind, db, kind, limit=limit, offset=offset)
    names = await asyncio.to_thread(_document_names, db, [i["subject"] for i in items])
    return QueuedItemListResponse(items=[QueuedItem(**i, name=names.get(i["subject"])) for i in items], count=len(items))


def _document_names(db: Database, ids: list[str]) -> dict[str, str]:
    """The names of the documents among `ids`, by id, in one read; an id that is no document is absent."""
    from fichero_server.execution import jobs as job_queue

    try:
        return job_queue.document_names(db, ids)
    except Exception as exc:  # noqa: BLE001 -- the items still list, unnamed
        logger.warning("queued items: no document names: %s", exc)
        return {}


@router.get("/jobs/{job_id}", response_model=JobTree)
@single_flight
@_reads_committed
async def get_job_tree(
    job_id: str,
    depth: Optional[int] = Query(None, ge=0, description=(
        "levels below this job to include (1: a run and its steps); every row keeps its rolled-up counts and "
        "says how many children it left out. Omitted: the whole tree, every page")),
    db: Database = Depends(get_library_database),
) -> JobTree:
    """One job and everything under it, with progress rolled up (`activity.jobs-are-a-tree`): a
    workflow run (its id is its thread id), its steps, and the pages each step handed to a lane,
    each with its state and why. A large run's pages are thousands of rows: an agent asks for a `depth`
    (`activity.job-tree-to-a-depth`, #5605)."""
    from fichero_server.execution import jobs as job_queue

    # A row that stands for many jobs (the import's "Processing imported pages", one kind's counted
    # waiting jobs) reads as a tree of its stages (`activity.details.what-it-works-on-now`, #5623).
    # Off the loop (#5843), and under a held writer what was committed (#6178).
    found = await asyncio.to_thread(
        lambda: job_queue.queue_tree(db, job_id) if job_queue.queue_of(job_id) else job_queue.tree(db, job_id))
    if found is None:
        raise HTTPException(status_code=404, detail=f"no job {job_id!r} in this project")
    if found["kind"] == "workflow":
        # A run's own node counts its pages from its account, the one its status shows (#5555): the
        # rows under its steps are lane work (a Kraken line, a model call), not pages, and a page read
        # without the lane has no row at all.
        from fichero_server.workflows.run_account import run_account

        account = await run_account(db, job_id)
        if account is not None:
            found["account"] = account
            # The account's pages, unless the rows under the run saw more: a sub-workflow's pages are in
            # its child run's checkpoint, and a step that failed outright never checkpointed its page.
            found.update(done=max(found["done"], account.pages_done), total=max(found["total"], account.pages_total),
                         failed=max(found["failed"], account.pages_failed))
            if account.waiting_reason and found["state"] in ("running", "waiting"):
                found["reason"] = account.waiting_reason
    elif found["kind"] == "run-a-recipe":
        await _recipe_run(db, found)
    if depth is not None:
        _cut(found, depth)
    # A waiting job under it says what the list says it waits for, from the one place (#5606), never the
    # reason an earlier scan left on its row. Only the rows returned are asked.
    def ask_waiting() -> None:
        for node in _walk(found):
            if node["state"] == "waiting" and node["kind"] not in job_queue.RUN_KINDS and node["kind"] != "run-a-recipe":
                now = job_queue.state_and_reason(db, node["id"])
                if now is not None:
                    node["reason"] = now[1]

    await asyncio.to_thread(ask_waiting)
    return JobTree.model_validate(found)


def _cut(node: dict[str, Any], depth: int) -> None:
    """Leave out the rows more than `depth` levels below `node`; the counts were rolled up before."""
    if depth == 0:
        node["children_omitted"], node["children"] = len(node["children"]), []
        return
    for child in node["children"]:
        _cut(child, depth - 1)


def _job_cost(db, job_id: str) -> Optional[float]:
    """The dollars of the cloud calls under one job (`activity.pane.cost-per-row-and-totals`, #6598): a call priced at $0 reads
    0.0 (free), local calls and a job with no calls read null. Calls recorded in each job's `detail["usage"]`."""
    from fichero_server.execution.jobs import RUN_KINDS
    from fichero_server.llm.usage import price_call

    try:
        rows = db.execute_fetchall(
            "WITH RECURSIVE t AS (SELECT id, kind, detail FROM jobs WHERE id = ? "
            "UNION ALL SELECT j.id, j.kind, j.detail FROM jobs j JOIN t ON j.parent_id = t.id) "
            f"SELECT detail FROM t WHERE detail IS NOT NULL AND kind NOT IN ({', '.join('?' * len(RUN_KINDS))})",
            [job_id, *RUN_KINDS], committed=True)
        calls = [price_call(u) for (detail,) in rows for u in (json.loads(detail) or {}).get("usage", [])]
    except Exception as exc:  # noqa: BLE001 -- the row stands without its cost
        logger.warning("list_background_jobs: no cost for job %s: %s", job_id, exc)
        return None
    cloud = [c.cost_usd for c in calls if c.priced and not c.free]
    return round(sum(cloud), 4) if cloud else None


def _cost_estimate(spent: Optional[float], stages: "list[StageCount]", state: str) -> Optional[float]:
    """What a live run may still cost, at its own pace: the running stage's spent-per-page times its pages left; None when
    nothing priced has been spent yet, the run has ended, or no stage runs (`activity.pane.cost-per-row-and-totals`)."""
    if not spent or state not in ("running", "waiting", "paused"):
        return None
    running = next((s for s in stages if s.state == "running" and s.done > 0 and s.total > s.done), None)
    if running is None:
        return None
    return round(spent / running.done * (running.total - running.done), 4)


def _recipe_progress(status: dict[str, Any], pages: int) -> tuple[int, int]:
    """(done, in all) a recipe run's row shows: THE numbers its Details show for the stage working now (#6125, owner
    2026-10-25: a row read "0 of 23" while Details read the Read stage "20 of 20"). The stage working is the running
    workflow stage with its account; the row reads its pages done and in all. With none running: the least of the stages'
    pages and 0 while a stage has not started (`activity.run.pages-counted-once`, #5959: 92 pages over three stages
    never read "184 of 276"), over the run's own pages or the most any stage has."""
    stages = [s for s in status["steps"] if s.get("card") == "workflow"]
    running = next((s for s in stages if s.get("state") == "running" and s.get("account") is not None), None)
    if running is not None:
        return running["account"].pages_done, running["account"].pages_total
    total = max([pages, *(s["account"].pages_total for s in status["steps"] if s.get("account") is not None)])
    if not stages or any(s.get("account") is None for s in stages):
        return 0, total
    return min(s["account"].pages_done for s in stages), total


_BAR_HIGH: dict[str, float] = {}  # run id -> the highest bar shown; a step put back to running for the next batch starts a new account


def _recipe_bar_percent(status: dict[str, Any], run_id: Optional[str] = None) -> float:
    """A recipe run's bar (`activity.run.bar-never-goes-back`, #7208): (finished steps + the working step's pages done /
    pages in all) over the number of steps. A done, partial or skipped step is finished; any other state with an account
    (running, paused, stopping, retrying) counts its fraction. It only rises: a step the runner puts back to running for
    the next batch (its account then covers the new batch) never lowers what the run's row already showed. It claims no
    page count; the row's words name the step and its own pages, which may restart per step."""
    steps = status["steps"]
    if not steps:
        return 0.0
    got = 0.0
    for step in steps:
        account = step.get("account")
        if step.get("state") in ("done", "partial", "skipped"):
            got += 1
        elif account is not None and account.pages_total:
            got += min(account.pages_done, account.pages_total) / account.pages_total
    bar = round(got * 100.0 / len(steps), 1)
    if run_id is None:
        return bar
    if len(_BAR_HIGH) > 512 and run_id not in _BAR_HIGH:
        _BAR_HIGH.pop(next(iter(_BAR_HIGH)))
    _BAR_HIGH[run_id] = bar = max(bar, _BAR_HIGH.get(run_id, 0.0))
    return bar


def _recipe_pages_done(status: dict[str, Any]) -> int:
    """A recipe run's pages done on its row (see `_recipe_progress`)."""
    return _recipe_progress(status, 0)[0]


def _recipe_pages_in_all(status: dict[str, Any], pages: int) -> int:
    """The run's pages in all on its row (see `_recipe_progress`): the running stage's, else the most any one stage has."""
    return _recipe_progress(status, pages)[1]


def _run_ids_under(tree: Optional[dict[str, Any]]) -> set[str]:
    """The ids of every job under a job tree's root: the workflow runs a recipe run started, whether or not its status has
    tied them to a stage yet."""
    out: set[str] = set()
    for child in (tree or {}).get("children") or []:
        out.add(child["id"])
        out |= _run_ids_under(child)
    return out


async def _recipe_state(db: Database, job_id: str) -> tuple[str, Optional[str], dict[str, Any]]:
    """A recipe run's state and reason, THE one derivation its row in the list and its tree both show (#5606):
    the row's own (`jobs.state_and_reason`: a waiting run says what it waits for as every waiting row does),
    and, while it runs, what its running stage waits for. Also its status with the stages' accounts, and under `paused_failure` the failure of the step run it is parked on
    when that run paused for a cause (`run_view.parked_failure`), which its reason then names."""
    from fichero_server.execution import jobs as job_queue
    from fichero_server.recipes import run_view, runner

    # Off the loop (#5843): `runner.status` reads the library's rows and waits on the transaction gate behind a write.
    status = await run_view.with_accounts(db, await asyncio.to_thread(runner.status, db, job_id))
    state, reason = await asyncio.to_thread(job_queue.state_and_reason, db, job_id) or (status["state"], status["reason"])
    if state == "running":
        # What it waits for, else the stage in words with its pages (#6125), not the stored "Running step 2 of 5".
        reason = status["waiting_for"] or status["reason"] or reason
    status["paused_failure"] = None
    if reason == job_queue.PAUSED_WITH_RUN:
        # Parked on a step whose run paused for a cause: the run says the cause, as that step's own row does (#6354).
        status["paused_failure"] = parked = await run_view.parked_failure(db, job_id, status)
        if parked and parked.get("row_words"):
            reason = f"Paused: {parked['row_words']}"
    return state, reason, status


async def _recipe_run(db: Database, found: dict[str, Any]) -> None:
    """A recipe run's node (#5576, #5577): its stages in order, each workflow stage with its run's account (the
    one that run's own node shows), its state and reason as its row in the list has them (`_recipe_state`),
    and, once it has ended, what it made."""
    from fichero_server.recipes import run_view

    found["state"], found["reason"], status = await _recipe_state(db, found["id"])
    found["stages"] = status["steps"]
    accounts = {s["child_id"]: s["account"] for s in status["steps"] if s.get("account") is not None}
    readers = {s["child_id"]: s["readers"] for s in status["steps"] if s.get("child_id") and s.get("readers")}
    timings = {}
    for s in status["steps"]:
        t = s.get("timing")
        if t is not None:
            timings.update({b.job_id: b for b in t.batches} if t.batches else {s["child_id"]: t})
    for child in found["children"]:
        if child["id"] in readers:  # the stage reads with a reader per kind: the row names each (#6134)
            child["readers"] = [dict(r) if isinstance(r, dict) else r.model_dump() for r in readers[child["id"]]]
        if child["id"] in timings:
            child["timing"] = timings[child["id"]]
        account = accounts.get(child["id"])
        if account is not None:
            child["account"] = account
            child.update(done=max(child["done"], account.pages_done), total=max(child["total"], account.pages_total),
                         failed=max(child["failed"], account.pages_failed))
    if found["children"]:  # the roll-up, again, over the stages' own counts
        for key in ("done", "total", "failed"):
            found[key] = sum(c[key] for c in found["children"])
    if found["state"] in ("done", "failed", "cancelled"):
        try:
            found["summary"] = await run_view.summary(db, found["id"])
        except Exception as exc:  # noqa: BLE001 -- a summary that raises must not fail the tree read (`activity.summary.never-fails-the-tree`, #6001)
            logger.warning("the summary of run %s could not be built: %s", found["id"], exc, exc_info=True)
            found["summary"] = None
            found["summary_unavailable"] = "The summary could not be built just now; it is tried again on the next read."


class JobLogLine(BaseModel):
    """One line the engine wrote for a job or a job under it (#5561)."""

    timestamp: Optional[str] = Field(None, description="ISO 8601, UTC; null for what a row waits for now")
    level: str = Field(description="info, warning or error")
    message: str
    job_id: str = Field(description="the row the line is about: the job asked for or one under it")
    detail: Literal["person", "developer"] = Field(
        "person", description="person: a page or stage done or failed, the person's log; developer: the debug lines "
        "(Node started, a row's start, what a row waits for now, a server's output), off unless asked for")


class JobLog(BaseModel):
    """The log of one job and the jobs under it, newest last (`activity.details.log-filtered-newest-last`)."""

    job_id: str
    lines: list[JobLogLine] = Field(default_factory=list)


#: The most lines a job's log returns: the newest are kept.
_JOB_LOG_LIMIT = 1000


_DEBUG_EVENT = re.compile(r"^Node '.*' (started|completed in \d+ms)$")


def _event_detail(level: str, message: str) -> str:
    """An activity event is the person's unless it is a debug line ("Node 'x' started", "completed in 12ms")."""
    return "developer" if level == "debug" or _DEBUG_EVENT.match(message) else "person"


#: What Problems shows (`activity.log.problems-first`, #5960): the warnings, errors and criticals.
_PROBLEM_LEVELS = frozenset({"warning", "error", "critical"})


def problem_lines(lines: list["JobLogLine"]) -> list["JobLogLine"]:
    """Only the warnings and errors, in the order given (newest last when the log is)."""
    return [line for line in lines if line.level in _PROBLEM_LEVELS]


def event_page(metadata: Optional[dict[str, Any]]) -> Optional[str]:
    """The page an activity event is about (`document_id`, else `file_path`), None for an event about no page."""
    meta = metadata or {}
    return meta.get("document_id") or meta.get("file_path") or None


def one_event_per_page(events: list[Any]) -> list[Any]:
    """The events a person's log keeps (`activity.log.one-line-per-page`, #5960): an event about a page is one line for a (node, page,
    level), however many times the lanes wrote it; an event about no page is kept as it is. Order is kept."""
    seen: set[tuple[Optional[str], str, str]] = set()
    kept = []
    for event in events:
        page = event_page(event.metadata)
        if page is not None:
            key = (event.node_id, str(page), str(getattr(event.level, "value", event.level)))
            if key in seen:
                continue
            seen.add(key)
        kept.append(event)
    return kept


def person_lines(lines: list["JobLogLine"]) -> list["JobLogLine"]:
    """The person's log (`activity.log.persons-log`): only person lines, and no sentence twice for the same row."""
    seen: set[tuple[str, str]] = set()
    kept = []
    for line in lines:
        if line.detail != "person" or (line.job_id, line.message) in seen:
            continue
        seen.add((line.job_id, line.message))
        kept.append(line)
    return kept


def _job_rows_log(node: dict[str, Any], stage: Optional[str] = None, seen: Optional[set[tuple[Optional[str], str]]] = None
                  ) -> list[JobLogLine]:
    """The lines a job's own row says, and the rows under it: it started, how it ended, what it waits for.

    Keyed by (stage, page) (`activity.log.one-line-per-page`, #5960): a stage says its start and end once, and a page says only that it
    failed, once for the stage; a page that merely finished says nothing, however many step rows the lanes handled it in."""
    seen = set() if seen is None else seen
    name = node.get("display_name") or node.get("name") or node["id"]
    page = node.get("document_id")
    lines = []
    if page is None and node.get("started_at"):
        lines.append(JobLogLine(timestamp=node["started_at"], level="info", message=f"Started {name}",
                                job_id=node["id"], detail="developer"))
    state, reason = node.get("state") or "", node.get("reason")
    ended = {"done": ("info", f"Done: {name}"),
             "failed": ("error", f"Failed: {name}: {reason or 'no reason recorded'}"),
             "cancelled": ("warning", f"Stopped: {name}" + (f": {reason}" if reason else ""))}.get(state)
    if page is not None and ended is not None and (state != "failed" or (stage, page) in seen):
        ended = None  # a page's Done is no line; its failure is one line a stage
    if page is not None and state == "failed":
        seen.add((stage, page))
    if ended is not None:
        lines.append(JobLogLine(timestamp=node.get("finished_at"), level=ended[0], message=ended[1],
                                job_id=node["id"]))
    elif reason and page is None:
        # A held row says why, to the person (decision 27: a row that ran is never "nothing written"); paused is a warning,
        # something the person can fix, so Problems shows it too (#6588).
        lines.append(JobLogLine(timestamp=None, level="warning" if state == "paused" else "info",
                                message=f"{state.capitalize()}: {name}: {reason}", job_id=node["id"],
                                detail="person" if state == "paused" else "developer"))
    below = node["id"] if node.get("kind") in ("workflow", "run-a-recipe") else stage
    for child in node.get("children", []):
        lines.extend(_job_rows_log(child, below, seen))
    return lines


def _walk(node: dict[str, Any]):
    yield node
    for child in node.get("children", []):
        yield from _walk(child)


def _event_threads(node: dict[str, Any], wanted: dict[str, Optional[set[str]]]) -> None:
    """The runs whose events belong to this job: a run's whole thread, a step's own node of its run."""
    if node["kind"] == "workflow":
        wanted[node["id"]] = None
    elif node["kind"] == "workflow-step" and ":" in node["id"]:
        thread, step = node["id"].rsplit(":", 1)
        if thread not in wanted:
            wanted[thread] = set()
        if wanted[thread] is not None:
            wanted[thread].add(step)
    for child in node.get("children", []):
        _event_threads(child, wanted)


class RunPageState(BaseModel):
    """One PAGE of a run (`activity.run.page-states`, #5960)."""

    document_id: str
    name: str = Field(description="what a person calls the page: its file name")
    state: Literal["done", "running", "waiting", "failed"] = Field(
        description="in the stage asked for, else the worst of its stages")
    reason: Optional[str] = Field(None, description="at most one: why it failed, or what it waits for")
    stages: dict[str, str] = Field(default_factory=dict, description="its state in each stage, by Set Up's stage id")


class RunPageStates(BaseModel):
    job_id: str
    stage: Optional[str] = None
    total: int = Field(description="pages in all for this stage, whatever page was asked for")
    offset: int = 0
    items: list[RunPageState] = Field(default_factory=list)


#: A run's page list, built once and shared by the pages of one read (the grid pages through it a request at a time, and each
#: build is the whole job tree): (monotonic time it was built, the list), by (library, run, stage).
_PAGE_LISTS: dict[tuple[str, str, Optional[str]], tuple[float, list[dict[str, Any]]]] = {}
_PAGE_LIST_SECONDS = 2.0


async def _run_page_list(db: Database, job_id: str, stage: Optional[str]) -> list[dict[str, Any]]:
    """`page_states` over the run's tree, built once for every request within a couple of seconds.

    ponytail: a time window, not an invalidation: the grid reads a moving run, and two seconds old is the same page."""
    import time

    from fichero_server.api.routes.system.activity_pages import page_states

    key, now = (str(db.path), job_id, stage), time.monotonic()
    held = _PAGE_LISTS.get(key)
    if held is not None and now - held[0] < _PAGE_LIST_SECONDS:
        return held[1]
    tree = (await get_job_tree(job_id=job_id, depth=None, db=db)).model_dump()
    # The grid reads in sidebar order, as done-in-order counts (#6186); the project's order is read off the loop.
    pages = page_states(tree, stage, order=await asyncio.to_thread(db.unit_of_work_ids))
    for old_key in [k for k, (built, _) in _PAGE_LISTS.items() if now - built >= _PAGE_LIST_SECONDS]:
        del _PAGE_LISTS[old_key]
    _PAGE_LISTS[key] = (now, pages)
    return pages


@router.get("/jobs/{job_id}/pages", response_model=RunPageStates)
async def get_run_page_states(
    job_id: str,
    stage: Optional[str] = Query(None, description="a Set Up stage id (read, find-lines, ...); omitted: every stage"),
    offset: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=2000),
    db: Database = Depends(get_library_database),
) -> RunPageStates:
    """One entry per PAGE of a run with its state in each stage, in reading order, paged (`activity.run.page-states`,
    #5960): the page grid's read, instead of the thousands of step rows under `GET /jobs/{id}`."""
    pages = await _run_page_list(db, job_id, stage)
    return RunPageStates(job_id=job_id, stage=stage, total=len(pages), offset=offset,
                         items=[RunPageState.model_validate(page) for page in pages[offset:offset + limit]])


@router.get("/jobs/{job_id}/failed-pages", response_model=RunPageStates)
async def get_run_failed_pages(
    job_id: str,
    stage: Optional[str] = Query(None, description="a Set Up stage id; omitted: a page that failed in any stage"),
    offset: int = Query(0, ge=0),
    limit: int = Query(200, ge=1, le=2000),
    db: Database = Depends(get_library_database),
) -> RunPageStates:
    """Every failed page of a run with its one reason, paged (`activity.run.failed-pages-paged`, #5960): the account lists the first ten;
    this is the rest, so "and 14 more" is never the only answer."""
    from fichero_server.api.routes.system.activity_pages import failed_only

    pages = failed_only(await _run_page_list(db, job_id, stage))
    return RunPageStates(job_id=job_id, stage=stage, total=len(pages), offset=offset,
                         items=[RunPageState.model_validate(page) for page in pages[offset:offset + limit]])


@router.get("/jobs/{job_id}/log", response_model=JobLog)
async def get_job_log(
    job_id: str,
    detail: Literal["person", "developer"] = Query("person", description="developer adds the debug lines"),
    level: Literal["all", "problems"] = Query("all", description="problems: warnings and errors only, newest last"),
    db: Database = Depends(get_library_database),
) -> JobLog:
    """The log of one row of Activity and the rows under it, newest last (#5561): what the engine wrote for
    a run (its activity events), for a step (the events of its node), and what each job's own row says (it
    started, it failed and why, it waits and for what). Nothing about another row."""
    from fichero_server.execution import jobs as job_queue

    found = await asyncio.to_thread(
        lambda: job_queue.queue_tree(db, job_id) if job_queue.queue_of(job_id) else job_queue.tree(db, job_id))
    if found is None:
        raise HTTPException(status_code=404, detail=f"no job {job_id!r} in this project")
    lines = _job_rows_log(found)
    wanted: dict[str, Optional[set[str]]] = {}
    _event_threads(found, wanted)
    rows = {node["id"] for node in _walk(found)}
    tracker = get_activity_tracker(str(db.path))
    for thread, steps in wanted.items():
        for event in one_event_per_page(await tracker.query(ActivityFilter(thread_id=thread, limit=_JOB_LOG_LIMIT))):
            if steps is not None and event.node_id not in steps:
                continue
            when = event.timestamp
            when = when.replace(tzinfo=timezone.utc) if when.tzinfo is None else when.astimezone(timezone.utc)
            error = f": {event.error}" if event.error and event.error not in event.message else ""
            level = event.level.value if isinstance(event.level, ActivityLevel) else str(event.level)
            lines.append(JobLogLine(
                timestamp=when.isoformat(), level=level, message=event.message + error,
                detail=_event_detail(level, event.message),
                # A node with no row of its own (the builder's routing) is the run's line.
                job_id=row if (row := job_queue.step_id(thread, event.node_id or "")) in rows else thread))

    # What a row's work kept (a server's output) and, for a paused row, the raw text behind its words (decision 27): a
    # database read, off the loop.
    for row, entry in await asyncio.to_thread(job_queue.logged_lines, db, list(rows)):
        lines.append(JobLogLine(timestamp=entry.get("at"), level=str(entry.get("level") or "info"),
                                message=str(entry["message"]), job_id=row, detail="developer"))

    def order(line: JobLogLine) -> tuple[int, datetime]:
        # A line with no time (what a row waits for now) is the newest.
        if line.timestamp is None:
            return (1, datetime.min)
        return (0, _parse_iso_to_naive_utc(line.timestamp))

    lines.sort(key=order)
    if detail == "person":
        lines = person_lines(lines)
    if level == "problems":
        lines = problem_lines(lines)
    return JobLog(job_id=job_id, lines=lines[-_JOB_LOG_LIMIT:])


@router.post("/jobs/{job_id}/bug-report", response_model=BugReport)
async def post_job_bug_report(job_id: str, request: Optional[BugReportRequest] = None,
                              db: Database = Depends(get_library_database)) -> BugReport:
    """The bug report for a failed workflow run (`run.fail.bug-report-route`, #6354): a title, a plain-text body and two attachments
    (`run.json`, `log.txt`), built here so the app, the CLI and an agent send the same one, with what is private taken out
    (`llm/failure.redact`). Builds and answers; sends nothing. The body is optional: the app names its version and build there, and
    the report carries them. 404 when the project has no such run, 409 (in words) when the run did not fail."""
    from fichero_server.api.routes.system import bug_report
    from fichero_server.core import engine_log

    run = await get_activity_tracker(str(db.path)).store.get_workflow_run(job_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"no workflow run {job_id!r} in this project")
    if run.status != "failed" or not run.failure:
        raise HTTPException(status_code=409, detail="This run did not fail, so there is nothing to report. A bug report is for a run that stopped.")
    problems = await get_job_log(job_id, "person", "problems", db)
    path = os.environ.get("FICHERO_ENGINE_LOG_PATH", "").strip()
    trace = None
    if run.failure.get("kind") == "unexpected" and path:
        trace = await asyncio.to_thread(engine_log.traceback_for_run, Path(path), job_id)
    _model, where = await _stage_where_and_model(db, job_id)
    return await asyncio.to_thread(
        bug_report.build_report, run, [f"{x.timestamp} {x.level} {x.message}" for x in problems.lines], traceback=trace,
        env=await asyncio.to_thread(bug_report.environment), where=where, app=request,
        names=await asyncio.to_thread(bug_report.private_names, db))


@router.put("/jobs/paused", response_model=BackgroundPauseResponse)
async def set_background_paused(
    request: BackgroundPauseRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> BackgroundPauseResponse:
    """Pause or resume ALL background work on this Mac (`activity.pause.global`). Kept across
    relaunch. While paused nothing is started by the queue; a job already running finishes."""
    result = registry.invoke(db, "background.pause", {"paused": request.paused}, ctx)
    return BackgroundPauseResponse.model_validate(result.result)


@router.put("/jobs/mode", response_model=BackgroundModeResponse)
async def set_background_mode(
    request: BackgroundModeRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> BackgroundModeResponse:
    """The Start / Stop control (`activity.mode.start-stop`, #5621), for the whole Mac: `started` lets
    waiting work go ahead although the person is at the Mac or it is on battery (memory and heat still
    hold it, and heavy work still runs one job at a time while memory is busy) until set back to
    `automatic`; `paused` pauses all background work. Kept across relaunch."""
    result = registry.invoke(db, "background.mode", {"mode": request.mode}, ctx)
    return BackgroundModeResponse.model_validate(result.result)


class RunControlsResponse(BaseModel):
    ids: list[str] = Field(description="the rows the control acted on")
    count: int
    runs_resumed: list[str] = Field(default_factory=list, description="Continue All: the paused workflow runs resumed")


class RunControlsParams(BaseModel):
    pass


@router.post("/pause-all", response_model=RunControlsResponse)
async def pause_all(
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> RunControlsResponse:
    """Pause All (`activity.window.run-controls`, #6588): every running and waiting piece of work of this project, a
    person's runs too, pauses as its own Pause does, and background work is paused so nothing new starts. One undo step;
    Continue All lets go exactly what it held."""
    result = registry.invoke(db, "activity.pause_all", {}, ctx)
    return RunControlsResponse.model_validate(result.result)


@router.post("/continue-all", response_model=RunControlsResponse)
async def continue_all(
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> RunControlsResponse:
    """Continue All, the Play of the window's Play/Pause: the work Pause All held goes on (a workflow run from its
    checkpoint), background work is let go; a row a person paused by hand stays paused."""
    result = registry.invoke(db, "activity.continue_all", {}, ctx)
    return RunControlsResponse.model_validate(result.result)


@router.post("/stop-all", response_model=RunControlsResponse)
async def stop_all(
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> RunControlsResponse:
    """Stop All (`activity.window.run-controls`): every running, waiting and paused piece of work of this project stops as
    its own Stop does; what it did is kept, and Retry runs it again. Not undoable."""
    result = registry.invoke(db, "activity.stop_all", {}, ctx)
    return RunControlsResponse.model_validate(result.result)


class ModelFailure(BaseModel):
    """The newest failure on a model today (`models.row.using-now-and-last-failed`): the row's words and the button of its fix."""

    words: str
    kind: Optional[str] = Field(default=None, description="the failure kind; null when the reason keeps its own words")
    button: Optional[str] = Field(default=None, description="the first action of the failure's fix, e.g. retry, open-settings")
    at: Optional[str] = Field(default=None, description="when the job ended, ISO 8601 UTC")


class ActivityModel(BaseModel):
    """One model of the Models tree (`activity.window.models-tree`, #6588)."""

    id: str
    name: str
    place: Literal["this-mac", "remote", "cloud"]
    provider: str
    loaded: bool = Field(description="held in memory now")
    active: bool = Field(description="a page or call on it is in flight now")
    memory_bytes: Optional[int] = Field(default=None, description="what it holds in memory; null when nothing measures it")
    memory_estimated: bool = Field(default=False, description="memory_bytes is the size its load is given, not measured")
    running: int = 0
    pages_today: int = 0
    calls_today: int = 0
    seconds_today: float = 0.0
    size_bytes: Optional[int] = Field(default=None, description="on disk, an installed model; null when nothing measures it")
    licence: Optional[str] = Field(default=None, description="the catalogue card's licence, as it names it")
    fits_here: Optional[Literal["yes", "tight", "no"]] = Field(
        default=None, description="from the one memory rule against this Mac's memory; null when nothing sizes the model")
    needs_bytes: Optional[int] = Field(default=None, description="what loading it asks of this Mac")
    fits_note: Optional[str] = Field(default=None, description="the engine's words for the fit")
    unload_to_fit: list[str] = Field(default_factory=list, description="loaded idle models whose unloading frees memory, when it does not fit")
    account: Optional[Literal["ready", "needs-key", "not-reachable"]] = Field(
        default=None, description="its place's account, from a probe or the key a call uses; null on this Mac and where nothing probes")
    using_now: list[str] = Field(default_factory=list, description="the kinds of job running on it now")
    last_failed: Optional[ModelFailure] = None
    model_type: Optional[str] = Field(default=None, description="an installed model's runtime in the local-models routes; null otherwise")
    model_id: Optional[str] = Field(default=None, description="an installed model's id in the local-models routes; null otherwise")


class ActivityPlace(BaseModel):
    """A place work can run, set up whether used or not (owner 2026-11-16): this Mac, another Mac by its address, a
    cluster by its name, a cloud provider. `provider` is its node under the place, as a model's provider is."""

    place: Literal["this-mac", "remote", "cloud"]
    provider: str
    account: Optional[Literal["ready", "needs-key", "not-reachable"]] = Field(
        default=None, description="from a probe or the key a call uses; null where nothing probes")
    egress: Literal["this-mac", "own-machine", "provider", "institution"] = Field(
        default="this-mac", description="where its data goes, from the address: this Mac, a machine of the person's own, the provider, the institution")
    calls_in_flight: Optional[int] = Field(default=None, description="calls to this cloud provider holding a slot now; null off the cloud")
    calls_cap: Optional[int] = Field(default=None, description="how many calls to it may be in flight (lowered by an in-flight-budget answer); null off the cloud")
    credit: Optional[ModelFailure] = Field(
        default=None, description="the newest no-credit, key-refused or rate-limited failure today on one of its models; null when none")
    probe: Optional[ProviderAccountResponse] = Field(
        default=None, description="the provider's account from its last probe (balance and limits where its API offers them); null before one")


class LaneLoad(BaseModel):
    lane: str
    busy: int = Field(description="this project's jobs running in it now")
    width: int = Field(description="how many it runs at once")


class ThisMac(BaseModel):
    """This Mac, measured (`activity.resources.everything-measured`): null where nothing measures it, never 0."""

    memory_used_bytes: Optional[int] = None
    memory_total_bytes: Optional[int] = None
    processor_percent: Optional[float] = Field(default=None, description="the last minute's load over all its cores, % (capped at 100)")
    fichero_bytes: Optional[int] = Field(default=None, description="memory the engine and its child processes hold (RSS); null when not measured")
    gpu: Optional[str] = Field(default=None, description="the GPU as the chip names it; null when nothing names it")
    lanes: list[LaneLoad] = Field(default_factory=list)


class TrainedModel(BaseModel):
    """A model trained in this project, a row under This Mac › Trained here (`models.trained.are-rows`)."""

    id: str
    name: str
    kind: str
    place: Literal["this-mac"] = "this-mac"
    section: str = Field(description="the sidebar section it sits under: Trained here")
    trained_at: Optional[str] = None
    trained_where: Optional[str] = Field(default=None, description="where it was trained, as its card says")
    scores: Optional[dict[str, Any]] = Field(default=None, description="its newest held-out evaluation; null when none was run")
    size_bytes: Optional[int] = None
    runs_on: list[dict[str, Any]] = Field(default_factory=list, description="the builds it has and where each can run")
    lives: Optional[str] = Field(default=None, description="project, global or both")
    ground_truth: Optional[dict[str, Optional[int]]] = Field(
        default=None, description="pages, lines, lines_checked_by_a_person and held_out_pages it was trained on; null when its card keeps none")
    not_for_release: bool = Field(description="its training data forbids publishing it")


class ActivityModelsResponse(BaseModel):
    models: list[ActivityModel] = Field(default_factory=list)
    trained: list[TrainedModel] = Field(default_factory=list, description="the models trained in this project")
    places: list[ActivityPlace] = Field(default_factory=list, description="every place set up, used or not")
    this_mac: Optional[ThisMac] = None
    providers: Optional[ProviderListResponse] = Field(
        default=None, description="the providers list (`GET /api/providers`), read by the engine into this answer")
    catalog: Optional[ProviderCatalogListResponse] = Field(
        default=None, description="the providers catalog (`GET /api/providers/catalog`), read into this answer")
    clusters: Optional[HpcClusterListResponse] = Field(
        default=None, description="the clusters list (`GET /api/hpc/clusters`), read into this answer")


@router.get("/models", response_model=ActivityModelsResponse)
async def activity_models(
    db: Database = Depends(get_library_database),
    app_db: AppDatabase = Depends(get_app_database),
) -> ActivityModelsResponse:
    """The Models tree (`activity.window.models-tree`, `activity.resources.everything-measured`, #6588): every model this
    project used today, the engine holds now or this Mac has installed, by place (this Mac, remote, cloud) and provider,
    loaded or not, active or not, its memory where measured, today's pages, calls and seconds; every place set up; and the
    providers list, the catalog and the clusters list, so the window reads one route (`models.window.one-list`)."""
    from fichero_server.api.routes.ai.hpc import cluster_list_answer
    from fichero_server.api.routes.ai.providers import catalog_answer, provider_list_answer
    from fichero_server.workflows.activity_models import (
        add_credit, chosen_cloud_models, installed_embedders, models, places, this_mac, trained_rows,
    )

    listed = await asyncio.to_thread(places)
    found = await asyncio.to_thread(lambda: models(db, accounts={(p["place"], p["provider"]): p["account"] for p in listed},
                                                   chosen=chosen_cloud_models(), embedders=installed_embedders()))
    add_credit(listed, found)
    return ActivityModelsResponse(models=[ActivityModel(**m) for m in found],
                                  trained=[TrainedModel(**t) for t in await asyncio.to_thread(trained_rows, db)],
                                  places=[ActivityPlace(**p) for p in listed],
                                  this_mac=ThisMac(**await asyncio.to_thread(this_mac, db)),
                                  providers=await asyncio.to_thread(provider_list_answer, app_db),
                                  catalog=await asyncio.to_thread(catalog_answer),
                                  clusters=await asyncio.to_thread(cluster_list_answer, app_db))


class RunSettingsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pages_at_once: Optional[int] = None
    threads: Optional[int] = None
    batch_size: Optional[int] = None
    device: Optional[str] = None


class RunSettingsParams(BaseModel):
    runtime: str
    values: dict[str, Any]


class RunSettingsResponse(BaseModel):
    settings: dict[str, Any] = Field(description="every knob of the runtime; null where the engine's own rule applies")
    cost: dict[str, Any] = Field(description="memory_bytes the settings ask of this Mac; seconds_per_page null (not measured)")
    defaults: dict[str, dict[str, Any]] = Field(default_factory=dict, description="per knob, what Auto means on this Mac now: `value` and `reason`")
    script_heights: dict[str, Any] = Field(default_factory=dict, description="the line finder's measured network height and base per script (read-only)")


def _run_settings_answer(runtime: str) -> RunSettingsResponse:
    from fichero_server.llm import model_run_settings as mrs

    try:
        values = mrs.run_settings(runtime)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"No run settings for {runtime}") from None
    return RunSettingsResponse(settings=values, cost=mrs.cost(runtime, values), defaults=mrs.defaults(runtime),
                               script_heights=mrs.script_heights())


@router.get("/models/run-settings/{runtime}", response_model=RunSettingsResponse,
            dependencies=[Depends(_require_authenticated_or_bootstrap)])
async def get_run_settings(runtime: str) -> RunSettingsResponse:
    """The run settings of a local runtime (`models.settings.run-knobs`, #6588) and what they cost this Mac."""
    return await asyncio.to_thread(_run_settings_answer, runtime)


@router.put("/models/run-settings/{runtime}", response_model=RunSettingsResponse,
            dependencies=[Depends(_require_owner_or_bootstrap)])
async def put_run_settings(
    runtime: str,
    body: RunSettingsBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> RunSettingsResponse:
    """Set (a value) or un-set (null) the knobs sent; the others keep their value. 422 for a value out of range."""
    from fichero_server.llm import model_run_settings as mrs

    if runtime not in mrs.KNOBS:
        raise HTTPException(status_code=404, detail=f"No run settings for {runtime}")
    try:
        registry.invoke(db, "models.set_run_settings",
                        {"runtime": runtime, "values": body.model_dump(exclude_unset=True)}, ctx)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await asyncio.to_thread(_run_settings_answer, runtime)


class ModelRunSettingsBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, description="the model's id in the models answer (it carries its place)")
    values: dict[str, Any] = Field(description="knob -> value; null puts the knob on Auto (Reset to Auto sends every knob null)")


class ModelRunSettingsResponse(BaseModel):
    id: str
    kind: str = Field(description="kraken, yolo, mlx or cloud: which knobs the model has")
    settings: dict[str, Any] = Field(description="every knob of its kind; null where it is on Auto")
    bounds: dict[str, list[Any]] = Field(description="per knob: its kind (int, float, choice) and its low and high, or the words allowed")


def _model_run_settings_answer(model_id: str, row: dict[str, Any]) -> ModelRunSettingsResponse:
    from fichero_server.llm import model_run_settings as mrs

    kind = mrs.kind_of(row)
    if kind is None:
        raise HTTPException(status_code=404, detail=f"The engine reads no run settings for {row['name']} ({row['provider']}).")
    return ModelRunSettingsResponse(id=model_id, kind=kind, settings=mrs.model_settings(kind, model_id),
                                    bounds={k: list(v) for k, v in mrs.MODEL_KNOBS[kind].items()})


def _row_or_404(db: Database, model_id: str) -> dict[str, Any]:
    from fichero_server.workflows import model_hold

    try:
        return _hold_row(db, model_id)
    except model_hold.ModelHoldError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.words) from exc


@router.get("/models/run-settings", response_model=ModelRunSettingsResponse, dependencies=[Depends(_require_authenticated_or_bootstrap)],
            responses={404: {"model": ErrorDetail}})
async def get_model_run_settings(id: str, db: Database = Depends(get_library_database)) -> ModelRunSettingsResponse:
    """One model's run settings, kept per model per place (`models.run-settings.per-model`, #6588): each knob of its kind,
    null where it is on Auto, and each knob's bounds. 404 for a model not in the list or one the engine reads none for."""
    row = await asyncio.to_thread(_row_or_404, db, id)
    return await asyncio.to_thread(_model_run_settings_answer, id, row)


@router.put("/models/run-settings", response_model=ModelRunSettingsResponse, dependencies=[Depends(_require_owner_or_bootstrap)],
            responses={404: {"model": ErrorDetail}, 422: {"model": ErrorDetail}})
async def put_model_run_settings(
    body: ModelRunSettingsBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ModelRunSettingsResponse:
    """Set (a value) or put on Auto (null) the knobs sent; the others keep their value. 422 in words for a value out of range."""
    row = await asyncio.to_thread(_row_or_404, db, body.id)
    await asyncio.to_thread(_model_run_settings_answer, body.id, row)  # 404 for a model with none
    try:
        registry.invoke(db, "models.set_model_run_settings", {"id": body.id, "values": body.values}, ctx)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await asyncio.to_thread(_model_run_settings_answer, body.id, row)


class UnloadIdleResponse(BaseModel):
    freed: list[str] = Field(default_factory=list, description="the models let go of, by name")


@router.post("/models/unload-idle", response_model=UnloadIdleResponse, dependencies=[Depends(_require_owner_or_bootstrap)])
async def unload_idle_models(
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> UnloadIdleResponse:
    """Unload Idle Models (`models.row.what-unloading-gives-back`, #4987): let go of every model the engine holds and nothing
    is using (the embedders; Kraken's readers unless a page is reading with them) and answer what was freed by name."""
    result = registry.invoke(db, "activity.unload_idle_models", {}, ctx)
    return UnloadIdleResponse.model_validate(result.result)


class ModelHoldBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1, description="the model's id in the models answer")


class ModelHoldResponse(BaseModel):
    id: str
    loaded: bool = Field(description="held in memory after the call")
    freed: list[str] = Field(default_factory=list, description="what an unload let go of, by name")


def _hold_row(db: Database, model_id: str) -> dict[str, Any]:
    from fichero_server.workflows import model_hold
    from fichero_server.workflows.activity_models import models, places

    listed = places()
    return model_hold.find_row(models(db, accounts={(p["place"], p["provider"]): p["account"] for p in listed}), model_id)


@router.post("/models/unload", response_model=ModelHoldResponse, dependencies=[Depends(_require_owner_or_bootstrap)],
             responses={404: {"model": ErrorDetail}, 409: {"model": ErrorDetail}, 422: {"model": ErrorDetail}})
async def unload_model(
    body: ModelHoldBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ModelHoldResponse:
    """Unload ONE model (`models.manage.load-and-unload`, #6588), not every idle one: 404 for an id not in the list, 409 when it
    is not loaded or a page is reading with it, 422 for a model the engine does not hold itself."""
    return await asyncio.to_thread(_hold, db, ctx, "models.unload_model", body.id)


@router.post("/models/load", response_model=ModelHoldResponse, dependencies=[Depends(_require_owner_or_bootstrap)],
             responses={404: {"model": ErrorDetail}, 409: {"model": ErrorDetail}, 422: {"model": ErrorDetail}})
async def load_model(
    body: ModelHoldBody,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ModelHoldResponse:
    """Load ONE model into memory now: 409 when it is loaded or does not fit this Mac (the engine's words for the fit), 422
    where the engine loads it only when a step uses it."""
    return await asyncio.to_thread(_hold, db, ctx, "models.load_model", body.id)


def _hold(db: Database, ctx: ActionContext, action_name: str, model_id: str) -> ModelHoldResponse:
    from fichero_server.workflows.model_hold import ModelHoldError

    try:
        result = registry.invoke(db, action_name, {"id": model_id}, ctx)
    except ModelHoldError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.words) from exc
    return ModelHoldResponse.model_validate(result.result)


class RecipeStepRow(BaseModel):
    id: str
    name: str
    model: Optional[str] = None
    place: Optional[str] = Field(default=None, description="where most of its calls went (this_mac, own_machine, provider)")
    state: Optional[str] = None
    pages_done: int = 0
    pages_failed: int = 0
    seconds: Optional[float] = None
    seconds_per_page: Optional[float] = Field(default=None, description="the median of its pages' own times")
    tokens: int = 0
    cost_usd: Optional[float] = None
    cost_per_page: Optional[float] = None


class RecipeRunRow(BaseModel):
    id: str
    status: str
    started_at: Optional[str] = None
    ended_at: Optional[str] = None
    scope: Optional[str] = None
    pages_done: int = 0
    pages_failed: int = 0
    failed_pct: Optional[float] = None
    seconds: Optional[float] = None
    seconds_per_page: Optional[float] = None
    cost_usd: Optional[float] = None
    cost_per_page: Optional[float] = None
    steps: list[RecipeStepRow] = Field(default_factory=list)


class RecipeRow(BaseModel):
    id: str
    name: str
    run_count: int = 0
    pages_done: int = 0
    pages_failed: int = 0
    failed_pct: Optional[float] = None
    seconds_per_page: Optional[float] = None
    cost_usd: Optional[float] = None
    cost_per_page: Optional[float] = None
    last_run: Optional[str] = None
    runs: list[RecipeRunRow] = Field(default_factory=list)


class ActivityRecipesResponse(BaseModel):
    recipes: list[RecipeRow] = Field(default_factory=list)


@router.get("/recipes", response_model=ActivityRecipesResponse)
async def activity_recipes(days: int = 30, db: Database = Depends(get_library_database)) -> ActivityRecipesResponse:
    """The Recipes view (`activity.window.recipes`, decision 37, #6588): each recipe of the last `days` with its runs and
    their steps, and the rates that compare them (failed %, seconds a page, cost a page, each step's model and place)."""
    from fichero_server.workflows.activity_recipes import recipes

    found = await asyncio.to_thread(recipes, db, days=max(1, min(days, 365)))
    return ActivityRecipesResponse(recipes=[RecipeRow(**r) for r in found])


class ForegroundItem(BaseModel):
    subject: str = Field(description="a page or document the person has in view")
    rank: int = Field(0, ge=0, description="its place in the view: 0 the page shown, then its neighbours")


class ForegroundRequest(BaseModel):
    client: str = Field(description="the window or pane reporting; its next report replaces this one")
    items: list[ForegroundItem] = Field(default_factory=list, description="empty: this client has nothing in view")


class ForegroundResponse(BaseModel):
    ranked: int = Field(description="waiting jobs now ranked for the page in view, in this project")


@router.put("/foreground", response_model=ForegroundResponse)
async def put_foreground(request: ForegroundRequest,
                         db: Database = Depends(get_library_database_for_write)) -> ForegroundResponse:
    """The page in view first (`activity.foreground.rank-on-the-row-and-the-pick`, #6442; Step 1.14): the client's set of
    what is in view replaces its last one, and the waiting jobs of those pages are ranked first in step order; the rest go
    back to 0. A set not reported again within 90 s lapses. It starts nothing and re-runs nothing."""
    from fichero_server.execution import jobs as job_queue

    ranked = await asyncio.to_thread(job_queue.set_foreground, db, request.client,
                                     [(item.subject, item.rank) for item in request.items])
    return ForegroundResponse(ranked=ranked)


class JobPauseRequest(BaseModel):
    paused: bool = Field(description="true pauses this job; false resumes it")


class JobControlParams(BaseModel):
    job_id: str
    paused: Optional[bool] = None


class JobStateResponse(BaseModel):
    id: str
    state: str = Field(description="the job's state after the request: waiting, paused, running, cancelled, …")


class RetryResponse(JobStateResponse):
    replaces: Optional[str] = Field(default=None, description=(
        "a retried workflow run: the run this new one reads the pages of again (`id` is the new run's); the old "
        "one is no longer listed"))


def _control_job(db: Database, ctx: ActionContext, name: str, params: dict) -> JobStateResponse:
    try:
        result = registry.invoke(db, name, params, ctx)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc).strip("'\"")) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JobStateResponse.model_validate(result.result)


@router.put("/jobs/{job_id}/paused", response_model=JobStateResponse)
async def set_job_paused(
    job_id: str,
    request: JobPauseRequest,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> JobStateResponse:
    """Pause one waiting job, or resume a paused one (`activity.pause.per-job`). A paused job stays
    paused across relaunch. A running job finishes the item it is on; a page a workflow run is
    waiting for is paused with its run (409). A paused workflow run is resumed from its checkpoint, as
    its own Resume does: the row's Continue is the one verb (#6588; it answered 409 before)."""
    from fichero_server.execution import jobs as job_queue

    if not request.paused:
        try:
            kind, state = job_queue._job_row(db, job_id)
        except KeyError:
            kind, state = None, None
        if kind == "workflow" and state == "paused":
            from fichero_server.api.routes.workflow_execution import core

            await core.resume_workflow(job_id, None, db=db)
            return JobStateResponse(id=job_id, state="running")
    return _control_job(db, ctx, "job.pause", {"job_id": job_id, "paused": request.paused})


@router.post("/jobs/{job_id}/cancel", response_model=JobStateResponse)
async def cancel_job(
    job_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> JobStateResponse:
    """Stop one job: a waiting or paused one ends cancelled; a page a run waits for is withdrawn;
    a training Job is cancelled on Hugging Face. A job running here finishes its item (the state
    returned says `running`)."""
    return _control_job(db, ctx, "job.cancel", {"job_id": job_id})


@router.post("/jobs/{job_id}/retry", response_model=RetryResponse, response_model_exclude_none=True)
async def retry_job(
    job_id: str,
    http: Request,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> RetryResponse:
    """Run a failed or stopped job again: it goes back to waiting and carries on from its own
    checkpoint where it keeps one (the same row: one row in Activity, its `failed_at` cleared). A failed
    or stopped workflow run is run again over the pages it did not do, as a new run that takes its place
    in the list (`replaces`; `activity.retry.one-row`). A page a workflow run waits for, a training on
    Hugging Face, or work that is already waiting again cannot be retried here (409, with the reason)."""
    from fichero_server.execution import jobs as job_queue

    try:
        kind, _state = job_queue._job_row(db, job_id)
    except KeyError:
        kind = None
    if kind == "workflow":
        from fichero_server.api.routes.workflow_execution.core import read_again

        await run_check(http, str(Path(db.path).parent), db, [job_id], write=True)  # as `read-again` on the run routes (#6325)

        new_thread, _workflow, _pages = await read_again(db, job_id)
        return RetryResponse(id=new_thread, state="running", replaces=job_id)
    if kind is not None and job_queue._is_attached(kind) and job_queue.run_of_page(db, job_id):
        # A page a run handed in: Retry reads it again WITHIN its run (`activity.retry.page-within-run`): a run that has
        # ended reopens for it, a run still going takes it into its queue. Never a new run, never a 409 for a live one.
        from fichero_server.api.routes.workflow_execution.core import retry_page_in_run

        await run_check(http, str(Path(db.path).parent), db, [job_queue.run_of_page(db, job_id)], write=True)  # the page's run
        _run_id, how = await retry_page_in_run(db, job_id)
        return RetryResponse(id=job_id, state="running" if how == "reopened" else "waiting")
    return RetryResponse(**_control_job(db, ctx, "job.retry", {"job_id": job_id}).model_dump())


class ClearFailedResponse(BaseModel):
    cleared_ids: list[str] = Field(description="the failed jobs cleared: kept, no longer listed")
    count: int


@router.post("/jobs/clear-failed", response_model=ClearFailedResponse)
async def clear_failed_jobs(
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ClearFailedResponse:
    """Clear Failed (`activity.window.clear-failed`, #5634): every failed job the jobs list shows is
    cleared. Its row is kept (its run's tree and the record still read it) and no longer listed; a
    retry lists it again. Failed workflow runs are cleared by `POST /api/workflow-execution/runs/delete`
    with `statuses: ["failed"]`."""
    result = registry.invoke(db, "job.clear_failed", {}, ctx)
    return ClearFailedResponse.model_validate(result.result)


class ClearFailedParams(BaseModel):
    pass


@action("job.clear_failed", ClearFailedParams, domains=["activity"])
def _action_job_clear_failed(db: Database, params: ClearFailedParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    ids = job_queue.clear_failed(db)
    return {"cleared_ids": ids, "count": len(ids)}, ChangeSpec(
        domains=["activity"], target_ids=ids, before={"state": "failed"},
        after={"cleared": len(ids)}, emit_type="job.updated",
    )


class DeleteJobsParams(BaseModel):
    ids: list[str] = Field(default_factory=list, description="job ids, or a kind's row (`waiting:<kind>`, `paused:<kind>`)")
    states: Optional[list[str]] = Field(default=None, description=(
        "also every top-level job of its own in these states (Clear Finished…: done, failed, cancelled)"))
    stop_running: bool = Field(default=False, description=(
        "Stop then Delete (the person confirmed): a running row is asked to stop and deleted at once instead of skipped"))


class DeleteJobsResponse(BaseModel):
    deleted_ids: list[str] = Field(description="the rows deleted: kept in the table, never listed again")
    skipped_ids: list[str] = Field(description="the rows left: running now, or unknown")
    count: int


@router.post("/jobs/delete", response_model=DeleteJobsResponse)
async def bulk_delete_jobs(
    params: DeleteJobsParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> DeleteJobsResponse:
    """Delete in Activity (`activity.window.delete-any-row`, #6583): any row the jobs list shows, in any state, and a
    kind's row for the whole group. A waiting or paused job is cancelled first; a job running now is skipped and named.
    The rows are kept (a tree, the record and a Retry still read them) and never listed again, after a relaunch too.
    Workflow runs are deleted by `POST /api/workflow-execution/runs/delete`."""
    result = registry.invoke(db, "job.delete", params.model_dump(), ctx)
    return DeleteJobsResponse.model_validate(result.result)


def _invert_job_delete(before: dict | None, after: dict | None, ctx: ActionContext):
    return ("job.undelete", {"ids": list((after or {}).get("deleted_ids") or [])})


@action("job.delete", DeleteJobsParams, domains=["activity"], undoable=True, invert=_invert_job_delete)
def _action_job_delete(db: Database, params: DeleteJobsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    deleted, skipped = job_queue.delete_jobs(db, params.ids, params.states, stop_running=params.stop_running)
    result = {"deleted_ids": deleted, "skipped_ids": skipped, "count": len(deleted)}
    return result, ChangeSpec(
        domains=["activity"], target_ids=deleted, before={"asked": params.ids, "states": params.states},
        after=result, emit_type="job.updated",
    )


class JobIdsParams(BaseModel):
    ids: list[str]


class JobIdsResponse(BaseModel):
    ids: list[str] = Field(description="the rows the action reached")
    count: int


@router.post("/jobs/undelete", response_model=JobIdsResponse)
async def undelete_jobs(
    params: JobIdsParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> JobIdsResponse:
    """Undo of Delete (`activity.pane.archive-old-runs`, #6583): the deleted rows come back in the state they had."""
    result = registry.invoke(db, "job.undelete", params.model_dump(), ctx)
    return JobIdsResponse.model_validate(result.result)


@action("job.undelete", JobIdsParams, domains=["activity"], undoable=True,
        invert=lambda before, after, ctx: ("job.delete", {"ids": list((after or {}).get("ids") or [])}))
def _action_job_undelete(db: Database, params: JobIdsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    ids = job_queue.undelete_jobs(db, params.ids)
    result = {"ids": ids, "count": len(ids)}
    return result, ChangeSpec(domains=["activity"], target_ids=ids, before={"asked": params.ids}, after=result, emit_type="job.updated")


class ArchiveJobsParams(BaseModel):
    ids: list[str] = Field(default_factory=list, description="ended rows to archive")
    states: Optional[list[str]] = Field(default=None, description="also every top-level ended job of its own in these states")
    older_than_days: Optional[int] = Field(default=None, ge=0, description="with `states`: only rows that ended more than this many days ago")


class ArchiveJobsResponse(BaseModel):
    archived_ids: list[str]
    skipped_ids: list[str] = Field(description="rows not archived: still waiting, paused or running, or unknown")
    count: int


@router.post("/jobs/archive", response_model=ArchiveJobsResponse)
async def archive_jobs(
    params: ArchiveJobsParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ArchiveJobsResponse:
    """Archive (`activity.pane.archive-old-runs`, #6583): an ended row leaves the table and keeps everything; Show Archived
    (`GET /api/activity/jobs?archived=true`) lists it; `POST …/unarchive` puts it back. A row still going is skipped and named."""
    result = registry.invoke(db, "job.archive", params.model_dump(), ctx)
    return ArchiveJobsResponse.model_validate(result.result)


@action("job.archive", ArchiveJobsParams, domains=["activity"], undoable=True,
        invert=lambda before, after, ctx: ("job.unarchive", {"ids": list((after or {}).get("archived_ids") or [])}))
def _action_job_archive(db: Database, params: ArchiveJobsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    archived, skipped = job_queue.archive_jobs(db, params.ids, params.states, params.older_than_days)
    result = {"archived_ids": archived, "skipped_ids": skipped, "count": len(archived)}
    return result, ChangeSpec(domains=["activity"], target_ids=archived, before=params.model_dump(), after=result,
                              emit_type="job.updated")


@router.post("/jobs/unarchive", response_model=JobIdsResponse)
async def unarchive_jobs(
    params: JobIdsParams,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> JobIdsResponse:
    """Put Back (`activity.pane.archive-old-runs`): the archived rows are listed again, unchanged."""
    result = registry.invoke(db, "job.unarchive", params.model_dump(), ctx)
    return JobIdsResponse.model_validate(result.result)


@action("job.unarchive", JobIdsParams, domains=["activity"], undoable=True,
        invert=lambda before, after, ctx: ("job.archive", {"ids": list((after or {}).get("ids") or [])}))
def _action_job_unarchive(db: Database, params: JobIdsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    ids = job_queue.unarchive_jobs(db, params.ids)
    result = {"ids": ids, "count": len(ids)}
    return result, ChangeSpec(domains=["activity"], target_ids=ids, before={"asked": params.ids}, after=result, emit_type="job.updated")


class StoppedAtQuitItem(BaseModel):
    id: str
    kind: str = Field(description="the engine's kind of work, or `workflow` for a workflow run")
    name: str
    subject: Optional[str] = None
    started_at: Optional[datetime] = None
    folder: Optional[str] = Field(default=None, description="a held synced folder read: the folder's name, never its path")


class StoppedAtQuitResponse(BaseModel):
    items: list[StoppedAtQuitItem]
    count: int


@router.get("/stopped-at-quit", response_model=StoppedAtQuitResponse)
@_reads_committed
async def list_stopped_at_quit(db: Database = Depends(get_library_database)) -> StoppedAtQuitResponse:
    """What the quit left unfinished and the open paused (`activity.launch.nothing-starts-one-alert`, #6584): the job
    rows that read "Stopped when Fichero quit" and the workflow runs the quit paused. Nothing of it runs until
    `POST /api/activity/stopped-at-quit/continue`."""
    from fichero_server.execution import jobs as job_queue
    from fichero_server.execution.runner import QUIT_PAUSED_ERROR
    from fichero_server import sync_folder
    from fichero_server.workflows.run_account import held_at_open

    def held_rows() -> list[dict[str, Any]]:
        rows = job_queue.stopped_at_quit(db)
        held = [row for row in rows if row["kind"] == sync_folder.READ_KIND and row["subject"]]
        names = sync_folder.folder_names(db) if held else {}
        for row in held:
            row["folder"] = names.get(row["subject"])
        return rows

    items = [StoppedAtQuitItem(**row) for row in await asyncio.to_thread(held_rows)]
    store = get_activity_tracker(str(db.path)).store
    listed = {i.id for i in items}
    for run in await store.list_workflow_runs(statuses=["paused"], limit=500):
        # the quit paused it, or the open held it (#6732); a run under a listed row is that row's own step (#6807)
        if (run.error == QUIT_PAUSED_ERROR or held_at_open(run.error)) and await asyncio.to_thread(job_queue.parent_of, db, run.thread_id) not in listed:
            items.append(StoppedAtQuitItem(id=run.thread_id, kind="workflow", name=run.workflow_name or "Workflow run",
                                           started_at=_utc(run.started_at)))
    return StoppedAtQuitResponse(items=items, count=len(items))


class ContinueAfterQuitParams(BaseModel):
    ids: Optional[list[str]] = Field(default=None, description="the rows to continue; None with `all` for every one")
    all: bool = False


class ContinueAfterQuitResponse(BaseModel):
    continued_ids: list[str]
    count: int


@router.post("/stopped-at-quit/continue", response_model=ContinueAfterQuitResponse)
async def continue_after_quit(
    params: ContinueAfterQuitParams,
    db: Database = Depends(get_library_database_for_write),
) -> ContinueAfterQuitResponse:
    """The launch alert's Continue (`activity.launch.nothing-starts-one-alert`): the chosen rows the quit stopped are let
    go; a workflow run the quit paused is resumed from its checkpoint. Nothing else is touched."""
    from fichero_server.execution import jobs as job_queue
    from fichero_server.workflows.activity import resume_quit_paused_runs

    if not params.all and not params.ids:
        return ContinueAfterQuitResponse(continued_ids=[], count=0)
    wanted = None if params.all else list(params.ids or [])
    continued = await asyncio.to_thread(job_queue.continue_after_quit, db, wanted)
    store = get_activity_tracker(str(db.path)).store
    # A run under a row of the list is that row's own step: its row's Continue resumes it (`pause_recipe`), never this.
    runs = [r.thread_id for r in await store.list_workflow_runs(statuses=["paused"], limit=500)
            if await asyncio.to_thread(job_queue.parent_of, db, r.thread_id) is None]
    continued += await resume_quit_paused_runs(store, db, runs if wanted is None else [i for i in wanted if i in runs])
    return ContinueAfterQuitResponse(continued_ids=continued, count=len(continued))


def _invert_job_pause(before: dict | None, after: dict | None, ctx: ActionContext):
    return ("job.pause", {"job_id": (after or {})["id"], "paused": (before or {}).get("state") == "paused"})


@action("job.pause", JobControlParams, domains=["activity"], undoable=True, invert=_invert_job_pause)
def _action_job_pause(db: Database, params: JobControlParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    before = job_queue.row_state(db, params.job_id)
    state = job_queue.pause_job(db, params.job_id, bool(params.paused))
    return {"id": params.job_id, "state": state}, ChangeSpec(
        domains=["activity"], target_ids=[params.job_id], before={"state": before},
        after={"id": params.job_id, "state": state}, emit_type="job.updated",
    )


@action("job.cancel", JobControlParams, domains=["activity"])
def _action_job_cancel(db: Database, params: JobControlParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    before = job_queue.row_state(db, params.job_id)
    job_queue.note_stopper(params.job_id, ctx.actor, ctx.client)  # the row says who stopped it
    state = job_queue.cancel_job(db, params.job_id)
    return {"id": params.job_id, "state": state}, ChangeSpec(
        domains=["activity"], target_ids=[params.job_id], before={"state": before},
        after={"id": params.job_id, "state": state}, emit_type="job.updated",
    )


@action("job.retry", JobControlParams, domains=["activity"])
def _action_job_retry(db: Database, params: JobControlParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    before = "waiting" if params.job_id.startswith("waiting:") else job_queue._job_row(db, params.job_id)[1]  # a kind's row (#6203)
    state = job_queue.retry_job(db, params.job_id)
    return {"id": params.job_id, "state": state}, ChangeSpec(
        domains=["activity"], target_ids=[params.job_id], before={"state": before},
        after={"id": params.job_id, "state": state}, emit_type="job.updated",
    )


def _invert_pause(before: dict | None, after: dict | None, ctx: ActionContext):
    return ("background.pause", {"paused": bool((before or {}).get("paused"))})


@action("background.pause", BackgroundPauseRequest, domains=["activity"], undoable=True, invert=_invert_pause)
def _action_background_pause(
    db: Database, params: BackgroundPauseRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    before = job_queue.is_paused()
    # Applied once the audit commits: a rolled-back action leaves the switch as it was.
    db.add_after_commit_hook(lambda: job_queue.set_paused(params.paused))
    return {"paused": params.paused}, ChangeSpec(
        domains=["activity"], before={"paused": before}, after={"paused": params.paused},
        emit_type="background.paused" if params.paused else "background.resumed",
    )


def _resume_runs_later(db: Database, runs: list[str]) -> None:
    """Resume these paused workflow runs from their checkpoints once the action commits, on the engine's background loop
    (an action is synchronous; a resume is not)."""
    if not runs:
        return
    from fichero_server.api.routes.workflow_execution import core
    from fichero_server.execution.runner import on_background_loop

    async def resume() -> None:
        for run in runs:
            try:
                await core.resume_workflow(run, None, db=db)
            except Exception as exc:  # noqa: BLE001 -- one run that cannot resume stays paused; the rest go on
                logger.warning("Continue All could not resume run %s: %s", run, exc)

    db.add_after_commit_hook(lambda: on_background_loop(resume()))


@action("activity.pause_all", RunControlsParams, domains=["activity"], undoable=True,
        invert=lambda before, after, ctx: ("activity.continue_all", {}))
def _action_pause_all(db: Database, params: RunControlsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    held = job_queue.pause_all(db)
    db.add_after_commit_hook(lambda: job_queue.set_paused(True))  # nothing new starts while it holds
    return {"ids": held, "count": len(held)}, ChangeSpec(
        domains=["activity"], target_ids=held, before={}, after={"ids": held}, emit_type="background.paused")


@action("activity.continue_all", RunControlsParams, domains=["activity"], undoable=True,
        invert=lambda before, after, ctx: ("activity.pause_all", {}))
def _action_continue_all(db: Database, params: RunControlsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    let_go, runs = job_queue.continue_all(db)
    db.add_after_commit_hook(lambda: job_queue.set_paused(False))
    _resume_runs_later(db, runs)
    ids = let_go + runs
    return {"ids": ids, "count": len(ids), "runs_resumed": runs}, ChangeSpec(
        domains=["activity"], target_ids=ids, before={}, after={"ids": ids}, emit_type="background.resumed")


@action("activity.unload_idle_models", RunControlsParams, domains=["activity"], owner_only=True, owner_scope="app")
def _action_unload_idle_models(db: Database, params: RunControlsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    freed = job_queue.release_idle_models()
    return {"freed": freed}, ChangeSpec(domains=["activity"], before={}, after={"freed": freed}, emit_type="models.unloaded")


@action("models.unload_model", ModelHoldBody, domains=["activity"], owner_only=True, owner_scope="app")
def _action_unload_model(db: Database, params: ModelHoldBody, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.workflows import model_hold

    freed = model_hold.unload(_hold_row(db, params.id))
    return {"id": params.id, "loaded": False, "freed": freed}, ChangeSpec(
        domains=["activity"], before={}, after={"freed": freed}, emit_type="models.unloaded")


@action("models.load_model", ModelHoldBody, domains=["activity"], owner_only=True, owner_scope="app")
def _action_load_model(db: Database, params: ModelHoldBody, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.workflows import model_hold

    name = model_hold.load(_hold_row(db, params.id))
    return {"id": params.id, "loaded": True, "freed": []}, ChangeSpec(
        domains=["activity"], before={}, after={"loaded": name}, emit_type="models.loaded")


@action("models.set_run_settings", RunSettingsParams, domains=["activity"], owner_only=True, owner_scope="app")
def _action_set_run_settings(db: Database, params: RunSettingsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.llm import model_run_settings as mrs

    if params.runtime not in mrs.KNOBS:
        raise ValueError(f"No run settings for {params.runtime}; they exist for {sorted(mrs.KNOBS)}")
    before = mrs.run_settings(params.runtime)
    after = mrs.save_run_settings(params.runtime, params.values)
    return after, ChangeSpec(domains=["activity"], before=before, after=after, emit_type="models.run_settings")


def _invert_model_run_settings(before: dict | None, after: dict | None, ctx: ActionContext):
    before = before or {}
    return ("models.set_model_run_settings", {"id": before["id"], "values": before["settings"]})


@action("models.set_model_run_settings", ModelRunSettingsBody, domains=["activity"], owner_only=True, owner_scope="app",
        undoable=True, invert=_invert_model_run_settings)
def _action_set_model_run_settings(db: Database, params: ModelRunSettingsBody, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.llm import model_run_settings as mrs

    kind = mrs.kind_of(_hold_row(db, params.id))
    if kind is None:
        raise ValueError(f"The engine reads no run settings for {params.id}.")
    before = mrs.model_settings(kind, params.id)
    after = mrs.save_model_settings(kind, params.id, params.values)
    return after, ChangeSpec(domains=["activity"], before={"id": params.id, "settings": before},
                             after={"id": params.id, "settings": after}, emit_type="models.run_settings")


@action("activity.stop_all", RunControlsParams, domains=["activity"])
def _action_stop_all(db: Database, params: RunControlsParams, ctx: ActionContext) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    held = job_queue.held_count(db)
    asked = job_queue.stop_all(db, ctx.actor, ctx.client)
    if held:
        db.add_after_commit_hook(lambda: job_queue.set_paused(False))  # Pause All's hold of the background ends with it
    return {"ids": asked, "count": len(asked)}, ChangeSpec(
        domains=["activity"], target_ids=asked, before={}, after={"ids": asked}, emit_type="job.updated")


def _invert_mode(before: dict | None, after: dict | None, ctx: ActionContext):
    return ("background.mode", {"mode": (before or {}).get("mode") or "automatic"})


@action("background.mode", BackgroundModeRequest, domains=["activity"], undoable=True, invert=_invert_mode)
def _action_background_mode(
    db: Database, params: BackgroundModeRequest, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.execution import jobs as job_queue

    before = job_queue.mode()
    # Applied once the audit commits: a rolled-back action leaves the mode as it was.
    db.add_after_commit_hook(lambda: job_queue.set_mode(params.mode))
    return {"mode": params.mode}, ChangeSpec(
        domains=["activity"], before={"mode": before}, after={"mode": params.mode},
        emit_type="background.mode",
    )


@router.get("/stats", response_model=ActivityStatsResponse)
@single_flight
async def get_activity_stats(
    db: Database = Depends(get_library_database),
    hours: int = Query(24, ge=1, le=720, description="Number of hours to analyze"),
) -> ActivityStatsResponse:
    """
    Get aggregated activity statistics.

    Returns counts by type and level, error/warning counts,
    average workflow duration, and success rate.
    """
    tracker = get_activity_tracker(str(db.path))

    until = utc_now()
    since = until - timedelta(hours=hours)

    stats = await tracker.get_stats(since=since, until=until)
    return ActivityStatsResponse.from_stats(stats)


@router.get("/stream")
async def stream_activities(
    http_request: Request,
    db: Database = Depends(get_library_database),
    types: Optional[str] = Query(None, description="Comma-separated activity types"),
    levels: Optional[str] = Query(None, description="Comma-separated levels"),
    workflow_id: Optional[str] = None,
    batch_id: Optional[str] = None,
):
    """
    Stream real-time activities via Server-Sent Events.

    Clients receive activity events as they occur, filtered by
    the provided criteria.
    """
    tracker = get_activity_tracker(str(db.path))
    library_path = str(Path(db.path).parent)

    # Parse filter
    type_list = None
    if types:
        try:
            type_list = [ActivityType(t.strip()) for t in types.split(",")]
        except ValueError:
            pass

    level_list = None
    if levels:
        try:
            level_list = [ActivityLevel(lvl.strip()) for lvl in levels.split(",")]
        except ValueError:
            pass

    filter = ActivityFilter(
        types=type_list,
        levels=level_list,
        workflow_id=workflow_id,
        batch_id=batch_id,
    )

    # Subscribe to activity stream
    sub_id = tracker.subscribe(filter)
    change_subscription = _change_hub.connect(library_path)

    async def event_generator():
        tracker_stream = tracker.stream(sub_id, filter)
        # PERSISTENT tasks across iterations (2026-08-10, the 11-second
        # reconnect churn in Daniel's log): the previous shape re-created and
        # then CANCELLED both tasks every iteration — including the keepalive
        # path, whose `continue` still runs the loop's finally. Cancelling an
        # `anext()` task FINALIZES the underlying async generator, so the very
        # next iteration got StopAsyncIteration and returned: every idle
        # stream died at its first 10s keepalive, and each client reconnected
        # a second later — one spurious access-log line, one
        # get_activity_tracker INFO, and a re-subscription every ~11s, forever.
        # A pending task now survives quiet ticks and is only awaited when it
        # actually completes.
        tracker_task = None
        change_task = None
        try:
            while True:
                if tracker_task is None:
                    tracker_task = asyncio.create_task(anext(tracker_stream))
                if change_task is None:
                    change_task = asyncio.create_task(change_subscription.queue.get())
                done, _pending = await asyncio.wait(
                    {tracker_task, change_task},
                    timeout=_KEEPALIVE_TIMEOUT,
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if not done:
                    yield ": keepalive\n\n"
                    continue
                if change_task in done:
                    change_event = change_task.result()
                    change_task = None
                    response = _change_event_to_activity_response(change_event)
                    yield f"data: {response.model_dump_json()}\n\n"
                if tracker_task in done:
                    try:
                        activity = tracker_task.result()
                    except StopAsyncIteration:
                        return
                    tracker_task = None
                    response = ActivityResponse.from_activity(activity)
                    yield f"data: {response.model_dump_json()}\n\n"
        except asyncio.CancelledError:
            logger.info("activity-stream: client cancelled cleanly lib=%s", library_path)
            raise
        except GeneratorExit:
            logger.info("activity-stream: client closed cleanly lib=%s", library_path)
            raise
        except Exception as e:
            logger.exception("activity-stream: SSE failed lib=%s", library_path)
            error_event = {"error": str(e)}
            yield f"data: {json.dumps(error_event)}\n\n"
        finally:
            for task in (tracker_task, change_task):
                if task is not None and not task.done():
                    task.cancel()
            await asyncio.gather(
                *(task for task in (tracker_task, change_task) if task is not None),
                return_exceptions=True,
            )
            await tracker_stream.aclose()
            tracker.unsubscribe(sub_id)
            _change_hub.unsubscribe(library_path, change_subscription.queue)

    return StreamingResponse(
        end_on_revoke(http_request, event_generator()),  # a revoked guest's stream ends (#5913)
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# /ws (a second, parallel live transport duplicating GET /activity/stream) was
# deleted in the verify-then-prune pass (#3235, 2026-07-30). One live transport
# — SSE, which folds change frames (#3159) and carries the client's
# reconnect/backoff semantics — is the invariant worth protecting; the
# WebSocket path had no callers (app, CLI, MCP, docs all verified) and did not
# fold change events, so any client using it would silently miss remote
# mutations.


@router.get("/workflow/{workflow_id}", response_model=ActivityListResponse)
async def get_workflow_activity(
    workflow_id: str,
    db: Database = Depends(get_library_database),
    limit: int = Query(100, ge=1, le=1000),
) -> list[ActivityResponse]:
    """Get all activity for a specific workflow."""
    tracker = get_activity_tracker(str(db.path))

    filter = ActivityFilter(
        workflow_id=workflow_id,
        limit=limit,
    )

    activities = await tracker.query(filter)
    return ActivityListResponse(items=[ActivityResponse.from_activity(a) for a in activities], count=len(activities))


@router.get("/batch/{batch_id}", response_model=ActivityListResponse)
async def get_batch_activity(
    batch_id: str,
    db: Database = Depends(get_library_database),
    limit: int = Query(100, ge=1, le=1000),
) -> list[ActivityResponse]:
    """Get all activity for a specific batch."""
    tracker = get_activity_tracker(str(db.path))

    filter = ActivityFilter(
        batch_id=batch_id,
        limit=limit,
    )

    activities = await tracker.query(filter)
    return ActivityListResponse(items=[ActivityResponse.from_activity(a) for a in activities], count=len(activities))


@router.delete("/cleanup")
async def cleanup_old_activities(
    db: Database = Depends(get_library_database_for_write),
    days: int = Query(
        30, ge=1, le=365, description="Delete activities older than N days"
    ),
    ctx: ActionContext = Depends(action_context),
) -> CleanupResponse:
    """
    Delete old activities to manage database size.

    Returns the number of deleted activities.
    """
    result = registry.invoke(
        db,
        "activity.cleanup",
        {"days": days},
        ctx,
    )
    return CleanupResponse.model_validate(result.result)


@action(
    "activity.cleanup",
    ActivityCleanupParams,
    domains=["activity"],
    undoable=False,
)
def _action_cleanup_old_activities(
    db: Database,
    params: ActivityCleanupParams,
    ctx: ActionContext,
) -> tuple[dict[str, Any], ChangeSpec]:
    tracker = get_activity_tracker(str(db.path))
    older_than = utc_now() - timedelta(days=params.days)
    deleted = tracker.store.delete_old_sync(older_than)
    result = {"deleted": deleted, "older_than": older_than.isoformat()}
    spec = ChangeSpec(
        domains=["activity"],
        target_ids=[],
        before={"days": params.days},
        after=result,
        emit_type="activity.updated",
    )
    return result, spec


@router.delete("/{activity_id}")
async def delete_activity(
    activity_id: str,
    db: Database = Depends(get_library_database_for_write),
    ctx: ActionContext = Depends(action_context),
) -> ActivityDeleteResponse:
    """Delete ONE activity entry the user chose to remove from the log.

    The bulk `/cleanup` deletes by age; this removes a single entry the user
    picked (Daniel: an old activity should be deletable). 404 when the id is
    unknown so the UI never claims a delete that removed nothing.
    """
    result = registry.invoke(
        db,
        "activity.delete",
        {"activity_id": activity_id},
        ctx,
    )
    response = ActivityDeleteResponse.model_validate(result.result)
    if response.deleted == 0:
        raise HTTPException(status_code=404, detail="Activity not found")
    return response


@action(
    "activity.delete",
    ActivityDeleteParams,
    domains=["activity"],
    undoable=False,
)
def _action_delete_activity(
    db: Database,
    params: ActivityDeleteParams,
    ctx: ActionContext,
) -> tuple[dict[str, Any], ChangeSpec]:
    tracker = get_activity_tracker(str(db.path))
    deleted = tracker.store.delete_by_id_sync(params.activity_id)
    result = {"deleted": deleted, "activity_id": params.activity_id}
    spec = ChangeSpec(
        domains=["activity"],
        target_ids=[params.activity_id],
        before={"activity_id": params.activity_id},
        after=result,
        emit_type="activity.updated",
    )
    return result, spec


# =============================================================================
# Enhanced Activity Metrics (Issue #425)
# =============================================================================
#
# /feed, /trends, /top and their response models (~420 lines of #425
# dashboard-shaped aggregation) were deleted in the verify-then-prune pass
# (#3235, 2026-07-30): no UI was ever built on them and no non-app caller
# existed (app, CLI, MCP, docs all verified — the CLI's `top_entities` reads
# /api/entities/top, not /activity/top). If an activity dashboard becomes
# real, rebuild the aggregations against the need it actually has, next to
# /metrics/summary below. (/entity-types — a hardcoded 4-element literal
# served over HTTP — went earlier, in the 2026-07-27 endpoint cleanup.)


class ActivityMetricsSummary(BaseModel):
    """Enhanced activity metrics summary."""

    total_activities: int
    total_workflows: int
    total_batches: int
    error_count: int
    warning_count: int
    success_rate: float
    avg_workflow_duration_ms: float | None
    avg_batch_duration_ms: float | None
    busiest_hour: int | None
    period_start: str
    period_end: str


# -----------------------------------------------------------------------------
# Enhanced Metrics Endpoint
# -----------------------------------------------------------------------------


@router.get("/metrics/summary", response_model=ActivityMetricsSummary)
async def get_activity_metrics_summary(
    db: Database = Depends(get_library_database),
    hours: int = Query(24, ge=1, le=720),
) -> ActivityMetricsSummary:
    """
    Get comprehensive activity metrics summary.

    Includes trends, rates, and busiest periods.
    """
    tracker = get_activity_tracker(str(db.path))

    until = utc_now()
    since = until - timedelta(hours=hours)

    # Get basic stats
    stats = await tracker.get_stats(since=since, until=until)

    # Get activities for enhanced metrics
    filter = ActivityFilter(since=since, until=until, limit=10000)
    activities = await tracker.query(filter)

    # Count by hour to find busiest
    hour_counts: dict[int, int] = {}
    workflow_durations: list[float] = []
    batch_durations: list[float] = []
    workflow_count = 0
    batch_count = 0

    for act in activities:
        # Hour distribution, in UTC. Timestamps are aware UTC as of #4347, so
        # `busiest_hour` below is a UTC hour-of-day — before the sweep it was
        # accidentally the *server's* local hour, which was never the viewer's
        # either. A client that wants a local hour converts the UTC one.
        hour = act.timestamp.hour
        hour_counts[hour] = hour_counts.get(hour, 0) + 1

        # Durations
        if act.type == ActivityType.WORKFLOW_COMPLETED and act.duration_ms:
            workflow_durations.append(act.duration_ms)
            workflow_count += 1
        elif act.type == ActivityType.BATCH_COMPLETED and act.duration_ms:
            batch_durations.append(act.duration_ms)
            batch_count += 1

    busiest_hour = max(hour_counts.items(), key=lambda x: x[1])[0] if hour_counts else None

    avg_workflow_duration = (
        sum(workflow_durations) / len(workflow_durations) if workflow_durations else None
    )
    avg_batch_duration = (
        sum(batch_durations) / len(batch_durations) if batch_durations else None
    )

    return ActivityMetricsSummary(
        total_activities=stats.total_activities,
        total_workflows=workflow_count,
        total_batches=batch_count,
        error_count=stats.error_count,
        warning_count=stats.warning_count,
        success_rate=stats.success_rate,
        avg_workflow_duration_ms=avg_workflow_duration,
        avg_batch_duration_ms=avg_batch_duration,
        busiest_hour=busiest_hour,
        period_start=stats.period_start.isoformat(),
        period_end=stats.period_end.isoformat(),
    )


# Resolve forward refs in ActivityListResponse (declared in models.py with
# items: list["ActivityResponse"]). Pydantic v2 needs this after both modules
# are loaded — see #1144.
from fichero_server.models import ActivityListResponse  # noqa: E402

ActivityListResponse.model_rebuild(_types_namespace={"ActivityResponse": ActivityResponse})
