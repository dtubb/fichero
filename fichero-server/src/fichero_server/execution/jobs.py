"""One job model, first slice: background work as durable rows, run by one scheduler (#5353).

Spec: `docs/contributor_manual/specs/ui/activity-pane.md` (sections 1, 3, 4, 5) and
the residency rules of `ai/local-runtimes.md` section 3.

A job is a row in the project database's `jobs` table: what it is (`kind`, from the recipe job
registry's vocabulary where one fits), what it works on (`subject`), the heavy model it needs
(`model`), its `state` (waiting, running, done, failed) and, in plain words, why (`reason`). The
row is written in the same transaction as the change that implied it (`enqueue` inside an action's
transaction), so a crash cannot lose it.

One scheduler for the whole engine runs every library's jobs, in LANES by the resource a kind
needs, each lane with its own threads:

* **The local ML lane runs one job at a time.** Heavy models (the embedder, Kraken, a local
  reader, spaCy) never run two at once on this lane, and a heavy job waits while a Kraken page is
  being read outside the queue (holding `kraken_runtime._INFERENCE_LOCK`), saying so.
* **The images lane runs two at a time** (thumbnails): more concurrent texture decodes once
  destabilised the window server (#1400).
  ponytail: two lanes; network and database lanes are added when their first kind moves here.
* **Thumbnails first** (#5585, `activity.lane.thumbnails-first`). A kind marked `first` (the
  thumbnail: cheap, and what a person sees) is made before heavy local work queued after it: the
  local ML lane takes no job of a library while a `first` job of that library queued at or before
  it is still waiting or running, so a reading or an embed of a new import waits for its pages'
  thumbnails, not the other way round. Not while paused (a person's page must not wait on a
  paused thumbnail).
* **Grouped by model.** The next job is one for the model already loaded, if any is waiting;
  only then the oldest job for another model. Loading a model once and using it fully is the
  point (#5370).
* **Throttled.** Each kind declares its QoS class, set on this thread (which the scheduler owns,
  so a class never leaks onto a pooled worker): background for work nobody waits on, utility for
  heavy work a person is waiting for (`core/background_compute.py`).
* **One pause.** *Pause Background Work* is stored in app settings, so a Mac paused at quit is
  paused at launch. While paused nothing is claimed; a job already running finishes.
* **Durable.** A row survives quit. A `running` row found when a library opens was interrupted:
  it goes back to `waiting`; one interrupted three times fails with its reason (a poison page does
  not loop forever).

The scheduler finds a library through the database manager on every scan and never holds a
closed one: querying a closed `Database` would silently reopen its file.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import re
import sys
import threading
import time
import uuid
import weakref
from concurrent.futures import Future
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable, Iterator, NoReturn

from fichero_server.core.background_compute import set_background_qos, set_utility_qos
from fichero_server.core.failure_text import MissingInWords
from fichero_server.core.timeutil import ensure_utc, utc_now

if TYPE_CHECKING:
    from fichero_server.db import Database

logger = logging.getLogger(__name__)

#: App setting holding the global pause (`activity.pause.global-survives-relaunch`).
PAUSE_SETTING_KEY = "background_work_paused"
#: App setting holding *Start* (`activity.mode.start-stop`, #5621): the holds for a build
#: and for battery are lifted for waiting work until the person goes back to automatic.
STARTED_SETTING_KEY = "background_work_started"
#: The three modes of background work (`activity.mode.start-stop`).
MODES = ("automatic", "started", "paused")
#: A row interrupted this many times is failed rather than retried (`activity.durable.poison-item`).
MAX_ATTEMPTS = 3
#: Kraken models are named `kraken:<reader id>` (or `kraken:blla`, the line finder alone).
KRAKEN_MODEL_PREFIX = "kraken:"
#: Modules that register kinds, imported before the first scan so a job left waiting at quit runs
#: after relaunch even before anything in this session enqueues one.
_KIND_MODULES = (
    "fichero_server.actions.page_text_cache",
    "fichero_server.importers.derivatives",
    "fichero_server.importers.interrupted_import",
    "fichero_server.training.job",
    "fichero_server.workflows.task_workers",
    "fichero_server.remote_read.job",
    "fichero_server.remote_read.cloud_batch",  # a cloud batch left waiting by a restart needs its runner (#6320)
    "fichero_server.training.reasons_job",
    "fichero_server.training.local",
    "fichero_server.training.yolo_local",
    "fichero_server.sync_folder",
    "fichero_server.checking.job",
    "fichero_server.recipes.runner",
    "fichero_server.training.evaluation",
    "fichero_server.kept_export",
    "fichero_server.image_op_job",
    "fichero_server.api.routes.document.segment_cut_into",
    "fichero_server.recipes.discovery",
    "fichero_server.recipes.bakeoff",
    "fichero_server.api.routes.kg.review",
    "fichero_server.recipes.samples",
    "fichero_server.importers.iiif_source",
    # A model download and a Find the Documents run left waiting by a restart need their runner
    # registered when the queue first looks, not when something else happens to (2026-10-11).
    "fichero_server.llm.local_models",
    "fichero_server.finddocs.job",
    # The run history's housekeeping (#5711): a run log from before moved into lines, a chunk at a time.
    "fichero_server.workflows.run_log_tidy",
    "fichero_server.maintenance.image_marker_repair",  # the reading-field repair (#6320)
)
#: Lane -> how many of its jobs run at once (`activity.throttle.lanes`). `remote`: work sent to another
#: place (a training run on Hugging Face Jobs, #5398). It waits on the network, holds no model here and
#: never holds the local ML lane.
#: `recipes`: a started recipe's run (#5390), which only waits on its steps' own jobs; one at a time, so two
#: recipes never hold each other's checks.
#: `tries`: Set Up's stage tries (#5806), which also only wait (on a download, on their copy of the samples); two at
#: once, so a Find Lines compare never queues behind the Read try waiting on a reader download.
#: `search`: looking for models online (`find-models`): a few small metadata calls that must never wait behind a
#: multi-GB download holding the network lane (#5809).
LANES = {
    "local-ml": 1,
    "embed": 1,
    "images": 2,
    "remote": 2,
    "database": 1,
    "network": 8,  # a cloud step has 8 pages in flight per provider (#7336)
    "search": 2,
    "recipes": 1,
    "tries": 2,
}
#: The one exception to the model lane's one job at a time (#5654, `compute.memory.reads-follow-memory`):
#: calls to the engine's own model server for the model it has loaded share the lane, as many at once as
#: that model's need and this Mac's memory allow (`local_inference.reads_at_once_for_model`, at most
#: `LOCAL_READS_CEILING`), the number the plan states. The lane keeps that many threads.
CO_RUN_KIND = "ask-a-model"
#: The lanes whose jobs are heavy on this Mac's memory: while memory is busy they run one job at a time
#: between them (`activity.throttle.one-heavy-when-memory-tight`, #5622).
HEAVY_LANES = ("local-ml", "images")
#: An images-lane job running longer than this is stuck (a thumbnail takes seconds): it gives back its slot (#6213).
STUCK_IMAGE_JOB_SECONDS = 60.0  # the spec's "first thumbnail within a minute"
#: A model-lane job that has shown no progress for this long, and is no live model call, is stuck: it lets the one slot go
#: (#6213). Progress is the job's words on its row (`say`, `save_detail`); a call waiting on its answer is slow (#5938).
STUCK_MODEL_JOB_SECONDS = 60.0
#: After an open that found work a dead engine left (#6216, ruling 2): for this long every memory lane takes one page at a
#: time whatever its gate allows, so a Mac just back from paging or a kill is not thrown straight back into it.
GENTLE_START_SECONDS = 60.0
RESUMING_WORDS = "resuming after a restart: one page at a time for a minute"
_GENTLE_LANES = ("local-ml", "images", "embed")
_gentle_until: float | None = None


def resuming_gently() -> bool:
    """Whether the gentle minute after a restart is on (`recipes-run.restart.resumes-at-once-gently`)."""
    return _gentle_until is not None and time.monotonic() < _gentle_until


#: The lanes whose background jobs the Mac's state holds (battery, memory, heat) and that wait for the thumbnails.
#: "embed" is the search embedder, a child process since #5847: it has a lane of its own so that an embed beside a
#: Kraken page neither unloads Kraken's models nor reloads them for the next step (`_heavy_switch` only looks at
#: "local-ml"), and it is held by the same signals.
#: A held reason already written to the waiting rows is written again only after this long (Fable review #11).
SAY_WHY_AGAIN_SECONDS = 30.0
THROTTLED_LANES = ("local-ml", "embed")
#: What a row held so says, before what runs.
ONE_HEAVY_REASON = "Waiting: memory is busy, so heavy work runs one job at a time"
#: Finished jobs older than this are deleted when their library opens (spec open question 8).
KEEP_FINISHED_DAYS = 30

_SCHEMA = """
    CREATE TABLE IF NOT EXISTS jobs (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        subject TEXT NOT NULL,
        model TEXT,
        state TEXT NOT NULL,
        reason TEXT,
        attempts INTEGER NOT NULL DEFAULT 0,
        started_by TEXT,
        created_at TIMESTAMP NOT NULL,
        started_at TIMESTAMP,
        finished_at TIMESTAMP
    )
"""
#: What a job sent away adds to its row (`compute.job.one-state-machine`): where it runs, and its
#: detail as JSON (the request, the far side's id, the phase and its history). Added to existing
#: libraries in place.
_ADDED_COLUMNS = (
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS target TEXT",
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS detail TEXT",
    # A job's parent (#5353, `activity.jobs-are-a-tree`): a step's run, a page's step.
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS parent_id TEXT",
    # Not before this time: a quiet period after a change (a synced folder's rewrite, #4952).
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS run_after TIMESTAMP",
    # A person waits on it (`activity.throttle.watched-first`): first in its lane, at utility QoS.
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS watched BOOLEAN DEFAULT FALSE",
    # A failed job the person cleared (`activity.window.clear-failed`, #5634): kept, no longer listed. Since 2026-11-13 the
    # ARCHIVE mark (`activity.pane.archive-old-runs`): hidden from the table, listed under Show Archived, Put Back lifts it.
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS cleared_at TIMESTAMP",
    # A row the person DELETED (`activity.pane.archive-old-runs`, #6583): in no list, not even the archive or a Retry; the
    # record kept for the audit; Undo lifts it.
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMP",
    # What a running job is waiting for right now (a page for the lane, Kraken, memory): set when the wait starts,
    # cleared when it ends. Activity lists the row as waiting by this, never by the words of its reason (#5839).
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS waiting_on TEXT",
    # What blocks a waiting row (`activity.pane.blocked-under-its-blocker`, #6593): another job's id (the download of a model)
    # or a typed need ("model:embeddings:<id>") when no job supplies it. The lane never picks a row with it set; the
    # blocker's end (done) clears it.
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS blocked_by TEXT",
    # Held by the window's Pause All (`activity.window.run-controls`, #6588): Play (Continue All) resumes exactly these rows,
    # never one a person paused by hand.
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS held_by TEXT",
    # The page in view first (`activity.foreground.rank-on-the-row-and-the-pick`, #6442): above 0 a waiting row of the page
    # the person has open, higher first, in the pipeline's step order; the lane picks by it. Back to 0 when they move on.
    "ALTER TABLE jobs ADD COLUMN IF NOT EXISTS foreground_rank INTEGER DEFAULT 0",
    # The view that set a rank lives in the engine's memory and ends with it: a rank left on a row by an engine that closed
    # or restarted is stale, so every connection's first read puts them all back to 0.
    "UPDATE jobs SET foreground_rank = 0 WHERE foreground_rank <> 0",
)


class JobCancelled(Exception):
    """Raised by a job's run when it was stopped: the row ends `cancelled`, not `failed`."""


class PageStopped(JobCancelled):
    """A person stopped ONE page of a run while it waited for the lane: that page is skipped (its row ends `cancelled`,
    "Stopped by you"; it is not a failure) and the run carries on with its next page. Stop on the run raises
    `WorkflowCancelled` instead."""


class JobDeferred(Exception):
    """Raised by a long job's run when it stops to come back later (memory got tight, background
    work was paused, a person is waiting for other work): the row goes back to `waiting` with the
    reason, and the attempt is not counted against it. The job resumes from its own checkpoint."""


class JobBlocked(JobDeferred):
    """Raised by a job that cannot run until something else exists (a model not downloaded or not loadable): the row goes
    back to `waiting` BLOCKED on `blocked_by` (a job id or a typed need), which the lane never picks and never re-defers.
    `str(exc)` is the blocker's short words, said once (`activity.pane.blocked-under-its-blocker`, #6593)."""

    def __init__(self, words: str, blocked_by: str) -> None:
        super().__init__(words)
        self.blocked_by = blocked_by


class JobPaused(Exception):
    """Raised by a job's run that must not go on until a person says so: the row ends `paused` with `str(exc)` as its
    words, no lane picks it, and the row's Continue lets it go (`activity.run.failed-is-never-requeued-by-itself`)."""


class JobOutOfReach(Exception):
    """Raised by a remote job's run when this engine cannot reach the place its work runs (it cannot
    read the token for it) while that work may still be running there (#5449,
    `compute.job.another-engine-never-fails-what-it-cannot-reach`). The row is left `running`, with
    the reason in words, and is not failed: failing it would lose track of paid work nobody could
    then cancel. The attempt is not counted; the job is taken up again when the library next opens."""


@dataclass(frozen=True)
class Kind:
    """What the scheduler needs to know about a kind of job."""

    #: None for an ATTACHED kind: its work is handed in by a caller that waits for it (`submit`).
    run: Callable[["Database", str], None] | None
    #: The heavy model it loads; jobs are grouped by it. None for work that loads no model.
    model: str | None
    #: Sets this thread's QoS class before the job runs.
    qos: Callable[[], None] = set_background_qos
    #: Which lane runs it (`LANES`).
    lane: str = "local-ml"
    #: What Activity calls it, when the recipe job registry has no name for it.
    name: str | None = None
    #: How to stop one of these when the generic way cannot (work running somewhere else, such
    #: as a training Job on Hugging Face): `(db, job_id) -> state after the request`.
    cancel: Callable[["Database", str], str] | None = None
    #: How to pause or resume one of these when the generic way cannot (a workflow run pauses at
    #: its own next boundary): `(db, job_id, paused) -> state after the request`.
    pause: Callable[["Database", str, bool], str] | None = None
    #: Made before heavy local work queued after it (`activity.lane.thumbnails-first`, #5585).
    first: bool = False
    #: Why a finished one of these cannot be retried in place, in words, or None when it can
    #: (`activity.pause.per-job`, #5356): retry runs the kind's own `run` again on its row.
    no_retry: str | None = None
    #: Says how it goes on its row at every page or item (`say`, `save_detail`), so on the model lane silence past
    #: `STUCK_MODEL_JOB_SECONDS` means stuck. A kind without it (training: words at an epoch's end) is never let go by
    #: silence alone, only by a dead claim (#6213, #6000).
    says_per_item: bool = False
    #: Names one of its rows by what it works on, `(db, subject, detail) -> words or None`, for a kind whose subject is
    #: no document ("Update kept export · Letters · 12 pages", `activity.kept-export.one-row-per-export`).
    names: Callable[["Database", str, dict[str, Any]], str | None] | None = None


KINDS: dict[str, Kind] = {}


#: A slip in Fichero's own code, not a failure with something to say: its text alone ("'x'") tells the person nothing.
_SLIPS = (
    KeyError,
    IndexError,
    AttributeError,
    TypeError,
    NameError,
    AssertionError,
    ZeroDivisionError,
)


def request_of(db: "Database", kind: str, subject: str) -> tuple[Any, Any] | None:
    """`(detail, started_by)` of the job of `kind` and `subject`, or None: the request a job was queued with."""
    row = db.execute_fetchone("SELECT detail, started_by FROM jobs WHERE kind = ? AND subject = ?", [kind, subject])
    return (row[0], row[1]) if row else None


def finished_details(db: "Database", kind: str, limit: int) -> list[tuple[Any, Any]]:
    """`(subject, detail)` of the latest `limit` finished jobs of `kind` that carry a detail, newest first (the booked-cost read)."""
    return db.execute_fetchall(
        "SELECT subject, detail FROM jobs WHERE kind = ? AND state = 'done' AND detail IS NOT NULL ORDER BY finished_at DESC LIMIT ?",
        [kind, limit])


# exceptions whose message is already the run's own words, written by Fichero for the row (not library text)
_IN_WORDS_BY_NAME = frozenset({"RunEnded", "LocalModelServerStoppedError"})


def failed_reason(kind: str, exc: BaseException) -> str:
    """A failed job's reason: the failure kind's row words (at most eight, no full stop, no exception type, path, status or
    bracket), never exception text (#6597, `activity.failure.no-raw-text-ever`). The full text is the row's detail
    (`_with_error_detail`), for Copy Details. An exception that already carries the row's words (`in_words`, or
    `MissingInWords`: "No local runtime installs model: X", b23, #6240) keeps them."""
    from fichero_server.core.failure_text import failure_text

    if isinstance(exc, MissingInWords) or getattr(exc, "in_words", False) or type(exc).__name__ in _IN_WORDS_BY_NAME:
        return failure_text(exc)
    from fichero_server.llm import failure

    try:
        classified = failure.classify(exc)
        if classified.kind == "unexpected" and not isinstance(exc, _SLIPS):
            from fichero_server import llm

            said = failure_text(exc)  # a refusal already in words, kept only if it reads as row words
            if _reads_as_row_words(said) or said in (llm.SERVER_STOPPED_REASON, llm.ENGINE_SHUTDOWN_REASON):
                return said
        return classified.row_words
    except Exception:  # noqa: BLE001 -- classification never decides whether a job's end is written
        return failure.row_words("unexpected")


def _reads_as_row_words(text: str) -> bool:
    """At most eight words, no full stop, no path, bracket, status code or exception type (`activity.failure.no-raw-text-ever`)."""
    if not text or len(text.split()) > 8 or text.rstrip().endswith("."):
        return False
    return not re.search(r"[/\\\[\]{}]|\b\d{3}\b|\b\w*(Error|Exception)\b|Traceback", text)


def _with_error_detail(db: "Database", job_id: str, exc: BaseException) -> None:
    """A failed job keeps what the row does not say, for Copy Details: the full error text and its type, in its detail."""
    from fichero_server.core.failure_text import failure_text

    row = db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [job_id])
    try:
        detail = json.loads(row[0]) if row and row[0] else {}
    except ValueError:
        detail = {}
    if not isinstance(detail, dict):
        detail = {"request": detail}
    detail["error"] = failure_text(exc)
    detail["error_type"] = type(exc).__name__
    db.execute("UPDATE jobs SET detail = ? WHERE id = ?", [json.dumps(detail), job_id])


def register_kind(
    kind: str,
    run: Callable[["Database", str], Any] | None,
    *,
    model: str | None,
    qos: Callable[[], None] = set_background_qos,
    lane: str = "local-ml",
    name: str | None = None,
    cancel: Callable[["Database", str], str] | None = None,
    pause: Callable[["Database", str, bool], str] | None = None,
    first: bool = False,
    no_retry: str | None = None,
    says_per_item: bool = False,
    names: Callable[["Database", str, dict[str, Any]], str | None] | None = None,
) -> None:
    if lane not in LANES:
        raise ValueError(f"no lane {lane!r}")
    KINDS[kind] = Kind(
        run=run,
        model=model,
        qos=qos,
        lane=lane,
        name=name,
        cancel=cancel,
        pause=pause,
        first=first,
        no_retry=no_retry,
        says_per_item=says_per_item,
        names=names,
    )


def kind_name(kind: str) -> str:
    """The kind in words: the recipe job registry's name, the kind's own, or its id."""
    from fichero_server.recipes.jobs import get_job

    job = get_job(kind)
    if job is not None:
        return job.name
    if kind not in KINDS:
        # A project opened with nothing waiting has not had its kinds registered by a lane: a recipe run read
        # "run-a-recipe" (#5615).
        load_kinds()
    registered = KINDS.get(kind)
    return (registered.name if registered else None) or kind


#: Rows that stand for many jobs (`activity.pause.per-queue`, #5621): a queue's prefix -> (its kinds, its
#: name). The import's "Processing imported pages" row is `derivatives` (in the project the request names);
#: `waiting:<kind>` and
#: `paused:<kind>` (one kind's waiting or paused jobs, counted on one row by `snapshot`) need no entry.
QUEUES: dict[str, tuple[tuple[str, ...], str]] = {}


def register_queue(prefix: str, kinds: tuple[str, ...], name: str) -> None:
    QUEUES[prefix] = (tuple(kinds), name)


_kinds_loaded_once = False


def load_kinds(*, again: bool = False) -> None:
    """Register every module's kinds (the scheduler does this before its first scan, `again`); else once."""
    global _kinds_loaded_once
    if _kinds_loaded_once and not again:
        return
    _kinds_loaded_once = True
    import importlib

    for module in _KIND_MODULES:
        getattr(importlib.import_module(module), "register_job_kinds", lambda: None)()


def queue_of(job_id: str) -> tuple[tuple[str, ...], str, tuple[str, ...]] | None:
    """The kinds a row that stands for many jobs covers, its name, and the states of the jobs it stands
    for; None for a row of one job."""
    prefix, sep, rest = job_id.partition(":")
    if sep and prefix in ("waiting", "paused") and rest and ":" not in rest:
        if rest not in KINDS:
            load_kinds()
        return ((rest,), kind_name(rest), (prefix,)) if rest in KINDS else None
    if (
        sep or not job_id.isidentifier()
    ):  # a job's id is a uuid, a step's "<run>:<node>"
        return None
    if job_id not in QUEUES:
        load_kinds()
    if job_id in QUEUES:
        kinds, name = QUEUES[job_id]
        return kinds, name, ("waiting", "running", "paused")
    return None


# Kraken's line finding, region finding and line reading, and a page read by a model served on this Mac, handed
# in by a workflow step that waits for each page. (`find-regions` was missing: a page handed in under an unregistered
# kind is never picked by the lane, so a recipe's Find Regions waited for good.) Named as the recipe job registry names them.
# Utility QoS: a person is waiting for these pages, and background measured ~18 times slower for
# Kraken (#4959).
for _attached in (
    "find-lines",
    "find-regions",
    "read-a-line",
    "read-a-page",
    "ask-a-model",
):
    register_kind(_attached, None, model=None, qos=set_utility_qos)

#: True inside `not_what_was_deleted`: the open's re-queue skips a subject a person deleted.
_skip_deleted: ContextVar[bool] = ContextVar("_skip_deleted", default=False)
#: True while this task holds a lane slot: a model call made inside work that already holds one
#: (a vision page's own `llm.vision` call) does not ask for a second, which a one-wide lane could
#: never grant.
_holding: ContextVar[bool] = ContextVar("_holding_a_lane", default=False)
#: The row of this task's latest model call's slot. Kept after the slot closes, because a call's
#: usage is read from its answer after the call (`llm.chat_structured`); cleared when this task's
#: next call starts outside a slot (`forget_call_row`).
_call_row: ContextVar[tuple[Any, str] | None] = ContextVar("_call_row", default=None)

#: Set while a person is looking at the result of the code running (a stage try): the lane rows it hands in are watched,
#: and (with `job`) the try's own row says "Waiting: ..." while its page waits for the lane (#5839).
_person_waiting: ContextVar[bool] = ContextVar("_person_waiting", default=False)
_waiting_job: ContextVar[tuple[Any, str, dict[str, str]] | None] = ContextVar(
    "_waiting_job", default=None
)


@contextlib.contextmanager
def person_is_waiting(db: "Database | None" = None, job_id: str | None = None):
    """Every model-lane row `submit` makes inside this is watched: ahead of a bulk run's rows (#5839). With `job_id`,
    that row (the try's own) takes on the reason its page waits for, and reads running again once the page starts."""
    token = _person_waiting.set(True)
    job_token = _waiting_job.set(
        (db, job_id, {}) if db is not None and job_id else None
    )
    try:
        yield
    finally:
        _waiting_job.reset(job_token)
        _person_waiting.reset(token)


def wait_on(db: "Database", job_id: str, words: str) -> None:
    """A running job starts waiting for something: its reason says what, and Activity lists it as waiting (#5839)."""
    if _has_column(db, "waiting_on"):
        db.execute(
            "UPDATE jobs SET reason = ?, waiting_on = ? WHERE id = ?",
            [words, words, job_id],
        )


def wait_over(db: "Database", job_id: str) -> None:
    """The wait ended: the row reads running again, its wait's words gone from its reason."""
    if _has_column(db, "waiting_on"):
        db.execute(
            "UPDATE jobs SET reason = CASE WHEN reason = waiting_on THEN NULL ELSE reason END, "
            "waiting_on = NULL WHERE id = ?",
            [job_id],
        )


#: How often a try's row looks again at what its waiting page waits for.
ECHO_WAIT_SECONDS = 1.0


async def _echo_wait(
    db: "Database", call_id: str, job: tuple[Any, str, dict[str, str]]
) -> None:
    """Say on `job`'s row what the call row `call_id` waits for, until cancelled (the page started). Pages of one try
    wait side by side: the first to wait owns the row's words (`claim`), the others say nothing, so they do not flicker."""
    job_db, job_id, claim = job
    try:
        while True:
            said = state_and_reason(db, call_id)
            if (
                said
                and said[0] == "waiting"
                and said[1]
                and claim.setdefault("by", call_id) == call_id
            ):
                wait_on(
                    job_db,
                    job_id,
                    said[1] if said[1].startswith("Waiting") else f"Waiting: {said[1]}",
                )
            await asyncio.sleep(ECHO_WAIT_SECONDS)
    finally:
        if claim.get("by") == call_id:
            del claim["by"]
            wait_over(job_db, job_id)


def forget_call_row() -> None:
    """A model call is starting with no slot of its own: its usage belongs to no row. Inside a
    held slot (a vision page's own call) the slot's row stays."""
    if not _holding.get():
        _call_row.set(None)


def note_usage(entry: dict[str, Any]) -> None:
    """A model call's usage (tokens, provider, model), recorded on the row of the slot it was made
    in, for the tree to price and sum (`activity.jobs-are-a-tree`). Nothing for a call with none."""
    held = _call_row.get()
    if held is None:
        return
    db, job_id = held
    row = db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [job_id])
    detail = json.loads(row[0]) if row and row[0] else {}
    detail.setdefault("usage", []).append(entry)
    db.execute("UPDATE jobs SET detail = ? WHERE id = ?", [json.dumps(detail), job_id])


def note_call_log(message: str, *, level: str = "info") -> None:
    """A line for the log of this task's model call (#5606: a model server's last output), kept on the row
    of the slot it holds and read by the job's log (`GET /api/activity/jobs/{id}/log`), never in its reason.
    Nothing outside a slot (the engine's own log has it)."""
    held = _call_row.get()
    if held is None or not _holding.get():
        return
    db, job_id = held
    row = db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [job_id])
    detail = json.loads(row[0]) if row and row[0] else {}
    detail.setdefault("log", []).append(
        {"at": utc_now().isoformat(), "level": level, "message": message}
    )
    db.execute("UPDATE jobs SET detail = ? WHERE id = ?", [json.dumps(detail), job_id])


def logged_lines(
    db: "Database", job_ids: list[str]
) -> list[tuple[str, dict[str, Any]]]:
    """A row's own log, as (row id, {"at", "level", "message"}): the lines `note_call_log` kept, then, for a paused row, the
    raw text of what paused it ("<error type>: <error text>", what `_with_error_detail` kept) as a warning with no time
    (`activity.log.raw-always-rendered`). A detail that is not a JSON object adds no line."""
    if not job_ids:
        return []
    _ensure(db)
    rows = db.execute_fetchall(
        f"SELECT id, state, detail FROM jobs WHERE id IN ({', '.join('?' for _ in job_ids)}) "
        "AND (detail LIKE ? OR (state = 'paused' AND detail LIKE ?))",
        [*job_ids, '%"log"%', '%"error"%'],
    )
    out: list[tuple[str, dict[str, Any]]] = []
    for job_id, state, detail in rows:
        try:
            kept = json.loads(detail)
        except (TypeError, ValueError):
            continue
        if not isinstance(kept, dict):
            continue
        entries = kept.get("log")
        out.extend(
            (job_id, entry)
            for entry in (entries if isinstance(entries, list) else [])
            if isinstance(entry, dict) and entry.get("message")
        )
        if state == "paused" and kept.get("error"):
            out.append((job_id, {"at": None, "level": "warning",
                                 "message": f"{kept.get('error_type') or 'Error'}: {kept['error']}"}))
    return out


def note_call_reason(reason: str | None) -> None:
    """Why this task's model call is not running yet (waiting for memory to load its model, #5537),
    said on the row of the slot it holds, so the run and Activity show it. Nothing outside a slot."""
    held = _call_row.get()
    if held is not None and _holding.get():
        db, job_id = held
        db.execute("UPDATE jobs SET reason = ? WHERE id = ?", [reason or None, job_id])


# A workflow run and its steps, as rows (#5353, spec "Workflow runs inside the one job model"). The
# runner runs them; these rows are their record in the one job table (written where the run's own
# record is written: `activity_store.save/update_workflow_run`, the tracker's node events). The
# run's id IS its thread id. Pause and Stop on the run's row reach the runner's own Pause and Stop.
def _pause_run(db: "Database", job_id: str, paused: bool) -> str:
    from fichero_server.execution.cancellation import request_pause

    if not paused:
        raise ValueError(
            "A paused run is resumed with its Resume (it restarts from its checkpoint)"
        )
    request_pause(job_id)
    # Said on the row at once: the runner clears its flag as it settles, and the row is what keeps
    # the run's pages off the lanes in between (`_run_stopped`).
    db.execute(
        "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'running'",
        [PAUSING, job_id],
    )
    return _job_row(db, job_id)[1]


def _cancel_run(db: "Database", job_id: str) -> str:
    from fichero_server.execution.cancellation import request_cancellation

    request_cancellation(job_id)
    db.execute(
        "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'running'",
        [STOPPING, job_id],
    )
    return _job_row(db, job_id)[1]


PAUSING = "Pausing at its next step"
#: A recipe run off the lane while its pause holds (`recipes/runner.py`): parked on its paused step run, or between steps.
PAUSED_WITH_RUN = "Paused with its run"
PAUSED_BETWEEN_STEPS = "Paused between steps"
#: A recipe parked on a step's run whose row is gone: held until the person's Continue, which runs that step again
#: (`activity.run.failed-is-never-requeued-by-itself`).
STEP_RUN_GONE = "Its step's run is gone. Continue to run that step again"


def step_run_is_gone(db: "Database", run_id: str) -> bool:
    """The run a recipe parked on has no job row and no state of its own: nothing is left to adopt. The open (`resume`) and
    the lane's retake (`recipes.runner._hold_if_step_run_is_gone`) both ask here. A run whose row alone was cleared is not gone."""
    from fichero_server.execution.runner import _get_workflow_state  # noqa: PLC0415

    if db.execute_fetchone("SELECT 1 FROM jobs WHERE id = ?", [run_id]) is not None:
        return False
    return _get_workflow_state(run_id) is None


#: What the open gives every row the quit (or a crash) left unfinished: paused, for the person to continue
#: (`activity.launch.nothing-starts-one-alert`, owner 2026-11-13).
QUIT_REASON = "Stopped when Fichero quit"
#: A synced folder's read queued by the open's rescan: held for the person like the rest (`activity.launch.nothing-starts-one-alert`).
NEW_MATERIAL_REASON = "New files in a synced folder since Fichero last ran: Continue to bring them in"
#: Every reason the open gives a row it held: the launch alert lists them (`stopped_at_quit`).
HELD_AT_OPEN_REASONS = (QUIT_REASON, NEW_MATERIAL_REASON)
STOPPING = "Stopping at its next step"
#: A running page a person stopped: its result is dropped when it returns.
STOPPING_PAGE = "Stopping: what it reads is not kept"
register_kind(
    "workflow",
    None,
    model=None,
    name="Workflow run",
    cancel=_cancel_run,
    pause=_pause_run,
)
register_kind("workflow-step", None, model=None, name="Step")
# A batch: one workflow over many items, each item a run of the one runner, its child (#5374).
register_kind("batch", None, model=None, name="Batch")


def _cancel_chain(db: "Database", job_id: str) -> str:
    """Stop a chain: the steps not yet started are skipped and the step run in flight is cancelled (its own run row)."""
    from fichero_server.api.routes.workflow.chains import stop_chain

    stop_chain(job_id)
    db.execute(
        "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'running'",
        [STOPPING, job_id],
    )
    return _job_row(db, job_id)[1]


# A chain: a list of workflows run one after the other, each step a run of the one runner, its child.
register_kind("chain", None, model=None, name="Chain run", cancel=_cancel_chain)
RUN_KINDS = ("workflow", "workflow-step", "batch", "chain")
#: The run record's words for its state -> the job table's.
_RUN_STATES = {
    "accepted": "waiting",
    "running": "running",
    "completed": "done",
    "failed": "failed",
    "cancelled": "cancelled",
    "paused": "paused",
}


def _library_from_db_path(db_path: str | Path) -> "Database | None":
    from fichero_server.db.manager import DatabaseManager, db_manager

    return db_manager.open_database(DatabaseManager._cache_key(Path(db_path).parent))


def _record(
    db: "Database",
    job_id: str,
    *,
    kind: str,
    subject: str,
    parent_id: str | None,
    state: str,
    reason: str | None,
    name: str | None,
) -> None:
    _ensure(db)
    now = utc_now()
    finished = now if state in ("done", "failed", "cancelled") else None
    db.execute(
        "INSERT INTO jobs (id, kind, subject, state, reason, attempts, started_by, created_at, started_at, "
        "finished_at, parent_id, detail) VALUES (?, ?, ?, ?, ?, 0, 'workflow', ?, ?, ?, ?, ?) "
        "ON CONFLICT (id) DO UPDATE SET state = excluded.state, reason = excluded.reason, "
        "finished_at = excluded.finished_at, started_at = COALESCE(jobs.started_at, excluded.started_at)",
        [
            job_id,
            kind,
            subject,
            state,
            reason,
            now,
            now if state == "running" else None,
            finished,
            parent_id,
            json.dumps({"name": name}) if name else None,
        ],
    )


def record_run(
    db_path: str | Path,
    thread_id: str,
    *,
    status: str,
    name: str | None = None,
    reason: str | None = None,
) -> None:
    """The run's row follows the run's own record (`activity.jobs-are-a-tree`)."""
    db = _library_from_db_path(db_path)
    if db is None or status not in _RUN_STATES:
        return
    _record(
        db,
        thread_id,
        kind="workflow",
        subject=thread_id,
        parent_id=None,
        state=_RUN_STATES[status],
        reason=reason,
        name=name,
    )
    if _RUN_STATES[status] == "cancelled":
        settle_stopped_children(db, thread_id)
    elif status in ("completed", "failed"):
        _reopen_for_queued_retries(
            db, thread_id
        )  # pages retried while it ran are read now, within this run


def settle_stopped_children(db: "Database", run_id: str) -> int:
    """Stop on a run stops everything under it, and the rows agree (owner, 2026-10-19: the run said "Stopped" while its
    step read "Running 0 of 2" and a page was still waiting): its steps, sub-runs and waiting or paused pages end
    `cancelled`. A page a lane thread is running right now finishes its item and settles its own row. Returns how many."""
    _ensure(db)
    live = _scheduler.running_ids()
    found: list[str] = []
    frontier = [run_id]
    while frontier:  # the run's descendants: steps, sub-runs under them, pages
        marks = ", ".join("?" for _ in frontier)
        children = [
            r[0]
            for r in db.execute_fetchall(
                f"SELECT id FROM jobs WHERE parent_id IN ({marks})", frontier
            )
        ]
        found += children
        frontier = [c for c in children if c not in found[: len(found) - len(children)]]
    ended = [i for i in found if i not in live]
    if not ended:
        return 0
    marks = ", ".join("?" for _ in ended)
    before = db.execute_fetchone(
        f"SELECT count(*) FROM jobs WHERE id IN ({marks}) AND state IN ('waiting', 'running', 'paused')",
        ended,
    )[0]
    db.execute(
        f"UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = ?{_clear_waiting_on(db)} "
        f"WHERE id IN ({marks}) AND state IN ('waiting', 'running', 'paused')",
        [stopped_by(run_id), utc_now(), *ended],
    )
    return int(before)


#: The batch record's words for its state -> the job table's.
_BATCH_STATES = {
    "pending": "waiting",
    "running": "running",
    "paused": "paused",
    "completed": "done",
    "partial_failure": "done",
    "failed": "failed",
    "cancelled": "cancelled",
}  # partly failed:
# done, its failed runs counted under it


def record_batch(
    db: "Database",
    batch_id: str,
    *,
    status: str,
    name: str | None = None,
    reason: str | None = None,
) -> None:
    """A batch's row follows the batch's own record; its runs are its children (`set_parent`)."""
    if status in _BATCH_STATES:
        if status == "partial_failure" and not reason:
            reason = "Partial: some of its runs failed"  # the state stays done until a real partial state exists (#5937)
        _record(
            db,
            batch_id,
            kind="batch",
            subject=batch_id,
            parent_id=None,
            state=_BATCH_STATES[status],
            reason=reason,
            name=name,
        )


def record_chain(
    db: "Database",
    execution_id: str,
    *,
    status: str,
    name: str | None = None,
    reason: str | None = None,
) -> None:
    """A chain's row follows its execution; its step runs are its children (`set_parent`), so a chain shows in Activity
    as one run with its steps under it (`activity.run.one-way-to-run`)."""
    states = {
        "pending": "waiting",
        "running": "running",
        "completed": "done",
        "failed": "failed",
        "cancelled": "cancelled",
    }
    if status in states:
        _record(
            db,
            execution_id,
            kind="chain",
            subject=execution_id,
            parent_id=None,
            state=states[status],
            reason=reason,
            name=name,
        )
        if states[status] == "cancelled":
            settle_stopped_children(db, execution_id)


def record_step(
    db_path: str | Path,
    thread_id: str,
    node_id: str,
    *,
    status: str,
    name: str | None = None,
    reason: str | None = None,
) -> None:
    """A step's row, a child of its run's."""
    db = _library_from_db_path(db_path)
    if db is None or not thread_id or node_id in _ROUTING_NODES:
        return
    _record(
        db,
        step_id(thread_id, node_id),
        kind="workflow-step",
        subject=step_id(thread_id, node_id),
        parent_id=thread_id,
        state=_RUN_STATES.get(status, status),
        reason=reason,
        name=name,
    )


#: The builder's routing functions, which LangGraph reports like steps; not steps of the workflow.
_ROUTING_NODES = frozenset({"fan_out", "route_and_fan_out"})


def step_id(thread_id: str, node_id: str) -> str:
    return f"{thread_id}:{node_id}"


def _ensure_step_row(db: "Database", step: str) -> None:
    """A sub-workflow's run has no tracker writing its steps (#5375): the first page a step of it
    hands in writes the step's row, under its run's; the run's end ends them (`finish_child_run`)."""
    from fichero_server.workflows.node_context import get_current_node

    node = get_current_node()
    if (
        node is None
        or not node.run_id
        or db.execute_fetchone("SELECT 1 FROM jobs WHERE id = ?", [step])
    ):
        return
    if db.execute_fetchone(
        "SELECT 1 FROM jobs WHERE id = ? AND kind = 'workflow'", [node.run_id]
    ):
        _record(
            db,
            step,
            kind="workflow-step",
            subject=step,
            parent_id=node.run_id,
            state="running",
            reason=None,
            name=node.step or node.node_label or None,
        )


def record_child_run(
    db: "Database", child_id: str, *, parent_step: str | None, name: str | None
) -> None:
    """A sub-workflow's run: a run row, a child of the step that called it (#5375)."""
    _record(
        db,
        child_id,
        kind="workflow",
        subject=child_id,
        parent_id=parent_step,
        state="running",
        reason=None,
        name=name,
    )


def finish_child_run(
    db: "Database", child_id: str, *, state: str, reason: str | None = None
) -> None:
    """A sub-workflow's run ended: its row and its steps' rows say how."""
    _record(
        db,
        child_id,
        kind="workflow",
        subject=child_id,
        parent_id=None,
        state=state,
        reason=reason,
        name=None,
    )
    db.execute(
        "UPDATE jobs SET state = ?, finished_at = ? WHERE parent_id = ? AND kind = 'workflow-step' "
        "AND state NOT IN ('done', 'failed', 'cancelled')",
        [state, utc_now(), child_id],
    )


def _current_step() -> str | None:
    """The step the calling code runs in (the builder stamps it on the node context), if any."""
    from fichero_server.workflows.node_context import get_current_node

    node = get_current_node()
    return (
        step_id(node.run_id, node.step or node.node_id)
        if node and node.run_id
        else None
    )


def model_and_places(db: "Database", job_id: str) -> dict[str, Any] | None:
    """What the activity summary says of a run (`activity.summary.where-and-model`), read without its tree (#7088): the
    `model` and `state` of a row under it that runs now, else of the newest row that names a model, and `places`, how
    many of its model calls went to each place. None for a job that has no row.

    No row's detail is held: the walk down the run carries each row's places alone (a join back to `jobs` by id put
    every detail in the join's table, and `tree`'s `SELECT *` walk kept them all; both ran out of memory under the
    256 MiB floor on a run of 20,000 pages), and the places are counted in the database."""
    _ensure(db)
    if db.execute_fetchone("SELECT 1 FROM jobs WHERE id = ?", [job_id], committed=True) is None:
        return None
    named = db.execute_fetchone(
        "WITH RECURSIVE t(id) AS (SELECT id FROM jobs WHERE id = ? UNION ALL "
        "SELECT j.id FROM jobs j JOIN t ON j.parent_id = t.id) "
        "SELECT model, state FROM jobs WHERE id IN (SELECT id FROM t) AND model IS NOT NULL AND model <> '' "
        "ORDER BY (state = 'running') DESC, created_at DESC LIMIT 1", [job_id], committed=True)
    places = db.execute_fetchall(
        "WITH RECURSIVE t(id, kind, places) AS ("
        "SELECT id, kind, json_extract_string(detail, '$.usage[*].place') FROM jobs WHERE id = ? UNION ALL "
        "SELECT j.id, j.kind, json_extract_string(j.detail, '$.usage[*].place') FROM jobs j JOIN t ON j.parent_id = t.id) "
        f"SELECT place, count(*) FROM (SELECT unnest(places) AS place FROM t WHERE kind NOT IN ({', '.join('?' for _ in RUN_KINDS)})) "
        "WHERE place IS NOT NULL AND place <> '' GROUP BY place",
        [job_id, *RUN_KINDS], committed=True)
    return {"model": named[0] if named else None, "state": named[1] if named else None, "places": dict(places)}


def _tool_of(entry: dict[str, Any]) -> dict[str, Any]:
    """One model call of a page as the tree's Tool row: only what the call's record says, never a guess (a model's origin
    or measured error the call did not record is null)."""
    from fichero_server.llm.usage import price_call

    call = price_call(entry)
    return {
        "tool": entry.get("tool"),
        "model": call.model or None,
        "model_origin": entry.get("model_origin"),
        "error_rate": entry.get("error_rate"),
        "error_measure": entry.get("error_measure"),
        "seconds": entry.get("seconds"),
        "tokens": call.total_tokens,
        "cost_usd": call.cost_usd if call.priced else None,
        "cost_estimated": call.cost_source == "price_list",
        "place": call.place,
    }


def item_states(db: "Database") -> dict[str, str]:
    """Which documents the engine has work running on, or failed, right now (#7119): the one source of every "working"
    indicator (Items rows, sidebar, page strip, Source badge).

    A page's state is its newest page row's (a retry that runs supersedes the old failure); `running` and `failed` are
    listed, `waiting` and `done` are not. A folder takes `running` when anything under it runs, else `failed` when anything
    under it failed."""
    _ensure(db)
    kinds = ", ".join("?" for _ in RUN_KINDS)
    hidden = _hidden_filter(db)  # a cleared, archived or deleted row says nothing about its page
    # Only subjects that have a running or failed row are ranked, so the scan does not grow with finished page rows.
    rows = db.execute_fetchall(
        "SELECT subject, state FROM (SELECT subject, state, row_number() OVER (PARTITION BY subject "
        f"ORDER BY created_at DESC, id DESC) AS n FROM jobs WHERE kind NOT IN ({kinds}){hidden} AND subject IN "
        f"(SELECT subject FROM jobs WHERE state IN ('running', 'failed') AND kind NOT IN ({kinds}){hidden} "
        "AND subject IS NOT NULL)) WHERE n = 1 AND state IN ('running', 'failed')",
        list(RUN_KINDS) * 2,
        committed=True,
    )
    own = {subject: state for subject, state in rows}
    if not own:
        return {}
    # Every ancestor of every listed document, in one query.
    parents = dict(
        db.execute_fetchall(
            "WITH RECURSIVE up(id, parent_id) AS (SELECT id, parent_id FROM documents WHERE id IN "
            f"({', '.join('?' for _ in own)}) UNION SELECT d.id, d.parent_id FROM documents d JOIN up ON d.id = up.parent_id) "
            "SELECT id, parent_id FROM up",
            list(own),
            committed=True,
        )
    )
    rank = {"running": 2, "failed": 1}
    states = {doc: state for doc, state in own.items() if doc in parents}
    for doc, state in list(states.items()):
        seen = {doc}
        parent = parents[doc]
        while parent and parent not in seen:
            seen.add(parent)
            if rank[state] > rank.get(states.get(parent), 0):
                states[parent] = state
            parent = parents.get(parent)
    return states


def _name_what_runs_work_on(node: dict[str, Any]) -> list[str]:
    """A run's and a step's `target` (its one file by name, else "N files"), `items` (the distinct files under it) and a run's
    `steps_done` / `steps_total` (`activity.run.tree-steps-pages-tools`, #7224, #7118); returns the file names under `node`."""
    names: list[str] = []
    for child in node["children"]:
        names += _name_what_runs_work_on(child)
    if node["kind"] not in RUN_KINDS:
        names = [node["display_name"] or node["subject"] or node["id"]]
    names = list(dict.fromkeys(names))
    node["items"] = len(names)
    node["target"] = names[0] if len(names) == 1 else f"{len(names)} files" if names else None
    steps = [c for c in node["children"] if c["kind"] == "workflow-step"]
    node["steps_total"] = len(steps)
    node["steps_done"] = sum(1 for c in steps if c["state"] == "done")
    return names


def tree(db: "Database", job_id: str) -> dict[str, Any] | None:
    """A job and its descendants, each with the pages under it done and in all
    (`activity.jobs-are-a-tree`: "progress ... roll[s] up the tree")."""
    _ensure(db)
    rows = db.execute_fetchall(
        "WITH RECURSIVE t AS (SELECT * FROM jobs WHERE id = ? UNION ALL "
        "SELECT j.* FROM jobs j JOIN t ON j.parent_id = t.id) "
        "SELECT id, kind, subject, model, state, reason, parent_id, created_at, finished_at, started_at, detail, "
        "started_by FROM t",
        [job_id],
        committed=True,
    )
    if not rows:
        return None
    names = (
        "id",
        "kind",
        "subject",
        "model",
        "state",
        "reason",
        "parent_id",
        "created_at",
        "finished_at",
        "started_at",
        "detail",
        "started_by",
    )
    nodes = {row[0]: {**dict(zip(names, row)), "children": []} for row in rows}
    for node in sorted(nodes.values(), key=lambda n: n["created_at"]):
        if node["id"] != job_id and node["parent_id"] in nodes:
            nodes[node["parent_id"]]["children"].append(node)

    from fichero_server.llm.usage import aggregate_usage

    # A page's row is named by its file (SM_NPQ_C01_004.jpg), never its id (#5560, and the details view's
    # "the page's document id and display name beside `subject`", #5561): a subject that is a document's
    # id gives `document_id` and that document's name; one that is a path, its last part.
    leaf_subjects = [
        n["subject"]
        for n in nodes.values()
        if n["kind"] not in RUN_KINDS and n["subject"]
    ]
    names: dict[str, str] = (
        dict(
            db.execute_fetchall(
                f"SELECT id, name FROM documents WHERE id IN ({', '.join('?' for _ in leaf_subjects)})",
                leaf_subjects,
                committed=True,
            )
        )
        if leaf_subjects
        else {}
    )
    # A page of a multi-page file names that file (`activity.pane.one-outline-table`, #6441): the pane lists a register as
    # one file row over its pages, not a row per page. A document that is not a `page` is its own file: null.
    files: dict[str, tuple[str, str]] = (
        {
            page: (file_id, file_name)
            for page, file_id, file_name in db.execute_fetchall(
                "SELECT p.id, f.id, f.name FROM documents p JOIN documents f ON f.id = p.parent_id "
                f"WHERE p.doc_type = 'page' AND p.id IN ({', '.join('?' for _ in names)})",
                list(names),
                committed=True,
            )
        }
        if names
        else {}
    )
    for node in nodes.values():
        subject = node["subject"] or ""
        is_page = node["kind"] not in RUN_KINDS
        node["document_id"] = subject if is_page and subject in names else None
        node["file_id"], node["file_name"] = files.get(subject, (None, None)) if is_page else (None, None)
        node["display_name"] = (
            names.get(subject) or (Path(subject).name if "/" in subject else None)
            if is_page
            else _run_kind_name(node)
        )
        if is_page and node["display_name"] is None:
            node["display_name"] = _named_by_its_kind(db, node)
        # The source step that lists a run's pages has no page under it: it is named for what it does, not "Files".
        if (
            node["kind"] == "workflow-step"
            and not node["children"]
            and node["display_name"] == "Files"
        ):
            node["display_name"] = "Choose files"

    now = utc_now()

    def roll(node: dict[str, Any]) -> list[dict[str, Any]]:
        """Fill in the node's roll-up; returns the model calls' usage under it."""
        detail = node.pop("detail")
        usage = (
            list((json.loads(detail) if detail else {}).get("usage", []))
            if node["kind"] not in RUN_KINDS
            else []
        )
        failed = (
            1
            if node["state"] == "failed"
            and not node["children"]
            and node["kind"] not in RUN_KINDS
            else 0
        )
        # A page is one page however many steps read it (#5959, `activity.run.pages-counted-once`): `units` holds, per page
        # (document), one (done, failed) entry for each step that read it; `extra` counts what has no document of its own.
        units: dict[str, list[tuple[bool, bool]]] = {}
        extra = [0, 0, 0]  # done, total, failed
        if not node["children"] and node["kind"] in RUN_KINDS:
            node["done"], node["total"] = (
                0,
                0,
            )  # a step that handed nothing to a lane has no pages
        elif not node["children"]:
            if node["document_id"]:
                units[node["document_id"]] = [(node["state"] == "done", failed == 1)]
                node["done"], node["total"] = (1 if node["state"] == "done" else 0), 1
            else:
                node["done"], node["total"] = (1 if node["state"] == "done" else 0), 1
                counted = json.loads(detail) if detail else {}
                if (
                    isinstance(counted.get("total"), int)
                    and counted["total"] > 0
                    and isinstance(counted.get("done"), int)
                ):
                    # A leaf that counts its own pages (a try: its pages live in a scratch copy that is gone after) says so
                    node["done"], node["total"] = (
                        (
                            counted["total"]
                            if node["state"] == "done"
                            else counted["done"]
                        ),
                        counted["total"],
                    )
                extra = [node["done"], node["total"], failed]
        else:
            for child in node["children"]:
                usage += roll(child)
            # A page read again (after a passing cause, #5555) is one page: its last attempt counts, as in
            # the run's account (#5654: the tree said failed 1 for a page read again and done).
            last: dict[Any, dict[str, Any]] = {}
            for child in node["children"]:  # in the order they were made
                page = child["document_id"] and not child["children"]
                last[(child["kind"], child["document_id"]) if page else child["id"]] = (
                    child
                )
            for child in last.values():
                for document, entries in child["_units"].items():
                    units.setdefault(document, []).extend(entries)
                for i in range(3):
                    extra[i] += child["_extra"][i]
            # A page is done only when it is done in every step that has not finished: a page missing from a FINISHED step was
            # skipped there by design; missing from an unfinished one it has not been reached yet (## 682).
            pending = [
                c
                for c in last.values()
                if c["kind"] in RUN_KINDS and c["state"] != "done"
            ]
            node["done"] = extra[0] + sum(
                1
                for document, e in units.items()
                if all(d for d, _ in e)
                and all(document in c["_units"] for c in pending)
            )
            node["total"] = extra[1] + len(units)
            failed += extra[2] + sum(1 for e in units.values() if any(f for _, f in e))
        node["_units"], node["_extra"] = units, extra
        node["name"] = kind_name(node["kind"])
        node["failed"] = (
            failed  # the pages under it that failed; each says why on its own row
        )
        # What a running row works on now (#5561): its running child by name, and what that one works on.
        running = next((c for c in node["children"] if c["state"] == "running"), None)
        node["working_on"] = (
            ", ".join(
                p
                for p in (
                    running["display_name"] or running["name"],
                    running["working_on"],
                )
                if p
            )
            if running is not None and node["state"] in ("running", "paused")
            else None
        )
        # The last work heard under it: its own start or finish, or its children's (a paused row's clock stops there).
        heard = [t for t in (node["started_at"], node["finished_at"]) if t] + [
            c["_heard"] for c in node["children"] if c.get("_heard")
        ]
        node["_heard"] = max(heard, key=ensure_utc) if heard else None
        # How long it took: its own start to its finish (until now while it runs; until its last work while it is
        # paused, so a run paused after 3 minutes does not read "1 h" the next morning, #6588).
        start = node["started_at"] or (
            node["created_at"] if node["kind"] in RUN_KINDS else None
        )
        end = node["finished_at"] or (
            now
            if node["state"] == "running"
            else node["_heard"]
            if node["state"] == "paused"
            else None
        )
        node["seconds"] = (
            max(0.0, (ensure_utc(end) - ensure_utc(start)).total_seconds())
            if start and end
            else None
        )
        # Cost from the vendored price list, summed; null unless every call under it is priced
        # (never zero, never a guess).
        totals = aggregate_usage(usage)
        node["tokens"] = totals.total_tokens
        node["cost_usd"] = totals.cost_usd if totals.priced else None
        node["unpriced_models"] = totals.unpriced_models
        node["cost_estimated"] = totals.cost_estimated
        # Where the calls under it ran, and how many went to each place (`ai.where.row-names-the-place`, #5582);
        # a call recorded before places carries none and is not counted under a guess.
        places: dict[str, int] = {}
        for entry in usage:
            if entry.get("place"):
                places[entry["place"]] = places.get(entry["place"], 0) + 1
        node["places"] = places
        # A page's Tools (`activity.run.tree-steps-pages-tools`, #7118): each model call recorded on its row, as the entry says it.
        node["tools"] = (
            [_tool_of(entry) for entry in usage if isinstance(entry, dict)]
            if not node["children"] and node["kind"] not in RUN_KINDS
            else []
        )
        return usage

    root = nodes[job_id]
    roll(root)
    _name_what_runs_work_on(root)
    for node in (
        nodes.values()
    ):  # absolute times, as the engine recorded them (#5561, never "now")
        node.pop("_units", None)  # the roll-up's working, not part of the answer
        node.pop("_extra", None)
        node.pop("_heard", None)
        if (
            node["started_at"] is None
            and node["kind"] in RUN_KINDS
            and node["state"] != "waiting"
        ):
            node["started_at"] = node[
                "created_at"
            ]  # a run row written before it said when it started
        for key in ("started_at", "finished_at", "created_at"):
            node[key] = (
                ensure_utc(node[key]).isoformat() if node[key] is not None else None
            )
    return root


def listed_name(db: "Database", job_id: str) -> str | None:
    """A stored job's name as its kind names it ("Update kept export · Letters · 12 pages"), for the jobs list as for its
    tree; None when its kind has no `names` or the row is gone."""
    row = db.execute_fetchone("SELECT id, kind, subject, detail FROM jobs WHERE id = ?", [job_id], committed=True)
    if row is None:
        return None
    return _named_by_its_kind(db, {"id": row[0], "kind": row[1], "subject": row[2], "detail": row[3]})


def _named_by_its_kind(db: "Database", node: dict[str, Any]) -> str | None:
    """A row named by its kind's own `names` (a subject that is no document), or None."""
    kind = KINDS.get(node["kind"])
    if kind is None or kind.names is None:
        return None
    try:
        detail = json.loads(node["detail"]) if node["detail"] else {}
        return kind.names(db, node["subject"] or "", detail if isinstance(detail, dict) else {})
    except Exception:  # noqa: BLE001 -- a name is the extra; the row is listed without it
        logger.warning("could not name job %s", node["id"], exc_info=True)
        return None


def _run_kind_name(node: dict[str, Any]) -> str | None:
    """A run's or a step's name as its record has it ("Transcribe", "Entities"), never its id (#5561): the
    name written with its row, else a step's part of its subject ("<run id>:<step>")."""
    try:
        detail = json.loads(node["detail"]) if node["detail"] else {}
    except (TypeError, ValueError):
        detail = {}
    name = detail.get("name") if isinstance(detail, dict) else None
    if name:
        return str(name)
    if node["kind"] == "workflow-step" and ":" in (node["subject"] or ""):
        return node["subject"].rsplit(":", 1)[-1] or None
    return None


def waiting_reason_under(db: "Database", run_id: str) -> str | None:
    """What a page of this run is waiting for: a waiting page's reason as `waiting_reason` decides it
    (#5606), or a running slot's own wait from its row (a memory wait says so there, #5537, #5555)."""
    _ensure(db)
    row = db.execute_fetchone(
        "SELECT id, kind, state, reason, created_at, run_after FROM jobs WHERE (parent_id = ? OR parent_id LIKE ?) "
        "AND (state = 'waiting' OR (state = 'running' AND reason LIKE 'Waiting%')) ORDER BY created_at LIMIT 1",
        [run_id, f"{run_id}:%"],
        committed=True,
    )
    if row is None:
        return None
    job_id, kind, state, reason, created_at, run_after = row
    if state != "waiting":
        return reason
    if _lane_held_by(db, _lane_of(job_id, kind), run_id):
        return None  # its turn behind this run's own pages: the run is reading, not waiting (#5685)
    return waiting_reason(
        db, job_id, kind, stored=reason, created_at=created_at, run_after=run_after
    )


def _lane_held_by(db: "Database", lane_name: str, run_id: str) -> bool:
    """Every job running on the lane is this run's own (a page of it, or the run itself)."""
    lane = _scheduler.lanes.get(lane_name)
    running = list(lane.running) if lane is not None else []
    if not running:
        return False
    for job_id in running:
        seen: set[str] = set()
        current: str | None = job_id
        while current and current not in seen and current != run_id:
            seen.add(current)
            row = db.execute_fetchone(
                "SELECT parent_id FROM jobs WHERE id = ?", [current], committed=True
            )
            current = row[0] if row else None
        if current != run_id:
            return False
    return True


def last_heard(db: "Database", run_id: str) -> Any:
    """The last moment a run recorded work on its rows: its own, its steps' and its pages' (#5555)."""
    _ensure(db)
    row = db.execute_fetchone(
        "SELECT max(greatest(COALESCE(finished_at, created_at), COALESCE(started_at, created_at))) FROM jobs "
        "WHERE id = ? OR id LIKE ? OR parent_id LIKE ?",
        [run_id, f"{run_id}:%", f"{run_id}:%"],
    )
    return row[0] if row else None


def parent_kind(db: "Database", job_id: str) -> str | None:
    """The kind of the job a job's row is under (a recipe's step run is under its run-a-recipe row); None for none."""
    _ensure(db)
    row = db.execute_fetchone(
        "SELECT p.kind FROM jobs c JOIN jobs p ON p.id = c.parent_id WHERE c.id = ?",
        [job_id],
    )
    return row[0] if row else None


def fail_run_rows(db: "Database", run_id: str, reason: str) -> None:
    """A run the engine did not finish (#5555): its row and its unfinished steps' rows fail with `reason`."""
    _ensure(db)
    db.execute(
        "UPDATE jobs SET state = 'failed', reason = ?, finished_at = ? WHERE (id = ? OR id LIKE ?) "
        "AND kind IN ('workflow', 'workflow-step') AND state NOT IN ('done', 'failed', 'cancelled')",
        [reason, utc_now(), run_id, f"{run_id}:%"],
    )


def pause_run_rows(db: "Database", run_id: str, reason: str) -> None:
    """A run its project's close paused (#6596): its row and its unfinished steps' rows are paused with `reason`."""
    _ensure(db)
    db.execute(
        "UPDATE jobs SET state = 'paused', reason = ? WHERE (id = ? OR id LIKE ?) "
        "AND kind IN ('workflow', 'workflow-step') AND state NOT IN ('done', 'failed', 'cancelled')",
        [reason, run_id, f"{run_id}:%"],
    )


def _key(db: "Database") -> str:
    from fichero_server.db.manager import DatabaseManager

    return DatabaseManager._cache_key(Path(db.path).parent)


def _still_open(db: "Database") -> bool:
    """Whether this connection is still its project's open one (not closed, nor replaced by a reopen)."""
    from fichero_server.db.manager import db_manager

    return db_manager.open_database(_key(db)) is db


_ALTER_FAILURES_LOGGED: set[str] = set()


def apply_added_columns(execute: Callable[..., Any], path: str) -> bool:
    """Add the columns later releases gave `jobs` (idempotent). A statement that fails is logged ONCE per library
    and statement and the rest still run. Only the two newest columns have a fallback: the list shows every failed job
    when `cleared_at` is missing (`_has_cleared_at`) and lists no row as waiting by `waiting_on` when that is missing
    (`wait_on` and `wait_over` do nothing); the older columns are required, and a failure that hits all of them (a
    read-only file, a lock) is not hidden by a list that degrades (#5814, review 204, review 237). Returns whether every
    statement applied."""
    done = True
    for statement in _ADDED_COLUMNS:
        try:
            execute(statement)
        except Exception as exc:
            done = False
            if f"{path}|{statement}" not in _ALTER_FAILURES_LOGGED:
                _ALTER_FAILURES_LOGGED.add(f"{path}|{statement}")
                logger.error(
                    "%s: could not apply %r (%s: %s); the jobs list degrades until it can",
                    path,
                    statement,
                    type(exc).__name__,
                    str(exc).splitlines()[0][:200],
                )
    return done


def _ensure(db: "Database") -> None:
    # The CREATE IF NOT EXISTS runs once per CONNECTION, not per call (#5843): the Activity poll called this every
    # second, and each DDL waited on the database's transaction gate behind a Kraken or derivatives write, on the
    # event loop (255 s). A new connection (reconnect, library reopened) runs it again.
    if getattr(db, "_jobs_schema_on", None) is not db.conn:
        db.execute(_SCHEMA)
        db._jobs_schema_on = db.conn
    # Once per CONNECTION, not per path (#5814): a reconnect after an invalidated connection (an ALTER that
    # was never committed is gone) or a library opened afresh at the same path starts from the file's
    # real columns, and a path-keyed cache skipped the ALTER there, so every read said "column not found".
    # Also applied when the library opens (`Database._apply_added_jobs_columns`). A failed ALTER is tried
    # again at the next read (cheap, IF NOT EXISTS) and logged once.
    if getattr(db, "_jobs_columns_on", None) is not db.conn:
        if apply_added_columns(db.execute, str(db.path)):
            db._jobs_columns_on = db.conn


def _has_column(db: "Database", name: str) -> bool:
    """Whether `jobs.<name>` is there; false only when its ALTER failed (every added column was applied when this
    connection's `_jobs_columns_on` is set)."""
    if getattr(db, "_jobs_columns_on", None) is db.conn:
        return True
    return (
        db.execute_fetchone(
            "SELECT 1 FROM information_schema.columns WHERE table_name = 'jobs' AND column_name = ?",
            [name],
        )
        is not None
    )


def _has_cleared_at(db: "Database") -> bool:
    """The lists show every failed job when `cleared_at` is missing."""
    return _has_column(db, "cleared_at")


def _has_deleted_at(db: "Database") -> bool:
    return _has_column(db, "deleted_at")


def usage_rows_since(db: "Database", since) -> list[tuple]:
    """(kind, model, state, target, detail, started_at, finished_at, reason) of every job running, or started or finished
    since `since`, deleted ones left out: the Activity window's Models figures read these."""
    _ensure(db)
    hidden = " AND deleted_at IS NULL" if _has_deleted_at(db) else ""
    return db.execute_fetchall(
        "SELECT kind, model, state, target, detail, started_at, finished_at, reason FROM jobs "
        f"WHERE (state = 'running' OR finished_at >= ? OR started_at >= ?){hidden}",
        [since, since],
    )


def _hidden_filter(db: "Database", *, archived: bool = False) -> str:
    """The SQL that hides what no list shows: deleted rows always; archived rows unless the archive is asked for."""
    out = " AND deleted_at IS NULL" if _has_deleted_at(db) else ""
    if not archived and _has_cleared_at(db):
        out += " AND cleared_at IS NULL"
    return out


def _clear_waiting_on(db: "Database") -> str:
    """`, waiting_on = NULL` for an UPDATE's SET list when the column is there, else nothing."""
    return ", waiting_on = NULL" if _has_column(db, "waiting_on") else ""


def _not_deleted(db: "Database") -> str:
    return " AND deleted_at IS NULL" if _has_deleted_at(db) else ""


def _was_deleted(db: "Database", kind: str, subjects: list[str]) -> set[str]:
    """The subjects among `subjects` that have a row of this kind a person deleted."""
    if not _has_deleted_at(db):
        return set()
    found: set[str] = set()
    for chunk in _chunks(list(subjects), 500):
        marks = ", ".join("?" for _ in chunk)
        found.update(r[0] for r in db.execute_fetchall(
            f"SELECT DISTINCT subject FROM jobs WHERE kind = ? AND deleted_at IS NOT NULL AND subject IN ({marks})",
            [kind, *chunk]))
    return found


def _live_row(db: "Database", kind: str, subject: str) -> bool:
    """A waiting or paused, not deleted row of this kind and subject exists."""
    return db.execute_fetchone(
        f"SELECT 1 FROM jobs WHERE kind = ? AND subject = ? AND state IN ('waiting', 'paused'){_not_deleted(db)}",
        [kind, subject]) is not None


@contextlib.contextmanager
def not_what_was_deleted() -> Iterator[None]:
    """Inside it, `enqueue_many` does not queue a subject whose row of that kind a person deleted: the open's
    re-queue of stranded work is not new material (`activity.engine.open-queues-nothing-twice`)."""
    token = _skip_deleted.set(True)
    try:
        yield
    finally:
        _skip_deleted.reset(token)


def enqueue(
    db: "Database",
    kind: str,
    subject: str,
    *,
    started_by: str = "automatic",
    detail: str | None = None,
    run_after: Any = None,
    watched: bool = False,
) -> str:
    """Queue one job, inside the caller's transaction if it has one. A job of this kind already
    WAITING for this subject is reused: it reads its input when it runs, so it covers this change
    too (many corrections to a page make one job). `detail` (JSON) is written with a new row.
    `watched`: a person waits on it, so it goes first in its lane at utility QoS
    (`activity.throttle.watched-first`); a reused job becomes watched too. Returns the job id."""
    _ensure(db)
    row = db.execute_fetchone(
        f"SELECT id FROM jobs WHERE kind = ? AND subject = ? AND state IN ('waiting', 'paused'){_not_deleted(db)}",
        [kind, subject],
    )
    if row:
        job_id = row[0]
        if watched:  # a person waits on it: a row paused at quit (or by them) that it reuses runs again, never swallows the ask
            db.execute(
                f"UPDATE jobs SET state = 'waiting', reason = NULL, run_after = NULL{_clear_waiting_on(db)} "
                "WHERE id = ? AND state = 'paused'",
                [job_id],
            )
    else:
        job_id = _insert(
            db, kind, subject, KINDS[kind].model if kind in KINDS else None, started_by
        )
        if detail is not None:
            db.execute("UPDATE jobs SET detail = ? WHERE id = ?", [detail, job_id])
    if (
        run_after is not None
    ):  # a quiet period: each new change pushes it later (one job for a run of changes)
        db.execute("UPDATE jobs SET run_after = ? WHERE id = ?", [run_after, job_id])
    if watched:
        db.execute("UPDATE jobs SET watched = TRUE WHERE id = ?", [job_id])
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))
    return job_id


#: The kinds whose row watches a Job elsewhere (Hugging Face or a cluster, its id the row's `target`).
FAR_SIDE_KINDS = ("train-a-model", "read-at-scale", "cloud-batch")


def details_of_kinds(
    db: "Database", kinds: tuple[str, ...] | list[str]
) -> list[tuple[datetime, dict[str, Any]]]:
    """Every row of these kinds as (created_at in UTC, its detail), oldest first."""
    _ensure(db)
    rows = db.execute_fetchall(
        f"SELECT created_at, detail FROM jobs WHERE kind IN ({', '.join('?' for _ in kinds)}) "
        "ORDER BY created_at",
        list(kinds),
    )
    return [(ensure_utc(at), json.loads(raw or "{}")) for at, raw in rows]


def enqueue_remote(
    db: "Database",
    kind: str,
    subject: str,
    *,
    target: str,
    detail: str,
    reason: str,
    started_by: str,
) -> str:
    """Queue one job sent to another place, with where it runs and its detail (JSON) written in the
    same statement, so the scheduler never claims it before it knows what to do."""
    _ensure(db)
    job_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO jobs (id, kind, subject, model, state, reason, attempts, started_by, created_at, target, detail) "
        "VALUES (?, ?, ?, NULL, 'waiting', ?, 0, ?, ?, ?, ?)",
        [job_id, kind, subject, reason, started_by, utc_now(), target, detail],
    )
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))
    return job_id


def record_not_run(
    db: "Database",
    kind: str,
    subject: str,
    *,
    reason: str,
    detail: str,
    started_by: str,
) -> str:
    """A job that was asked for and could not run, as a finished row that says why (#5575): `failed`, so
    Activity lists it among the failures with its reason, and nothing is queued."""
    _ensure(db)
    job_id = str(uuid.uuid4())
    now = utc_now()
    db.execute(
        "INSERT INTO jobs (id, kind, subject, model, state, reason, attempts, started_by, created_at, finished_at, "
        "detail) VALUES (?, ?, ?, NULL, 'failed', ?, 0, ?, ?, ?, ?)",
        [job_id, kind, subject, reason, started_by, now, now, detail],
    )
    return job_id


def requeue(db: "Database", job_id: str, *, reason: str) -> None:
    """Put a finished stored job back to waiting (a reading run whose failed shards are re-sent)."""
    _ensure(db)
    db.execute(
        "UPDATE jobs SET state = 'waiting', reason = ?, finished_at = NULL WHERE id = ?",
        [reason, job_id],
    )
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))


def parent_of(db: "Database", job_id: str) -> str | None:
    """The job a job runs under (a recipe step's run under its recipe run), or None."""
    _ensure(db)
    row = db.execute_fetchone("SELECT parent_id FROM jobs WHERE id = ?", [job_id])
    return row[0] if row and row[0] else None


def page_jobs_of_run(db: "Database", thread_id: str, limit: int = 200) -> list[tuple[str, str | None]]:
    """The kind and detail of a run's page jobs (its rows and its steps' rows), committed: where the run ran (#6588)."""
    return db.execute_fetchall(
        "SELECT kind, detail FROM jobs WHERE parent_id = ? OR parent_id LIKE ? LIMIT ?",
        [thread_id, thread_id + ":%", limit], committed=True)


def document_names(db: "Database", ids: list[str]) -> dict[str, str]:
    """The names of the documents among `ids`, by id, in one committed read; an id that is no document is absent."""
    if not ids:
        return {}
    wanted = list(dict.fromkeys(ids))
    rows = db.execute_fetchall(f"SELECT id, name FROM documents WHERE id IN ({', '.join('?' for _ in wanted)})",
                               wanted, committed=True)
    return {row[0]: row[1] for row in rows if row[1]}


def finished_page_jobs_since(db: "Database", since: Any, run_kinds: Any) -> list[tuple]:
    """Each finished page job (a job under a run's step, not a run or step row) since `since`: its end, state, detail,
    target, model and parent, committed (the Activity history, #6588)."""
    kinds = list(run_kinds)
    return db.execute_fetchall(
        "SELECT finished_at, state, detail, target, model, parent_id FROM jobs WHERE parent_id IS NOT NULL "
        f"AND kind NOT IN ({', '.join('?' * len(kinds))}) AND state IN ('done', 'failed') AND finished_at >= ?",
        [*kinds, since], committed=True)


def latest_job_id(db: "Database", kind: str, subject: str) -> str | None:
    """The job of this kind and subject a waiter should hang on: a live one first, else the newest."""
    row = db.execute_fetchone(
        "SELECT id FROM jobs WHERE kind = ? AND subject = ? ORDER BY "
        "CASE WHEN state IN ('waiting', 'running', 'paused') THEN 0 ELSE 1 END, created_at DESC LIMIT 1",
        [kind, subject])
    return row[0] if row else None


def read_job(db: "Database", job_id: str) -> dict[str, Any] | None:
    """One job's row (its `detail` as stored, JSON text), or None."""
    _ensure(db)
    row = db.execute_fetchone(
        "SELECT id, kind, subject, state, reason, detail, created_at, started_by FROM jobs WHERE id = ?",
        [job_id],
        committed=True,
    )
    if row is None:
        return None
    return dict(
        zip(
            (
                "id",
                "kind",
                "subject",
                "state",
                "reason",
                "detail",
                "created_at",
                "started_by",
            ),
            row,
        )
    )


def times(db: "Database", job_ids: list[str]) -> dict[str, tuple[Any, Any]]:
    """Each job's (started_at, finished_at) from its row (#6215: a step's time survives a restart)."""
    _ensure(db)
    ids = [i for i in dict.fromkeys(job_ids) if i]
    if not ids:
        return {}
    rows = db.execute_fetchall(
        f"SELECT id, started_at, finished_at FROM jobs WHERE id IN ({', '.join('?' * len(ids))})",
        ids,
        committed=True,
    )
    return {r[0]: (r[1], r[2]) for r in rows}


#: A finished job's calls, rolled up once: (calls, dollars of the priced ones, every call priced), keyed by the job and
#: its end, so a poll never re-reads a finished step's page rows (review b24).
# ponytail: one small tuple per finished batch for the process's life; an LRU if a library runs millions of batches.
_FINISHED_COST: dict[tuple[str, Any], tuple[int, float, bool]] = {}


def cost_under(
    db: "Database", job_ids: list[str], ended: dict[str, tuple[Any, Any]] | None = None
) -> float | None:
    """The dollars of every model call under these jobs, as `tree` rolls them up: null unless every call is priced, and
    null for no calls or a free sum (a local step says its time, never "$0"; `recipes-run.timing.cost-per-step`, #6234).

    `ended`: `times`' (started_at, finished_at) for the jobs; a job with a finished_at is read once and remembered, so a
    poll reads only the running jobs' calls."""
    from fichero_server.llm.usage import aggregate_usage

    _ensure(db)
    ids = [i for i in dict.fromkeys(job_ids) if i]
    if not ids:
        return None
    key = {
        i: (i, ended[i][1])
        if ended and ended.get(i) and ended[i][1] is not None
        else None
        for i in ids
    }
    unread = [i for i in ids if key[i] is None or key[i] not in _FINISHED_COST]
    usage: dict[str, list[dict[str, Any]]] = {i: [] for i in unread}
    if unread:
        rows = db.execute_fetchall(
            f"WITH RECURSIVE t AS (SELECT id AS root, id, kind, detail FROM jobs WHERE id IN ({', '.join('?' * len(unread))}) "
            "UNION ALL SELECT t.root, j.id, j.kind, j.detail FROM jobs j JOIN t ON j.parent_id = t.id) "
            f"SELECT root, detail FROM t WHERE detail IS NOT NULL AND kind NOT IN ({', '.join('?' * len(RUN_KINDS))})",
            [*unread, *RUN_KINDS],
            committed=True,
        )
        for root, detail in rows:
            usage[root].extend((json.loads(detail) or {}).get("usage", []))
    rolled = []
    for i in ids:
        if i in usage:
            totals = aggregate_usage(usage[i])
            sums = (totals.model_calls, totals.cost_usd or 0.0, totals.priced)
            if key[i] is not None:
                _FINISHED_COST[key[i]] = sums
        else:
            sums = _FINISHED_COST[key[i]]
        rolled.append(sums)
    calls = sum(n for n, _c, _p in rolled)
    cost = sum(c for _n, c, _p in rolled)
    priced = all(p for n, _c, p in rolled if n)
    return cost if calls and priced and cost else None


def work_under(db: "Database", job_ids: list[str]) -> dict[str, list[tuple[Any, ...]]]:
    """Each job's page jobs, in one read: the first rows under it (or the job itself) whose kind is not a run's, as
    `tree` counts a page; never a page job's own children. Each row: (kind, subject, started_at, finished_at, state,
    detail). `recipes-run.timing.page-time-is-the-page-job` (#6809)."""
    _ensure(db)
    ids = [i for i in dict.fromkeys(job_ids) if i]
    if not ids:
        return {}
    runs = ", ".join("?" * len(RUN_KINDS))
    # ponytail: every page row of the run's steps on each poll, as the stored timelines were; remember a finished
    # job's rows as `cost_under` does if a poll of a very large run grows slow.
    rows = db.execute_fetchall(
        f"WITH RECURSIVE t AS (SELECT id AS root, id, kind, subject, started_at, finished_at, state, detail FROM jobs "
        f"WHERE id IN ({', '.join('?' * len(ids))}) "
        "UNION ALL SELECT t.root, j.id, j.kind, j.subject, j.started_at, j.finished_at, j.state, j.detail "
        f"FROM jobs j JOIN t ON j.parent_id = t.id WHERE t.kind IN ({runs})) "
        f"SELECT root, kind, subject, started_at, finished_at, state, detail FROM t WHERE kind NOT IN ({runs})",
        [*ids, *RUN_KINDS, *RUN_KINDS],
        committed=True,
    )
    out: dict[str, list[tuple[Any, ...]]] = {i: [] for i in ids}
    for root, *row in rows:
        out[root].append(tuple(row))
    return out


def say(db: "Database", job_id: str, reason: str) -> None:
    """A job's reason in words, as it goes (a run downloading its pages from iCloud, #5669)."""
    db.execute("UPDATE jobs SET reason = ? WHERE id = ?", [reason or None, job_id])
    _heard_from(job_id)


def save_detail(
    db: "Database", job_id: str, detail: str, *, reason: str | None = None
) -> None:
    """Store a job's `detail` (JSON text) and, when given, its reason in words."""
    db.execute(
        "UPDATE jobs SET detail = ?, reason = COALESCE(?, reason) WHERE id = ?",
        [detail, reason, job_id],
    )
    _heard_from(job_id)


def start_own_row(db: "Database", kind: str, subject: str, detail: str, *, replaces_held: str) -> str:
    """A row the caller runs itself (not through the lane): made 'running' with its `detail` (JSON text). A row of the same
    kind and subject still waiting or paused is ended with the reason `replaces_held`. Returns the new row's id."""
    _ensure(db)
    db.execute(
        "UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = ? "
        "WHERE kind = ? AND subject = ? AND state IN ('waiting', 'paused')",
        [replaces_held, utc_now(), kind, subject],
    )
    job_id = _insert(db, kind, subject, None, "person")
    db.execute("UPDATE jobs SET state = 'running', started_at = ?, detail = ? WHERE id = ?", [utc_now(), detail, job_id])
    return job_id


def end_own_row(db: "Database", job_id: str, state: str, reason: str | None = None) -> None:
    """End a row `start_own_row` made, if it is still running."""
    db.execute(
        "UPDATE jobs SET state = ?, reason = ?, finished_at = ? WHERE id = ? AND state = 'running'",
        [state, reason, utc_now(), job_id],
    )


def detail_text(db: "Database", job_id: str) -> str | None:
    """A row's `detail` (JSON text), or None."""
    row = db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [job_id])
    return row[0] if row and row[0] else None


def running_row_of(db: "Database", kind: str, subject: str) -> tuple[str, str | None] | None:
    """The newest running row of this kind and subject: (id, detail text)."""
    row = db.execute_fetchone(
        "SELECT id, detail FROM jobs WHERE kind = ? AND subject = ? AND state = 'running' ORDER BY started_at DESC LIMIT 1",
        [kind, subject],
    )
    return (row[0], row[1]) if row else None


def _heard_from(job_id: str) -> None:
    """A running job showed progress: the model lane's stuck-lane deadline counts from now (#6213)."""
    lane = _scheduler.lanes["local-ml"]
    if job_id in lane.running:
        lane.heard[job_id] = time.monotonic()


@contextlib.contextmanager
def _live_call():
    """This thread's model-lane job waits on one model call that says nothing while it computes (a Kraken page: about 39 s
    on the M4, minutes on a 4-core Mac, #5846): slow, never stuck, as `lane_slot`'s call is (#6213)."""
    job_id, lane = current_job_id(), _scheduler.lanes["local-ml"]
    if job_id is None or job_id not in lane.running or job_id in lane.live_calls:
        yield
        return
    lane.live_calls.add(job_id)
    try:
        yield
    finally:
        lane.live_calls.discard(job_id)


def job_id_for(db: "Database", kind: str, subject: str) -> str | None:
    """The newest job of this kind on this subject."""
    row = db.execute_fetchone(
        "SELECT id FROM jobs WHERE kind = ? AND subject = ? ORDER BY created_at DESC LIMIT 1",
        [kind, subject],
    )
    return row[0] if row else None


def newest_job_id_of_kinds(db: "Database", kinds: tuple[str, ...]) -> str | None:
    """The newest job of any of these kinds, on any subject."""
    row = db.execute_fetchone(
        f"SELECT id FROM jobs WHERE kind IN ({', '.join('?' for _ in kinds)}) "
        "ORDER BY created_at DESC LIMIT 1",
        list(kinds),
    )
    return row[0] if row else None


def end_cancelled(db: "Database", job_id: str, reason: str) -> None:
    """End a job whose work elsewhere was cancelled from here while nothing here was following it
    (an adopted job this engine could not reach, #5449): `cancelled`, with the reason."""
    db.execute(
        "UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = ? WHERE id = ?",
        [reason, utc_now(), job_id],
    )


def come_back_after(db: "Database", job_id: str, seconds: float) -> None:
    """A job about to raise `JobDeferred` asks not to be taken up again for `seconds` (a download whose
    connection broke on every try waits a while before it tries again, #5660)."""
    db.execute(
        "UPDATE jobs SET run_after = ? WHERE id = ?",
        [utc_now() + timedelta(seconds=seconds), job_id],
    )


def say_pausing(db: "Database", job_id: str) -> None:
    """A running job asked to pause says so until it does (#5933)."""
    db.execute(
        "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'running'",
        [PAUSING, job_id],
    )


#: The page in view first (`activity.foreground.rank-on-the-row-and-the-pick`, #6442; Step 1.14 of the activity spec).
#: A client that has not reported for this long loses its set (three missed 30 s heartbeats).
FOREGROUND_EXPIRES_SECONDS = 90.0
#: Foreground picks in a row on a lane before one goes to the oldest job that is not foreground.
FOREGROUND_PICKS_BEFORE_ONE_OTHER = 3
#: A job waiting this long behind foreground picks goes next, once (`activity.foreground.background-never-starved`).
FOREGROUND_AGE_SECONDS = 300.0
#: Each project's clients' sets: library key -> client -> (when it lapses, monotonic; [(subject, view rank)]).
_FOREGROUND: dict[str, dict[str, tuple[float, list[tuple[str, int]]]]] = {}
_FOREGROUND_LOCK = threading.Lock()


def _step_order(kind: str) -> int:
    """A kind's place in the pipeline (`KINDS`' order: the thumbnail and working rendition, Find Regions, Find Lines,
    the Reader), so a page's waiting jobs run in sequence."""
    order = list(KINDS)
    return min(order.index(kind), 99) if kind in order else 99


def set_foreground(db: "Database", client: str, items: list[tuple[str, int]]) -> int:
    """The page (or pages) a client has in view: its set REPLACES the client's last one and lapses after
    `FOREGROUND_EXPIRES_SECONDS` without a report. Every WAITING job of a subject in any live set is ranked above 0, the
    view's first item highest and, within a page, in step order; every other waiting row goes back to 0. Never a new row,
    never a done job re-run. Returns how many rows are ranked."""
    with _FOREGROUND_LOCK:
        sets = _FOREGROUND.setdefault(_key(db), {})
        if items:
            sets[client] = (time.monotonic() + FOREGROUND_EXPIRES_SECONDS, list(items))
        else:
            sets.pop(client, None)
    return _apply_foreground(db)


def _live_foreground(key: str) -> tuple[dict[str, int], bool]:
    """The live sets of a project as one: subject -> its best (lowest) view rank; and whether a set lapsed just now."""
    now = time.monotonic()
    with _FOREGROUND_LOCK:
        sets = _FOREGROUND.get(key, {})
        lapsed = [client for client, (until, _items) in sets.items() if until <= now]
        for client in lapsed:
            del sets[client]
        best: dict[str, int] = {}
        for _until, items in sets.values():
            for subject, rank in items:
                best[subject] = min(rank, best.get(subject, rank))
    return best, bool(lapsed)


def _apply_foreground(db: "Database") -> int:
    _ensure(db)
    if not _has_column(db, "foreground_rank"):
        return 0
    best, _lapsed = _live_foreground(_key(db))
    ranks: dict[str, int] = {}
    if best:
        marks = ", ".join("?" for _ in best)
        rows = db.execute_fetchall(
            f"SELECT id, kind, subject FROM jobs WHERE state = 'waiting' AND deleted_at IS NULL "
            f"AND split_part(subject, ':', 1) IN ({marks})", list(best))
        for job_id, kind, subject in rows:
            view = best.get(subject, best.get(str(subject).split(":", 1)[0], 99))
            ranks[job_id] = 10_000 - min(view, 99) * 100 - _step_order(kind)
    # The ranks this connection last wrote: a heartbeat that finds the same ranks rewrites nothing.
    if getattr(db, "_foreground_applied", None) == (db.conn, ranks):
        return len(ranks)
    db.execute("UPDATE jobs SET foreground_rank = 0 WHERE state = 'waiting' AND COALESCE(foreground_rank, 0) > 0")
    if ranks:
        values = ", ".join("(?, ?)" for _ in ranks)
        db.execute(f"UPDATE jobs SET foreground_rank = v.r FROM (VALUES {values}) v(id, r) WHERE jobs.id = v.id",
                   [x for pair in ranks.items() for x in pair])
        _scheduler.wake(_key(db))
    db._foreground_applied = (db.conn, ranks)
    return len(ranks)


def expire_foreground(db: "Database") -> None:
    """A client that stopped reporting loses its set; its rows go back to 0 (called as a lane looks at a project)."""
    _best, lapsed = _live_foreground(_key(db))
    if lapsed:
        _apply_foreground(db)


def _aged_behind_foreground(db: "Database", lane: Any, where: str, params: list[Any], now: Any) -> bool:
    """A job that is not foreground has waited `FOREGROUND_AGE_SECONDS` behind foreground picks: it goes next, once
    in that time (`activity.foreground.background-never-starved`)."""
    if time.monotonic() - lane.aged_pick_at < FOREGROUND_AGE_SECONDS:
        return False
    from datetime import timedelta

    oldest = db.execute_fetchone(
        f"SELECT 1 FROM jobs WHERE state = 'waiting' AND COALESCE(foreground_rank, 0) = 0 AND {where} "
        "AND created_at <= ? LIMIT 1", [*params, now - timedelta(seconds=FOREGROUND_AGE_SECONDS)])
    return oldest is not None


def wake_lane(db: "Database") -> None:
    """Look at the lane again once this transaction commits (a job let go of its pause is picked soon)."""
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))


def say_stopping(db: "Database", job_id: str) -> None:
    """A running job asked to stop says so until it does (#5609)."""
    db.execute(
        "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'running'",
        [STOPPING, job_id],
    )


#: Who stopped a job, by its id, for the words its row ends with (`activity.recipe-run.stop-reaches-its-step`):
#: the person's own Stop reads "Stopped by you"; an agent's or another account's names it. Held in memory: a stop the
#: engine did not finish is settled on the next open in the person's words.
_STOPPED_BY: dict[str, str] = {}


def note_stopper(job_id: str, actor: str | None, client: str | None = None) -> None:
    """Remember who asked this job to stop: an account other than the owner by its name; the owner through an
    agent's client (the MCP server, the command line) as "you, through <client>"."""
    if actor and actor not in ("owner", "system"):
        _STOPPED_BY[job_id] = actor
    elif client:  # the app sends no client name
        _STOPPED_BY[job_id] = "you, through " + _CLIENT_WORDS.get(client, client)
    else:  # the owner's own stop is recorded too, so a later engine stop's setdefault keeps it (#6240); else nobody (#6005)
        _STOPPED_BY[job_id] = "you" if actor == "owner" else ""


def pass_stopper(parent_id: str, child_id: str) -> None:
    """A step stopped because its run was stopped names whoever stopped the run (#6005)."""
    # A step someone stopped itself keeps who did (#6240); the engine's "" (a restore's stop_everything reaching the step
    # first) names nobody, so the run's stopper replaces it (#6242).
    if parent_id in _STOPPED_BY and not _STOPPED_BY.get(child_id):
        _STOPPED_BY[child_id] = _STOPPED_BY[parent_id]


_CLIENT_WORDS = {"fichero-mcp": "an agent (MCP)", "fichero-cli": "the command line"}


def stopped_by(job_id: str | None) -> str:
    """The words a stopped job's row ends with: "Stopped by you", by whom else asked, or "Stopped" when no one known."""
    who = _STOPPED_BY.get(job_id or "", "you")
    return f"Stopped by {who}" if who else "Stopped"


def cancel_waiting(db: "Database", job_id: str) -> None:
    """End a job that has not started: `cancelled`, "Stopped by you" (or by whom else asked)."""
    db.execute(
        "UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = ? "
        "WHERE id = ? AND state IN ('waiting', 'paused')",
        [stopped_by(job_id), utc_now(), job_id],
    )


def enqueue_many(
    db: "Database", kind: str, subjects: list[str], *, started_by: str = "automatic", held: bool = False
) -> list[Future]:
    """`enqueue` for many subjects in a few statements (an import queues thousands of pages
    inside its own transaction, where a statement per page would be felt). Returns one future
    per subject, resolved with the job's result when it finishes in this process; a job finished
    after a restart resolves nothing (nobody is waiting on it any more). `held`: a new row is made paused with the
    quit's reason, for the launch alert's Continue (`stopped_at_quit`), and starts nothing."""
    if not subjects:
        return []
    _ensure(db)
    ids: dict[str, str] = {}
    for chunk in _chunks(list(dict.fromkeys(subjects)), 500):
        marks = ", ".join("?" for _ in chunk)
        ids.update(
            db.execute_fetchall(
                f"SELECT subject, id FROM jobs WHERE kind = ? AND state IN ('waiting', 'paused') "
                f"AND subject IN ({marks}){_not_deleted(db)}",
                [kind, *chunk],
            )
        )
    new = [subject for subject in dict.fromkeys(subjects) if subject not in ids]
    if new and _skip_deleted.get():
        gone = _was_deleted(db, kind, new)
        new = [subject for subject in new if subject not in gone]
    model = KINDS[kind].model if kind in KINDS else None
    now = utc_now()
    for chunk in _chunks(new, 200):
        rows = [(str(uuid.uuid4()), subject) for subject in chunk]
        ids.update((subject, job_id) for job_id, subject in rows)
        db.execute(
            "INSERT INTO jobs (id, kind, subject, model, state, reason, attempts, started_by, created_at) VALUES "
            + ", ".join("(?, ?, ?, ?, ?, ?, 0, ?, ?)" for _ in rows),
            [
                value
                for job_id, subject in rows
                for value in (
                    job_id, kind, subject, model, "paused" if held else "waiting", QUIT_REASON if held else None,
                    started_by, now,
                )
            ],
        )
    futures = [_scheduler.watch(ids[subject]) for subject in subjects if subject in ids]
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))
    return futures


def _chunks(items: list, size: int) -> list[list]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _is_attached(kind: str) -> bool:
    return kind in KINDS and KINDS[kind].run is None


def _insert(
    db: "Database",
    kind: str,
    subject: str,
    model: str | None,
    started_by: str,
    watched: bool = False,
) -> str:
    job_id = str(uuid.uuid4())
    db.execute(
        "INSERT INTO jobs (id, kind, subject, model, state, attempts, started_by, watched, created_at) "
        "VALUES (?, ?, ?, ?, 'waiting', 0, ?, ?, ?)",
        [job_id, kind, subject, model, started_by, watched, utc_now()],
    )
    return job_id


def submit(
    db: "Database",
    kind: str,
    subject: str,
    *,
    model: str,
    fn: Callable[[], Any],
    started_by: str = "workflow",
    lane: str = "local-ml",
    run_id: str | None = None,
    parent_id: str | None = None,
) -> Future:
    """Hand the local-model lane one piece of work a caller is WAITING for (a workflow step's
    Kraken page) and return a future for its result.

    The work is a row like any job: visible in Activity, grouped with the other work for `model`
    (a folder's pages keep one reader loaded), and never run beside another heavy model. Only the
    model work belongs here: anything after it that waits on the network (a vision model reading
    the lines Kraken found) runs in the caller, off the lane.

    A person is waiting, so the global pause does not hold it (spec open question 2); the row says
    it ran although background work is paused. Cancelling the future before the work starts
    cancels the row (an awaiting task that is cancelled does this). Not re-run after a restart:
    the row holds no recipe for the work, and the caller's run resumes or fails on its own, so
    `resume` cancels it."""
    _ensure(db)
    future: Future = Future()
    job_id = _insert(
        db, kind, subject, model, started_by, watched=_person_waiting.get()
    )
    parent = _current_step()
    if parent:  # a page of a step of a run (`activity.jobs-are-a-tree`)
        _ensure_step_row(db, parent)
        db.execute("UPDATE jobs SET parent_id = ? WHERE id = ?", [parent, job_id])
    elif parent_id:  # a page of a RECIPE step: it has no workflow node context, so its caller names the row it hangs under
        db.execute("UPDATE jobs SET parent_id = ? WHERE id = ?", [parent_id, job_id])
    future.job_id = job_id  # type: ignore[attr-defined] -- what `withdraw` cancels
    _scheduler.attach(job_id, fn, future, lane, run_id)
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))
    return future


def _open_library(library_path: str | None) -> "Database | None":
    if not library_path:
        return None
    from fichero_server.db.manager import DatabaseManager, db_manager

    return db_manager.open_database(DatabaseManager._cache_key(library_path))


#: How often a page waiting for the lane looks at its run's Stop flag.
STOP_POLL_MAX_SECONDS = 1.0
STOP_POLL_SECONDS = 0.25


async def run_on_lane(
    library_path: str | None,
    kind: str,
    subject: str,
    *,
    model: str,
    fn: Callable[[], Any],
    run_id: str | None = None,
) -> Any:
    """`submit` for an async caller with a library path. Work outside an open project has no
    table to be a row in, and runs on a worker thread as it did before the queue.

    With `run_id`, Stop on that run reaches the page while it is still WAITING for the lane:
    its row is cancelled ("Stopped by you") and `WorkflowCancelled` is raised, the runner's
    signal for a stop, not a failure. A page already running is not waited for: its result is
    dropped and it ends on the lane (`_stop_the_page`)."""
    from fichero_server.core.no_model_in_get import forbid_in_get

    forbid_in_get("model work")
    db = _open_library(library_path)
    if db is None:
        return await asyncio.to_thread(fn)
    future = submit(db, kind, subject, model=model, fn=fn, run_id=run_id)
    return await _wait_for_lane(db, future, asyncio.wrap_future(future), run_id)


#: A page whose document went to the Trash while it waited (#6232, `activity.run.trashed-pages-leave-the-run`).
TRASHED_PAGE = "Skipped: the page was moved to the Trash"


def _in_the_trash(db: "Database", subject: str | None) -> bool:
    """The job's subject is a document in the Trash; a subject that is no document (a file name, a run) is not."""
    found = (
        db.execute_fetchone("SELECT deleted_at FROM documents WHERE id = ?", [subject])
        if subject
        else None
    )
    return bool(found and found[0] is not None)


#: Why handed-in work stops waiting when its project closes (#5608): no lane looks at a closed project.
CLOSED_BEFORE_RUN = "Interrupted: the project was closed before this work ran"


def _withdrawn(db: "Database", future: Future, run_id: str | None) -> BaseException:
    """What a waiter raises once its job was withdrawn from the lane: the run's Stop or Pause, or this page alone."""
    from fichero_server.execution.cancellation import WorkflowCancelled, WorkflowPaused

    if run_id and _stop_requested(run_id):
        return WorkflowCancelled(run_id)
    if run_id and _pause_requested(run_id):
        return WorkflowPaused(run_id)
    job_id = getattr(future, "job_id", None)
    found = (
        db.execute_fetchone("SELECT reason FROM jobs WHERE id = ?", [job_id])
        if job_id
        else None
    )
    said = (found[0] if found else None) or stopped_by(
        job_id
    )  # the words its withdrawal wrote on the row
    if run_id and said == "Paused with its run":
        # The run's pause flag is cleared once it has settled, which can be before this waiter wakes: the row's words
        # still say why it was withdrawn. A paused page is not a failed one (it would be recorded as the page's error
        # and never read on Resume: `activity.durable.paused-stays-paused`).
        return WorkflowPaused(run_id)
    if said == TRASHED_PAGE:
        return PageStopped(
            said
        )  # skipped as a stopped page is: the run goes on to its next page
    if said == CLOSED_BEFORE_RUN or not said.startswith("Stopped"):
        return JobCancelled(
            said
        )  # closed, or withdrawn for another reason: not a person's Stop of this page
    return PageStopped(said)  # skip this page; the run goes on


#: Running pages whose run's Stop dropped them (`_stop_the_page`), job id -> (reason, its future): the row ends
#: cancelled, not done. The lane pops an entry as the page ends, whatever its end.
_DROPPED_PAGES: dict[str, tuple[str, Future]] = {}


def _note_dropped(job_id: str, reason: str, future: Future) -> None:
    """Note a dropped page. A page that ended between the withdraw and this note was popped before it landed: any entry
    whose future is done is such a one (a future is done only after its row is written), so it goes here.
    ponytail: pruned on the next Stop, not at once; bounded by the pages one Stop drops."""
    for stale in [j for j, (_r, f) in _DROPPED_PAGES.items() if f.done()]:
        _DROPPED_PAGES.pop(stale, None)
    _DROPPED_PAGES[job_id] = (reason, future)


def _stop_the_page(db: "Database", future: Future, run_id: str) -> NoReturn:
    """Its run's Stop: a page still waiting is withdrawn (its row "Stopped by you"); a page already running is not waited
    for (`activity.run.stop-reaches-in-flight-calls`, #4402: a Kraken page is C code on a thread and cannot be
    interrupted). Its result is dropped, the page wrote nothing (its caller saves what it returns), and it goes on to its
    end on the lane, inside Kraken's own page gate (`kraken_runtime._INFERENCE_LOCK`), so memory is never doubled."""
    from fichero_server.execution.cancellation import WorkflowCancelled

    reason = _run_stopped(run_id)
    if not _scheduler.withdraw(db, future, reason=reason):
        _note_dropped(future.job_id, reason or "Stopped by you", future)  # type: ignore[attr-defined]
    raise WorkflowCancelled(run_id)


def _wait_for_lane_blocking(db: "Database", future: Future, run_id: str | None) -> Any:
    """`_wait_for_lane` for a thread: poll, and while the job still WAITS let a Stop, a Pause or a closed project
    withdraw it; a Stop does not wait for a page already running (`_stop_the_page`). Without this a closed project or a Stop left the thread
    hung for good (review 424)."""
    from concurrent.futures import CancelledError, TimeoutError as FutureTimeout

    while True:
        try:
            return future.result(timeout=STOP_POLL_SECONDS)
        except FutureTimeout:
            pass
        except CancelledError:
            raise _withdrawn(db, future, run_id) from None
        if run_id and _stop_requested(run_id):
            _stop_the_page(db, future, run_id)
        if not _still_open(db) and _scheduler.withdraw(
            db, future, reason=CLOSED_BEFORE_RUN
        ):
            raise JobCancelled(CLOSED_BEFORE_RUN)
        if (
            run_id
            and _pause_requested(run_id)
            and _scheduler.withdraw(db, future, reason="Paused with its run")
        ):
            from fichero_server.execution.cancellation import WorkflowPaused

            raise WorkflowPaused(run_id)


async def _wait_for_lane(
    db: "Database", future: Future, signal: "asyncio.Future", run_id: str | None
) -> Any:
    """Wait for `signal`, withdrawing the job and raising `WorkflowCancelled` if the run is
    stopped while the job is still waiting for the lane, or `JobCancelled` if its project closes
    (#5608: it waited for good, a lane never looks at a closed project)."""
    polls = 0
    while True:
        # A page that has waited a while looks less often (Fable review #18: 500 waiting pages woke 2,000 times a second):
        # 0.25 s, 0.5 s, then `STOP_POLL_MAX_SECONDS`. A Stop is felt within that.
        done, _ = await asyncio.wait(
            {signal},
            timeout=min(STOP_POLL_MAX_SECONDS, STOP_POLL_SECONDS * 2 ** min(polls, 6)),
        )
        polls += 1
        if done:
            if signal.cancelled():  # the scheduler withdrew it: its run stopped or paused, or this page alone was stopped
                raise _withdrawn(db, future, run_id)
            return signal.result()
        if run_id and _stop_requested(run_id):
            _stop_the_page(db, future, run_id)
        if not _still_open(db) and _scheduler.withdraw(
            db, future, reason=CLOSED_BEFORE_RUN
        ):
            raise JobCancelled(CLOSED_BEFORE_RUN)
        if (
            run_id
            and _pause_requested(run_id)
            and _scheduler.withdraw(db, future, reason="Paused with its run")
        ):
            from fichero_server.execution.cancellation import WorkflowPaused

            raise WorkflowPaused(run_id)


def _run_stopped(run_id: str | None, db: "Database | None" = None) -> str | None:
    """Why handed-in work of this run must not start now, or None: its Stop or Pause was pressed,
    or its row says it already ended or paused (the runner clears its flags once it has settled,
    and a branch can still reach the lane after that)."""
    if not run_id:
        return None
    from fichero_server.workflows.run_account import closed_mid_run

    if closed_mid_run(
        run_id
    ):  # its project closed while it ran (#5608): not a person's Stop
        return CLOSED_BEFORE_RUN
    if _stop_requested(run_id):
        return "Stopped by you"
    if _pause_requested(run_id):
        return "Paused with its run"
    if db is not None:
        # The run's row, and the rows of the runs above it (a sub-workflow's run hangs under the
        # step that called it, #5375): a paused or ended parent holds its child's pages too.
        job_id, depth = run_id, 0
        while job_id and depth < 12:
            row = db.execute_fetchone(
                "SELECT state, reason, kind, parent_id FROM jobs WHERE id = ?", [job_id]
            )
            if row is None:
                break
            if row[2] == "workflow":
                if row[0] == "paused" or row[1] == PAUSING:
                    return "Paused with its run"
                if row[0] in ("cancelled", "failed", "done") or row[1] == STOPPING:
                    return (
                        "Stopped by you"
                        if row[1] == STOPPING or row[0] == "cancelled"
                        else "Its run had ended"
                    )
            job_id, depth = row[3], depth + 1
    return None


def _pause_requested(run_id: str) -> bool:
    from fichero_server.execution.cancellation import pause_requested

    return pause_requested(run_id)


#: What a local ML job held behind thumbnails says (`activity.lane.thumbnails-first`, #5585).
FIRST_REASON = "Waiting: thumbnails are made first"


def first_reason(db: "Database", first_kinds: list[str], since: Any) -> str:
    """FIRST_REASON, plus the thumbnail pages that failed since the held job was queued, each with why (#5818).
    Bare FIRST_REASON when none failed."""
    marks = ", ".join("?" for _ in first_kinds)
    failed = db.execute_fetchall(
        f"SELECT reason FROM jobs WHERE kind IN ({marks}) AND state = 'failed' AND reason IS NOT NULL "
        f"AND finished_at >= ? ORDER BY finished_at DESC LIMIT 4",
        [*first_kinds, since],
        committed=True,
    )
    if any(
        is_set_aside(r[0]) for r in failed
    ):  # its own row says why, once; this one only says it is waiting on it
        return "Waiting for thumbnails (set aside)"
    return FIRST_REASON + (
        "; failed: " + "; ".join(r[0] for r in failed) if failed else ""
    )


#: The page jobs that read: the text the embedder and spaCy work on comes out of them.
READING_KINDS = ("find-lines", "read-a-line", "read-a-page", "ask-a-model")
READING_FIRST_REASON = "Waiting for reading to finish"
#: How soon the local ML lane looks again at work held behind thumbnails (each takes well under this).
FIRST_LOOK_AGAIN_SECONDS = 0.5

#: How soon a heavy lane that stepped aside for a person's page on another heavy lane looks again.
PERSON_HEAVY_LOOK_AGAIN_SECONDS = 0.25
#: The most a heavy lane steps aside, in a row, for a person's page on another heavy lane.
PERSON_HEAVY_YIELD_SECONDS = 20.0

#: How soon the model lane looks again at a job held by the throttle.
THROTTLE_LOOK_AGAIN_SECONDS = 5.0

#: Longest the lane is held for one model call before it carries on regardless (a caller that
#: vanished without letting go must not wedge the lane for good).
HOLD_LIMIT_SECONDS = 900.0
#: A held model call that has not finished after this long says so on its row, and again at each multiple (Fable review #16).
SLOW_CALL_SECONDS = 60.0


async def hold_lane(
    library_path: str | None,
    kind: str,
    subject: str,
    *,
    model: str,
    work: Callable[[], Any],
    run_id: str | None = None,
    lane: str = "local-ml",
) -> Any:
    """Run async `work` (a call to a model) as a job on a lane: `lane_slot` around it."""
    async with lane_slot(
        library_path, kind, subject, model=model, run_id=run_id, lane=lane
    ):
        return await work()


@contextlib.asynccontextmanager
async def lane_slot(
    library_path: str | None,
    kind: str,
    subject: str,
    *,
    model: str,
    run_id: str | None = None,
    lane: str = "local-ml",
):
    """Hold a slot on a lane while the body runs (a call to a model: one served on this Mac on the
    local-model lane, a cloud one on the network lane). The call stays in the caller, on its event
    loop; the lane's thread holds the slot while it runs, so the lane's cap holds for the whole
    Mac, and its row is shown, grouped by model and stoppable while it waits, like a Kraken page.
    No library, or a slot already held by this task: the body just runs."""
    db = _open_library(library_path)
    if db is None or _holding.get():
        forget_call_row()
        yield
        return
    loop = asyncio.get_running_loop()
    granted: asyncio.Future = loop.create_future()
    release = threading.Event()
    #: What the caller's work came to, so the row says it: None (the caller went away), "done", or
    #: the error in words.
    outcome: dict[str, str | None] = {"result": None}
    job_ref: list[str] = []  # the slot's own row, for the words a slow call earns

    def hold() -> None:
        try:
            loop.call_soon_threadsafe(
                lambda: granted.done() or granted.set_result(None)
            )
        except Exception as exc:  # noqa: BLE001 -- the caller's loop is gone: so is the caller
            raise JobCancelled("Its run had ended before this page started") from exc
        waited = 0.0
        live_calls = _scheduler.lanes[lane].live_calls
        live_calls.add(
            current_job_id()
        )  # slow, never stuck while it waits on its answer (#6213)
        # A live call keeps its slot past the limit: freeing the lane under it would let another heavy job start beside the model
        # (or unload it). Only the words change; the call's own timeout or a Stop ends it (#5938).
        while not release.wait(
            min(SLOW_CALL_SECONDS, HOLD_LIMIT_SECONDS - waited)
            if waited < HOLD_LIMIT_SECONDS
            else SLOW_CALL_SECONDS
        ):
            waited += SLOW_CALL_SECONDS
            if (
                loop.is_closed()
            ):  # the caller's loop is gone, so its finally never runs: let the slot go
                break
            if job_ref:  # in words, so a model server that stopped answering is not a silent 15 minutes
                words = (
                    f"Waiting for the model to answer ({waited / 60:g} min so far)"
                    if waited >= 60
                    else f"Waiting for the model to answer ({waited:g} s so far)"
                )
                if waited >= HOLD_LIMIT_SECONDS:
                    words = f"This call has run {round(waited / 60, 1):g} min and keeps its place; Stop ends it"
                db.execute(
                    "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'running'",
                    [words, job_ref[0]],
                )
        if outcome["result"] is None:
            raise JobCancelled("Its run had ended before this page was read")
        if outcome["result"] == STOPPED_BY_YOU:
            raise JobCancelled(
                STOPPED_BY_YOU
            )  # its run was stopped while the call ran: 'cancelled', not 'failed'
        if outcome["result"] == PAUSED_WITH_ITS_RUN:
            raise JobCancelled(
                PAUSED_WITH_ITS_RUN
            )  # its run was paused while the call waited: 'cancelled', not 'failed'
        if outcome["result"] != "done":
            raise RuntimeError(outcome["result"])

    future = submit(db, kind, subject, model=model, fn=hold, lane=lane, run_id=run_id)
    job_ref.append(future.job_id)
    token = None
    guard = None
    waiting_job = _waiting_job.get()
    echo = (
        asyncio.ensure_future(_echo_wait(db, future.job_id, waiting_job))
        if waiting_job
        else None
    )
    try:
        waiting = asyncio.wrap_future(future)
        try:
            await _wait_for_lane(db, future, _first_of(granted, waiting), run_id)
        except asyncio.CancelledError:
            # its caller is gone: the slot is not wanted
            _scheduler.withdraw(
                db, future, reason="Its run had ended before this page started"
            )
            raise
        if echo is not None:  # the page starts: the try's row reads running again
            echo.cancel()
        token = _holding.set(True)
        _call_row.set((db, future.job_id))
        stop_state: dict[str, bool] = {"fired": False, "over": False}
        guard = (
            asyncio.ensure_future(
                _end_call_on_stop(run_id, asyncio.current_task(), stop_state)
            )
            if run_id
            else None
        )

        async def stopped() -> None:
            """The run was stopped while the call ran: balance the cancel, book what a cloud call may have cost, raise the stop."""
            asyncio.current_task().uncancel()
            outcome["result"] = STOPPED_BY_YOU
            if (
                lane == "network"
            ):  # a cloud call may have been billed: a Stop never hides spend
                await asyncio.to_thread(
                    _note_stopped_cost, model
                )  # off the loop: it reads and writes the library's database
            from fichero_server.execution.cancellation import WorkflowCancelled

            raise WorkflowCancelled(run_id) from None

        try:
            yield
        except asyncio.CancelledError:
            if not stop_state["fired"]:
                raise  # cancelled by someone else (its caller went away): not ours to turn into a stop
            await stopped()
        except Exception as exc:
            from fichero_server.execution.cancellation import (
                WorkflowCancelled,
                WorkflowPaused,
            )

            # A Pause or Stop from its run is not a failure of the call (#5936): the slot's row ends cancelled, in those words.
            outcome["result"] = (
                PAUSED_WITH_ITS_RUN
                if isinstance(exc, WorkflowPaused)
                else STOPPED_BY_YOU
                if isinstance(exc, WorkflowCancelled)
                else str(exc) or type(exc).__name__
            )
            raise
        finally:
            stop_state["over"] = True
        if stop_state[
            "fired"
        ]:  # the callee swallowed the cancel and came back normally: the Stop still stands
            await stopped()
        outcome["result"] = "done"
        if _scheduler.is_stopping(future.job_id):
            raise PageStopped(
                stopped_by(future.job_id)
            )  # stopped while it ran: the caller's next step is skipped
    finally:
        if echo is not None:
            echo.cancel()
        if guard is not None:
            guard.cancel()
        if token is not None:
            _holding.reset(token)
        release.set()
        # `hold` raises the call's own error into the lane's future after the slot was granted, and nobody awaits
        # `waiting` past the grant: asyncio then logs "Future exception was never retrieved" with the words the caller
        # already has (13 times on the Air, 2026-10-30). Mark it retrieved once the job has finished.
        waiting.add_done_callback(lambda done: None if done.cancelled() else done.exception())


#: The reason a call's row carries when its run was stopped while the call ran.
STOPPED_BY_YOU = "Stopped by you"
#: The reason a call's row carries when its run was paused while the call waited.
PAUSED_WITH_ITS_RUN = "Paused with its run"
#: What a cloud call stopped before its provider answered is booked at: a FLOOR, not a measurement (the provider never said how
#: many tokens it billed, and the prompt's size is not known at the lane). Labelled `estimated`, kind `stopped`.
STOPPED_CALL_INPUT_TOKENS = 1000


def _note_stopped_cost(model: str) -> None:
    """Book a stopped cloud call on its slot's row when no usage came back, so the run's cost still counts it (`estimated`)."""
    held = _call_row.get()
    if held is None:
        return
    db, job_id = held
    row = db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [job_id])
    if row and row[0] and json.loads(row[0]).get("usage"):
        return  # the provider did answer with usage before the Stop: that is the figure
    provider, _, name = (model or "").partition(":")
    note_usage(
        {
            "provider": provider,
            "model": name,
            "kind": "stopped",
            "input_tokens": STOPPED_CALL_INPUT_TOKENS,
            "output_tokens": 0,
            "total_tokens": STOPPED_CALL_INPUT_TOKENS,
            "cache_read_tokens": 0,
            "estimated": True,
            "place": "cloud",
        }
    )
    note_call_log(
        f"Stopped before the provider answered: its cost is booked as an ESTIMATE (a floor of "
        f"{STOPPED_CALL_INPUT_TOKENS} input tokens), not what it billed.",
        level="warning",
    )


async def _end_call_on_stop(
    run_id: str, task: "asyncio.Task | None", state: dict[str, bool]
) -> None:
    """While a model call holds its slot, look at its run's Stop every `STOP_POLL_SECONDS` and end the call the moment it is
    pressed (`activity.run.stop-reaches-in-flight-calls`): cancel the awaiting task, which `lane_slot` turns into
    `WorkflowCancelled`. Without this a Stop waited for the call to answer, up to the hold limit with a hung server."""
    if task is None:
        return
    while not state["over"]:
        await asyncio.sleep(STOP_POLL_SECONDS)
        if state["over"]:
            return
        if _stop_requested(run_id):
            state["fired"] = True
            task.cancel()
            return


def _first_of(granted: "asyncio.Future", lane: "asyncio.Future") -> "asyncio.Future":
    """`granted`, or the lane's own failure if the job fails before it is granted."""

    def failed(done: "asyncio.Future") -> None:
        if granted.done():
            return
        if done.cancelled():
            granted.cancel()
        elif done.exception() is not None:
            granted.set_exception(done.exception())

    lane.add_done_callback(failed)
    return granted


def _stop_requested(run_id: str) -> bool:
    from fichero_server.execution.cancellation import cancellation_requested

    return cancellation_requested(run_id)


#: A job set aside after its interruptions says so once, short (#5844): "Stopped 3 times by the engine stopping; set
#: aside. Resume to carry on." Such a row offers Resume (#5615). Rows stored before #5844 begin "Interrupted 3 times".
_SET_ASIDE = re.compile(
    r"^(Stopped \d+ times? by the engine stopping|Interrupted \d+ times?)"
)


def is_set_aside(reason: str | None) -> bool:
    """Whether this is the reason of a job set aside after its interruptions."""
    return bool(reason and _SET_ASIDE.match(reason))


#: What a set-aside row offers: Retry (`POST /api/activity/jobs/{id}/retry`) carries it on from where it was.
RESUME = "Resume"


def _clock(at: Any) -> str:
    """A time as the person reads it: the Mac's local clock, never UTC (#5844)."""
    return (
        ensure_utc(at).astimezone().strftime("%Y-%m-%d %H:%M")
        if at is not None
        else "at a time not recorded"
    )


def set_aside_reason(
    attempts: int, started_at: Any = None, found_at: Any = None
) -> str:
    """Why a job was set aside, said once and short (#5844): what stopped it, that it is set aside, what carries it
    on. Only the engine stopping (the app quit, or the engine or the Mac stopped) leaves a job running at an open;
    the times are in the job's log, not its row."""
    return f"Stopped {attempts} times by the engine stopping; set aside. Resume to carry on."


def offer_for(kind: str, state: str, reason: str | None) -> str | None:
    """What a row offers: Resume for a job set aside after its interruptions that can be run again; else None."""
    if state != "failed" or not is_set_aside(reason):
        return None
    if kind not in KINDS:
        load_kinds()
    registered = KINDS.get(kind)
    return (
        RESUME
        if registered is not None
        and registered.run is not None
        and not registered.no_retry
        else None
    )


def run_on_lane_blocking(
    library_path: str | None,
    kind: str,
    subject: str,
    *,
    model: str,
    fn: Callable[[], Any],
    parent_id: str | None = None,
    run_id: str | None = None,
) -> Any:
    """`run_on_lane` for a synchronous caller. `parent_id` is the row the page hangs under when the caller is not a workflow
    node (a recipe step names its run's row): its tree, its starter (`person_waits_on`) and its Stop are then the run's own.

    Called from a thread that is itself running a job on the model lane, it runs `fn` in place: waiting for a slot of the lane
    it holds would never end."""
    from fichero_server.core.no_model_in_get import forbid_in_get

    forbid_in_get("model work")
    db = _open_library(library_path)
    if db is None or getattr(_current, "lane", None) == "local-ml":
        with _live_call():
            return fn()
    future = submit(
        db, kind, subject, model=model, fn=fn, parent_id=parent_id, run_id=run_id
    )
    return _wait_for_lane_blocking(db, future, run_id)


def settle_made_thumbnails(db: "Database") -> int:
    """End every thumbnail job (a `first` kind) waiting or set aside whose thumbnail file already exists: `done`,
    with no reason (a done job says nothing; its thumbnail is the proof). Returns how many (#5845)."""
    from fichero_server.db.storage import has_thumbnail

    if not any(kind.first for kind in KINDS.values()):
        load_kinds()
    first_kinds = [name for name, kind in KINDS.items() if kind.first]
    if not first_kinds:
        return 0
    package = Path(db.path).parent
    marks = ", ".join("?" for _ in first_kinds)
    made = [
        row[0]
        for row in db.execute_fetchall(
            f"SELECT id, subject FROM jobs WHERE kind IN ({marks}) AND state IN ('waiting', 'paused', 'failed') "
            "AND parent_id IS NULL",
            first_kinds,
        )
        if has_thumbnail(row[1], package)
    ]
    for job_id in made:
        db.execute(
            "UPDATE jobs SET state = 'done', reason = NULL, finished_at = COALESCE(finished_at, ?) "
            "WHERE id = ?",
            [utc_now(), job_id],
        )
    return len(made)


#: A `first` job row marked running with no lane thread behind it, this long, was left by a worker that is gone.
ORPHAN_FIRST_GRACE_SECONDS = 60.0


def requeue_orphaned_first(db: "Database") -> int:
    """Back to waiting: every `first` (thumbnail) job row running that no lane thread of this engine runs, started
    more than `ORPHAN_FIRST_GRACE_SECONDS` ago (the grace covers the moment between a claim's row update and its
    lane entry). Such a row holds the thumbnails-first gate for good: only a reopen reset it (#6203). Returns how many."""
    first_kinds = [name for name, kind in KINDS.items() if kind.first]
    if not first_kinds:
        return 0
    live = _scheduler.running_ids()
    marks = ", ".join("?" for _ in first_kinds)
    not_live = f" AND id NOT IN ({', '.join('?' for _ in live)})" if live else ""
    cutoff = utc_now() - timedelta(seconds=ORPHAN_FIRST_GRACE_SECONDS)
    found = db.execute_fetchall(
        f"SELECT id FROM jobs WHERE state = 'running' AND kind IN ({marks}) AND parent_id IS NULL "
        f"AND started_at < ?{not_live}",
        [*first_kinds, cutoff, *live],
    )
    for (job_id,) in found:
        db.execute(
            f"UPDATE jobs SET state = 'waiting', reason = 'Interrupted; carries on'{_clear_waiting_on(db)} "
            "WHERE id = ? AND state = 'running'",
            [job_id],
        )
    return len(found)


def resume(db: "Database") -> None:
    """On library open: every job the quit left unfinished is paused ("Stopped when Fichero quit") for the
    person to continue; nothing starts by itself (`activity.launch.nothing-starts-one-alert`). Then, if anything
    is waiting (a far-side watcher), wake the scheduler for this library."""
    global _gentle_until
    _ensure(db)
    db.execute(
        "DELETE FROM jobs WHERE state IN ('done', 'cancelled') AND finished_at < ?",
        [utc_now() - timedelta(days=KEEP_FINISHED_DAYS)],
    )
    # A job one of this engine's lane threads runs right now is not one an earlier engine left: a library opened again
    # while a page runs must leave it running, in every update below (review 278: an attached Kraken page was cancelled).
    live = _scheduler.running_ids()
    not_live = f" AND id NOT IN ({', '.join('?' for _ in live)})" if live else ""
    if db.execute_fetchone(
        f"SELECT 1 FROM jobs WHERE state = 'running'{not_live} LIMIT 1", live
    ):
        _gentle_until = (
            time.monotonic() + GENTLE_START_SECONDS
        )  # a dead engine left work: resume it, gently (#6216)
    # A page's work, handed in by a caller that is gone. NOT a run's or a batch's own row: those are not pages, and a
    # page's words on them read wrong (Fable review #7). The runs are settled by `mark_interrupted_runs` on open; a batch
    # row left running by a killed engine is settled here, in its own words.
    attached = [name for name in KINDS if _is_attached(name) and name not in RUN_KINDS]
    db.execute(
        f"UPDATE jobs SET state = 'cancelled', finished_at = ?, "
        f"reason = 'Its workflow run stopped before this page was done' "
        f"WHERE state IN ('waiting', 'running') AND kind IN ({', '.join('?' for _ in attached)}){not_live}",
        [utc_now(), *attached, *live],
    )
    db.execute(
        f"UPDATE jobs SET state = 'cancelled', finished_at = ?, "
        f"reason = 'The engine stopped before this batch finished' "
        f"WHERE state IN ('waiting', 'running') AND kind = 'batch'{not_live}",
        [utc_now(), *live],
    )
    # A job a person stopped that was still winding down when the engine went away is not taken up again
    # (#5609): it ends as stopped. (A workflow run's row is settled with its record, `mark_interrupted_runs`.)
    # (Any "Stopping…" words: a page's, a recipe's; the states table: at open stopping → stopped.)
    db.execute(
        f"UPDATE jobs SET state = 'cancelled', reason = 'Stopped by you', finished_at = ? "
        f"WHERE state = 'running' AND reason LIKE 'Stopping%' AND kind NOT IN ({', '.join('?' for _ in RUN_KINDS)}){not_live}",
        [utc_now(), *RUN_KINDS, *live],
    )
    # Only work that was running at quit, and that nobody cancelled or deleted, carries on (owner 2026-11-13, #6584,
    # `activity.relaunch.only-running-work-resumes`). A row deleted in Activity (`cleared_at`) ends instead of coming back.
    mark = "deleted_at" if _has_deleted_at(db) else "cleared_at" if _has_cleared_at(db) else None
    if mark:
        db.execute(
            f"UPDATE jobs SET state = 'cancelled', reason = 'Deleted by you', finished_at = COALESCE(finished_at, ?) "
            f"WHERE state IN ('waiting', 'running', 'paused') AND {mark} IS NOT NULL{not_live}",
            [utc_now(), *live],
        )
    # A pause asked before the quit is still a pause: a recipe run's pause was held only in memory, so its row (running
    # and pausing, or waiting to look at its pause again) was taken up and the run carried on; now it is the stored pause
    # (`pause_stored`), which Resume lets go. The row's own words stay, a "pausing" one now says paused.
    db.execute(
        f"UPDATE jobs SET state = 'paused', run_after = NULL, reason = CASE WHEN reason = ? THEN ? ELSE reason END{_clear_waiting_on(db)} "
        f"WHERE state IN ('waiting', 'running') AND reason IN (?, ?, ?){not_live}",
        [PAUSING, PAUSED_REASON, PAUSING, PAUSED_WITH_RUN, PAUSED_BETWEEN_STEPS, *live],
    )
    # A recipe parked on a step's run that is gone (deleted, or swept above) says so: Continue runs that step again. One
    # read finds the parked rows whose run has no row; a detail that is not a JSON object names no run.
    for job_id, child in db.execute_fetchall(
        "SELECT p.id, p.child FROM (SELECT id, CASE WHEN json_valid(detail) THEN "
        "json_extract_string(detail, '$.awaiting.child') END AS child FROM jobs WHERE state = 'paused' AND reason = ?) p "
        "WHERE p.child IS NOT NULL AND NOT EXISTS (SELECT 1 FROM jobs c WHERE c.id = p.child)",
        [PAUSED_WITH_RUN],
    ):
        if step_run_is_gone(db, child):
            db.execute("UPDATE jobs SET reason = ? WHERE id = ?", [STEP_RUN_GONE, job_id])
    # Nothing starts by itself after a quit (owner 2026-11-13, `activity.launch.nothing-starts-one-alert`): every row the
    # quit or a crash left unfinished, running or still queued, is PAUSED and says so; the launch alert lists them
    # (`stopped_at_quit`) and only the person's Continue lets them go (`continue_after_quit`). A job on Hugging Face or a
    # cluster runs there whatever happens here (#5449, #5769): its watcher row is left as it is, to follow or cancel it.
    # (Only rows no live thread runs were left by an engine that is gone; owner, 2026-10-19.)
    db.execute(
        f"UPDATE jobs SET state = 'paused', reason = ?, run_after = NULL{_clear_waiting_on(db)} "
        f"WHERE state IN ('waiting', 'running') AND COALESCE(target, '') <> 'huggingface-jobs' "
        f"AND kind NOT IN ({', '.join('?' for _ in FAR_SIDE_KINDS)}){not_live}",
        [QUIT_REASON, *FAR_SIDE_KINDS, *live],
    )
    # A page whose thumbnail is already there needs no job: one left queued, interrupted just now, or set aside after
    # its kills, would hold the heavy work queued after it for good (#5845). After the reset above, so a thumbnail job
    # that was running when the engine stopped is settled too.
    settle_made_thumbnails(db)
    if db.execute_fetchone("SELECT 1 FROM jobs WHERE state = 'waiting' LIMIT 1"):
        _scheduler.wake(_key(db))


def begin_open(db: "Database") -> None:
    """A library is registered as open before `resume` holds what the quit left unfinished: until `end_open`, no lane
    looks at it, so nothing a dead engine left waiting (a queued or parked recipe run) starts by itself."""
    db._lane_waits_for_open = True


def end_open(db: "Database") -> None:
    """The open has held what the quit left: the lanes look at the library, and are woken to do so."""
    db._lane_waits_for_open = False
    _scheduler.wake(_key(db))


#: Job rows that are a workflow run or a batch of runs, not a page job.
_RUN_KINDS = ("workflow", "batch")


def live_work(db: "Database") -> tuple[list[str], int, int]:
    """(the names of the workflow runs and batches waiting or running, page jobs running, page jobs
    waiting) in this library. Read by a project release (#5563): a run holds the project from its
    own thread and has no stop at a page boundary, so a release refuses while one is live."""
    from fichero_server.execution.runner import _running_workflows
    from fichero_server.workflows.run_status import is_terminal

    _ensure(db)
    marks = ", ".join("?" for _ in _RUN_KINDS)
    runs = db.execute_fetchall(
        f"SELECT id, detail, state, kind FROM jobs WHERE state IN ('waiting', 'running') AND kind IN ({marks}) "
        "AND parent_id IS NULL ORDER BY created_at",
        list(_RUN_KINDS),
    )
    # A workflow run's row says running, but only a thread of this engine runs it: one with no live thread is a phantom a
    # dead process left, and never refuses a release (#6213, `recipes-run.isolation.release-never-refused-by-a-phantom`).
    live = {
        tid
        for tid, s in list(_running_workflows.items())
        if not is_terminal(s.get("status"))
    }
    names: list[str] = []
    for run_id, detail, state, kind in runs:
        if kind == "workflow" and state == "running" and run_id not in live:
            continue
        try:
            name = (json.loads(detail) or {}).get("name") or run_id
        except (TypeError, ValueError):
            name = run_id
        names.append(f"{name}, {run_id}, {state}")
    counts = dict(
        db.execute_fetchall(
            f"SELECT state, count(*) FROM jobs WHERE state IN ('waiting', 'running') "
            f"AND kind NOT IN ('workflow-step', {marks}) GROUP BY state",
            list(_RUN_KINDS),
        )
    )
    return names, int(counts.get("running", 0)), int(counts.get("waiting", 0))


def count_jobs(
    db: "Database",
    kind: str,
    *,
    subject_prefix: str,
    states: tuple[str, ...] = ("waiting", "running", "paused"),
) -> int:
    """How many jobs of this kind, on subjects starting so, are not finished."""
    _ensure(db)
    return int(
        db.execute_fetchone(
            f"SELECT count(*) FROM jobs WHERE kind = ? AND subject LIKE ? AND state IN ({', '.join('?' for _ in states)})",
            [kind, subject_prefix + "%", *states],
        )[0]
    )


def find_jobs(
    db: "Database",
    *,
    kinds: list[str],
    states: list[str] | None = None,
    job_id: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[dict[str, Any]]:
    """Rows of these kinds, newest first, optionally only in these states or only this id."""
    _ensure(db)
    sql = (
        f"SELECT id, kind, state, reason, detail, created_at, started_at, finished_at FROM jobs "
        f"WHERE kind IN ({', '.join('?' for _ in kinds)})"
    )
    params: list[Any] = list(kinds)
    if states:
        sql += f" AND state IN ({', '.join('?' for _ in states)})"
        params += states
    if job_id is not None:
        sql += " AND id = ?"
        params.append(job_id)
    rows = db.execute_fetchall(
        sql + " ORDER BY created_at DESC LIMIT ? OFFSET ?",
        [*params, limit, offset],
        committed=True,
    )
    names = (
        "id",
        "kind",
        "state",
        "reason",
        "detail",
        "created_at",
        "started_at",
        "finished_at",
    )
    return [dict(zip(names, row)) for row in rows]


def jobs_on_subjects(db: "Database", subjects: list[str]) -> list[dict[str, Any]]:
    """Every job whose subject is one of these (a page's stages and the pages a run handed in name
    their document as their subject), newest first, in one statement per 500 subjects
    (`activity.document.what-has-been-run`, #5434)."""
    _ensure(db)
    names = (
        "id",
        "kind",
        "subject",
        "model",
        "state",
        "reason",
        "parent_id",
        "created_at",
        "started_at",
        "finished_at",
    )
    rows: list[dict[str, Any]] = []
    for chunk in _chunks(list(dict.fromkeys(subjects)), 500):
        marks = ", ".join("?" for _ in chunk)
        rows += [
            dict(zip(names, row))
            for row in db.execute_fetchall(
                f"SELECT {', '.join(names)} FROM jobs WHERE subject IN ({marks})", chunk
            )
        ]
    return rows


def delete_job(db: "Database", job_id: str) -> None:
    """Forget one finished job's row."""
    db.execute("DELETE FROM jobs WHERE id = ?", [job_id])


def set_started_by(db: "Database", job_id: str, started_by: str) -> None:
    """Who or what started a job (a schedule, a trigger), when its row was written by its kind."""
    _ensure(db)
    db.execute("UPDATE jobs SET started_by = ? WHERE id = ?", [started_by, job_id])


def set_parent(db: "Database", job_id: str, parent_id: str) -> None:
    """Hang a job under another (a started recipe's step runs under the recipe's row; a batch's
    item run under its batch). Later writes of the row keep it."""
    _ensure(db)
    db.execute("UPDATE jobs SET parent_id = ? WHERE id = ?", [parent_id, job_id])


def running_child(db: "Database", parent_id: str) -> str | None:
    """The newest job under `parent_id` not yet ended (a recipe run's step it is running now), or None."""
    _ensure(db)
    row = db.execute_fetchone(
        "SELECT id FROM jobs WHERE parent_id = ? AND state IN ('waiting', 'running', 'paused') "
        "ORDER BY created_at DESC, rowid DESC LIMIT 1",
        [parent_id],
        committed=True,
    )
    return row[0] if row else None


def children_of(db: "Database", parent_id: str, kind: str, states: tuple[str, ...]) -> list[tuple[str, str, str | None]]:
    """`(id, state, detail)` of every job of `kind` under `parent_id` in one of `states`, newest first."""
    _ensure(db)
    marks = ", ".join("?" for _ in states)
    return db.execute_fetchall(
        f"SELECT id, state, detail FROM jobs WHERE parent_id = ? AND kind = ? AND state IN ({marks}) "
        "ORDER BY created_at DESC, rowid DESC", [parent_id, kind, *states])


def _job_row(db: "Database", job_id: str) -> tuple[str, str]:
    _ensure(db)
    row = db.execute_fetchone("SELECT kind, state FROM jobs WHERE id = ?", [job_id])
    if row is None:
        raise MissingInWords(f"no job {job_id!r} in this project")
    return row[0], row[1]


def pause_job(db: "Database", job_id: str, paused: bool) -> str:
    """Pause one waiting job, or resume one paused job (`activity.pause.per-job`). A paused job
    stays paused across relaunch until resumed. A job already running finishes its item; a page a
    workflow run is waiting for is paused with its run, not here. Returns the job's state. A row that
    stands for many jobs (`queue_of`) pauses or resumes every one of them not started."""
    queue = queue_of(job_id)
    if queue is not None:
        return _pause_queue(db, queue[0], paused)
    kind, state = _job_row(db, job_id)
    registered = KINDS.get(kind)
    if registered is not None and registered.pause is not None:
        return registered.pause(db, job_id, paused)
    if _is_attached(kind):
        raise ValueError(
            "This page belongs to a workflow run that is waiting for it: pause the run instead"
        )
    return pause_stored(db, job_id, paused, state)


def pause_stored(db: "Database", job_id: str, paused: bool, state: str) -> str:
    """The plain pause of a stored row: a waiting one is held, a paused one is let go. Its state after."""
    if paused and state == "waiting":
        db.execute(
            "UPDATE jobs SET state = 'paused', reason = 'Paused by you' WHERE id = ? AND state = 'waiting'",
            [job_id],
        )
        return "paused"
    if not paused and state == "paused":
        db.execute(
            "UPDATE jobs SET state = 'waiting', reason = NULL WHERE id = ? AND state = 'paused'",
            [job_id],
        )
        key = _key(db)
        db.add_after_commit_hook(lambda: _scheduler.wake(key))
        return "waiting"
    return state


def cancel_job(db: "Database", job_id: str) -> str:
    """Stop one job (`activity.pause.per-job`): a waiting or paused one ends `cancelled` now; a page
    a run is waiting for is withdrawn from the lane (the run sees it stopped); a kind that runs
    somewhere else stops there by its own `cancel`. A job running here finishes the item it is on
    (nothing can interrupt it midway yet). Returns the job's state after the request. A row that stands
    for many jobs (`queue_of`) stops every one of them not started; those running finish their item."""
    queue = queue_of(job_id)
    if queue is not None:
        return _cancel_queue(db, queue[0])
    kind, state = _job_row(db, job_id)
    registered = KINDS.get(kind)
    if registered is not None and registered.cancel is not None:
        return registered.cancel(db, job_id)
    if state == "failed":
        # A job set aside (or failed) that a person stops has nothing running: it ends cancelled, so Delete and Stop
        # work on it, and it no longer offers Resume (#5845).
        db.execute(
            "UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = COALESCE(finished_at, ?) "
            "WHERE id = ? AND state = 'failed'",
            [stopped_by(job_id), utc_now(), job_id],
        )
        return "cancelled"
    if state == "running" and _is_attached(kind) and job_id in _scheduler.running_ids():
        # A page a run is waiting for, mid-read: nothing can interrupt the model midway, so it is marked stopping, its
        # result is dropped when it returns (nothing saved), and the run goes on to its next page
        # (`activity.stop.page-skips-run-stops-children`, review 284).
        _scheduler.mark_stopping(db, job_id)
        return "stopping"
    if state not in ("waiting", "paused"):
        return state
    with _scheduler._lock:
        handed_in = _scheduler._attached.get(job_id)
    if handed_in is not None:
        return "cancelled" if _scheduler.withdraw(db, handed_in[1]) else "running"
    cancel_waiting(db, job_id)
    return "cancelled"


def stop_everything(db: "Database") -> int:
    """Ask every job not yet ended to stop, and return how many were asked: a restore or a bulk Undo writes
    over the library, so nothing may be writing (`safety.net.restore-stops-the-workers-first`, #5246). Each stop
    is the per-job stop (`cancel_job`): a running job finishes the item it is on. Nothing is restarted here."""
    _ensure(db)
    ids = [
        r[0]
        for r in db.execute_fetchall(
            "SELECT id FROM jobs WHERE state IN ('waiting', 'running', 'paused') ORDER BY created_at"
        )
    ]
    for job_id in ids:
        _STOPPED_BY.setdefault(
            job_id, ""
        )  # the engine's own stop names nobody; a person's stop already asked keeps theirs (#6005)
        try:
            cancel_job(db, job_id)
        except KeyError:
            pass  # ended between the list and the stop
    return len(ids)


#: The mark Pause All leaves on each row it holds (`activity.window.run-controls`).
HELD_BY_PAUSE_ALL = "pause-all"


def _top_level_live(db: "Database", states: tuple[str, ...]) -> list[tuple[str, str, str]]:
    """The rows a person sees as work (no page or step under a run), not deleted, in these states: (id, kind, state)."""
    marks = ", ".join("?" for _ in states)
    hidden = " AND deleted_at IS NULL" if _has_deleted_at(db) else ""
    return [
        (r[0], r[1], r[2])
        for r in db.execute_fetchall(
            f"SELECT id, kind, state FROM jobs WHERE parent_id IS NULL AND state IN ({marks}){hidden} ORDER BY created_at",
            list(states),
        )
    ]


def pause_all(db: "Database") -> list[str]:
    """Pause All (`activity.window.run-controls`, #6588): every running and waiting piece of work of this project, a
    person's runs too, is paused as its own Pause does (a run settles after the pages it is reading; a waiting job is held;
    a job running here finishes its item), and each row it holds is marked, so Continue All resumes exactly those. The
    caller sets the background pause, so nothing new starts. Returns the ids it held."""
    _ensure(db)
    held = []
    for job_id, kind, state in _top_level_live(db, ("running", "waiting")):
        if _is_attached(kind):
            continue  # a page a run handed in is paused with its run
        registered = KINDS.get(kind)
        try:
            after = pause_job(db, job_id, True)
        except (KeyError, ValueError):
            continue
        # Held when it is paused now, or a run asked to pause that settles after its pages.
        if after == "paused" or (state == "running" and registered is not None and registered.pause is not None):
            held.append(job_id)
    if held:
        db.execute(
            f"UPDATE jobs SET held_by = ? WHERE id IN ({', '.join('?' for _ in held)})",
            [HELD_BY_PAUSE_ALL, *held],
        )
    return held


def continue_all(db: "Database") -> tuple[list[str], list[str]]:
    """Continue All (Play, `activity.window.run-controls`): the rows Pause All held are let go, and only those; a row paused
    by hand before or after stays paused. Returns (the jobs let go, the paused workflow runs the caller resumes from their
    checkpoints). A held run still settling keeps its mark, so the next Play takes it."""
    _ensure(db)
    let_go, runs, done = [], [], []
    for job_id, kind, state in [
        (r[0], r[1], r[2])
        for r in db.execute_fetchall(
            "SELECT id, kind, state FROM jobs WHERE held_by = ? ORDER BY created_at", [HELD_BY_PAUSE_ALL]
        )
    ]:
        if state == "running":
            continue
        done.append(job_id)
        if state != "paused":
            continue  # ended since (stopped, deleted): nothing to let go
        if kind == "workflow":
            runs.append(job_id)
            continue
        try:
            pause_job(db, job_id, False)
            let_go.append(job_id)
        except (KeyError, ValueError):
            pass
    if done:
        db.execute(f"UPDATE jobs SET held_by = NULL WHERE id IN ({', '.join('?' for _ in done)})", done)
    return let_go, runs


def held_count(db: "Database") -> int:
    """How many rows Pause All holds now."""
    _ensure(db)
    return int(db.execute_fetchone("SELECT count(*) FROM jobs WHERE held_by = ?", [HELD_BY_PAUSE_ALL], committed=True)[0])


def stop_all(db: "Database", actor: str | None = None, client: str | None = None) -> list[str]:
    """Stop All (`activity.window.run-controls`): every running, waiting and paused piece of work of this project is stopped
    as its own Stop does (a run at its next step, a job running here after its item); what it did is kept and Retry runs
    it again. Pause All's marks go with them. Returns the ids asked to stop."""
    _ensure(db)
    asked = []
    for job_id, kind, _state in _top_level_live(db, ("running", "waiting", "paused")):
        if _is_attached(kind):
            continue  # stopped with its run
        note_stopper(job_id, actor, client)
        try:
            cancel_job(db, job_id)
            asked.append(job_id)
        except (KeyError, ValueError):
            pass
    db.execute("UPDATE jobs SET held_by = NULL WHERE held_by = ?", [HELD_BY_PAUSE_ALL])
    return asked


def row_state(db: "Database", job_id: str) -> str:
    """A row's state now: one job's, or for a row that stands for many (`queue_of`), running while one of
    them runs, else waiting, else paused, else done. KeyError when there is no such row."""
    queue = queue_of(job_id)
    if queue is None:
        return _job_row(db, job_id)[1]
    for state in ("running", "waiting", "paused"):
        if _queue_rows(db, queue[0], (state,)):
            return state
    return "done"


def _queue_rows(db: "Database", kinds: tuple[str, ...], states: tuple[str, ...]) -> int:
    _ensure(db)
    return int(
        db.execute_fetchone(
            f"SELECT count(*) FROM jobs WHERE kind IN ({', '.join('?' for _ in kinds)}) "
            f"AND state IN ({', '.join('?' for _ in states)})",
            [*kinds, *states],
        )[0]
    )


def _pause_queue(db: "Database", kinds: tuple[str, ...], paused: bool) -> str:
    """Pause every waiting job of these kinds, or resume every paused one (`activity.pause.per-queue`)."""
    stored = [k for k in kinds if not _is_attached(k)]
    if not stored:
        raise ValueError(
            "These pages belong to a workflow run that is waiting for them: pause the run instead"
        )
    marks = ", ".join("?" for _ in stored)
    if paused:
        db.execute(
            f"UPDATE jobs SET state = 'paused', reason = ? WHERE state = 'waiting' AND kind IN ({marks})",
            [PAUSED_REASON, *stored],
        )
    else:
        db.execute(
            f"UPDATE jobs SET state = 'waiting', reason = NULL WHERE state = 'paused' AND kind IN ({marks})",
            stored,
        )
        key = _key(db)
        db.add_after_commit_hook(lambda: _scheduler.wake(key))
    if _queue_rows(db, tuple(stored), ("running",)):
        return "running"
    return (
        "paused"
        if paused
        else ("waiting" if _queue_rows(db, tuple(stored), ("waiting",)) else "done")
    )


def _cancel_queue(db: "Database", kinds: tuple[str, ...]) -> str:
    """Stop every job of these kinds not started (`activity.pause.per-queue`); running ones finish their item."""
    stored = [k for k in kinds if not _is_attached(k)]
    if not stored:
        raise ValueError(
            "These pages belong to a workflow run that is waiting for them: stop the run instead"
        )
    db.execute(
        f"UPDATE jobs SET state = 'cancelled', reason = 'Stopped by you', finished_at = ? "
        f"WHERE state IN ('waiting', 'paused') AND kind IN ({', '.join('?' for _ in stored)})",
        [utc_now(), *stored],
    )
    return "running" if _queue_rows(db, tuple(stored), ("running",)) else "cancelled"


def queue_tree(db: "Database", job_id: str) -> dict[str, Any] | None:
    """A row that stands for many jobs, as a tree (`activity.details.what-it-works-on-now`, #5623): one child
    per kind (a stage of the import), each with its state, why it waits, its jobs done, failed and in all
    for the work in hand, and its running and most recent jobs under it. "The work in hand" is every job
    of these kinds not finished, and those finished since the oldest of them was queued. None for a row of one job, or when
    nothing of the queue is waiting, running or paused."""
    queue = queue_of(job_id)
    if queue is None:
        return None
    kinds, name, _states = queue
    _ensure(db)
    marks = ", ".join("?" for _ in kinds)
    live_since = db.execute_fetchone(
        f"SELECT min(created_at) FROM jobs WHERE kind IN ({marks}) AND state IN ('waiting', 'running', 'paused')",
        list(kinds),
        committed=True,
    )[0]
    if live_since is None:
        return None
    # The work in hand: what is not finished, and what finished since then (an import's thumbnails, made
    # before its embeds were picked up), back to the oldest of those.
    since = db.execute_fetchone(
        f"SELECT min(created_at) FROM jobs WHERE kind IN ({marks}) AND (state IN ('waiting', 'running', 'paused') "
        f"OR finished_at >= ?)",
        [*kinds, live_since],
        committed=True,
    )[0]
    counts = db.execute_fetchall(
        f"SELECT kind, state, count(*) FROM jobs WHERE kind IN ({marks}) AND created_at >= ? GROUP BY kind, state",
        [*kinds, since],
        committed=True,
    )
    by_kind: dict[str, dict[str, int]] = {k: {} for k in kinds}
    for kind, state, n in counts:
        by_kind[kind][state] = int(n)
    shown: dict[str, list[str]] = {}
    for kind in kinds:  # the running ones, then the newest finished, a few each
        rows = db.execute_fetchall(
            "SELECT id FROM jobs WHERE kind = ? AND created_at >= ? AND state IN ('running', 'done', 'failed', "
            "'cancelled') ORDER BY state = 'running' DESC, COALESCE(finished_at, started_at, created_at) DESC "
            "LIMIT ?",
            [kind, since, QUEUE_PAGES_SHOWN],
            committed=True,
        )
        shown[kind] = [r[0] for r in rows]
    waiting_first = {
        kind: db.execute_fetchone(
            "SELECT id, reason, created_at, run_after FROM jobs WHERE kind = ? AND state = 'waiting' "
            "ORDER BY created_at, rowid LIMIT 1",
            [kind],
            committed=True,
        )
        for kind in kinds
    }
    now = utc_now()
    children = []
    for kind in kinds:
        tally = by_kind[kind]
        if not tally:
            continue
        pages = [tree(db, page_id) for page_id in shown[kind]]
        pages = [p for p in pages if p is not None]
        for page in pages:  # a page on no document is named by what it works on, never by its kind alone
            page["display_name"] = page["display_name"] or page["subject"]
        first = waiting_first[kind]
        state = (
            "running"
            if tally.get("running")
            else "waiting"
            if tally.get("waiting")
            else "paused"
            if tally.get("paused")
            else "failed"
            if tally.get("failed") and not tally.get("done")
            else "done"
        )
        reason = (
            waiting_reason(
                db,
                first[0],
                kind,
                stored=first[1],
                created_at=first[2],
                run_after=first[3],
            )
            if state == "waiting" and first is not None
            else PAUSED_REASON
            if state == "paused"
            else None
        )
        running = next((p for p in pages if p["state"] == "running"), None)
        children.append(
            {
                "id": f"{job_id}|{kind}",
                "kind": kind,
                "name": kind_name(kind),
                "subject": kind,
                "document_id": None,
                "display_name": kind_name(kind),
                "model": KINDS[kind].model if kind in KINDS else None,
                "state": state,
                "reason": reason,
                "parent_id": job_id,
                "started_at": None,
                "finished_at": None,
                "created_at": ensure_utc(since).isoformat(),
                "started_by": None,
                "working_on": running["display_name"] if running else None,
                "done": tally.get("done", 0),
                "total": sum(tally.values()),
                "failed": tally.get("failed", 0),
                "seconds": None,
                "tokens": 0,
                "cost_usd": None,
                "unpriced_models": [],
                "children": pages,
            }
        )
    if not children:
        return None
    running_stage = next((c for c in children if c["state"] == "running"), None)
    state = (
        "running"
        if running_stage
        else "waiting"
        if any(c["state"] == "waiting" for c in children)
        else "paused"
        if any(c["state"] == "paused" for c in children)
        else "done"
    )
    reason = (
        next(
            (c["reason"] for c in children if c["state"] == state and c["reason"]), None
        )
        if state in ("waiting", "paused")
        else None
    )
    return {
        "id": job_id,
        "kind": "queue",
        "name": name,
        "subject": job_id,
        "document_id": None,
        "display_name": name,
        "model": None,
        "state": state,
        "reason": reason,
        "parent_id": None,
        "started_at": ensure_utc(since).isoformat(),
        "finished_at": None,
        "created_at": ensure_utc(since).isoformat(),
        "started_by": "automatic",
        "working_on": (
            ", ".join(
                p for p in (running_stage["name"], running_stage["working_on"]) if p
            )
            if running_stage
            else None
        ),
        "done": sum(c["done"] for c in children),
        "total": sum(c["total"] for c in children),
        "failed": sum(c["failed"] for c in children),
        "seconds": max(0.0, (now - ensure_utc(since)).total_seconds()),
        "tokens": 0,
        "cost_usd": None,
        "unpriced_models": [],
        "children": children,
    }


#: How many of a queue's running and newest finished jobs its tree shows under each stage.
QUEUE_PAGES_SHOWN = 8


#: Pages a person retried while their run was still going: run id -> document ids, read when the run's pass ends.
_PAGE_RETRIES: dict[str, list[str]] = {}
_PAGE_RETRIES_LOCK = threading.Lock()
QUEUED_RETRY = "Retried by you; waits in its run"


def live_run_ids() -> list[str]:
    """The workflow runs this engine is running now."""
    from fichero_server.execution.runner import _running_workflows  # noqa: PLC0415

    return [
        t
        for t, state in list(_running_workflows.items())
        if (state.get("status") or "") in ("accepted", "running")
    ]


def queue_page_retry(
    db: "Database", page_job_id: str, run_id: str, document: str
) -> None:
    """Take a retried page into its live run's queue: its row waits, and the run reads it when its pass ends."""
    with _PAGE_RETRIES_LOCK:
        queued = _PAGE_RETRIES.setdefault(run_id, [])
        if document not in queued:
            queued.append(document)
    db.execute(
        "UPDATE jobs SET state = 'waiting', reason = ?, finished_at = NULL WHERE id = ? "
        "AND state IN ('failed', 'cancelled')",
        [QUEUED_RETRY, page_job_id],
    )


def take_page_retries(run_id: str) -> list[str]:
    """The pages retried into this run's queue, taken (once: a second caller finds none)."""
    with _PAGE_RETRIES_LOCK:
        return _PAGE_RETRIES.pop(run_id, [])


def _reopen_for_queued_retries(db: "Database", run_id: str) -> None:
    documents = take_page_retries(run_id)
    if not documents:
        return
    from fichero_server.api.routes.workflow_execution.core import reopen_run_for_pages  # noqa: PLC0415
    from fichero_server.execution.runner import on_background_loop  # noqa: PLC0415

    on_background_loop(reopen_run_for_pages(db, run_id, documents))


def run_of_page(db: "Database", job_id: str) -> str | None:
    """The workflow run (its thread id) a page job belongs to, following the parents (page, step, run), or None."""
    seen: set[str] = set()
    current: str | None = job_id
    while current and current not in seen:
        seen.add(current)
        row = db.execute_fetchone(
            "SELECT kind, parent_id FROM jobs WHERE id = ?", [current]
        )
        if row is None:
            return None
        if row[0] == "workflow" and current != job_id:
            return current
        current = row[1]
    return None


def _retry_kind(db: "Database", kind: str) -> str:
    """Retry on a kind's row (`waiting:thumbnail`): its set-aside jobs and the claims no live thread of this engine runs go
    back to waiting, and the lane looks (#6203, `recipes-run.restart.retry-reaches-a-kind-row`). The kind's row has no job
    id of its own; without this Retry answered 404 and nothing in Activity could restart the thumbnail work."""
    if kind not in KINDS:
        load_kinds()
    if kind not in KINDS:
        raise MissingInWords(f"no work of kind {kind!r} in this project")
    _ensure(db)
    live = _scheduler.running_ids()
    not_live = f" AND id NOT IN ({', '.join('?' for _ in live)})" if live else ""
    db.execute(
        "UPDATE jobs SET state = 'waiting', reason = 'Retried by you', attempts = 0, finished_at = NULL, run_after = NULL"
        f"{', cleared_at = NULL' if _has_cleared_at(db) else ''}{_clear_waiting_on(db)} "
        f"WHERE kind = ? AND parent_id IS NULL AND (state = 'failed' OR (state = 'running'{not_live}))"
        f"{' AND deleted_at IS NULL' if _has_deleted_at(db) else ''}",
        [kind, *live],
    )
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))
    return "waiting"


def retry_job(db: "Database", job_id: str) -> str:
    """Run a failed or stopped job again (`activity.pause.per-job`, #5356): its row goes back to
    waiting with its attempts cleared, and its kind's `run` takes it up again, from its own
    checkpoint where it keeps one. A stop asked of its last attempt is forgotten. Refused (ValueError,
    in words) for a page or step a workflow run waits for (the run is retried, not its page), for a
    kind that says why it cannot be, and where the same work already waits. Any other state is
    returned unchanged."""
    if job_id.startswith("waiting:"):
        return _retry_kind(db, job_id.split(":", 1)[1])
    if _has_deleted_at(db) and db.execute_fetchone(
        "SELECT 1 FROM jobs WHERE id = ? AND deleted_at IS NOT NULL", [job_id]
    ):
        raise ValueError("This row was deleted; Undo the delete to run it again")  # `activity.pane.archive-old-runs`
    kind, state = _job_row(db, job_id)
    if kind not in KINDS:
        load_kinds()  # a project opened with nothing waiting: its kinds not yet registered by a lane (#5615)
    registered = KINDS.get(kind)
    if (
        kind == "workflow"
    ):  # the row IS a run: it is run again as a new run over its pages (`activity.retry.one-row`)
        raise ValueError(
            "A workflow run is run again over the pages it did not do, as a new run: Retry on its row "
            "in Activity, or Read Again, does that"
        )
    if registered is None or registered.run is None:
        raise ValueError(
            "This is work a workflow run (or a training) handed in and waits for: retry that instead"
        )
    if registered.no_retry:
        raise ValueError(registered.no_retry)
    if state not in ("failed", "cancelled"):
        return state
    subject = db.execute_fetchone("SELECT subject FROM jobs WHERE id = ?", [job_id])[0]
    if db.execute_fetchone(
        "SELECT id FROM jobs WHERE kind = ? AND subject = ? AND state IN ('waiting', 'paused') "
        "AND id <> ?",
        [kind, subject, job_id],
    ):
        raise ValueError("The same work is already waiting to run")
    detail = json.loads(
        db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [job_id])[0] or "{}"
    )
    detail.pop("cancel", None)
    detail.pop(
        "interrupted", None
    )  # a download's rounds of broken connections start again (#5660)
    db.execute(
        "UPDATE jobs SET state = 'waiting', reason = 'Retried by you', attempts = 0, finished_at = NULL, "
        f"{'cleared_at = NULL, ' if _has_cleared_at(db) else ''}run_after = NULL, detail = ? WHERE id = ?",
        [json.dumps(detail) if detail else None, job_id],
    )
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))
    return "waiting"


#: The two flags every claim reads. Read once, then only ever REPLACED by `set_paused` / `set_mode` (their only writers),
#: so a claim never reads the app database again, and `_claim` warms them before it takes `_heavy_pick`.
_flag_cache: dict[str, bool] = {}


def _flag(key: str) -> bool:
    if key in _flag_cache:
        return _flag_cache[key]
    from fichero_server.db.app import get_app_db

    try:
        value = get_app_db().get_setting(key) == "1"
    except Exception as exc:  # noqa: BLE001 -- an unreadable setting must not stop the queue for good
        logger.warning("Could not read %s: %s", key, exc)
        return False
    _flag_cache[key] = value
    return value


def is_paused() -> bool:
    """Polled on every claim by every lane thread: cached, so the lane threads never queue on the app-DB lock the
    request path needs (`activity.engine.auth-never-hangs`)."""
    return _flag(PAUSE_SETTING_KEY)


def set_paused(paused: bool) -> None:
    from fichero_server.db.app import get_app_db

    get_app_db().set_setting(PAUSE_SETTING_KEY, "1" if paused else "0")
    _flag_cache[PAUSE_SETTING_KEY] = paused
    _scheduler.wake(None)


def is_started() -> bool:
    """*Start* is on (`activity.mode.start-stop`, #5621): waiting work goes ahead although the person is
    on battery or a build runs. Memory and heat still hold it (`throttle.why_wait`)."""
    return _flag(STARTED_SETTING_KEY)


def mode() -> str:
    """How background work runs on this Mac now: "paused", "started" or "automatic"."""
    return "paused" if is_paused() else "started" if is_started() else "automatic"


def set_mode(new_mode: str) -> None:
    """THE one way the Start / Stop control changes how work runs (`activity.mode.start-stop`): *Stop*
    pauses all background work, *Start* lifts the holds for a build and for battery,
    *automatic* clears both. Both settings are written, so the mode is one of the three, never a mix."""
    if new_mode not in MODES:
        raise ValueError(f"no mode {new_mode!r}; one of {', '.join(MODES)}")
    from fichero_server.db.app import get_app_db

    app_db = get_app_db()
    app_db.set_setting(STARTED_SETTING_KEY, "1" if new_mode == "started" else "0")
    app_db.set_setting(PAUSE_SETTING_KEY, "1" if new_mode == "paused" else "0")
    _flag_cache[STARTED_SETTING_KEY] = new_mode == "started"
    _flag_cache[PAUSE_SETTING_KEY] = new_mode == "paused"
    _scheduler.wake(None)


def finished_seconds(db: "Database", model: str, *, limit: int = 200) -> list[float]:
    """How long each of `model`'s most recent finished jobs took, newest first: the measured
    speed `recipes/routes.py` reports (`source.onboard.routes-for-the-volume`). A job row stores a local model with
    its runtime (`kraken:kraken-x`); `model` named without it (`kraken-x`, as the plan names it) matches those rows too."""
    _ensure(db)
    rows = db.execute_fetchall(
        "SELECT epoch(finished_at) - epoch(started_at) FROM jobs WHERE (model = ? OR ends_with(model, ?)) "
        "AND state = 'done' AND started_at IS NOT NULL AND finished_at IS NOT NULL ORDER BY finished_at DESC LIMIT ?",
        [model, ":" + model, limit],
    )
    return [float(r[0]) for r in rows if r[0] is not None and r[0] >= 0]


def snapshot(db: "Database", *, failed_limit: int = 20, archived: bool = False) -> list[dict[str, Any]]:
    """The jobs worth showing: every running one, the waiting ones (one row per kind when more
    than one waits, with `count`: an import queues thousands), and the most recent failures, each
    with the reason in words. Read by `/api/activity/jobs`. `archived`: the ARCHIVED top-level rows instead (Show
    Archived, `activity.pane.archive-old-runs`), any ended state, newest first. A deleted row is in neither list."""
    _ensure(db)
    cleared_filter = _hidden_filter(db, archived=archived)
    waiting_on_col = (
        "waiting_on" if _has_column(db, "waiting_on") else "NULL AS waiting_on"
    )
    # Not every waiting row (an import queues thousands) fetched and sorted per poll (#5843): the count of each group,
    # and the few rows that stand for it. A "queue" group is a kind's running and waiting jobs as ONE row (#5839: a
    # recipe run or a try is a thing of its own, so each keeps its row); a (waiting|paused, kind) group is the rest.
    runs = f"kind NOT IN ({', '.join(repr(k) for k in RUN_KINDS)})"  # a batch's record is its own row: listed once (#20)
    own = ", ".join(f"'{k}'" for k in sorted(_OWN_ROW_KINDS))
    queued = f"(parent_id IS NULL AND kind NOT IN ({own}))"
    really_going = "waiting_on IS NULL" if _has_column(db, "waiting_on") else "TRUE"
    # A blocked row (`blocked_by`, #6593) is a group of its own per blocker: listed with `blocked_by`, never folded into its
    # kind's queue row (which the lane is working through).
    has_blocked = _has_column(db, "blocked_by")
    blocked_col = "blocked_by" if has_blocked else "NULL AS blocked_by"
    # The page in view first (#6442): its rank orders the waiting rows as the lane picks them.
    in_view_sql = "COALESCE(foreground_rank, 0)" if _has_column(db, "foreground_rank") else "0"
    in_queue = "(state = 'running' OR (state = 'waiting' AND blocked_by IS NULL))" if has_blocked else "state IN ('running', 'waiting')"
    blocked_case = "WHEN state = 'waiting' AND blocked_by IS NOT NULL THEN 'blocked:' || blocked_by " if has_blocked else ""
    counts = {
        (g, kind): n
        for g, kind, n in db.execute_fetchall(
            f"SELECT CASE {blocked_case}WHEN state IN ('waiting', 'running') AND {queued} THEN 'queue' ELSE state END AS g, kind, COUNT(*) "
            f"FROM jobs WHERE state IN ('waiting', 'paused', 'running') AND {runs}{cleared_filter} GROUP BY g, kind",
            committed=True,
        )
    } if not archived else {}
    # A deleted row (`cleared_at`, `activity.window.delete-any-row`) is listed in no state, and stands for no group.
    parts = [f"SELECT * FROM jobs WHERE state = 'running' AND {runs} AND NOT {queued}{cleared_filter}"]
    params: list[Any] = []
    for g, kind in counts:
        if g == "queue":
            # The first row of the kind (running before waiting, then the lane's pick), and one job really going,
            # which makes the row Running.
            parts.append(
                f"(SELECT * FROM jobs WHERE kind = ? AND {queued} AND {in_queue}{cleared_filter} "
                f"ORDER BY CASE state WHEN 'running' THEN 0 ELSE 1 END, "
                f"CASE WHEN state = 'waiting' THEN -{in_view_sql} ELSE 0 END, "
                f"CASE WHEN state = 'waiting' THEN -{_PERSON_RANK_SQL} ELSE 0 END, epoch_ms(created_at), rowid LIMIT 1)"
            )
            parts.append(
                f"(SELECT * FROM jobs WHERE kind = ? AND {queued} AND state = 'running' AND {really_going}{cleared_filter} LIMIT 1)"
            )
            params += [kind, kind]
        elif g.startswith("blocked:"):
            parts.append(
                f"(SELECT * FROM jobs WHERE state = 'waiting' AND kind = ? AND blocked_by = ?{cleared_filter} "
                f"ORDER BY epoch_ms(created_at), rowid LIMIT 1)"
            )
            params += [kind, g[len("blocked:"):]]
        elif g in ("waiting", "paused"):
            first = f"{_PERSON_RANK_SQL} DESC, " if g == "waiting" else ""
            # A paused job is never in a "queue" group (that holds waiting and running ones), so every paused job of
            # the kind stands for the kind's paused row; only waiting ones of a kind with its own rows are left here.
            own_only = f"AND NOT {queued} " if g == "waiting" else ""
            parts.append(
                f"(SELECT * FROM jobs WHERE state = ? AND kind = ? {own_only}{cleared_filter} "
                f"ORDER BY {first}epoch_ms(created_at), rowid LIMIT 1)"
            )
            params += [g, kind]
    parts.append(
        f"(SELECT * FROM jobs WHERE state = 'failed' AND {runs}{cleared_filter} ORDER BY finished_at DESC LIMIT ?)"
    )
    params.append(failed_limit)
    if archived:
        parts = [f"SELECT * FROM jobs WHERE cleared_at IS NOT NULL AND parent_id IS NULL AND {runs}{cleared_filter} "
                 "ORDER BY finished_at DESC LIMIT ?"]
        params = [failed_limit * 10]
    rows = db.execute_fetchall(
        "SELECT id, kind, subject, state, reason, attempts, created_at, parent_id, run_after, finished_at, "
        f"started_by, {waiting_on_col}, {blocked_col} FROM (" + " UNION ALL ".join(parts) + ") "
        "ORDER BY CASE state WHEN 'running' THEN 0 WHEN 'waiting' THEN 1 WHEN 'paused' THEN 2 ELSE 3 END, "
        # waiting rows in the order the lane will pick them (#5839): the page in view (#6442), a person's, then oldest
        f"CASE WHEN state = 'waiting' THEN -{in_view_sql} ELSE 0 END, "
        f"CASE WHEN state = 'waiting' THEN -{_PERSON_RANK_SQL} ELSE 0 END, "
        "CASE WHEN state = 'failed' THEN -epoch_ms(finished_at) ELSE epoch_ms(created_at) END, id",  # finished: newest first
        params,
        committed=True,
    )
    out: list[dict[str, Any]] = []
    reps: dict[
        tuple[str, str], dict[str, Any]
    ] = {}  # a row fetched twice (first and really going) folds into its group
    # Runs and their steps are listed from the run record (`/api/activity/jobs` merges them); their rows
    # are read as a tree with `tree()`. Pages carry their step as `parent_id`.
    for (
        job_id,
        kind,
        subject,
        state,
        reason,
        attempts,
        created_at,
        parent_id,
        run_after,
        finished_at,
        started_by,
        waiting_on,
        blocked_by,
    ) in rows:
        # A running row that is waiting for something (a try whose page waits for the lane, a page held for Kraken or
        # memory) is listed as waiting until the wait ends: by the row's `waiting_on`, not by its reason's words (#5839).
        shown = "waiting" if state == "running" and waiting_on else state
        one_row = (
            state in ("waiting", "running")
            and not blocked_by
            and parent_id is None
            and kind not in _OWN_ROW_KINDS
        )
        # The first row of a group stands for all of its jobs (`activity.pause.per-queue`: pausing 137 pages lists one row).
        group = (
            ("queue", kind)
            if one_row
            else (f"blocked:{blocked_by}", kind)
            if state == "waiting" and blocked_by
            else (state, kind)
            if state in ("waiting", "paused")
            else None
        )
        if group is not None and group in reps:
            rep = reps[group]
            if (
                shown == "running" and rep["state"] != "running"
            ):  # a job that is really going makes the row running
                rep.update(state="running", reason=reason, subject=subject)
            continue
        if state == "waiting" and not blocked_by:  # a blocked row says its blocker's words, as stored
            reason = waiting_reason(
                db,
                job_id,
                kind,
                stored=reason,
                created_at=created_at,
                run_after=run_after,
            )
        count = counts.get(group, 1)
        row = {
            "id": job_id,
            "kind": kind,
            "subject": subject,
            "state": shown,
            "reason": reason,
            "attempts": attempts,
            "created_at": created_at,
            "count": count,
            "parent_id": parent_id,
            "started_by": started_by,
            "blocked_by": blocked_by,
            # When it failed: its end, for a failed row only; a retry sets it waiting and clears its end.
            "failed_at": finished_at if state == "failed" else None,
            # When any ended job ended: the window's DONE TODAY goes by it (#5960).
            "finished_at": finished_at
            if state not in ("waiting", "running", "paused")
            else None,
        }
        if group is not None:
            reps[group] = row
            if (
                count > 1
            ):  # a row for many jobs is the kind's queue: Stop and Pause on it reach every one not started
                row["id"] = (
                    f"paused:{kind}" if group[0] == "paused" else f"waiting:{kind}"
                )  # `queue_of` reads this id
        out.append(row)
    # A failed row names its exception: the type and text `_with_error_detail` kept, read as two fields, never the whole detail.
    failed_ids = [r["id"] for r in out if r["failed_at"] is not None]
    if failed_ids:
        kept = {
            jid: json.dumps({"error_type": etype, "error": text})
            for jid, etype, text in db.execute_fetchall(
                f"SELECT id, json_extract_string(detail, '$.error_type'), json_extract_string(detail, '$.error') FROM jobs "
                f"WHERE id IN ({', '.join('?' for _ in failed_ids)})", failed_ids, committed=True)
            if etype
        }
        for r in out:
            if r["id"] in kept:
                r["detail"] = kept[r["id"]]
    # How many of each row's waiting jobs are for the page in view (`activity.foreground.one-glyph-not-words`, #6442).
    if in_view_sql != "0" and not archived:
        in_view = dict(db.execute_fetchall(
            "SELECT kind, count(*) FROM jobs WHERE state = 'waiting' AND COALESCE(foreground_rank, 0) > 0 "
            "AND deleted_at IS NULL GROUP BY kind", committed=True))
        for (group_kind, name), rep in reps.items():
            if group_kind in ("queue", "waiting") and in_view.get(name):
                rep["in_view"] = in_view[name]
    # How many of this kind's work are already done (since its oldest job still queued was queued), so a row reads
    # "12 of 41" (#5839). Only for the rows that stand for a whole kind.
    for (group_kind, name), rep in reps.items():
        if group_kind == "queue":
            since = db.execute_fetchone(
                "SELECT MIN(created_at) FROM jobs WHERE kind = ? AND parent_id IS NULL "
                "AND state IN ('waiting', 'running', 'paused')",
                [name],
                committed=True,
            )[0]
            rep["done"] = (
                0
                if since is None
                else db.execute_fetchone(
                    "SELECT count(*) FROM jobs WHERE kind = ? AND parent_id IS NULL AND state = 'done' AND finished_at >= ?",
                    [name, since],
                    committed=True,
                )[0]
            )
    # The run each row's work is for (#5615): a page's parent is its step's row ("<run id>:<step name>"),
    # whose own parent is the run.
    parents = sorted({r["parent_id"] for r in out if r["parent_id"]})
    if parents:
        known = {
            pid: (pkind, grand)
            for pid, pkind, grand in db.execute_fetchall(
                f"SELECT id, kind, parent_id FROM jobs WHERE id IN ({', '.join('?' for _ in parents)})",
                parents,
                committed=True,
            )
        }
        for r in out:
            pkind, grand = known.get(r["parent_id"], (None, None))
            r["run_id"] = (
                grand
                if pkind == "workflow-step"
                else r["parent_id"]
                if pkind in _RUN_KINDS
                else None
            )
    return out


#: How many of a kind's latest finished jobs set its measured time per item.
MEASURED_ITEMS = 50


def seconds_per_item(db: "Database", kind: str) -> float | None:
    """The median seconds one job of this kind took, from its latest finished ones; None when none is measured."""
    rows = db.execute_fetchall(
        "SELECT epoch(finished_at) - epoch(started_at) FROM jobs WHERE kind = ? AND state = 'done' "
        "AND started_at IS NOT NULL AND finished_at IS NOT NULL ORDER BY finished_at DESC LIMIT ?",
        [kind, MEASURED_ITEMS],
        committed=True,
    )
    times = sorted(r[0] for r in rows if r[0] is not None and r[0] >= 0)
    return times[len(times) // 2] if times else None


def queue_summary(db: "Database", rows: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The whole queue in one line (#5839): done, left and about how long is left, from `snapshot`'s one-row-per-kind
    rows. The time counts only kinds with a measured time per item (jobs one after another, so a rough upper bound);
    None when nothing is queued, and no time when nothing is measured."""
    queued = [
        r
        for r in rows
        if r["state"] in ("waiting", "running", "paused")
        and r["parent_id"] is None
        and r["kind"] not in _OWN_ROW_KINDS
    ]
    left = sum(r["count"] for r in queued)
    if not left:
        return None
    done = sum(r.get("done") or 0 for r in queued)
    seconds = 0.0
    measured = False
    for r in queued:
        per = seconds_per_item(db, r["kind"])
        if per is not None:
            seconds += per * r["count"]
            measured = True
    return {
        "done": done,
        "left": left,
        "seconds_left": round(seconds) if measured else None,
    }


def items_of_kind(
    db: "Database", kind: str, *, limit: int = 50, offset: int = 0
) -> list[dict[str, Any]]:
    """One kind's queued jobs, each its own line, in the order the lane picks them (running first), for a row that
    expands to its pages (#5839)."""
    _ensure(db)
    waiting_col = "waiting_on" if _has_column(db, "waiting_on") else "NULL"
    rows = db.execute_fetchall(
        f"SELECT id, subject, state, reason, {waiting_col} FROM jobs WHERE kind = ? AND parent_id IS NULL "
        "AND state IN ('waiting', 'running', 'paused') "
        f"ORDER BY CASE WHEN state = 'running' AND {waiting_col} IS NULL THEN 0 WHEN state = 'running' THEN 1 "
        f"WHEN state = 'waiting' THEN 2 ELSE 3 END, {_PERSON_RANK_SQL} DESC, created_at, rowid LIMIT ? OFFSET ?",
        [kind, limit, offset],
    )
    return [
        {
            "id": i,
            "subject": subj,
            "state": "waiting" if state == "running" and w else state,
            "reason": reason,
        }
        for i, subj, state, reason, w in rows
    ]


def clear_failed(db: "Database") -> list[str]:
    """Clear Failed (`activity.window.clear-failed`, #5634): every failed job `snapshot` would list
    is cleared. Its row is kept (its run's tree, the record and a retry still read it) and is no
    longer listed; a retry lists it again. Workflow runs are cleared through `workflow_run.delete`.
    Returns the ids cleared."""
    _ensure(db)
    if not _has_cleared_at(db):
        return []  # nothing can be marked cleared; the failure was logged when the column was tried
    ids = [
        row[0]
        for row in db.execute_fetchall(
            "SELECT id FROM jobs WHERE state = 'failed' AND kind NOT IN ('workflow', 'workflow-step') "
            f"AND cleared_at IS NULL{' AND deleted_at IS NULL' if _has_deleted_at(db) else ''} ORDER BY id"
        )
    ]
    if ids:
        marks = ", ".join("?" * len(ids))
        db.execute(
            f"UPDATE jobs SET cleared_at = ? WHERE id IN ({marks})", [utc_now(), *ids]
        )
    return ids


DELETED_REASON = "Deleted by you"


def _under(db: "Database", job_id: str) -> list[str]:
    """A row's id and every row's under it (its steps, pages, child runs), by `parent_id`."""
    found, frontier = [job_id], [job_id]
    while frontier:
        marks = ", ".join("?" for _ in frontier)
        frontier = [r[0] for r in db.execute_fetchall(f"SELECT id FROM jobs WHERE parent_id IN ({marks})", frontier)]
        found.extend(frontier)
    return found


#: The states a row may be archived in: ended ones (`activity.pane.archive-old-runs`); a waiting or paused row cannot.
ARCHIVABLE_STATES = ("done", "failed", "cancelled")


def _top_level_in(db: "Database", states: list[str], older_than_days: int | None, extra: str) -> list[str]:
    """Every top-level job of its own in `states` (not a workflow run or batch), ended more than `older_than_days` ago."""
    marks = ", ".join("?" for _ in states)
    run_marks = ", ".join("?" for _ in RUN_KINDS)
    params: list[Any] = [*states, *RUN_KINDS]
    age = ""
    if older_than_days is not None:
        age = " AND finished_at IS NOT NULL AND finished_at < ?"
        params.append(utc_now() - timedelta(days=older_than_days))
    return [
        r[0] for r in db.execute_fetchall(
            f"SELECT id FROM jobs WHERE state IN ({marks}) AND parent_id IS NULL AND kind NOT IN ({run_marks}){extra}{age} "
            "ORDER BY created_at, id",
            params,
        )
    ]


def archive_jobs(db: "Database", ids: list[str], states: list[str] | None = None,
                 older_than_days: int | None = None) -> tuple[list[str], list[str]]:
    """Archive (`activity.pane.archive-old-runs`, #6583): an ENDED row leaves the table and keeps everything (its rows, its
    results, its cost); Show Archived lists it, Put Back (`unarchive_jobs`) restores it. `ids` are rows; `states` (with
    `older_than_days`) every top-level ended job of its own. A row still waiting, paused or running is skipped and named; a
    kind's row (`waiting:<kind>`) too. Returns (archived, skipped)."""
    _ensure(db)
    if not _has_cleared_at(db):
        raise ValueError("This project's jobs table cannot mark archived rows; see the engine log")
    asked = list(ids)
    if states:
        asked += [i for i in _top_level_in(db, states, older_than_days, _hidden_filter(db)) if i not in asked]
    archived: list[str] = []
    skipped: list[str] = []
    now = utc_now()
    for job_id in asked:
        row = db.execute_fetchone(f"SELECT state FROM jobs WHERE id = ?{_hidden_filter(db)}", [job_id])
        if row is None or row[0] not in ARCHIVABLE_STATES:
            skipped.append(job_id)
            continue
        under = _under(db, job_id)
        marks = ", ".join("?" for _ in under)
        db.execute(f"UPDATE jobs SET cleared_at = ? WHERE id IN ({marks})", [now, *under])
        archived.append(job_id)
    return archived, skipped


#: A workflow run's record statuses it may be archived in: ended ones.
RUN_ARCHIVABLE_STATUSES = ("completed", "failed", "cancelled")


def archive_runs(db: "Database", thread_ids: list[str]) -> tuple[list[str], list[str]]:
    """Archive of a workflow run (`activity.pane.archive-old-runs`, #6441): the run's own row in `jobs` (its id is the run's
    thread id) and every row under it get the archive mark, so the runs list (`records.list_runs`) leaves it out and Show
    Archived lists it; Put Back is `unarchive_jobs`. Nothing is deleted. A run still going, deleted, or with no row in
    `jobs` (from before runs had one) is skipped. Returns (archived, skipped)."""
    _ensure(db)
    if not _has_cleared_at(db):
        raise ValueError("This project's jobs table cannot mark archived rows; see the engine log")
    from fichero_server.db.activity_records import RUNS

    archived: list[str] = []
    skipped: list[str] = []
    now = utc_now()
    for thread_id in dict.fromkeys(thread_ids):
        run = db.execute_fetchone(f"SELECT status FROM {RUNS} WHERE id = ?", [thread_id])
        row = db.execute_fetchone(f"SELECT 1 FROM jobs WHERE id = ?{_hidden_filter(db)}", [thread_id])
        if run is None or run[0] not in RUN_ARCHIVABLE_STATUSES or row is None:
            skipped.append(thread_id)
            continue
        under = _under(db, thread_id)
        marks = ", ".join("?" for _ in under)
        db.execute(f"UPDATE jobs SET cleared_at = ? WHERE id IN ({marks})", [now, *under])
        archived.append(thread_id)
    return archived, skipped


def unarchive_jobs(db: "Database", ids: list[str]) -> list[str]:
    """Put Back: an archived row and everything under it are listed again, unchanged. Returns the ids put back."""
    _ensure(db)
    out: list[str] = []
    for job_id in ids:
        if db.execute_fetchone(
            f"SELECT 1 FROM jobs WHERE id = ? AND cleared_at IS NOT NULL{' AND deleted_at IS NULL' if _has_deleted_at(db) else ''}",
            [job_id],
        ) is None:
            continue
        under = _under(db, job_id)
        marks = ", ".join("?" for _ in under)
        db.execute(f"UPDATE jobs SET cleared_at = NULL WHERE id IN ({marks})", [*under])
        out.append(job_id)
    return out


def _write_unfinished_end(
    db: "Database", job_id: str, state: str, reason: str | None, blocked_by: str | None = None
) -> None:
    """The lane's end write for a deferred or out-of-reach job. A row Delete marked stays deleted
    (`activity.engine.deleted-stays-deleted`): the write that arrives after the delete does not revive it."""
    alive = " AND deleted_at IS NULL" if _has_deleted_at(db) else ""
    mark = ", blocked_by = ?" if blocked_by and _has_column(db, "blocked_by") else ""
    db.execute(
        f"UPDATE jobs SET state = ?, reason = ?{_clear_waiting_on(db)}{mark}, attempts = attempts - 1 WHERE id = ?{alive}",
        [state, reason, *([blocked_by] if mark else []), job_id],
    )
    if mark and db.execute_fetchone("SELECT 1 FROM jobs WHERE id = ? AND state = 'done'", [blocked_by]):
        # The blocker finished between the look and this write: nothing would clear it, so it is cleared now.
        db.execute("UPDATE jobs SET blocked_by = NULL, reason = NULL WHERE id = ?", [job_id])


def unblock_on_download(db: "Database", download_id: str, subject: str) -> int:
    """A download of `subject` (`<runtime>:<name>`) ended done: every row blocked on it, on an earlier download of the same
    model, or on the typed need `model:<subject>` is unblocked and the lane looks again. A failed download unblocks nothing:
    the rows stay blocked and the blocker carries the fix (`activity.pane.blocked-under-its-blocker`). Returns how many."""
    if not _has_column(db, "blocked_by"):
        return 0
    same = "SELECT id FROM jobs WHERE kind = 'download-model' AND subject = ?"
    where = f"blocked_by = ? OR blocked_by = ? OR blocked_by IN ({same})"
    args = [download_id, f"model:{subject}", subject]
    count = db.execute_fetchone(f"SELECT count(*) FROM jobs WHERE {where}", args)[0]
    if count:
        db.execute(f"UPDATE jobs SET blocked_by = NULL, reason = NULL WHERE {where}", args)
        _scheduler.wake(_key(db))
    return count


def undelete_jobs(db: "Database", ids: list[str]) -> list[str]:
    """Undo of Delete (`activity.pane.archive-old-runs`): a deleted row and everything under it come back in the state they
    had (a row Delete stopped goes back to waiting or paused as it was). Returns the ids restored."""
    _ensure(db)
    if not _has_deleted_at(db):
        return []
    out: list[str] = []
    for job_id in ids:
        if db.execute_fetchone("SELECT 1 FROM jobs WHERE id = ? AND deleted_at IS NOT NULL", [job_id]) is None:
            continue
        under = _under(db, job_id)
        for rid in under:
            detail = json.loads(db.execute_fetchone("SELECT detail FROM jobs WHERE id = ?", [rid])[0] or "{}")
            before = detail.pop("deleted_from", None)
            if before:
                state_back, reason_back = before["state"], before.get("reason")
                if state_back == "running":  # Delete stopped it: no thread is behind it now (`undelete-running-is-a-phantom`)
                    state_back, reason_back = "paused", "Stopped by you"
                db.execute(
                    "UPDATE jobs SET state = ?, reason = ?, finished_at = NULL, detail = ? WHERE id = ?",
                    [state_back, reason_back, json.dumps(detail) if detail else None, rid],
                )
        marks = ", ".join("?" for _ in under)
        # Only the mark the delete set comes off: a row archived before the delete (`cleared_at` older) stays archived.
        db.execute(
            f"UPDATE jobs SET cleared_at = CASE WHEN cleared_at < deleted_at THEN cleared_at ELSE NULL END, deleted_at = NULL "
            f"WHERE id IN ({marks})",
            [*under],
        )
        out.append(job_id)
    key = _key(db)
    db.add_after_commit_hook(lambda: _scheduler.wake(key))
    return out


def delete_jobs(db: "Database", ids: list[str], states: list[str] | None = None, *,
                stop_running: bool = False) -> tuple[list[str], list[str]]:
    """Delete in Activity (`activity.window.delete-any-row`, #6583): each id a job row, or a kind's row
    (`waiting:<kind>`, `paused:<kind>`: every job of that kind not started); with `states`, every top-level job of its
    own in one of those states as well (Clear Finished…: done, failed, cancelled; `activity.pane.automatic-runs-easy-to-delete`;
    workflow runs and batches keep their own delete). A row still running on a lane is skipped and named, unless
    `stop_running` (Stop then Delete, the person's one confirmation): it is asked to stop through its kind's own Stop (a page
    mid-read drops its result when it returns, `mark_stopping`), marked deleted at once so no list shows it, and ends under
    the mark.
    A waiting or paused row is cancelled first ("Deleted by you"), so no lane picks it; then the row and every row under
    it are marked `cleared_at` (kept for the tree, the record and a Retry, never listed again; `resume` ends a marked
    row instead of taking it up). Returns (the ids deleted, the ids skipped)."""
    _ensure(db)
    if not _has_cleared_at(db):
        raise ValueError("This project's jobs table cannot mark deleted rows; see the engine log")
    has_deleted = _has_deleted_at(db)
    deleted: list[str] = []
    skipped: list[str] = []
    now = utc_now()
    ids = list(ids)
    if states:
        ids += [i for i in _top_level_in(db, states, None, _hidden_filter(db, archived=True)) if i not in ids]
    for asked in ids:
        if asked.startswith(("waiting:", "paused:")):
            kind = asked.split(":", 1)[1]
            rows = db.execute_fetchall(
                "SELECT id, state FROM jobs WHERE kind = ? AND parent_id IS NULL AND state IN ('waiting', 'paused', 'running') "
                "AND cleared_at IS NULL ORDER BY created_at, id",  # a running one is skipped and named below
                [kind],
            )
        else:
            rows = db.execute_fetchall("SELECT id, state FROM jobs WHERE id = ?", [asked])
            if not rows:
                skipped.append(asked)
                continue
        for job_id, _state_when_asked in rows:
            # Judged at receipt (review 2026-11-13): a row that started between the person's click and this request is
            # skipped and named, never deleted under its lane thread. The row's state is the truth: a row a lane thread took
            # after any read of `running_ids()` reads running before its thread is listed, and is Stopped like the rest
            # (review 2026-11-14: a snapshot of `running_ids()` let it be cancelled under its thread without its Stop).
            now_state = db.execute_fetchone("SELECT state FROM jobs WHERE id = ?", [job_id])
            if now_state is None or (now_state[0] == "running" and not stop_running):
                skipped.append(job_id)
                continue
            if now_state[0] == "running":
                # Stop then Delete (`activity.pane.row-actions-on-the-table`): the kind's own Stop; a page mid-read drops
                # what it reads; the lane writes the row's end under the deleted mark set below, where no list reads it.
                kind_now = db.execute_fetchone("SELECT kind FROM jobs WHERE id = ?", [job_id])[0]
                if _is_attached(kind_now):
                    _scheduler.mark_stopping(db, job_id)
                else:
                    try:
                        cancel_job(db, job_id)
                    except (ValueError, KeyError):  # a kind with no Stop of its own finishes its item; the mark hides it
                        pass
            if has_deleted and db.execute_fetchone("SELECT 1 FROM jobs WHERE id = ? AND deleted_at IS NOT NULL", [job_id]):
                continue  # already deleted: not re-stamped, so one Undo still restores it (`deleted-stays-deleted`)
            under = _under(db, job_id)
            marks = ", ".join("?" for _ in under)
            # What Delete stops remembers its state, so Undo (`undelete_jobs`) puts it back as it was.
            for rid, st, rs, detail in db.execute_fetchall(
                f"SELECT id, state, reason, detail FROM jobs WHERE id IN ({marks}) AND state IN ('waiting', 'paused', 'running')",
                [*under],
            ):
                kept = json.loads(detail or "{}")
                kept["deleted_from"] = {"state": st, "reason": rs}
                db.execute("UPDATE jobs SET detail = ? WHERE id = ?", [json.dumps(kept), rid])
            db.execute(
                f"UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = COALESCE(finished_at, ?) "
                f"WHERE id IN ({marks}) AND state IN ('waiting', 'paused', 'running')",
                [DELETED_REASON, now, *under],
            )
            db.execute(
                # An archive mark already there is kept (its time older than the delete's), so Undo leaves that row archived.
                f"UPDATE jobs SET cleared_at = COALESCE(cleared_at, ?){', deleted_at = ?' if has_deleted else ''} "
                f"WHERE id IN ({marks})",
                [now, *([now] if has_deleted else []), *under],
            )
            deleted.append(job_id)
    return deleted, skipped


def _marked_stopped(detail: str | None) -> str | None:
    """A row's detail text with `"stopped": true`, so its kind's `names` can say "stopped at" in the launch alert."""
    try:
        parsed = json.loads(detail) if detail else {}
    except ValueError:
        return detail
    return json.dumps({**parsed, "stopped": True}) if isinstance(parsed, dict) else detail


def stopped_at_quit(db: "Database") -> list[dict[str, Any]]:
    """The top-level rows the open held (`HELD_AT_OPEN_REASONS`: what the quit left unfinished, a synced folder's new files), for the launch alert:
    id, kind, name, subject, done/total when known, when they last started. Nothing a person paused, nothing failed.
    The held jobs of a queue (`QUEUES`: an import's thumbnails, embeds and name drafts) are one item whose id is the
    queue's, named with the pages it holds (`importer.resume.launch-alert-is-one-row-per-queue`)."""
    _ensure(db)
    out: list[dict[str, Any]] = []
    load_kinds()
    queued = sorted({k for ks, _ in QUEUES.values() for k in ks})
    queue_marks = ", ".join("?" for _ in queued) or "NULL"
    reason_marks = ", ".join("?" for _ in HELD_AT_OPEN_REASONS)
    held = f"state = 'paused' AND reason IN ({reason_marks}) AND parent_id IS NULL{_hidden_filter(db)}"
    for job_id, kind, subject, started_at, detail in db.execute_fetchall(
        f"SELECT id, kind, subject, started_at, detail FROM jobs WHERE {held} AND kind NOT IN ({queue_marks}) "
        f"ORDER BY created_at, id",
        [*HELD_AT_OPEN_REASONS, *queued],
        committed=True,
    ):
        named = _named_by_its_kind(db, {"id": job_id, "kind": kind, "subject": subject, "detail": _marked_stopped(detail)})
        out.append({"id": job_id, "kind": kind, "name": named or kind_name(kind), "subject": subject, "started_at": started_at})
    for prefix, (kinds, name) in QUEUES.items():
        marks = ", ".join("?" for _ in kinds)
        row = db.execute_fetchone(
            f"SELECT count(DISTINCT subject), min(started_at) FROM jobs WHERE {held} AND kind IN ({marks})",
            [*HELD_AT_OPEN_REASONS, *kinds],
            committed=True,
        )
        if row and row[0]:
            out.append({"id": prefix, "kind": prefix, "name": f"{name}, {row[0]:,} pages", "subject": None, "started_at": row[1]})
    return out


def continue_after_quit(db: "Database", ids: list[str] | None) -> list[str]:
    """The person's Continue on the launch alert: the chosen rows the quit stopped (all of them when `ids` is None) are
    let go, the stored pause lifted through each kind's own resume (`pause_job`), and the lane woken. Returns the ids.
    A queue's item (`stopped_at_quit`) lets all its held jobs go in one statement."""
    stopped_rows = stopped_at_quit(db)
    stopped = [row["id"] for row in stopped_rows]
    chosen = stopped if ids is None else [i for i in ids if i in stopped]
    released: list[dict[str, Any]] = []
    for job_id in chosen:
        if job_id in QUEUES:
            released += _release_queue(db, job_id)
            continue
        db.execute("UPDATE jobs SET reason = NULL WHERE id = ? AND state = 'paused'", [job_id])  # not "stopped" any more
        pause_job(db, job_id, False)
    if chosen:
        key = _key(db)
        db.add_after_commit_hook(lambda: _scheduler.wake(key))
        from fichero_server.importers.derivatives import arm_released_pages

        arm_released_pages(db, [r for r in stopped_rows if r["id"] in chosen and r["id"] not in QUEUES] + released)
    return chosen


def _release_queue(db: "Database", prefix: str) -> list[dict[str, Any]]:
    """Every held job of a queue's kinds waits again, in one UPDATE. Returns each (kind, subject) let go, for the page count."""
    kinds = QUEUES[prefix][0]
    marks = ", ".join("?" for _ in kinds)
    reasons = ", ".join("?" for _ in HELD_AT_OPEN_REASONS)
    held = f"state = 'paused' AND reason IN ({reasons}) AND parent_id IS NULL AND kind IN ({marks}){_hidden_filter(db)}"
    params = [*HELD_AT_OPEN_REASONS, *kinds]
    rows = [{"kind": k, "subject": sub} for k, sub in db.execute_fetchall(f"SELECT kind, subject FROM jobs WHERE {held}", params)]
    db.execute(f"UPDATE jobs SET state = 'waiting', reason = NULL WHERE {held}", params)
    return rows


#: Kinds whose every job is a row of its own in Activity, however many are queued (`snapshot`).
_OWN_ROW_KINDS = frozenset({"run-a-recipe", "try-a-stage"})

#: What a waiting row calls the lane it waits for (`activity.waiting-says-why`, #5606).
LANE_WORDS = {
    "local-ml": "the model lane",
    "embed": "the small-model lane",
    "images": "the thumbnail lane",
    "remote": "the remote lane",
    "database": "the database lane",
    "network": "the network lane",
    "search": "the search lane",
    "recipes": "the recipe lane",
    "tries": "the tries lane",
}
#: Lane work that reads for a run: its holder "is reading".
_READING_KINDS = frozenset({"find-lines", "read-a-line", "read-a-page", "ask-a-model"})
PAUSED_REASON = "Paused by you"


def _decided_here(reason: str) -> bool:
    """A reason this function decides afresh each time it is asked (the throttle's, thumbnails first,
    the pause): one stored on the row by an earlier scan says what held the job THEN, not now (#5606:
    "the Mac is on battery" was still shown long after it was plugged in)."""
    return reason.startswith("Waiting: ") or reason == PAUSED_REASON


def _lane_of(job_id: str, kind: str) -> str:
    entry = _scheduler._attached.get(job_id)
    if entry is not None:
        return entry[2]
    registered = KINDS.get(kind)
    return registered.lane if registered else "local-ml"


def _holder_words(db: "Database", job_id: str) -> str:
    """What a running job is, in words: the run it reads for ("Review the Reading is reading"),
    else its kind ("Embed for search is running")."""
    row = db.execute_fetchone(
        "SELECT kind, parent_id FROM jobs WHERE id = ?", [job_id], committed=True
    )
    if row is None:
        return "work in another project is running"
    kind, parent = row
    seen: set[str] = set()
    while (
        parent and parent not in seen
    ):  # the nearest named run above it (a sub-workflow's own name)
        seen.add(parent)
        up = db.execute_fetchone(
            "SELECT kind, parent_id, detail FROM jobs WHERE id = ?",
            [parent],
            committed=True,
        )
        if up is None:
            break
        if up[0] == "workflow":
            name = _run_kind_name({"kind": up[0], "subject": parent, "detail": up[2]})
            if name:
                return f"{name} is {'reading' if kind in _READING_KINDS else 'running'}"
        parent = up[1]
    return f"{kind_name(kind)} is running"


#: A page's reason when the model lane is reading as many pages of its model as it may at once (`activity.lane.same-model-pages-together`).
def pages_at_cap_reason(count: int) -> str:
    words = {2: "two", 3: "three", 4: "four"}.get(count, str(count))
    return f"Waiting: {words} pages of this model are already reading"


def waiting_reason(
    db: "Database",
    job_id: str,
    kind: str,
    *,
    stored: str | None = None,
    created_at: Any = None,
    run_after: Any = None,
) -> str:
    """THE one place a waiting row's reason is decided (`activity.waiting-says-why`, #5606): what it
    truly waits for now, never None. In order: paused by you (not work a person waits for); the lane
    full, naming what holds it ("Waiting for the model lane: Review the Reading is reading"), which
    it would wait for even if the person stepped away (#5622); one heavy job at a time while memory is
    busy (#5622); the throttle's reason, only while the throttle gives one now (so "you're using the
    Mac" only while the Mac is in use, and never while Start is on); thumbnails made first (#5585); a
    reason the job recorded itself; a quiet spell after a change; else its turn on its lane."""
    attached = _is_attached(kind)
    paused = is_paused()
    if paused and not attached:
        return PAUSED_REASON
    lane_name = _lane_of(job_id, kind)
    lane = _scheduler.lanes.get(lane_name)
    words = LANE_WORDS.get(lane_name, f"the {lane_name} lane")
    running = (
        [r for r in lane.holding() if r != job_id] if lane is not None else []
    )  # a stuck job holds no slot (#6213)
    if running:  # only a job that is running holds a lane: never name one whose row says otherwise
        marks = ", ".join("?" for _ in running)
        not_running = {
            row[0]
            for row in db.execute_fetchall(
                f"SELECT id FROM jobs WHERE id IN ({marks}) AND state <> 'running'",
                running,
                committed=True,
            )
        }
        running = [r for r in running if r not in not_running]
    if (
        lane is not None
        and running
        and lane_name in _GENTLE_LANES
        and resuming_gently()
    ):
        return f"Waiting: {RESUMING_WORDS}"
    if lane is not None and len(running) >= lane.slots:
        if (
            lane_name == "local-ml" and len(running) >= 2
        ):  # the cap of pages at once, not a lane held by something else
            found = db.execute_fetchone(
                "SELECT model FROM jobs WHERE id = ?", [job_id], committed=True
            )
            same = {lane.running.get(r) for r in running}
            if (
                found
                and (found[0] or "").startswith(KRAKEN_MODEL_PREFIX)
                and same == {found[0]}
            ):
                return pages_at_cap_reason(len(running))
        return f"Waiting for {words}: {_holder_words(db, running[0])}"
    if lane_name in HEAVY_LANES:
        from fichero_server.execution.throttle import memory_is_busy

        holder = _scheduler.heavy_running(besides=job_id)
        if holder is not None and memory_is_busy():
            return f"{ONE_HEAVY_REASON}: {_holder_words(db, holder)}"
    if lane_name in THROTTLED_LANES:
        from fichero_server.execution.throttle import why_wait

        found = db.execute_fetchone(
            "SELECT model FROM jobs WHERE id = ?", [job_id], committed=True
        )
        model = found[0] if found else None
        held = why_wait(
            person_waiting=attached or _watched(db, job_id),
            model=model,
            loaded=lane is not None
            and model is not None
            and model == lane.loaded_model,
        )
        if held:
            return held
        first_kinds = [name for name, k in KINDS.items() if k.first]
        if (
            first_kinds
            and not paused
            and created_at is not None
            and db.execute_fetchone(
                f"SELECT 1 FROM jobs WHERE kind IN ({', '.join('?' for _ in first_kinds)}) "
                f"AND state IN ('waiting', 'running') AND created_at <= ? LIMIT 1",
                [*first_kinds, created_at],
                committed=True,
            )
            is not None
        ):
            return first_reason(db, first_kinds, created_at)
    if stored and not _decided_here(stored):
        return stored
    if run_after is not None and ensure_utc(run_after) > ensure_utc(utc_now()):
        return "Waiting a moment after the last change"
    return f"Waiting for its turn on {words}"


#: Who starts work that waits for the Mac to be free: the engine by itself, a synced folder, a kept export.
#: Anything else (the owner, an account, an agent acting for them) is a person, and a person's job is one
#: a person waits for: battery and the Mac in use never hold it; memory and heat still do (ruled
#: 2026-10-04; a Kraken run clicked on battery was held, 2026-10-09).
#: Every literal `started_by=` in the engine is decided here or in `PERSON_STARTERS` (a test reads the source, so a new
#: starter must be decided): "import" (the recipe run and downloads an import starts by itself), "schedule" and
#: "trigger" (a scheduled workflow, a watched-folder trigger) are nobody waiting at the Mac.
BACKGROUND_STARTERS = (
    "automatic",
    "sync",
    "kept export",
    "import",
    "schedule",
    "trigger",
)
#: The literal starters that are a person's (or an account's, agent's: `started_by_for`): not background. "correction"
#: follows the person's own edit and they wait to see the names (ruled 2026-10-19), so its re-embed and re-read go first.
#: "ui" is an image operation the person asked for in the app (`image_op_job`, #6384): they wait on it.
PERSON_STARTERS = ("owner", "person", "workflow", "correction", "ui")
_PERSON_WAITS_SQL = (
    "(COALESCE(watched, FALSE) OR COALESCE(started_by, 'automatic') NOT IN ("
    + ", ".join(f"'{who}'" for who in BACKGROUND_STARTERS)
    + "))"
)


#: Who goes first when a lane picks, and in the order Activity lists the waiting rows (#5839): work a person is
#: looking at (2: a stage try, a page open on screen) ahead of work a person started and went away from (1: a
#: bulk recipe run), ahead of background work (0).
_PERSON_RANK_SQL = f"(CASE WHEN COALESCE(watched, FALSE) THEN 2 WHEN {_PERSON_WAITS_SQL} THEN 1 ELSE 0 END)"


def person_waits_on(db: "Database", job_id: str) -> bool:
    """Whether a person started this job's RUN, or watches the job (#5819): the job's chain of parents (a page, its
    step, the run, the recipe) is followed to its root, whose starter says who started it. A page's own row says
    'workflow' for every page, which is nobody; the run that handed it in is what a person started or did not."""
    _ensure(db)
    current, last = job_id, None
    for _ in range(8):
        row = db.execute_fetchone(
            "SELECT parent_id, COALESCE(started_by, 'automatic'), COALESCE(watched, FALSE) FROM jobs WHERE id = ?",
            [current],
            committed=True,
        )
        if row is None:
            break
        parent, started_by, watched = row
        if watched:
            return True
        last = started_by
        if not parent:
            break
        current = parent
    return last is not None and last not in BACKGROUND_STARTERS


def _watched(db: "Database", job_id: str) -> bool:
    """A person waits on this stored job (`activity.throttle.watched-first`)."""
    row = db.execute_fetchone(
        f"SELECT {_PERSON_WAITS_SQL} FROM jobs WHERE id = ?", [job_id], committed=True
    )
    return bool(row and row[0])


def state_and_reason(db: "Database", job_id: str) -> tuple[str, str | None] | None:
    """One row's state and reason as every surface shows it (#5606: the list and the tree gave a recipe run
    "running" with no reason and "waiting — Interrupted; carries on" at once): a waiting row's reason as
    `waiting_reason` decides it, any other row's as stored. None when there is no such row."""
    _ensure(db)
    row = db.execute_fetchone(
        "SELECT kind, state, reason, created_at, run_after FROM jobs WHERE id = ?",
        [job_id],
        committed=True,
    )
    if row is None:
        return None
    kind, state, reason, created_at, run_after = row
    if state == "waiting":
        reason = waiting_reason(
            db, job_id, kind, stored=reason, created_at=created_at, run_after=run_after
        )
    return state, reason


def read_again_runs(db: "Database") -> set[str]:
    """The workflow runs a newer run read again (Retry, or Read Again): their thread ids (`activity.retry.one-row`)."""
    prefix = "read-again:"
    return {
        row[0][len(prefix) :]
        for row in db.execute_fetchall(
            "SELECT started_by FROM jobs WHERE kind = 'workflow' AND started_by LIKE 'read-again:%'",
            committed=True,
        )
    }


def waiting_reason_of(db: "Database", kinds: list[str]) -> str | None:
    """Why work of these kinds is not moving: None while one of them runs or none waits, else the
    oldest waiting one's reason as `waiting_reason` decides it (the import's "Processing imported
    pages" row, #5606)."""
    _ensure(db)
    if not kinds:
        return None
    marks = ", ".join("?" for _ in kinds)
    if db.execute_fetchone(
        f"SELECT 1 FROM jobs WHERE kind IN ({marks}) AND state = 'running' LIMIT 1",
        kinds,
    ):
        return None
    row = db.execute_fetchone(
        f"SELECT id, kind, reason, created_at, run_after FROM jobs WHERE kind IN ({marks}) AND state = 'waiting' "
        f"ORDER BY created_at, rowid LIMIT 1",
        kinds,
    )
    if row is None:
        return None
    return waiting_reason(
        db, row[0], row[1], stored=row[2], created_at=row[3], run_after=row[4]
    )


_current = threading.local()


#: Whether a person started the RUN the code now executing is of, set by `process_vision` from `person_waits_on`. A
#: workflow thread has no `_current`; a context variable follows the run into its tasks and `asyncio.to_thread` (review 344).
_run_is_a_persons: ContextVar[bool | None] = ContextVar(
    "_run_is_a_persons", default=None
)


def current_job_is_a_persons() -> bool:
    """The job this thread is running is work a person started or watches (`_PERSON_WAITS_SQL`): it runs flat out.
    A run that says who started it (`_run_is_a_persons`) is believed over the thread's job, which a workflow thread lacks."""
    run = _run_is_a_persons.get()
    return run if run is not None else bool(getattr(_current, "person", False))


def current_job_id() -> str | None:
    """The id of the job this thread is running, for a kind that reports progress on its row."""
    return getattr(_current, "job_id", None)


def _kraken_pages_at_once() -> int:
    """How many Kraken pages the lane may run together for a person's run now: r1's rule (`kraken_runtime.pages_at_once`: fast
    priority, cores, memory), the same number the gate lets in. 1 when Kraken is not loaded yet."""
    runtime = sys.modules.get("fichero_server.llm.kraken_runtime")
    return runtime.pages_at_once(True) if runtime is not None else 1


def _kraken_busy(queued: int = 0) -> bool:
    """A Kraken page outside the queue is reading, or the gate is held whole. `queued` is how many Kraken jobs the model
    lane itself runs beside the one asking: with two pages together (`activity.lane.same-model-pages-together`) they are
    in the gate, and are not "another page"."""
    # Only if the module is loaded: when it is not, no Kraken page can be running, and importing
    # it here would cost the engine its startup time.
    runtime = sys.modules.get("fichero_server.llm.kraken_runtime")
    return runtime is not None and runtime._INFERENCE_LOCK.held_beside(queued)


def _release_kraken(reason: str = "another heavy model takes the lane") -> None:
    """Free Kraken's resident models. Under Kraken's own lock, which guards them."""
    runtime = sys.modules.get("fichero_server.llm.kraken_runtime")
    if runtime is not None:
        with runtime._INFERENCE_LOCK:
            runtime.release_resident_models(reason)


def _release_embedder(reason: str = "another heavy model takes the lane") -> None:
    """Free the embedding model, unless an embed or a search holds it right now."""
    embeddings = sys.modules.get("fichero_server.db.embeddings")
    if embeddings is not None:
        embeddings.release_idle_embedders(idle_seconds=0, reason=reason)


#: Providers whose models run in a server on this Mac (named `<provider>:<model>` on the lane).
LOCAL_MODEL_SERVERS = frozenset({"omlx", "ollama", "lmstudio"})


def _family(model: str | None) -> str | None:
    if (model or "").startswith(KRAKEN_MODEL_PREFIX):
        return "kraken"
    if (model or "").split(":", 1)[0] in LOCAL_MODEL_SERVERS:
        return "local-model"
    return model


def _stop_local_model_server(reason: str = "") -> bool:
    """Stop the model server the engine started, so its weights leave memory (`activity.lane.small-mac-one-heavy-model`). It
    starts again on the next request (30 to 300 s); runs are step-major, so the lane switches families rarely. A server the person
    runs themselves is left alone. Before 2026-10-21 this did nothing, and a 7B model stayed beside Kraken for its 10 idle minutes."""
    module = sys.modules.get("fichero_server.api.routes.ai.local_inference")
    return (
        True if module is None else module.release_served_models(reason)
    )  # False: a call still reads from it, nothing freed


def release_idle_models(besides: "str | set[str | None] | None" = None) -> list[str]:
    """Let go of the models this engine holds and nothing is using, except `besides`' family: Kraken's resident readers (unless a
    page is reading with them: the lock is only tried) and every embedding model no embed or search holds, however recently it
    was used. What was released, by name (#6129: the lane said 'memory is tight' with the embedder idle in the engine)."""
    freed: list[str] = []
    keep = besides if isinstance(besides, (set, frozenset)) else {besides}
    if _kraken_pages_in_flight():  # `recipes-run.memory.one-heavy-model-in-sequence`: never for an embed while its stage has pages left
        keep = {*keep, "kraken"}
    runtime = sys.modules.get("fichero_server.llm.kraken_runtime")
    if (
        "kraken" not in keep
        and runtime is not None
        and runtime._RESIDENT
        and runtime._INFERENCE_LOCK.acquire(blocking=False)
    ):
        try:
            runtime.release_resident_models("memory is tight")
            freed.append("Kraken")
        finally:
            runtime._INFERENCE_LOCK.release()
    embeddings = sys.modules.get("fichero_server.db.embeddings")
    if "embedder" not in keep and embeddings is not None:
        freed += embeddings.release_idle_embedders(
            idle_seconds=0, reason="memory is tight"
        )
    return freed


def memory_holds(reason: str | None) -> bool:
    """Whether a throttle reason is the memory one (the only hold the engine can lift by handing memory back)."""
    from fichero_server.execution.throttle import MEMORY_REASON

    return bool(reason) and reason.startswith(MEMORY_REASON)


#: The order the lane takes model groups when it has a choice (`activity.lane.model-order`, #5939): Kraken's block first,
#: then the local language model (MLX), then spaCy, then the embedder. The loaded model still goes first of all.
MODEL_ORDER = ("kraken", "local-model", "spacy", "embedder")


def _model_rank(model: str | None) -> int:
    family = _family(model)
    return (
        MODEL_ORDER.index(family)
        if family in MODEL_ORDER
        else MODEL_ORDER.index("local-model")
    )


def _model_rank_sql() -> str:
    """`_model_rank` as SQL over the `model` column, so a library's own pick follows the same order."""
    local = " OR ".join(f"model LIKE '{p}:%'" for p in sorted(LOCAL_MODEL_SERVERS))
    whens = [
        f"WHEN model LIKE '{KRAKEN_MODEL_PREFIX}%' THEN {MODEL_ORDER.index('kraken')}"
    ]
    if local:
        whens.append(f"WHEN {local} THEN {MODEL_ORDER.index('local-model')}")
    whens += [
        f"WHEN model = 'spacy' THEN {MODEL_ORDER.index('spacy')}",
        f"WHEN model = 'embedder' THEN {MODEL_ORDER.index('embedder')}",
    ]
    return f"CASE {' '.join(whens)} ELSE {MODEL_ORDER.index('local-model')} END"


#: The heavy models the lane frees when it switches from one to another (`activity.lane.group-by-
#: model`: a switch unloads the old model first). A light one (spaCy) stays loaded beside them.
_RELEASE = {
    "kraken": _release_kraken,
    "embedder": _release_embedder,
    # Converting a trained model for MLX (#5398) holds a 7B model's weights itself; it frees
    # nothing when it ends (its process exits), but switching TO it frees Kraken or the embedder.
    "mlx-convert": lambda _reason="": None,
    "local-model": _stop_local_model_server,
}
#: A background job for another heavy model waits until the loaded one has had no work for this
#: long, so work that arrives in bursts (a run's Kraken pages, each followed by its page's embed)
#: does not swap two models in and out page by page. Work a person waits for switches at once.
SWITCH_AFTER_QUIET_SECONDS = 20.0
#: A job whose release of the loaded model found a call still using it asks again this often, for this long, then goes back to waiting.
RELEASE_RETRY_SECONDS = 1.0
RELEASE_KEEP_WAITING_SECONDS = (
    120.0  # one no-progress window of a local read (## 847: 300 s held a Stop too long)
)
#: How many times one claim makes a scan again because the lane moved during it (`activity.lane.one-model-at-a-time`, #5920).
MAX_RESCANS = 8


#: The longest the loaded model's queued pages hold another heavy model off the lane since the loaded model last ran.
LOADED_WORK_HOLD_SECONDS = 300.0


def _loaded_work_queued(keys: list[str], lane: "_Lane") -> bool:
    """Whether a page for the model the lane has loaded waits, in any of its libraries (every other heavy model's
    background work waits for it): the pages queued by this family's models, and the pages a run has taken up but not
    yet queued (a Kraken run's, counted by its page gate)."""
    from fichero_server.db.manager import db_manager

    family = _family(lane.loaded_model)
    if family == "kraken" and _kraken_pages_in_flight():
        return True
    prefixes = (
        [KRAKEN_MODEL_PREFIX]
        if family == "kraken"
        else [f"{p}:" for p in sorted(LOCAL_MODEL_SERVERS)]
        if family == "local-model"
        else [family]
        if family
        else []
    )
    if not prefixes:
        return False
    like = " OR ".join("COALESCE(model, '') LIKE ?" for _ in prefixes)
    for key in keys:
        db = db_manager.open_database(key)
        if db is not None and db.execute_fetchone(
            f"SELECT 1 FROM jobs WHERE state = 'waiting' AND (run_after IS NULL OR run_after <= ?) "
            f"AND ({like}) LIMIT 1",
            [utc_now(), *[p + "%" for p in prefixes]],
        ):
            return True
    return False


def _kraken_pages_in_flight() -> bool:
    """Whether a Kraken run has a page inside or waiting for its gate, or a recipe run is going (running, not paused):
    between two pages of a run Kraken's reader stays loaded and no embed takes its memory (#7187, owner ruling: no
    embedding during a recipe run; the bulk embed follows the run). Part of what a claim's hold is worked out from."""
    vision = sys.modules.get("fichero_server.workflows.tools.vision_base")
    if vision is not None and vision._KrakenPageGate.in_flight > 0:
        return True
    runner = sys.modules.get("fichero_server.execution.runner")
    return runner is not None and any(
        state.get("status") in ("accepted", "running") for state in list(runner._running_workflows.values())
    )


def _heavy_switch(loaded: str | None, model: str | None) -> bool:
    return (
        _family(loaded) in _RELEASE
        and _family(model) in _RELEASE
        and _family(loaded) != _family(model)
    )


def is_light(model: str | None) -> bool:
    """A small model (the embedder, spaCy): it runs beside the big ones, and is never "the loaded model" the lane
    groups its pages by. (Apple Vision is built in and returns before any lane.)"""
    return model in ("embedder", "spacy")


def _model_need_bytes(model: str | None) -> int | None:
    """What loading this heavy model needs free, from the throttle's one rule: Kraken's (the small working need when its
    models are resident, else the cold 2.5 GB), a served model's own size; None when nobody sizes it."""
    if _family(model) == "kraken":
        from fichero_server.llm import kraken_runtime

        sized = getattr(
            kraken_runtime, "kraken_need_bytes", None
        )  # resident-aware, when this build has it
        return (
            sized() if sized is not None else kraken_runtime._kraken_memory_need_bytes()
        )
    from fichero_server.execution.throttle import model_need

    return model_need(model).get("need_bytes")


#: At or below this much memory the lane never keeps two heavy models loaded.
SMALL_MAC_BYTES = 16 * 1024**3


def _physical_memory_bytes() -> int | None:
    from fichero_server.llm.kraken_runtime import _physical_memory_bytes as physical

    return physical()


def _fits_beside(model: str | None) -> tuple[bool, str]:
    """Whether `model` loads without freeing the loaded one: this Mac's free memory covers its need. Unknown sizes or
    an unreadable memory say no (the old behaviour: swap). The words are the reason the swap or the keep is logged with."""
    from fichero_server.execution.throttle import memory_available_bytes

    physical = _physical_memory_bytes()
    if physical is not None and physical <= SMALL_MAC_BYTES:
        # One heavy model at a time (owner, via the manager, 2026-10-21). macOS's 'free' counts compressible pages and file cache,
        # so it read adequate while swap was full and a 7B model ran beside Kraken at 0.1 tok/s.
        return (
            False,
            f"this Mac has {physical / 1024**3:.0f} GB or less: one heavy model at a time",
        )
    need, free = _model_need_bytes(model), memory_available_bytes()
    if need is None or free is None:
        return False, f"{model} cannot be sized, so the loaded model is freed"
    gib = 1024**3
    return (
        free >= need,
        f"{model} needs {need / gib:.1f} GiB, {free / gib:.1f} GiB is free",
    )


class _Lane:
    """One lane's threads and what they share: the libraries that may have work for it, and the
    model its last job loaded."""

    def __init__(self, name: str, slots: int) -> None:
        self.name = name
        self.slots = slots
        self.event = threading.Event()
        self.threads: list[threading.Thread] = []
        #: Libraries that may have waiting jobs for this lane; one found with none is forgotten
        #: until woken.
        self.libraries: set[str] = set()
        #: Woken since the current scan began: not forgotten by it (its enqueue may not have
        #: committed when the scan looked).
        self.rewoken: set[str] = set()
        #: Held while a thread picks and claims a job, so two threads never take the same row.
        self.pick = threading.Lock()
        #: The model the last job loaded: the next job prefers it (`activity.lane.group-by-model`).
        self.loaded_model: str | None = None
        #: When the last job for that model finished (monotonic), and when to look again for a
        #: switch that is waiting for the quiet spell.
        self.loaded_used_at = 0.0
        self.look_again_at: float | None = None
        #: Foreground picks in a row, and when a background job last went first by its age
        #: (`activity.foreground.background-never-starved`).
        self.foreground_streak = 0
        self.aged_pick_at = 0.0
        #: A claim found the lane held by memory: the next claim frees the models the engine holds idle BEFORE it takes any lock
        #: (closing a process and a collect under `_heavy_pick` stalled every heavy lane, #6129). None: not asked; else the
        #: families of the jobs that were held, kept (freeing a held job's own model would only load it again). Set and taken
        #: under `free_lock`, so two threads of the lane neither lose an ask nor free twice.
        self.free_idle_for: set[str | None] | None = None
        self.free_lock = threading.Lock()
        #: What each running job is for, by job id (its model, `provider:model`): the network
        #: lane's share per provider counts these.
        self.running: dict[str, str | None] = {}
        #: The running jobs that are calls to the engine's own model server (`CO_RUN_KIND`).
        self.calls: set[str] = set()
        #: When each running job was claimed (monotonic), by job id: the images lane's stuck ones give back their slot.
        self.started: dict[str, float] = {}
        #: The model lane: when each running job last showed progress (`_heard_from`), and the jobs that are model calls
        #: waiting on their answer (`lane_slot`), which are slow, never stuck (#6213, #5938).
        self.heard: dict[str, float] = {}
        self.live_calls: set[str] = set()
        #: Each running job's kind, by job id: only a kind that `says_per_item` is stuck by silence.
        self.kinds: dict[str, str] = {}

    def stuck(self) -> set[str]:
        """The images lane's running jobs claimed more than `STUCK_IMAGE_JOB_SECONDS` ago (a thumbnail takes seconds), and the
        model lane's that have shown no progress for `STUCK_MODEL_JOB_SECONDS` and are no live model call: their threads are
        blocked (a file that never reads, a lock), and they no longer hold a slot against any project (#6213).
        ponytail: a blocked Python thread cannot be killed; the lane runs beside it on a thread of its own, at most `slots`
        extra, and the stuck row stays running (its thread may still finish it). A Kraken page is one call with no words of
        its own: handed to the lane it is a live call (`_live_call`), slow, never stuck."""
        if self.name == "images":
            cutoff = time.monotonic() - STUCK_IMAGE_JOB_SECONDS
            return {
                job_id
                for job_id, at in list(self.started.items())
                if at < cutoff and job_id in self.running
            }
        if self.name != "local-ml":
            return set()
        cutoff = time.monotonic() - STUCK_MODEL_JOB_SECONDS
        return {
            job_id
            for job_id in list(self.running)
            if job_id not in self.live_calls
            and getattr(KINDS.get(self.kinds.get(job_id, "")), "says_per_item", False)
            and self.heard.get(job_id, self.started.get(job_id, cutoff + 1)) < cutoff
        }

    def holding(self) -> dict[str, str | None]:
        """The running jobs that hold a slot of this lane: every one but the stuck."""
        stuck = self.stuck()
        return {
            job_id: model
            for job_id, model in list(self.running.items())
            if job_id not in stuck
        }

    @property
    def threads_wanted(self) -> int:
        if self.name != "local-ml":
            return self.slots + min(len(self.stuck()), self.slots)
        from fichero_server.llm.local_inference import LOCAL_READS_CEILING

        return max(self.slots, LOCAL_READS_CEILING)

    def may_start(
        self,
        kind: str,
        model: str | None,
        is_person: Callable[[], bool] = lambda: False,
    ) -> bool:
        """Whether a job may start now: a free slot, or on the model lane a call to the engine's own
        model server joining the calls to the same model already running, up to its reads at once."""
        running = self.holding()
        gentle = self.name in _GENTLE_LANES and resuming_gently()
        if len(running) < (1 if gentle else self.slots):
            return True
        if gentle:
            return False
        if (
            self.name == "local-ml"
            and (model or "").startswith(KRAKEN_MODEL_PREFIX)
            and not (set(running) & self.calls)
            and set(running.values()) == {model}
        ):
            # A second page of the model already running, for a person's run, when memory holds both
            # (`activity.lane.same-model-pages-together`).
            return len(running) < _kraken_pages_at_once() and is_person()
        if (
            self.name != "local-ml"
            or kind != CO_RUN_KIND
            or not (model or "").startswith("omlx:")
        ):
            return False
        if set(running) - self.calls or set(running.values()) != {model}:
            return False
        from fichero_server.llm.local_inference import reads_at_once_for_model

        return len(running) < (reads_at_once_for_model(model) or 1)


class _Scheduler:
    #: How long a thread sleeps with nothing to do before looking again (a missed wake costs at
    #: most this).
    IDLE_SECONDS = 30.0
    KRAKEN_POLL_SECONDS = 0.2

    def __init__(self) -> None:
        self._lock = threading.Lock()
        #: Held while a heavy lane picks, so the model lane and the images lane never both start a job
        #: while memory is busy (`activity.throttle.one-heavy-when-memory-tight`).
        self._heavy_pick = threading.Lock()
        self.lanes = {name: _Lane(name, slots) for name, slots in LANES.items()}
        self._kinds_loaded = False
        #: Work handed in by waiting callers, by job id: (the work, the caller's future).
        self._attached: dict[str, tuple[Callable[[], Any], Future]] = {}
        self._stopping: set[str] = (
            set()
        )  # running pages a person stopped: their result is dropped
        self._yielding_since: dict[
            str, float
        ] = {}  # heavy lane -> when it began stepping aside for a person's page
        #: Futures waiting on stored jobs, by job id (`enqueue_many`).
        self._watchers: dict[str, list[Future]] = {}
        _SCHEDULERS.add(self)

    @property
    def loaded_model(self) -> str | None:
        return self.lanes["local-ml"].loaded_model

    def attach(
        self,
        job_id: str,
        fn: Callable[[], Any],
        future: Future,
        lane: str = "local-ml",
        run_id: str | None = None,
    ) -> None:
        with self._lock:
            self._attached[job_id] = (fn, future, lane, run_id)

    def watch(self, job_id: str) -> Future:
        future: Future = Future()
        with self._lock:
            self._watchers.setdefault(job_id, []).append(future)
        return future

    def withdraw(
        self, db: "Database", future: Future, reason: str = "Stopped by you"
    ) -> bool:
        """Cancel handed-in work that has not started. False when it already runs."""
        if not future.cancel():
            return False
        job_id = future.job_id  # type: ignore[attr-defined]
        with self._lock:
            self._attached.pop(job_id, None)
        try:
            db.execute(
                "UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = ? "
                "WHERE id = ? AND state = 'waiting'",
                [reason, utc_now(), job_id],
            )
        except Exception:  # noqa: BLE001 -- its project closed (#5608): the row is settled when it opens (`resume`)
            if _still_open(db):
                raise
        return True

    def someone_is_waiting(self, lane: str = "local-ml") -> bool:
        """Whether work a person is waiting for has been handed to this lane (a long job steps aside)."""
        with self._lock:
            return any(entry[2] == lane for entry in self._attached.values())

    def _fail_attached(self, exc: BaseException) -> None:
        """Every handed-in work still waiting hears `exc`, but a page of a run its project's close stopped
        (#5608): its run stops it as a Stop does (`_wait_for_lane`), so the run does not count it as a page
        that failed."""
        from fichero_server.workflows.run_account import closed_mid_run

        with self._lock:
            waiting = {
                job: entry
                for job, entry in self._attached.items()
                if not (entry[3] and closed_mid_run(entry[3]))
            }
            for job in waiting:
                del self._attached[job]
        for _fn, future, _lane, _run in waiting.values():
            if not future.done():
                future.set_exception(exc)

    def wake(self, key: str | None) -> None:
        with self._lock:
            for lane in self.lanes.values():
                if key is not None:
                    lane.libraries.add(key)
                    lane.rewoken.add(key)
                lane.threads = [t for t in lane.threads if t.is_alive()]
                # A lane with no library to look at has no thread (#5503): one would only poll.
                while lane.libraries and len(lane.threads) < lane.threads_wanted:
                    # The local-ML lane's one thread keeps the name tests and logs know it by.
                    name = (
                        "fichero-jobs"
                        if lane.name == "local-ml"
                        else f"fichero-jobs-{lane.name}"
                    )
                    thread = threading.Thread(
                        target=self._loop, args=(lane,), name=name, daemon=True
                    )
                    lane.threads.append(thread)
                    thread.start()
        for lane in self.lanes.values():
            lane.event.set()

    def _loop(self, lane: _Lane) -> None:
        with self._lock:
            if not self._kinds_loaded:
                # A module registers its kinds on import, or lazily through this hook.
                load_kinds(again=True)
                self._kinds_loaded = True
        while True:
            timeout = self.IDLE_SECONDS
            if lane.look_again_at is not None:
                timeout = min(timeout, max(0.0, lane.look_again_at - time.monotonic()))
            lane.event.wait(timeout)
            # Retire before clearing: the lane's threads share one event, and a thread that cleared
            # it after a stop would leave its siblings asleep with nothing left to look at (#5503).
            if self._retire(lane):
                return
            lane.event.clear()
            images = self.lanes["images"]
            if images.libraries and len(images.threads) < images.threads_wanted:
                self.wake(
                    None
                )  # its threads are stuck: no other wake may come to start the one beside them (#6213)
            # An error in a scan ends this thread (logged by threading's excepthook); the next
            # wake (an enqueue, a library open, a pause change) starts a new one. A caller waiting
            # on handed-in work hears the error rather than waiting forever.
            try:
                while (picked := self._claim(lane)) is not None:
                    try:
                        self._run(lane, *picked)
                    finally:
                        lane.running.pop(picked[2][0], None)
                        lane.started.pop(picked[2][0], None)
                        lane.heard.pop(picked[2][0], None)
                        lane.kinds.pop(picked[2][0], None)
                        lane.live_calls.discard(picked[2][0])
                        lane.calls.discard(picked[2][0])
                        if (
                            lane.name in HEAVY_LANES
                        ):  # a heavy job held for this one may go now
                            for name in HEAVY_LANES:
                                if name != lane.name:
                                    self.lanes[name].event.set()
            except Exception as exc:
                if lane.name == "local-ml":
                    self._fail_attached(exc)
                # This thread ends; the jobs still waiting must not sit until the next enqueue (Fable review #21).
                threading.Timer(0.5, self.wake, args=(None,)).start()
                raise
            if self._retire(lane):
                return

    def _retire(self, lane: _Lane) -> bool:
        """Whether this thread ends: its lane has no library left to look at (each was closed, or
        found with nothing waiting). Decided under the lock `wake` adds a library under, so a wake
        either finds this thread still counted or starts a new one (#5503)."""
        with self._lock:
            if lane.libraries:
                return False
            current = threading.current_thread()
            lane.threads = [t for t in lane.threads if t is not current]
        lane.event.set()  # its siblings, asleep with nothing left either, end too
        return True

    def stop(self, key: str | None, deadline: float) -> list[threading.Thread]:
        """Forget a closed library (every library when `key` is None, the engine shutting down)
        and end the threads of each lane left with none, waiting for them until `deadline`
        (monotonic). A thread in the middle of a job finishes it first; those still running at the
        deadline are returned. Work handed in and still waiting is failed on shutdown: no library
        is left to run it in."""
        with self._lock:
            for lane in self.lanes.values():
                if key is None:
                    lane.libraries.clear()
                    lane.rewoken.clear()
                else:
                    lane.libraries.discard(key)
                    lane.rewoken.discard(key)
            ending = [
                t
                for lane in self.lanes.values()
                if not lane.libraries
                for t in lane.threads
            ]
        if key is None:
            self._fail_attached(
                RuntimeError("The engine closed every project before this work ran")
            )
        for lane in self.lanes.values():
            lane.event.set()
        current = threading.current_thread()
        for thread in ending:
            if thread is not current:
                thread.join(max(0.0, deadline - time.monotonic()))
        return [t for t in ending if t.is_alive()]

    def mark_stopping(self, db: "Database", job_id: str) -> None:
        """A person stopped this running page: say so on its row, and drop its result when it returns."""
        with self._lock:
            self._stopping.add(job_id)
        db.execute(
            "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'running'",
            [STOPPING_PAGE, job_id],
        )

    def is_stopping(self, job_id: str) -> bool:
        with self._lock:
            return job_id in self._stopping

    def running_ids(self) -> list[str]:
        """The jobs this engine's lane threads are running now, on every lane."""
        return [job_id for lane in self.lanes.values() for job_id in list(lane.running)]

    def heavy_running(self, besides: str | None = None) -> str | None:
        """A job running on a heavy lane now (its id), other than `besides`, or None."""
        for name in HEAVY_LANES:
            for job_id in self.lanes[
                name
            ].holding():  # a stuck job holds nothing (#6213)
                if job_id != besides:
                    return job_id
        return None

    @staticmethod
    def _ask_to_free_idle(
        lane: _Lane, reason: str | None, model: str | None = None
    ) -> None:
        """A memory hold asks the next claim to free the idle models, keeping the held job's own family."""
        if memory_holds(reason):
            with lane.free_lock:
                lane.free_idle_for = {*(lane.free_idle_for or ()), _family(model)}

    def _free_idle_when_asked(self, lane: _Lane) -> None:
        """If the last claim for this lane was held by memory, let go of the models the engine holds idle now, with no lock held
        (the lane's loaded family stays: its next page is the one this claim may be about to start)."""
        with lane.free_lock:
            keep, lane.free_idle_for = (
                lane.free_idle_for,
                None,
            )  # the check and the clear are one step
        if keep is None:
            return
        freed = release_idle_models(besides={*keep, _family(lane.loaded_model)})
        if freed:
            logger.info("model-lane: released %s, memory was tight", ", ".join(freed))
            lane.look_again_at = (
                time.monotonic()
            )  # look again at once: memory may be free now

    def _claim(self, lane: _Lane) -> tuple[str, Any, tuple, Any] | None:
        """Pick the next job for this lane and mark it running, as one step among its threads. A heavy
        lane picks under `_heavy_pick` and, while memory is busy, starts nothing while any heavy job runs
        (`activity.throttle.one-heavy-when-memory-tight`, #5622): whatever started it, in any project."""
        self._free_idle_when_asked(lane)
        if lane.name not in HEAVY_LANES:
            return self._claim_one(lane)
        from fichero_server.execution.throttle import memory_is_busy

        # The flags a claim reads come from the app database on their first read only: warm them HERE, never while
        # `_heavy_pick` is held (a stuck app-DB call under it stalled every heavy lane, owner 18:11).
        is_paused(), is_started()
        # The battery reading runs `pmset` (up to 5 s, every 10 s): take it HERE, so the pick under the lock reads a fresh cache
        # (Fable review #11: thumbnails waited on `_heavy_pick` for the whole subprocess).
        from fichero_server.execution.throttle import battery_or_low_power

        battery_or_low_power()
        with self._heavy_pick:
            if memory_is_busy() and self.heavy_running() is not None:
                lane.look_again_at = time.monotonic() + THROTTLE_LOOK_AGAIN_SECONDS
                return None
            if memory_is_busy() and self._yields_to_a_person(lane):
                lane.look_again_at = time.monotonic() + PERSON_HEAVY_LOOK_AGAIN_SECONDS
                return None
            return self._claim_one(lane)

    def _yields_to_a_person(self, lane: _Lane) -> bool:
        """Whether this heavy lane's background work lets a PERSON'S page on another heavy lane have the next slot
        (`activity.throttle.person-heavy-first`; review 308): only a page whose run a person started, that can start now
        (the throttle does not hold it), and for at most `PERSON_HEAVY_YIELD_SECONDS` in a row, so a page that cannot
        start never holds this lane for good. A background run's handed-in page never makes it yield."""
        if self.someone_is_waiting(lane.name):
            return False  # this lane has a person's page of its own: it goes on
        waiting = self._person_page_waiting(lane.name)
        now = time.monotonic()
        if not waiting:
            self._yielding_since.pop(lane.name, None)
            return False
        since = self._yielding_since.setdefault(lane.name, now)
        return now - since < PERSON_HEAVY_YIELD_SECONDS

    def _person_page_waiting(self, besides: str) -> bool:
        """A waiting page handed in on another heavy lane whose run a person started, and that the throttle lets go."""
        from fichero_server.db.manager import db_manager
        from fichero_server.execution.throttle import decide

        with self._lock:
            handed = {
                job_id: entry
                for job_id, entry in self._attached.items()
                if entry[2] in HEAVY_LANES and entry[2] != besides
            }
            keys = [
                key
                for name in HEAVY_LANES
                if name != besides
                for key in self.lanes[name].libraries
            ]
        if not handed:
            return False
        for key in set(keys):
            db = db_manager.open_database(key)
            if db is None:
                continue
            marks = ", ".join("?" for _ in handed)
            for job_id, model in db.execute_fetchall(
                f"SELECT id, model FROM jobs WHERE state = 'waiting' AND id IN ({marks})",
                list(handed),
            ):
                # The RUN's starter decides (`person_waits_on`), never the page's own row ('workflow' for every page).
                if (
                    person_waits_on(db, job_id)
                    and decide(True, model=model).action != "hold"
                ):
                    return True
        return False

    def _claim_one(self, lane: _Lane) -> tuple[str, Any, tuple, Any] | None:
        with lane.pick:
            # Heavy local work waits while the Mac needs itself (`activity.throttle.power-heat-
            # memory`). Background jobs wait on all four signals, so while any holds, only work a
            # person is waiting for is looked at; each held row says why, and the lane looks again.
            held = None
            if lane.name in THROTTLED_LANES:
                from fichero_server.execution.throttle import why_wait

                held = why_wait(person_waiting=False)
                self._ask_to_free_idle(lane, held)
                if held:
                    self._say_why_background_waits(lane, held)
                    lane_look_again = time.monotonic() + THROTTLE_LOOK_AGAIN_SECONDS
            rescans = 0
            while True:
                before = (
                    lane.loaded_model,
                    frozenset(lane.running),
                    _kraken_pages_in_flight(),
                )
                picked = self._next(lane, background=held is None)
                if picked is None:
                    break
                if (
                    lane.loaded_model,
                    frozenset(lane.running),
                    _kraken_pages_in_flight(),
                ) != before:
                    rescans += 1
                    if (
                        rescans > MAX_RESCANS
                    ):  # a lane that keeps moving: look again in a moment, never spin (## 608)
                        lane.look_again_at = (
                            time.monotonic() + THROTTLE_LOOK_AGAIN_SECONDS
                        )
                        return None
                    # The lane moved while this scan ran (a job finished and its model became the loaded one): the choice was
                    # made for a lane that no longer exists, so it is made again (#5920, `activity.lane.one-model-at-a-time`).
                    continue
                key, db, row = picked
                if not lane.may_start(
                    row[1], row[3], lambda: person_waits_on(db, row[0])
                ):
                    return None  # the lane is full: its running job's thread picks this when it ends
                if lane.name in THROTTLED_LANES:
                    # memory and heat hold even these; memory by this job's own model's need (#5654)
                    reason = why_wait(
                        person_waiting=True,
                        model=row[3],
                        loaded=row[3] == lane.loaded_model,
                    )
                    if reason:
                        self._ask_to_free_idle(lane, reason, row[3])
                        db.execute(
                            "UPDATE jobs SET reason = ? WHERE id = ? AND state = 'waiting'",
                            [reason, row[0]],
                        )
                        lane.look_again_at = (
                            time.monotonic() + THROTTLE_LOOK_AGAIN_SECONDS
                        )
                        return None
                with self._lock:
                    handed_in = self._attached.pop(row[0], None)
                if handed_in is None and _is_attached(row[1]):
                    continue  # withdrawn between the scan and now (Stop, Pause, a caller gone)
                stopped = (
                    _run_stopped(handed_in[3], db) if handed_in is not None else None
                )
                if (
                    stopped
                ):  # its run was stopped or paused while it waited: nobody wants it now
                    handed_in[1].cancel()
                    db.execute(
                        "UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = ? WHERE id = ?",
                        [stopped, utc_now(), row[0]],
                    )
                    continue
                if handed_in is not None and _in_the_trash(
                    db, row[2]
                ):  # trashed while it waited: never read (#6232)
                    handed_in[1].cancel()
                    db.execute(
                        "UPDATE jobs SET state = 'cancelled', reason = ?, finished_at = ? WHERE id = ?",
                        [TRASHED_PAGE, utc_now(), row[0]],
                    )
                    continue
                if (
                    handed_in is not None
                    and not handed_in[1].set_running_or_notify_cancel()
                ):
                    db.execute(
                        "UPDATE jobs SET state = 'cancelled', reason = 'Stopped before it started', "
                        "finished_at = ? WHERE id = ?",
                        [utc_now(), row[0]],
                    )
                    continue
                db.execute(
                    "UPDATE jobs SET state = 'running', started_at = ?, attempts = attempts + 1, "
                    f"reason = ?{_clear_waiting_on(db)} WHERE id = ? AND state = 'waiting'",
                    [
                        utc_now(),
                        "Running although background work is paused"
                        if handed_in is not None and is_paused()
                        else None,
                        row[0],
                    ],
                )
                lane.running[row[0]] = row[3]
                lane.started[row[0]] = time.monotonic()
                lane.kinds[row[0]] = row[1]
                if row[1] == CO_RUN_KIND:
                    lane.calls.add(row[0])
                return key, db, row, handed_in
            if held:
                lane.look_again_at = lane_look_again
            return None

    def _say_why_background_waits(self, lane: _Lane, reason: str) -> None:
        from fichero_server.db.manager import db_manager

        stored = [
            name
            for name, kind in KINDS.items()
            if kind.run is not None and kind.lane == lane.name
        ]
        with self._lock:
            keys = list(lane.libraries)
        # Said once per change, not once per scan (every 5 s while held, one write per open project): the list recomputes
        # the reason itself (`waiting_reason`); this write is for the tree. Again after `SAY_WHY_AGAIN_SECONDS`, for rows
        # that joined the queue since.
        said = (reason, tuple(sorted(keys)))
        now = time.monotonic()
        last = getattr(lane, "_said_held", None)
        if (
            last is not None
            and last[0] == said
            and now - last[1] < SAY_WHY_AGAIN_SECONDS
        ):
            return
        lane._said_held = (said, now)  # type: ignore[attr-defined]
        for key in keys:
            db = db_manager.open_database(key)
            if db is not None and stored:
                db.execute(
                    f"UPDATE jobs SET reason = ? WHERE state = 'waiting' AND kind IN "
                    f"({', '.join('?' for _ in stored)}) AND reason IS DISTINCT FROM ? "
                    f"AND NOT {_PERSON_WAITS_SQL}",
                    [reason, *stored, reason],
                )

    def _next(
        self, lane: _Lane, *, background: bool = True
    ) -> tuple[str, Any, tuple] | None:
        from fichero_server.db.manager import db_manager

        # A look-again time is this scan's to set: one left from an earlier scan would make an idle
        # lane wake at once, every time, while paused (#5503).
        lane.look_again_at = None
        # Stored kinds run unless paused or held by the throttle; handed-in work runs whenever its
        # caller is waiting, and so does a stored job a person waits on (watched) while the throttle
        # holds only background work (`activity.throttle.hand-started-waits-for-memory-and-heat`).
        # Only a scan that looked at every kind may forget an idle library.
        paused = is_paused()
        full_scan = background and not paused
        stored = (
            []
            if paused
            else [
                name
                for name, kind in KINDS.items()
                if kind.run is not None and kind.lane == lane.name
            ]
        )
        with self._lock:
            keys = list(lane.libraries)
            lane.rewoken.clear()
            attached = [
                job_id
                for job_id, entry in self._attached.items()
                if entry[2] == lane.name
            ]
        # A closed library is forgotten by every scan, paused or not: opening it again resumes its
        # jobs. Kept, it would hold its lane's threads polling for good (#5503).
        closed = {key for key in keys if db_manager.open_database(key) is None}
        if closed:
            with self._lock:
                lane.libraries.difference_update(closed - lane.rewoken)
            keys = [key for key in keys if key not in closed]
        # A library whose open has not held what the quit left is not looked at: a row a dead engine left waiting
        # would start by itself (`activity.launch.nothing-starts-one-alert`; `begin_open`).
        keys = [key for key in keys if not getattr(db_manager.open_database(key), "_lane_waits_for_open", False)]
        if not stored and not attached:
            if full_scan:  # no stored kind runs on this lane and no one waits on it: nothing to find
                with self._lock:
                    lane.libraries.difference_update(set(keys) - lane.rewoken)
            return None
        watched_only = "" if full_scan else f" AND {_PERSON_WAITS_SQL}"
        where = " OR ".join(
            filter(
                None,
                [
                    f"(kind IN ({', '.join('?' for _ in stored)}){watched_only})"
                    if stored
                    else "",
                    f"id IN ({', '.join('?' for _ in attached)})" if attached else "",
                ],
            )
        )
        where, params = f"({where})", [*stored, *attached]
        held_back = False
        # Thumbnails first (`activity.lane.thumbnails-first`, #5585): heavy local work waits for the
        # `first` jobs queued at or before it. Not while paused: those would never run.
        first_kinds = (
            [name for name, kind in KINDS.items() if kind.first]
            if lane.name in THROTTLED_LANES
            else []
        )
        first_clause = ""
        if first_kinds and not is_paused():
            marks = ", ".join("?" for _ in first_kinds)
            first_clause = (
                f"EXISTS (SELECT 1 FROM jobs AS f WHERE f.kind IN ({marks}) "
                f"AND f.state IN ('waiting', 'running') AND f.created_at <= jobs.created_at)"
            )
            waiting_on_first = (f"{where} AND {first_clause}", [*params, *first_kinds])
            where += f" AND NOT {first_clause}"
            params += first_kinds
        # Embedding and name-reading work on the TEXT, so they come after the reading (owner, 2026-10-19 16:27): a
        # background text job waits while any reading page of the library is queued or running, whatever was queued
        # first. A person's own (a correction's re-embed) never waits behind background reading.
        text_kinds = (
            [
                name
                for name, kind in KINDS.items()
                if kind.run is not None
                and kind.lane == "embed"
                and is_light(kind.model)
            ]
            if lane.name == "embed"
            else []
        )
        text_held_sql = ""
        text_params: list[Any] = []
        if text_kinds:
            # A run's Kraken pages in flight hold every background embed too (`recipes-run.memory.one-heavy-model-in-sequence`);
            # ponytail: the page gate does not name its library, so on a Mac with more than 16 GB other projects' embeds wait as well.
            kinds_in = f"kind IN ({', '.join('?' for _ in text_kinds)}) AND {_PERSON_RANK_SQL} = 0"
            if _kraken_pages_in_flight():
                text_held_sql, text_params = f"({kinds_in})", [*text_kinds]
            else:
                text_held_sql = (
                    f"({kinds_in} AND EXISTS (SELECT 1 FROM jobs AS r WHERE "
                    f"(r.kind IN ({', '.join('?' for _ in READING_KINDS)}) OR COALESCE(r.model, '') LIKE ?) "
                    f"AND r.state IN ('waiting', 'running')))"
                )
                text_params = [*text_kinds, *READING_KINDS, f"{KRAKEN_MODEL_PREFIX}%"]
            where += f" AND NOT {text_held_sql}"
            params += text_params
        # One provider's calls never take the whole network lane while another provider's call is
        # waiting (`activity.run.lane-cap-per-mac`, the cap per provider): a provider stuck on a rate
        # limit leaves a slot for the others. Work-conserving: with no other provider's call waiting,
        # it takes the last slot too, so a Mac using one provider keeps the whole lane.
        share_clause, share_params = "", []
        if lane.name == "network":
            share = max(1, lane.slots - 1)
            counts: dict[str, int] = {}
            for model in list(lane.running.values()):
                provider = (model or "").split(":", 1)[0]
                counts[provider] = counts.get(provider, 0) + 1
            full = [
                provider for provider, n in counts.items() if provider and n >= share
            ]
            # A library whose waiting rows are only held back by a share is not idle: it is looked
            # at again when one of those running calls ends (the lane's thread loops at once).
            held_back = bool(full)
            if full:
                share_clause = (
                    " AND NOT ("
                    + " OR ".join("COALESCE(model, '') LIKE ?" for _ in full)
                    + ")"
                )
                share_params = [f"{provider}:%" for provider in full]
        # One model at a time (owner ruling, 2026-10-19; #5846's affinity for every model): the lane's next background job is
        # the oldest for the model already loaded, and it switches to another heavy model only when the loaded one has
        # nothing queued (a short grace after its last page covers a run's next page, handed in a moment later). Work a
        # person started or watches goes first, at a page boundary, and its own model then becomes the loaded one, so
        # its queued pages follow it.
        quiet_from = lane.loaded_used_at + SWITCH_AFTER_QUIET_SECONDS
        others = [f for f in _RELEASE if f != _family(lane.loaded_model)]
        loaded_work = (
            _family(lane.loaded_model) in _RELEASE
            and time.monotonic() < lane.loaded_used_at + LOADED_WORK_HOLD_SECONDS
            and _loaded_work_queued(keys, lane)
        )
        if loaded_work:
            quiet_from = max(quiet_from, time.monotonic() + THROTTLE_LOOK_AGAIN_SECONDS)
        if (
            _family(lane.loaded_model) in _RELEASE
            and (time.monotonic() < quiet_from or loaded_work)
            and others
        ):
            held_parts, held_params = [], []
            for f in others:
                prefixes = (
                    [KRAKEN_MODEL_PREFIX]
                    if f == "kraken"
                    else [f"{p}:" for p in sorted(LOCAL_MODEL_SERVERS)]
                    if f == "local-model"
                    else []
                )
                if prefixes:
                    held_parts += ["COALESCE(model, '') LIKE ?"] * len(prefixes)
                    held_params += [p + "%" for p in prefixes]
                else:
                    held_parts.append("COALESCE(model, '') = ?")
                    held_params.append(f)
            held = " OR ".join(held_parts)
            person_first = f"{_PERSON_RANK_SQL} > 0"  # a person's job is never held for the loaded model's batch
            # A page a run handed in is held like a stored job: exempting it let two background runs on different heavy models swap
            # per page (`activity.run.stage-by-stage-no-model-juggling`, #5939). A person's page still goes first (person_first).
            where += f" AND ({person_first} OR NOT ({held}))"
            params += held_params
            lane.look_again_at = quiet_from  # look again when the spell ends
            # Held jobs are waiting, not absent: the library stays on the lane so its thread is still
            # there to look again when the spell ends (else it retired, and the held job sat unrun).
            held_back = True
        # Work a person is waiting for goes first (`activity.throttle.watched-first`): a long
        # background job that stepped aside for it must not take the lane straight back.
        attached_first = (
            f"(id IN ({', '.join('?' for _ in attached)})) DESC, " if attached else ""
        )
        candidates = []
        idle = []
        for key in keys:
            db = db_manager.open_database(key)
            if db is None:  # closed since the look above
                idle.append(key)
                continue
            now = utc_now()
            expire_foreground(db)  # a client gone quiet for 90 s: its page in view goes back to 0 (#6442)
            # A row blocked on something (`blocked_by`, #6593) is never picked, never re-deferred, never held or re-worded here.
            unblocked = " AND blocked_by IS NULL" if _has_column(db, "blocked_by") else ""
            # The page in view first (#6442), but never starving the rest: after three foreground picks, or once a
            # background job has waited five minutes behind them, this pick takes the oldest job that is not foreground.
            fg_sql, fg_only = "0", ""
            if _has_column(db, "foreground_rank"):
                fg_sql = "COALESCE(foreground_rank, 0)"
                if lane.foreground_streak and (
                    lane.foreground_streak >= FOREGROUND_PICKS_BEFORE_ONE_OTHER
                    or _aged_behind_foreground(db, lane, where, params, now)
                ):
                    fg_sql, fg_only = "0", " AND COALESCE(foreground_rank, 0) = 0"

            def first(clause: str, extra: list[Any]) -> tuple | None:
                return db.execute_fetchone(
                    f"SELECT id, kind, subject, model, created_at, {_PERSON_WAITS_SQL}, {_PERSON_RANK_SQL}, {fg_sql} FROM jobs "
                    f"WHERE state = 'waiting' AND (run_after IS NULL OR run_after <= ?) AND {where}{clause}{unblocked}{fg_only} "
                    # Never "ORDER BY 0": a bare integer there is a column's position, not a value.
                    f"ORDER BY {attached_first}{fg_sql + ' DESC, ' if fg_sql != '0' else ''}"
                    f"{_PERSON_RANK_SQL} DESC, (model IS NOT DISTINCT FROM ?) DESC, "
                    f"{_model_rank_sql()}, created_at, rowid LIMIT 1",
                    [now, *params, *extra, *attached, lane.loaded_model],
                ) or (db.execute_fetchone(
                    f"SELECT id, kind, subject, model, created_at, {_PERSON_WAITS_SQL}, {_PERSON_RANK_SQL}, 0 FROM jobs "
                    f"WHERE state = 'waiting' AND (run_after IS NULL OR run_after <= ?) AND {where}{clause}{unblocked} "
                    f"ORDER BY {attached_first}{_PERSON_RANK_SQL} DESC, (model IS NOT DISTINCT FROM ?) DESC, "
                    f"{_model_rank_sql()}, created_at, rowid LIMIT 1",
                    [now, *params, *extra, *attached, lane.loaded_model],
                ) if fg_only else None)

            # Asked BEFORE the pick, never after (#5585): a thumbnail finishing between the two would
            # otherwise leave the work it held neither picked (still held at the pick) nor held (done
            # at this look), and the library forgotten as idle with that work waiting until the next
            # wake. Asked first, a thumbnail done since lets the pick below take the work.
            if first_clause:
                requeue_orphaned_first(
                    db
                )  # a running row no thread runs would hold the gate for good (#6203)
            held_by_first = (
                bool(first_clause)
                and db.execute_fetchone(
                    f"SELECT 1 FROM jobs WHERE state = 'waiting' AND {waiting_on_first[0]}{unblocked} LIMIT 1",
                    waiting_on_first[1],
                )
                is not None
            )
            if (
                held_by_first
            ):  # each held row says why, and the lane looks again soon (not idle)
                since = db.execute_fetchone(
                    f"SELECT MIN(created_at) FROM jobs WHERE state = 'waiting' AND {waiting_on_first[0]}{unblocked}",
                    waiting_on_first[1],
                )[0]
                said_first = first_reason(db, first_kinds, since)
                db.execute(
                    f"UPDATE jobs SET reason = ? WHERE state = 'waiting' AND {waiting_on_first[0]}{unblocked} "
                    f"AND reason IS DISTINCT FROM ?",
                    [said_first, *waiting_on_first[1], said_first],
                )
                due = time.monotonic() + FIRST_LOOK_AGAIN_SECONDS
                lane.look_again_at = min(lane.look_again_at or due, due)
            if text_held_sql and db.execute_fetchone(
                f"SELECT 1 FROM jobs WHERE state = 'waiting' AND {text_held_sql}{unblocked} LIMIT 1",
                text_params,
            ):
                db.execute(
                    f"UPDATE jobs SET reason = ? WHERE state = 'waiting' AND {text_held_sql}{unblocked} "
                    f"AND reason IS DISTINCT FROM ?",
                    [READING_FIRST_REASON, *text_params, READING_FIRST_REASON],
                )
                due = time.monotonic() + FIRST_LOOK_AGAIN_SECONDS
                lane.look_again_at = min(lane.look_again_at or due, due)
                held_back = True  # waiting, not absent: the library stays on the lane
            row = first(share_clause, share_params) if share_clause else None
            # Only a provider at its share is waiting here: it may take the spare slot, after any
            # other library's call that is within its share.
            spare = False
            if row is None:
                row = first("", [])
                spare = bool(share_clause) and row is not None
            later = db.execute_fetchone(
                f"SELECT min(run_after) FROM jobs WHERE state = 'waiting' AND run_after > ? AND {where}{unblocked}",
                [now, *params],
            )[0]
            if (
                later is not None
            ):  # a job waiting out its quiet period: look again when it ends
                from fichero_server.core.timeutil import ensure_utc

                due = time.monotonic() + max(
                    0.0, (ensure_utc(later) - ensure_utc(now)).total_seconds()
                )
                lane.look_again_at = min(lane.look_again_at or due, due)
            if row:
                candidates.append((key, db, row, spare))
            elif later is None and not held_back and not held_by_first:
                idle.append(key)
        if full_scan:
            with self._lock:
                lane.libraries.difference_update(set(idle) - lane.rewoken)
        if not candidates:
            return None
        # Across libraries the same rule: within its share first, then waited-for work (handed in, then a
        # person's own), then the loaded model, then the model order (Kraken, MLX, spaCy, embed), then the oldest.
        candidates.sort(
            key=lambda c: (
                c[3],
                c[2][0] not in attached,
                -c[2][7],  # the page in view (#6442)
                -c[2][6],
                c[2][3] != lane.loaded_model,
                _model_rank(c[2][3]),
                c[2][4],
            )
        )
        chosen = candidates[0]
        # The streak the one-in-four counts: a foreground pick adds one, any other ends it (#6442).
        if chosen[2][7]:
            lane.foreground_streak += 1
        else:
            if lane.foreground_streak:
                lane.aged_pick_at = time.monotonic()
            lane.foreground_streak = 0
        return chosen[:3]

    def _work(
        self, db: "Database", job_id: str, kind: "Kind", subject: str, handed_in: Any
    ) -> Any:
        """Run one job's work. Memory too short to load its model is never a failure (#5524): a
        stored job goes back to waiting with the reason (`JobDeferred`; the throttle's same memory
        check holds it until it fits, and it resumes from its own checkpoint), and handed-in work,
        whose caller waits on this thread, waits here and tries again, unless its run is stopped."""
        from fichero_server.execution.throttle import MEMORY_HOLD_PATIENCE_SECONDS, MemoryShortError

        held_since: float | None = None
        while True:
            try:
                if handed_in is None:
                    return kind.run(db, subject)
                with _live_call():  # handed-in work is one model call (a Kraken page): slow, never stuck (#6213)
                    return handed_in[0]()
            except MemoryShortError as exc:
                if handed_in is None:
                    raise JobDeferred(str(exc)) from exc
                held_since = held_since or time.monotonic()
                if handed_in[3] and time.monotonic() - held_since >= MEMORY_HOLD_PATIENCE_SECONDS:
                    from fichero_server.llm.retry import pause_the_run_for_memory

                    pause_the_run_for_memory(handed_in[3], str(exc))  # held past its patience: the run pauses, never dies (#6075)
                stopped = _run_stopped(handed_in[3], db)
                if stopped:
                    raise JobCancelled(stopped) from exc
                wait_on(db, job_id, str(exc))
                self._wait_until_memory_fits(db, job_id)
                wait_over(db, job_id)

    #: How often a page held for memory asks again, inside the `THROTTLE_LOOK_AGAIN_SECONDS` it may wait.
    MEMORY_POLL_SECONDS = 0.25

    def _wait_until_memory_fits(self, db: "Database", job_id: str) -> None:
        """A page held for memory goes on the moment the throttle's one decision (`decide`, which sizes a resident
        model by its small working need) lets it, not after a fixed 5 s: it asked once and the answer was already
        "go" for a resident model, or memory freed a moment later. Gives up after the look-again time and lets the
        page try again, as before."""
        from fichero_server.execution.throttle import decide

        found = db.execute_fetchone("SELECT model FROM jobs WHERE id = ?", [job_id])
        model = found[0] if found else None
        loaded = model is not None and model == self.lanes["local-ml"].loaded_model
        deadline = time.monotonic() + THROTTLE_LOOK_AGAIN_SECONDS
        while decide(True, model=model, loaded=loaded).action == "hold":
            if time.monotonic() >= deadline:
                return
            time.sleep(self.MEMORY_POLL_SECONDS)

    def _run(
        self, lane: _Lane, key: str, db: "Database", row: tuple, handed_in: Any
    ) -> None:
        from fichero_server.db.manager import db_manager
        from fichero_server.execution.cancellation import WorkflowPaused

        job_id, kind_name, subject, model, *_ = row
        kind = KINDS[kind_name]
        held: str | None = (
            None  # why this job did not start: the lane could not release the loaded model
        )
        if lane.name == "local-ml":
            queued = sum(
                1
                for other, m in list(lane.running.items())
                if other != job_id and (m or "").startswith(KRAKEN_MODEL_PREFIX)
            )
            if _kraken_busy(
                queued
            ):  # a Kraken page outside the queue: no second heavy model beside it
                wait_on(db, job_id, "Waiting for Kraken (another page is using it)")
                while _kraken_busy(queued):
                    time.sleep(self.KRAKEN_POLL_SECONDS)
                wait_over(db, job_id)
            if _heavy_switch(lane.loaded_model, model):
                fits, why = _fits_beside(model)
                if fits:
                    logger.info(
                        "model-lane: keep %s loaded beside %s (%s)",
                        _family(lane.loaded_model),
                        _family(model),
                        why,
                    )
                else:
                    # The reason FIRST, then the release: it takes the family's own lock, which a model call in flight may
                    # hold, and the row must not sit silent behind it (Fable review #19).
                    wait_on(
                        db,
                        job_id,
                        f"Waiting for {_family(lane.loaded_model)} to let go of its models",
                    )
                    try:
                        release = _RELEASE[_family(lane.loaded_model)]
                        reason = f"memory: {why}; the lane switches to {_family(model)} for job {job_id}"
                        freed = release(reason)
                        if (
                            freed is False
                        ):  # a call still reads from the loaded model: nothing loads beside it, so the job keeps waiting
                            said = (
                                f"Waiting: a call is still using the {_family(lane.loaded_model)} model, and {_family(model)} loads when "
                                "it ends (this Mac holds one heavy model at a time)"
                            )
                            wait_on(db, job_id, said)
                            give_up = time.monotonic() + RELEASE_KEEP_WAITING_SECONDS
                            while freed is False and time.monotonic() < give_up:
                                with self._lock:
                                    if job_id in self._stopping:
                                        break
                                time.sleep(RELEASE_RETRY_SECONDS)
                                freed = release(reason)
                            if (
                                freed is False
                            ):  # still in use: back to waiting with the reason; Kraken has not loaded
                                held = said
                    finally:
                        wait_over(db, job_id)
            if model is not None and not is_light(model) and held is None:
                lane.loaded_model = model
        if (
            os.environ.get("FICHERO_JOB_QOS", "1") != "0"
        ):  # the test suite runs jobs at normal priority
            watched = (
                handed_in is None
                and db.execute_fetchone(
                    "SELECT COALESCE(watched, FALSE) FROM jobs WHERE id = ?", [job_id]
                )[0]
            )
            # A job a person waits on runs at utility QoS whatever its kind's class (`watched-first`).
            set_utility_qos() if watched else kind.qos()
        state, reason, result, error = "done", None, None, None
        blocked_by: str | None = None
        _current.job_id = job_id
        _current.lane = lane.name
        _current.done_note = None
        _current.person = person_waits_on(
            db, job_id
        )  # who started the RUN this page is of, not the page's own row
        # The job's project is the project its model calls belong to (the egress gate, #5368): a worker thread does not
        # carry the caller's context, and a stored job has none.
        from fichero_server.observability.episodes import (
            _episode_library_path,
            set_library,
        )

        library_token = set_library(key)
        try:
            if held is not None:
                with self._lock:
                    stopped_meanwhile = job_id in self._stopping
                if stopped_meanwhile:  # Stop during the release wait ends the page stopped, not deferred (## 847)
                    raise PageStopped(stopped_by(job_id))
                raise JobDeferred(
                    held
                )  # back to waiting with its reason; it asks again soon
            result = self._work(db, job_id, kind, subject, handed_in)
            with self._lock:
                stopping = job_id in self._stopping
            if stopping:  # a person stopped this page while it ran: what it made is dropped, and its run goes on
                result = None
                raise PageStopped(stopped_by(job_id))
            reason = getattr(
                _current, "done_note", None
            )  # a job that finished with something to say (`note_done`)
        except JobCancelled as exc:
            state, reason, error = "cancelled", str(exc) or "Stopped by you", exc
        except WorkflowPaused as exc:  # its run was paused while the page waited (an MLX memory wait): paused, not failed
            state, reason, error = "cancelled", "Paused with its run", exc
        except JobDeferred as exc:
            state, reason, error = "waiting", str(exc), exc
            blocked_by = getattr(exc, "blocked_by", None)  # blocked on something: never picked until it ends
        except JobPaused as exc:  # held for the person: paused, never failed, never back to waiting
            state, reason, error = "paused", str(exc), None
        except JobOutOfReach as exc:
            state, reason, error = "running", str(exc), exc
        except Exception as exc:  # noqa: BLE001 -- recorded on the row, and handed to whoever waits
            logger.warning(
                "job %s (%s on %s) failed: %s",
                job_id,
                kind_name,
                subject,
                exc,
                exc_info=True,
            )
            state, reason, error = "failed", failed_reason(kind_name, exc), exc
            from fichero_server.llm import failure as _failure

            kind = _failure.kind_of(exc)[0]
            paused_for = _PAUSED_NOT_FAILED.get(kind) or (
                _failure.paused_reason(kind, getattr(exc, "provider", None)) if kind in _failure.PAUSES else None)
            if paused_for is not None:  # a cause a person removes, then Continues: paused, never failed (#6596, #6588)
                state, reason = "paused", paused_for
        finally:
            _current.job_id = None
            _current.lane = None
            _current.person = False
            with self._lock:
                self._stopping.discard(job_id)
            _episode_library_path.reset(library_token)
        if model is not None and model == lane.loaded_model:
            lane.loaded_used_at = time.monotonic()
        dropped = _DROPPED_PAGES.pop(
            job_id, None
        )  # on every end, the deferred one too: never left behind
        if dropped is not None and state in (
            "waiting",
            "running",
        ):  # its run stopped: it ends, never back to waiting
            state, reason = "cancelled", dropped[0]
        if state in (
            "waiting",
            "running",
        ):  # deferred or out of reach: not finished, and not failed;
            # it comes back (deferred: soon; out of reach: when the library next opens), and its watchers wait on
            current = db_manager.open_database(
                key
            )  # the project's connection NOW: a reopen made a new one (Fable #8, #14)
            if current is not None:
                _write_unfinished_end(current, job_id, state, reason, blocked_by)
            if state == "waiting" and not blocked_by:
                lane.look_again_at = time.monotonic() + THROTTLE_LOOK_AGAIN_SECONDS
                # Its project has waiting work again: a scan while this job ran saw its row `running`, found
                # nothing waiting there and forgot the project as idle, and the lane would then have nothing
                # to look again at; its thread ended and this job waited for an unrelated wake (#5702).
                with self._lock:
                    lane.libraries.add(key)
            return
        # The row first, then whoever waits: a caller told the outcome must find it on the row.
        if (
            dropped is not None and state == "done"
        ):  # its run stopped and dropped what it read: it did not finish
            state, reason = "cancelled", dropped[0]
        current = db_manager.open_database(key)
        if (
            current is not None
        ):  # the same project, reopened while it ran: the row is written on the connection it has now
            current.execute(
                f"UPDATE jobs SET state = ?, reason = ?, finished_at = ?{_clear_waiting_on(current)} WHERE id = ?",
                [state, reason, None if state == "paused" else utc_now(), job_id],
            )
            if state in ("failed", "paused") and error is not None:
                try:
                    _with_error_detail(current, job_id, error)
                except Exception:  # noqa: BLE001 -- the detail is the extra; the row's end is already written
                    logger.warning("job %s: could not keep its error text", job_id, exc_info=True)
            if state == "done" and kind_name == "download-model":
                unblock_on_download(current, job_id, subject)
        # (closed while it ran: the row stays `running` and resumes when the library opens)
        with self._lock:
            waiting = self._watchers.pop(job_id, [])
        if handed_in is not None:
            waiting.append(handed_in[1])
        for future in waiting:
            if future.done():
                continue
            if error is not None:
                future.set_exception(error)
            else:
                future.set_result(result)


#: Every scheduler with threads: the engine's one, and any a test made in its place, so a closed
#: library is forgotten by all of them.
_SCHEDULERS: "weakref.WeakSet[_Scheduler]" = weakref.WeakSet()

#: How long the engine shutting down waits for its job threads to end.
STOP_TIMEOUT_SECONDS = 2.0

#: How long closing ONE project waits for its running work to let go of the connection (#6596,
#: `activity.engine.close-pauses-running-work`): a page in the middle of its write finishes it first.
CLOSE_WAIT_SECONDS = 15.0

#: A row paused because its project closed under it (never a failure, never the library's path).
PAUSED_PROJECT_CLOSED = "Paused: the project closed"
#: A kept export's row paused because its folder is gone (`activity.kept-export.one-row-per-export`): one row waits for the
#: folder, and the edits meanwhile join it, never a failed row per edit.
PAUSED_EXPORT_FOLDER_GONE = "The export folder is gone"
#: The paused row's words for the two kinds whose words predate the table; every other pausing kind (`failure.PAUSES`, the table's
#: pause-or-fail column) is worded by `failure.paused_reason`. The cause is outside the work and Continue carries on.
_PAUSED_NOT_FAILED = {"library-closed": PAUSED_PROJECT_CLOSED, "export-folder-gone": PAUSED_EXPORT_FOLDER_GONE}


def paused_failure(db: "Database", job_id: str, reason: str | None) -> Any:
    """The failure a row paused for a cause a person removes is listed with (`RunFailure`, its fix the row's button), or
    None for any other row. A gone export folder's Choose Folder… names the export, the job's subject (#6588)."""
    from fichero_server.llm import failure as _failure

    kind = next((k for k, said in _PAUSED_NOT_FAILED.items() if said == reason), None) or _failure.kind_of_paused_reason(reason)
    if kind is None:
        return None

    row = db.execute_fetchone("SELECT subject FROM jobs WHERE id = ?", [job_id], committed=True)
    subject = (row[0] or "") if row else ""
    return _failure.of_kind(kind, folder_for=subject.partition(":")[0] if kind == "export-folder-gone" else None)


def failed_failure(reason: str | None, detail: str | dict | None = None) -> Any:
    """The failure a FAILED job row is listed with (`RunFailure`: words, fix, buttons), read back from the row words
    `failed_reason` wrote; a reason that keeps its own words is `unexpected` with those words (#6354, #6597).
    `detail` is the row's detail: the exception type and text `_with_error_detail` kept, so the failure names why (#7334)."""
    from fichero_server.llm import failure as _failure

    kind = _failure.kind_of_failed_reason(reason)
    built = (_failure.of_kind(kind) if kind is not None
             else _failure.of_kind("unexpected").model_copy(update={"words": reason or _failure.row_words("unexpected")}))
    if isinstance(detail, str):
        try:
            detail = json.loads(detail) if detail else None
        except ValueError:
            detail = None
    if isinstance(detail, dict) and detail.get("error_type"):
        built = built.model_copy(update={"exception_type": str(detail["error_type"]), "detail": str(detail.get("error") or "")})
    return built


def _pause_for_close(db: "Database", live: list[str] | None) -> None:
    """Closing a project PAUSES its waiting rows (`live` None), or its running ones (`live` the ids still running here):
    "Paused: the project closed", for Continue on reopen. A run's own row is settled by its record (`closing_runs`)."""
    rows = f"state = 'waiting' AND kind NOT IN ({', '.join('?' for _ in RUN_KINDS)})"
    params: list[Any] = [*RUN_KINDS]
    if live is not None:
        if not live:
            return
        rows = f"state = 'running' AND id IN ({', '.join('?' for _ in live)}) AND kind NOT IN ({', '.join('?' for _ in RUN_KINDS)})"
        params = [*live, *RUN_KINDS]
    try:
        db.execute(
            f"UPDATE jobs SET state = 'paused', reason = ?, run_after = NULL{_clear_waiting_on(db)} WHERE {rows}",
            [PAUSED_PROJECT_CLOSED, *params],
        )
    except Exception:  # noqa: BLE001 -- a close is never held up by saying so on a row
        logger.warning("could not pause the work of a closing project", exc_info=True)


def stop(
    key: str | None, timeout: float | None = None
) -> list[threading.Thread]:
    """A library's database is closing (`key`, from `DatabaseManager._cache_key`), or every one is
    (None: the engine is shutting down). Its job threads stop looking at it, and a lane left with
    no library ends its threads, waited for up to `timeout` (a project closing: CLOSE_WAIT_SECONDS,
    the engine shutting down: STOP_TIMEOUT_SECONDS). A closing project's waiting rows are paused first,
    and its work still running at the timeout is paused before the connection closes (#6596). Called only by the
    database manager, which owns when a library is open (#5503). Returns the threads still running a job at
    the timeout; each ends when that job does."""
    from fichero_server.db.manager import db_manager

    if timeout is None:
        timeout = CLOSE_WAIT_SECONDS if key is not None else STOP_TIMEOUT_SECONDS
    closing = db_manager.open_database(key) if key is not None else None
    if closing is not None:
        _pause_for_close(closing, None)
    deadline = time.monotonic() + timeout
    left: list[threading.Thread] = []
    for scheduler in list(_SCHEDULERS):
        left += scheduler.stop(key, deadline)
    if left:
        logger.warning(
            "%d job thread(s) still finishing a job after %.1fs: %s",
            len(left),
            timeout,
            ", ".join(t.name for t in left),
        )
        if closing is not None:
            _pause_for_close(closing, [i for s in list(_SCHEDULERS) for i in s.running_ids()])
    return left


def note_done(words: str) -> None:
    """The running job, when it finishes `done`, keeps these words as its reason ("2 image(s) left out"); a no-op outside a job."""
    _current.done_note = words


def is_queued_or_running(db, kind: str, subject: str) -> bool:
    """True while a job of this kind and subject waits or runs (so a second is not queued)."""
    return (
        db.execute_fetchone(
            "SELECT id FROM jobs WHERE kind = ? AND subject = ? AND state IN ('waiting', 'running')",
            [kind, subject],
        )
        is not None
    )


def failed_since(db, kind: str, subject: str, since) -> bool:
    """True when a job of this kind and subject failed at or after `since`."""
    return (
        db.execute_fetchone(
            "SELECT 1 FROM jobs WHERE kind = ? AND subject = ? AND state = 'failed' AND finished_at >= ? LIMIT 1",
            [kind, subject, since],
        )
        is not None
    )


def queue_state(db, own_kinds: list[str], since=None) -> str | None:
    """What the job table says about a queue made of `own_kinds`: "moving" while page work of ours on a model or
    image lane runs behind it (a workflow, batch or far-side row does not count); "over" when its jobs have all
    ended, one failed since `since`, and none waits or runs; "held" when none waits or runs and some are paused (what a
    quit left, or a person's pause: Continue or Resume lets them go); else None."""
    marks = ", ".join("?" for _ in own_kinds)
    running = [
        r[0]
        for r in db.execute_fetchall(
            f"SELECT DISTINCT kind FROM jobs WHERE state = 'running' AND kind NOT IN ({marks})",
            own_kinds,
        )
    ]
    if any(
        k in KINDS
        and KINDS[k].lane in ("local-ml", "images")
        and k not in RUN_KINDS
        and k not in FAR_SIDE_KINDS
        for k in running
    ):
        return "moving"
    if (
        since is not None
        and db.execute_fetchone(
            f"SELECT 1 FROM jobs WHERE kind IN ({marks}) AND state IN ('waiting', 'running', 'paused') LIMIT 1",
            own_kinds,
        )
        is None
        and db.execute_fetchone(
            f"SELECT 1 FROM jobs WHERE kind IN ({marks}) AND state = 'failed' AND finished_at >= ? LIMIT 1",
            [*own_kinds, since],
        )
        is not None
    ):
        return "over"
    if (
        db.execute_fetchone(
            f"SELECT 1 FROM jobs WHERE kind IN ({marks}) AND state IN ('waiting', 'running') LIMIT 1", own_kinds
        )
        is None
        and db.execute_fetchone(f"SELECT 1 FROM jobs WHERE kind IN ({marks}) AND state = 'paused' LIMIT 1", own_kinds)
        is not None
    ):
        return "held"
    return None


_scheduler = _Scheduler()
