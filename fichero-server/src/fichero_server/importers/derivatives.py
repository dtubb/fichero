"""Post-ingest derivative generation, off the import fast path (#4225).

Import records rows at ~900 files/sec (#4203) precisely because it does the
minimum per file. Thumbnail generation is slow, failure-prone, and needs
decoding — putting it inline would destroy that. So ingest queues the work
here and returns, and each stage lands as it finishes: the thumbnail stage
emits a ``document.updated`` change per document, so the row gains its
thumbnail in place with no refresh and no polling.

The stages are JOBS (#5353, `execution/jobs.py`): rows in the project's `jobs`
table, written in the import's own transaction, so a quit mid-import loses
nothing and nothing is done twice; they show in Activity and obey Pause
Background Work. Thumbnails run on the images lane, two at a time, because
unbounded concurrent texture decode destabilised the window server once
already (#1400, the reason the canvas caps at 250 nodes). Embedding and the NLP
draft run on the local-model lane, one heavy model at a time, grouped by model:
a folder's pages are all embedded, then all read for names.

Failure is recorded, never silent: a document whose derivative could not be
produced keeps ``Status.pending`` and gains ``metadata["derivative_error"]``,
which is what makes it distinguishable from one that is merely waiting and
what a retry can select on.
"""

from __future__ import annotations

from contextvars import ContextVar

import contextlib
import itertools
import logging
import threading
import time
from concurrent.futures import Future
from pathlib import Path
from typing import TYPE_CHECKING, Any, Iterable

from fichero_server.core.timeutil import utc_now
from fichero_server.models import DocType, Document, FileType, Status

if TYPE_CHECKING:  # pragma: no cover - typing only
    from fichero_server.db import Database

logger = logging.getLogger(__name__)

# Two at a time. See the module docstring: this is the #1400 hazard, not a
# tuning knob to raise casually. It is the images lane's width (`jobs.LANES`).
MAX_CONCURRENT_DERIVATIVES = 2

#: The job kinds (`execution/jobs.py`), one per stage.
THUMBNAIL_KIND = "thumbnail"
EMBED_KIND = "embed"
EMBED_KNOWLEDGE_KIND = "embed-knowledge"  # subject "claims" or "entities"
NLP_KIND = "nlp-draft"
EDITED_KIND = "edited-picture"

# Types whose derivative is worth generating eagerly. Everything else keeps the
# existing lazy path (the storage endpoints still call ensure_thumbnail on a
# miss), so this stage never becomes a bottleneck for types that cannot
# produce an image anyway.
DERIVATIVE_FILE_TYPES = frozenset({FileType.image, FileType.pdf})

# #4823: the Settings ▸ General ▸ Ingestion toggle for the free NLP draft
# stage. Imported at module scope (not lazily inside queue_derivatives) so a
# test can monkeypatch this module's own name the same way other derivatives
# tests already monkeypatch this module's other seams.
from fichero_server.importers.nlp_draft import auto_nlp_enabled  # noqa: E402

# Balanced background throttle ([[user-machine-always-useful]]): embedding is
# the CPU-heavy stage, and its ONNX call already uses embed_threads() cores, so
# we also bound how many embeds run AT ONCE. Default 1 → total embedding CPU ≈
# embed_threads() ≈ half the machine, even mid bulk-import. The local-model lane
# already runs one job at a time; the gate also covers the embeds that run
# outside it (a direct page edit). Sized once at import.
from fichero_server.core.background_compute import embed_concurrency  # noqa: E402

_embed_gate = threading.Semaphore(embed_concurrency())


def needs_derivative(doc: Document) -> bool:
    """True when this document should get an eager derivative."""
    return doc.file_type in DERIVATIVE_FILE_TYPES


def needs_nlp(doc: Document) -> bool:
    """True when this document should get a free NLP draft pass (#4823).
    Delegates to ``importers.nlp_draft`` — same population as embedding."""
    from fichero_server.importers.nlp_draft import needs_nlp as _needs_nlp

    return _needs_nlp(doc)


def needs_embedding(doc: Document) -> bool:
    """True when this document (or its PDF page children) carries text to
    embed. Embedding moved here from the inline ingest path (2026-08-09) —
    the ~19s first-model-load plus per-page compute froze imports; now the
    row lands instantly and stays ``pending`` until this stage embeds it."""
    return bool(doc.page_content) or doc.file_type == FileType.pdf


def queue_derivatives(
    docs: Iterable[Document],
    *,
    library_path: str | Path,
    db: "Database | None" = None,
    arrived: bool = True,
) -> list[Future]:
    """Queue derivative generation for freshly ingested documents: one job per
    stage and document, written in the caller's transaction when it has one.

    Returns the futures so a caller (and the tests) can wait; the ingest path
    deliberately does NOT wait.

    Pass ``db`` when the caller might be inside a transaction — the audited
    ``import.file`` action is atomic, so the job rows commit (or roll back)
    with the documents they name, and no stage can look up a document id that
    has not been COMMITTED yet. The returned list fills in on commit.
    """
    library = str(library_path)
    if not library:
        logger.warning("Not queueing derivatives: no library path given")
        return []

    docs = list(docs)
    if not arrived:
        # The open's recovery of stranded pages (#6584, `activity.relaunch.only-running-work-resumes`): a page whose
        # derivative already FAILED is not one the quit stranded. It said why (`derivative_error`), and its Retry runs it
        # again; queued at every open it failed again at every open.
        docs = [doc for doc in docs if "derivative_error" not in (doc.metadata or {})]
    taken: set[str] = set()
    taken_by_page: dict[str, set[str]] = {}  # the recovery's: pages an unfinished run does the embed and names for itself
    if not arrived and docs:
        from fichero_server.recipes.runner import stages_unfinished_runs_take

        taken_by_page = stages_unfinished_runs_take(db if db is not None else _library_db(library), [doc.id for doc in docs])
    if arrived and docs:
        # New material: after Start, a "just do it" project runs its recipe over it (`source.onboard.just-do-it`).
        # `arrived=False` is the library-open recovery of stranded pages, which are not new.
        from fichero_server.recipes.runner import material_arrived, stages_the_run_takes

        run_db = db if db is not None else _library_db(library)
        taken = stages_the_run_takes(run_db, material_arrived(run_db, [doc.id for doc in docs]))
    queued = [
        doc.id for doc in docs if needs_derivative(doc) or needs_embedding(doc)
    ]
    if not arrived and queued:
        # A page whose thumbnail job finished while the page is still pending (it waits for its embed) has its thumbnail:
        # the open does not give it a second thumbnail row (`importer.resume.no-twin-rows-at-open`).
        from fichero_server.db import activity_queries

        made = activity_queries.subjects_with_done_job(
            db if db is not None else _library_db(library), THUMBNAIL_KIND, queued
        )
        queued = [doc_id for doc_id in queued if doc_id not in made]
    # The run's Search embeds these pages once after reading (ruling 5, #6186): no per-page embed now.
    # A page with no text has nothing to embed: its thumbnail landing is what ends `pending` and counts it.
    embed_queued = [] if EMBED_KIND in taken else [
        doc.id for doc in docs if needs_embedding(doc) and EMBED_KIND not in taken_by_page.get(doc.id, ())]
    # #4823: gated separately from thumbnails/embeds by the Settings ▸
    # General ▸ Ingestion toggle (default ON) -- OFF means not queued at
    # all, never a stage that runs and no-ops. The run's names stage takes it as Search takes the embed.
    nlp_queued = (
        [doc.id for doc in docs if needs_nlp(doc) and NLP_KIND not in taken_by_page.get(doc.id, ())]
        if auto_nlp_enabled() and NLP_KIND not in taken else []
    )
    futures: list[Future] = []
    if not queued and not embed_queued and not nlp_queued:
        return futures
    from fichero_server.execution import jobs

    register_job_kinds()
    db = db if db is not None else _library_db(library)
    # Thumbnails run on their own lane, so an image never waits behind a
    # ~1.3s embed of an earlier page (user, live 2026-08-19). The NLP draft
    # runs on the model lane with the embeds, never interleaved with them
    # (the lane groups work by model, `activity.lane.group-by-model`, so
    # either group may go first) and is not counted in `_progress_add`'s total: its
    # per-document visibility is its job row and the `nlp_error` field.
    queued_jobs = (
        jobs.enqueue_many(db, THUMBNAIL_KIND, queued, held=not arrived)
        + jobs.enqueue_many(db, EMBED_KIND, embed_queued, held=not arrived)
        + jobs.enqueue_many(db, NLP_KIND, nlp_queued, held=not arrived)
    )

    def committed() -> None:
        # The open's rows are held for Continue: no queue is counted until it lets them go (`arm_released_pages`).
        if queued and arrived:
            _progress_add(library, len(queued), db_path=str(db.path))
        futures.extend(queued_jobs)

    db.add_after_commit_hook(committed)
    return futures


def arm_released_pages(db: "Database", rows: list[dict]) -> None:
    """Continue on the launch alert let these held rows go: the queue's count is armed with the pages they name
    (a page with a thumbnail row and an embed row is one page)."""
    pages = {r["subject"] for r in rows if r["kind"] in (THUMBNAIL_KIND, EMBED_KIND)}
    # A page held only for its embed, its thumbnail made before the quit, is already counted: the count starts from
    # those, and the embed that follows does not count them again. With every thumbnail made there is no count to arm
    # (the queue ends when its last thumbnail lands).
    from fichero_server.db import activity_queries

    waits_for_thumbnail = {r["subject"] for r in rows if r["kind"] == THUMBNAIL_KIND}
    made = activity_queries.subjects_with_done_job(db, THUMBNAIL_KIND, sorted(pages - waits_for_thumbnail))
    if len(made) < len(pages):
        _counted_at_thumbnail.update(made)
        _progress_add(str(Path(db.path).parent), len(pages), db_path=str(db.path), done=len(made))


def _library_db(library: str) -> "Database":
    from fichero_server.db.manager import db_manager

    return db_manager.get_database(library)


def queue_embedding(
    doc_id: str,
    *,
    library_path: str | Path,
    db: "Database | None" = None,
    run_id: str | None = None,
) -> None:
    """Embed ONE saved document as a job, queued with its save (#5264); a save by a live run (`run_id`) is collected and
    queued once, when the run settles (#8112).

    A workflow's save used to embed inline, in the thread that saves the page: ~45 ms of ONNX
    per page, serialized behind every other page's save (48 pages: 5.3 s of runner time with an
    instant model, 3.0 s without it). The import path moved its embedding here on 2026-08-09 for
    the same reason. The stage re-reads the document, so it embeds the text as saved, and it is
    gated by ``embed_concurrency()`` like every other embed.
    """
    library = str(library_path)
    if not library:
        logger.warning("Not queueing an embedding for %s: no library path given", doc_id)
        return
    from fichero_server.importers.embed_hold import hold_for_run
    from fichero_server.recipes.runner import leave_embed_to_search

    if leave_embed_to_search(doc_id):  # the run's Search stage embeds this page once, from its text then (#6126)
        return
    db = db if db is not None else _library_db(library)
    if run_id and hold_for_run(run_id, doc_id, db, library):
        return  # a live run is writing this page: its embed is queued once, when the run settles (#8112)
    _enqueue_embeds(db, library, [doc_id])


def _enqueue_embeds(db: "Database", library: str, doc_ids: list[str]) -> None:
    from fichero_server.execution import jobs

    register_job_kinds()
    jobs.enqueue_many(db, EMBED_KIND, doc_ids, started_by="automatic")  # the top-level re-embed: nobody waits (#5819)
    db.add_after_commit_hook(lambda: _progress_add(library, len(doc_ids), db_path=str(db.path)))


# ---------------------------------------------------------------------------
# Queue progress → backend.work.* events (user, live 2026-08-19): the status
# island said "Ready" while hundreds of pages were still embedding. One
# logical task per library tracks the queue; the app's ActivityStore already
# understands these frames (same shape task_workers emits).
# ---------------------------------------------------------------------------
_progress_lock = threading.Lock()
_progress: dict[str, dict[str, int]] = {}
#: library -> the library DB path, so the queue's COALESCED tracker activities
#: (started / completed / stalled) reach that library's ActivityTracker. Kept
#: beside _progress rather than inside it so the int-valued progress map stays
#: the shape background_jobs_snapshot reads.
_queue_db_paths: dict[str, str] = {}


def _key(library: str) -> str:
    """One queue per library, however it is spelled: the import queued under the path it was given (`/tmp/…`), the
    stages touched and ticked under their database's (`/private/tmp/…`), and the queue read "stalled at 0 of 86" while
    its thumbnails landed (real run 2026-10-27)."""
    from fichero_server.db.manager import DatabaseManager

    return DatabaseManager._cache_key(library)


def _emit_queue_activity(
    db_path: str | None, *, warning: bool, message: str, done: int, total: int
) -> None:
    """Emit ONE coalesced Activity for the derivative/embed queue to the full
    Activity viewer (which reads the tracker, not the live change-stream).

    Called at queue START, COMPLETE, and STALL only — never per doc. Per-doc
    tracker writes would be the same flood the per-doc document.updated was
    (34s folder clicks). Best-effort: a status write must never fail the queue.
    """
    if not db_path:
        return
    try:
        from fichero_server.workflows.activity import get_activity_tracker
        from fichero_server.workflows.activity_types import ActivityLevel, ActivityType

        get_activity_tracker(db_path).log(
            type=ActivityType.SYSTEM_WARNING if warning else ActivityType.SYSTEM_INFO,
            level=ActivityLevel.WARNING if warning else ActivityLevel.INFO,
            message=message,
            metadata={
                "task_type": "derivatives",
                "task_name": "Processing imported pages",
                "current": str(done),
                "total": str(total),
            },
        )
    except Exception:  # never fail a stage over a status frame
        logger.debug("derivatives: queue activity emit failed", exc_info=True)

#: How long the queue may go without completing anything before the status
#: island is told it has STALLED. A page takes ~1.3s to embed, so a minute of
#: total silence is not slowness — it is a pool with nothing moving through it.
STALL_SECONDS = 60.0
#: A single embed (or the model load before the first one) may legitimately outlast STALL_SECONDS: 140 s for one
#: 233-char page on 2026-10-16 (#5807). While one is running the watchdog says what it is doing and looks again;
#: past this ceiling with still no finish it is a hang and reports the stall.
BUSY_CEILING_SECONDS = 900.0
#: Per library, each embed or page picture in flight (the pool runs two at once) -> (label, start). One slot per library let the
#: first embed to finish clear the mark while the other still ran.
_busy: dict[str, dict[int, tuple[str, float]]] = {}
_busy_tokens = itertools.count()
_stall_timer: threading.Timer | None = None


def background_jobs_snapshot(library: str | None = None) -> list[dict[str, object]]:
    """Live snapshot of the background derivative/embed queues (one per library).

    Point-in-time, cheap, and read-only — the ``_progress`` map holds ONLY
    active work (an entry is deleted the moment its queue finishes, see
    ``_progress_tick``), so this is exactly "what is running right now". Feeds
    the Activity surface so the user can see WHAT is consuming compute and how
    far along it is ([[user-machine-always-useful]] FIX 2/3).

    ``library`` filters to one library's queue when given (the Activity view is
    per-library); None returns every active queue.
    """
    library = _key(library) if library is not None else None
    with _progress_lock:
        active = {
            lib: dict(state)
            for lib, state in _progress.items()
            if library is None or lib == library
        }
    jobs: list[dict[str, object]] = []
    for library, state in active.items():
        done, total = state.get("done", 0), state.get("total", 0)
        percent = 100.0 if (total and done >= total) else (
            done * 100.0 / total if total else 0.0
        )
        jobs.append(
            {
                # The queue's own id (`execution.jobs.QUEUES`): its Pause, Stop and details reach its
                # stages in this project (the request names the project; a path would not fit a URL).
                "id": "derivatives",
                "task_type": "derivatives",
                "name": queue_name(library, total),
                "library": library,
                "current": done,
                "total": total,
                "percent": round(percent, 1),
                "state": "running",
            }
        )
    return jobs


#: The import's stages in the order they run, for the row's children (`activity.pane.names-what-it-works-on`).
STAGE_KINDS = (THUMBNAIL_KIND, NLP_KIND, EMBED_KIND)
#: At most this many files named under a running stage: the ones in flight, never the whole folder.
IN_FLIGHT_NAMED = 8


def queue_since(library: str) -> Any:
    """When this project's import queue began (its first page queued), or None when none is active."""
    with _progress_lock:
        state = _progress.get(_key(library))
        return state.get("since") if state else None


def queue_stages(db: Any, since: Any) -> list[dict[str, Any]]:
    """The import's stages since its queue began (`activity.pane.names-what-it-works-on`, #6588): each derivative kind with
    its own counts, and the files it is on now by name (at most `IN_FLIGHT_NAMED`), so "which files" is one disclosure
    away. A kind with nothing queued since is left out."""
    from fichero_server.core.timeutil import ensure_utc
    from fichero_server.db import activity_queries
    from fichero_server.execution import jobs as job_queue
    from fichero_server.models import Document

    job_queue._ensure(db)
    begun = ensure_utc(since).replace(tzinfo=None) if since is not None else None
    rows = activity_queries.stage_rows(db, STAGE_KINDS, begun)
    stages: list[dict[str, Any]] = []
    for kind in STAGE_KINDS:
        mine = [(state, subject) for k, state, subject in rows if k == kind]
        if not mine:
            continue
        running = [subject for state, subject in mine if state == "running"]
        done = sum(1 for state, _ in mine if state == "done")
        failed = sum(1 for state, _ in mine if state == "failed")
        state = "running" if running else ("done" if done + failed == len(mine) else "waiting")
        names = []
        for subject in running[:IN_FLIGHT_NAMED]:
            doc = db.get(Document, str(subject).split(":", 1)[0])
            names.append(getattr(doc, "name", None) or str(subject))
        stages.append({"stage": kind, "title": job_queue.kind_name(kind), "state": state, "done": done,
                       "failed": failed, "total": len(mine), "in_flight": names})
    return stages


def stages_now(db: Any, library: str) -> list[dict[str, Any]]:
    """The import's stages since its queue began, read off the event loop by the jobs route (#5860)."""
    return queue_stages(db, queue_since(library))


def queue_name(library: str, total: int) -> str:
    """The import's row names what it works on: "Prepare pages · Letters · 2,618" (the project and the count), never only
    its kind (`activity.pane.names-what-it-works-on`)."""
    from pathlib import Path

    project = Path(str(library)).stem or "this project"
    return f"Prepare pages · {project} · {total:,}"


def _emit_queue_progress(
    library: str, done: int, total: int, *, stalled: bool = False, working: str | None = None
) -> None:
    from fichero_server.api.change_stream import emit_change

    finished = done >= total
    percent = 100.0 if finished else (done * 100.0 / total if total else 0.0)
    if stalled:
        message = (
            f"Stalled at {done} of {total} — nothing has finished for "
            f"{STALL_SECONDS:.0f}s. A source on a network volume or one still "
            "copying from another Mac can block this queue."
        )
    elif working:
        message = f"{working} ({done} of {total} pages embedded)"
    else:
        message = f"{done} of {total} pages embedded"
    try:
        emit_change(
            library,
            type="backend.work.completed" if finished else "backend.work.progress",
            run_id=f"derivatives:{library}",
            actor="system",
            metadata={
                "task_type": "derivatives",
                "task_name": "Processing imported pages",
                "status": "completed" if finished else ("stalled" if stalled else "running"),
                "message": message,
                "current": str(done),
                "total": str(total),
                "percent": f"{percent:.1f}",
            },
        )
    except Exception:  # never fail the stage over a status frame
        logger.warning("derivatives: progress emit failed", exc_info=True)


#: Why the last job-table read for the stall check failed, or None.
jobs_say_failure: str | None = None


def _jobs_say(library: str, since: Any = None) -> str | None:
    """What the project's job table says about this queue, asked only when none of its own embeds is in flight:
    "moving" while page work of ours on a model or image lane is running (the queue waits its turn behind it: a Kraken
    run holds the model lane for minutes); a workflow or batch row, a far-side watcher and this queue's own stages do
    not count. "over" when its stages' jobs have all ended, one of them failed or set aside since this batch began
    (`since`), and none waits or runs. Else None: nothing explains the silence."""
    from pathlib import Path as _Path

    from fichero_server.db.manager import DatabaseManager, db_manager
    from fichero_server.execution import jobs

    global jobs_say_failure
    try:
        db = db_manager.open_database(DatabaseManager._cache_key(_Path(library)))
        if db is None:
            return None
        said = jobs.queue_state(db, [THUMBNAIL_KIND, EMBED_KIND, NLP_KIND], since)
        jobs_say_failure = None  # readable again: the next outage warns afresh
        return said
    except Exception as exc:  # noqa: BLE001 -- the job table cannot be read: say nothing, the stall rule decides
        if jobs_say_failure is None:  # once per outage, not once per poll
            logger.warning("derivatives: job table unreadable for the stall check: %s", exc)
        jobs_say_failure = f"{type(exc).__name__}: {exc}"
    return None


def _arm_stall_watchdog(library: str) -> None:
    """Say so when the queue stops moving (#4574 follow-up).

    A bar sitting at 0% is indistinguishable from a bar about to move, and
    that ambiguity is the whole bug: an import that could never finish looked
    exactly like one that had just started. The probe in the stages catches a
    source that FAILS to read; this catches the rest — a read blocked in the
    kernel, a pool wedged on something nobody predicted — and turns silence
    into a sentence.
    """
    library = _key(library)
    global _stall_timer
    if _stall_timer is not None:
        _stall_timer.cancel()

    def report() -> None:
        with _progress_lock:
            state = _progress.get(library)
            if state is None:
                return
            done, total = state["done"], state["total"]
            since = state.get("since")
            tracker_path = _queue_db_paths.get(library)
        if not Path(library).exists():
            # The library was deleted or moved while it was watched: nothing to report, nothing to write into it.
            with _progress_lock:
                _progress.pop(library, None)
                _queue_db_paths.pop(library, None)
            return
        # A deliberate wait is not a stall (`activity.throttle.power-heat-memory`): while the throttle holds
        # background work (the person at the Mac, battery, heat, memory), the rows already say why. Look again later.
        from fichero_server.execution import throttle

        if throttle.why_wait(person_waiting=False):
            _arm_stall_watchdog(library)
            return
        with _progress_lock:
            flying = list(_busy.get(library, {}).values())
        if flying:
            # The ceiling counts from the OLDEST start: a newer embed must not hide one that never returns, and a hung
            # embed alarms whatever else is running.
            if time.monotonic() - min(start for _, start in flying) < BUSY_CEILING_SECONDS:
                _emit_queue_progress(library, done, total, working=min(flying, key=lambda f: f[1])[0])
                _arm_stall_watchdog(library)
                return
        else:
            # Nothing of ours in flight: queued behind other work is waiting its turn, not stalled; and a queue whose
            # jobs have all ended (set aside after their kills, failed) has nothing left to wait for (#5807, #5845).
            said = _jobs_say(library, since)
            if said == "moving":
                _arm_stall_watchdog(library)
                return
            if said == "held":  # paused rows wait for a person's Continue or Resume; the next tick that moves re-arms
                return
            if said == "over":
                with _progress_lock:
                    _progress.pop(library, None)
                    _queue_db_paths.pop(library, None)
                logger.info("derivatives: no queued job is left for %s at %d of %d; the queue is over",
                            library, done, total)
                return
        logger.error(
            "derivatives: queue stalled for %s at %d of %d — no completion in %.0fs",
            library, done, total, STALL_SECONDS,
        )
        _emit_queue_progress(library, done, total, stalled=True)
        _emit_queue_activity(
            tracker_path,
            warning=True,
            message=f"Processing imported pages stalled at {done} of {total}",
            done=done,
            total=total,
        )

    _stall_timer = threading.Timer(STALL_SECONDS, report)
    _stall_timer.daemon = True
    _stall_timer.start()


def _disarm_stall_watchdog() -> None:
    global _stall_timer
    if _stall_timer is not None:
        _stall_timer.cancel()
        _stall_timer = None


def _progress_add(library: str, count: int, db_path: str | None = None, done: int = 0) -> None:
    """Add `count` pages to the library's queue, `done` of them already counted."""
    library = _key(library)
    with _progress_lock:
        newly_created = library not in _progress
        state = _progress.setdefault(library, {"done": 0, "total": 0, "since": utc_now()})
        state["total"] += count
        state["done"] += done
        done, total = state["done"], state["total"]
        if db_path and library not in _queue_db_paths:
            _queue_db_paths[library] = db_path
        tracker_path = _queue_db_paths.get(library)
    _emit_queue_progress(library, done, total)
    _arm_stall_watchdog(library)
    if newly_created:
        _emit_queue_activity(
            tracker_path,
            warning=False,
            message="Processing imported pages started",
            done=done,
            total=total,
        )


def _progress_expand(library: str, extra: int) -> None:
    """Grow the total once a stage discovers how much work it REALLY is.

    The queue is seeded with one unit per DOCUMENT, because that is all the
    import path knows at queue time. For a 252-page book that made the bar a
    two-state device: 0% for as long as the whole book took to embed, then
    100%. The label said "pages", which made a truthful count of documents
    read as a stuck count of pages — and a user watching 0% for twenty minutes
    has no way to tell that from a hang (#4574 follow-up).

    So the moment a stage knows its page count, it says so and the bar starts
    moving through pages instead of sitting on the one document.
    """
    if extra <= 0:
        return
    library = _key(library)
    with _progress_lock:
        state = _progress.get(library)
        if state is None:
            return
        state["total"] += extra
        done, total = state["done"], state["total"]
    _emit_queue_progress(library, done, total)
    _arm_stall_watchdog(library)


@contextlib.contextmanager
def _embedding(library: str | None):
    """Mark one embed as in flight, so a long one reads as work and not as a stall (#5807)."""
    if library is None:
        yield
        return
    from fichero_server.db.embeddings import embedder_loaded

    with _in_flight(library, "Embedding a page" if embedder_loaded() else "Loading the search model"):
        yield


@contextlib.contextmanager
def _in_flight(library: str, label: str):
    """Mark one piece of this queue's work as in flight under ``label``: while it is younger than
    ``BUSY_CEILING_SECONDS`` the watchdog shows the label and calls no stall."""
    library = _key(library)
    token = next(_busy_tokens)
    with _progress_lock:
        _busy.setdefault(library, {})[token] = (label, time.monotonic())
    try:
        yield
    finally:
        with _progress_lock:
            flying = _busy.get(library, {})
            flying.pop(token, None)
            if not flying:
                _busy.pop(library, None)


def _embed_one(db: Database, target: Document, library: str | None) -> bool:
    with _embedding(library):
        return db.embed_unless_current(target)


def _progress_touch(library: str) -> None:
    """Something moved without finishing a unit (#5807): a thumbnail landed, a stage started, a page began to embed.

    The deadline measures silence, not completions: a slow first embed or a model load completes nothing for
    minutes while the queue is busy, and "stalled at 0 of 23" nine seconds before "completed" is a false alarm.
    """
    library = _key(library)
    with _progress_lock:
        if library not in _progress:
            return
    _arm_stall_watchdog(library)


def _progress_tick(library: str) -> None:
    library = _key(library)
    with _progress_lock:
        state = _progress.get(library)
        if state is None:
            return
        state["done"] += 1
        done, total = state["done"], state["total"]
        finished = done >= total
        tracker_path = _queue_db_paths.get(library)
        if finished:
            del _progress[library]
            _queue_db_paths.pop(library, None)
    # Something moved, so the queue is not stalled: push the deadline out, or
    # stand the watchdog down when there is nothing left to watch.
    if finished:
        _disarm_stall_watchdog()
    else:
        _arm_stall_watchdog(library)
    # Every 5th completion plus the final one — enough for a live percent
    # without an event per page on top of each page's document.updated.
    if finished or done % 5 == 0:
        _emit_queue_progress(library, done, total)
    if finished:
        # ONE coalesced completion Activity for the full viewer (not per doc).
        _emit_queue_activity(
            tracker_path,
            warning=False,
            message=f"Processing imported pages completed ({total} pages)",
            done=total,
            total=total,
        )


def _embed_document_tree(
    doc: Document, db: "Database", library: str | None = None
) -> str | None:
    """Embed a document's text, and its PDF page children, off the import
    path. Returns an error summary (never raises) — an embed failure is
    recorded on the document, not allowed to strand it in ``pending``.

    ``library`` keeps the queue's stall deadline moving while a long book embeds. The pages are not counted
    here: the PDF's thumbnail job counts each as its picture lands (`_pdf_page_pictures`).
    """
    import time as _time

    failures = 0
    embedded = 0
    started = _time.monotonic()
    targets: list[Document] = []
    if doc.page_content:
        targets.append(doc)
    if doc.file_type == FileType.pdf:
        try:
            children = db.query(Document, parent_id=doc.id)
        except Exception as exc:
            return f"could not list pages: {type(exc).__name__}: {exc}"
        targets.extend(child for child in children if child.page_content)
    for target in targets:
        if library is not None:
            _progress_touch(library)
        try:
            if db.has_embedding(target.id):
                # Already embedded — resume after an interrupted import, or a
                # crash between the vector write and the pending→completed flip,
                # re-queues this page. Skip the recompute (has_embedding is a
                # cheap limit(1) lookup, not a vectorization) so a restart never
                # re-hogs the machine re-embedding finished pages
                # ([[user-machine-always-useful]]).
                embedded += 1
            elif not _embed_one(db, target, library):
                outcome = getattr(db, "last_embed_outcome", None)
                reason = getattr(outcome, "reason", None)
                if reason == "embedder_unavailable":  # the model is not there: the stage waits and says so, once
                    from fichero_server.db.embed_process import EmbedderUnavailable

                    raise EmbedderUnavailable(getattr(outcome, "error", None) or "The search model is not available.")
                # 'unsupported'/'empty' style outcomes are not failures.
                if reason in (None, "embedding_failed", "memory_short", "error"):
                    failures += 1
            else:
                embedded += 1
        except Exception as exc:
            from fichero_server.db.embed_process import EmbedderUnavailable

            if isinstance(exc, EmbedderUnavailable):
                raise  # not this page's failure: the stage waits (`_embed_stage`)
            failures += 1
            logger.warning(
                "Deferred embed failed for %s: %s", target.id, exc
            )
    if targets:
        # chars + rss make the 951s-for-"1 target" case explicable at a
        # glance (the 2026-08-22 Air OOM: one target hid thousands of
        # passages) and give the death-by-memory ramp a visible slope.
        total_chars = sum(len(t.page_content or "") for t in targets)
        logger.info(
            "derivatives.embed doc=%s targets=%d embedded=%d failed=%d "
            "elapsed_ms=%d chars=%d rss_mb=%d",
            doc.id, len(targets), embedded, failures,
            int((_time.monotonic() - started) * 1000),
            total_chars, _current_rss_mb(),
        )
    if failures:
        return f"{failures} of {len(targets)} embeds failed"
    return None


def _current_rss_mb() -> int:
    """This process's resident set, in MB — the one number the three
    2026-08-22 silent deaths never logged."""
    try:
        import resource

        import sys

        # ru_maxrss is BYTES on macOS, KB on Linux.
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(peak / (1 << 20)) if sys.platform == "darwin" else int(peak / 1024)
    except Exception:  # pragma: no cover - platform without resource
        return -1


#: How long a worker waits for a single byte of a document's source before it
#: declares the file unreadable. A local disk answers in microseconds; a
#: healthy SMB mount in milliseconds. A mount whose credentials have expired
#: (the macOS Kerberos prompt) or a file promise that never materialised
#: answers never — and THAT is the case this bounds, because a blocked read
#: holds one of only two pool workers and two of them stop the queue dead.
SOURCE_READ_DEADLINE_SECONDS = 10.0


def _probe_source_readable(path: Path) -> str | None:
    """Read one byte of ``path`` under a deadline. Error string, or None.

    ``exists()`` is not readability. A file on a network volume can stat fine
    and then block for ever on the first read; an un-materialised file promise
    (the shape a drag from another Mac produces) is a path with no bytes
    behind it yet. Both looked identical to a local file right up to the point
    where the import stopped moving.

    The probe runs on a throwaway daemon thread so the DEADLINE is real: a
    read blocked in the kernel cannot be cancelled, so the thread may stay
    stuck, but the worker returns and the queue keeps draining. One leaked
    thread is a far better outcome than a wedged pool and a bar at 0%.
    """
    outcome: list[str | None] = []

    def read_one_byte() -> None:
        try:
            with path.open("rb") as handle:
                handle.read(1)
            outcome.append(None)
        except OSError as exc:
            outcome.append(f"{type(exc).__name__}: {exc}")

    probe = threading.Thread(target=read_one_byte, daemon=True, name="source-probe")
    probe.start()
    probe.join(SOURCE_READ_DEADLINE_SECONDS)
    if probe.is_alive():
        return (
            f"source unreadable: {path} did not return a byte within "
            f"{SOURCE_READ_DEADLINE_SECONDS:.0f}s. If it lives on a network "
            "volume, the mount may need re-authenticating; if it was dragged "
            "from another Mac, the file may not have finished copying."
        )
    if outcome and outcome[0] is not None:
        return f"source unreadable: {path} — {outcome[0]}"
    return None


#: What a page says when its original is gone; the same words #5811 gives a try (`importer.missing-original-fails-in-words`).
MISSING_ORIGINAL_TAIL = "isn't where it was imported from: Locate Originals…"


def _source_error(doc: Document, db: "Database", library: str) -> str | None:
    """Why this document's bytes cannot be read right now, or None.

    Only documents that ARE expected to have bytes are judged. Plenty of rows
    legitimately have none — an extracted entry, a workflow node, a note whose
    whole content is its text — and calling those "unreadable" would fail
    documents that are perfectly fine. Expecting bytes means: an image or PDF
    file, or a page child that renders from its parent PDF.
    """
    from fichero_server.db.storage import resolve_pdf_render_source, resolve_source

    package = Path(library)
    pdf_render = resolve_pdf_render_source(doc, db=db, library_root=package)
    expects_bytes = pdf_render is not None or doc.file_type in DERIVATIVE_FILE_TYPES
    if not expects_bytes:
        return None
    path = pdf_render[0] if pdf_render else resolve_source(doc, library_root=package)
    if path is None:
        # A page child whose parent PDF is gone, or a row whose file moved.
        # Named, not silent: "no source" is an answer; a stalled bar is not.
        return f"{doc.name} {MISSING_ORIGINAL_TAIL}"
    return _probe_source_readable(path)


def _record_source_failure(
    db: "Database", doc_id: str, library: str, error: str
) -> None:
    """Record WHY a document's bytes could not be read, and say so live.

    Uses ``derivative_error`` — the existing key a retry selects on (#4225) —
    so an unreadable source joins the same recorded-failure model as a decode
    that failed, rather than inventing a second one nothing queries. The
    status stays ``pending`` for the same reason: this document has not been
    processed and still could be, once the volume is back.

    What must NOT happen is silence. The caller returns immediately after
    this, so the stage stops instead of blocking a pool worker — and the embed
    stage's ``finally`` still ticks the queue, so the bar keeps moving instead
    of sitting at 0% while the user waits for something that is never coming.
    """
    from fichero_server.api.change_stream import emit_change

    logger.error("Derivative stage: %s (%s)", error, doc_id)
    doc = db.get(Document, doc_id)
    if doc is None or getattr(doc, "deleted_at", None) is not None:
        return
    metadata = dict(doc.metadata or {})
    metadata["derivative_error"] = error
    doc.metadata = metadata
    try:
        db.save(doc)
    except Exception as exc:  # pragma: no cover - defensive
        logger.error("Could not persist source failure for %s: %s", doc_id, exc)
        return
    emit_change(
        library,
        type="document.updated",
        document_ids=[doc_id],
        actor="derivatives",
    )


def _open_stage_db(library: str, doc_id: str) -> "tuple[Database, Document] | None":
    """Worker-thread database handle + the queued document, or None (logged)."""
    from fichero_server.db.manager import db_manager

    try:
        db: "Database" = db_manager.get_database(library)
    except Exception as exc:
        logger.error("Derivative stage could not open %s: %s", library, exc)
        return None
    doc = db.get(Document, doc_id)
    if doc is None:
        # Loud: a queued id that no longer resolves means the row vanished
        # between ingest and this stage, which is worth seeing.
        logger.warning("Derivative stage: document %s no longer exists", doc_id)
        return None
    return db, doc


class SourceMissing(Exception):
    """A page's original is not where it was imported from; the message is the sentence the job row shows (#5818)."""

    in_words = True  # its message is the row's words (`jobs.failed_reason`)


#: True while a derivative stage runs as a JOB on the lane (`_embed_job`): a failure then ends the job failed in words. An
#: import's inline pass (`generate_derivative`) runs with it False: the error is recorded and the import goes on.
LOUD: ContextVar[bool] = ContextVar("fichero_derivatives_loud", default=False)


class DerivativeFailed(Exception):
    """A thumbnail or an embed could not be made: the message is the plain sentence with its fix that the job row shows
    (owner 2026-11-13: never fail silently; `activity.run.failed-is-never-requeued-by-itself`). The raw error stays on the
    document's metadata for Copy Details."""

    in_words = True  # its message is the row's words (`jobs.failed_reason`)


#: Page ids the thumbnail stage has counted while their embed job was still to run: the embed stage skips their count.
_counted_at_thumbnail: set[str] = set()


def _embed_job_is_open(db: "Database", doc_id: str) -> bool:
    """The page's embed job has not finished (waiting, running or paused)."""
    from fichero_server.db import activity_queries

    return activity_queries.job_is_open(db, EMBED_KIND, doc_id)


def _thumbnail_stage(doc_id: str, library: str) -> Path | None:
    """Generate one document's thumbnail and announce it IMMEDIATELY — the
    change event used to wait behind that document's ~1.3s embed, so the grid
    learned about a finished image over a second late (user, live 2026-08-19).
    """
    _progress_touch(library)
    ends_the_page: list[bool] = []
    try:
        return _thumbnail_stage_body(doc_id, library, ends_the_page)
    except SourceMissing:
        return None
    finally:
        _progress_touch(library)
        if ends_the_page:
            _progress_tick(library)


def _thumbnail_stage_body(doc_id: str, library: str, ends_the_page: list[bool]) -> Path | None:
    """The thumbnail work. A page with no text has no embed job: appends True to ``ends_the_page`` (the caller
    counts the page) and, when the thumbnail did not fail, flips it ``pending`` to ``completed`` here."""
    from fichero_server.api.change_stream import emit_change
    from fichero_server.db.storage import ensure_thumbnail

    opened = _open_stage_db(library, doc_id)
    if opened is None:
        return None
    db, doc = opened
    if not needs_embedding(doc):
        ends_the_page.append(True)
    elif needs_derivative(doc) and _embed_job_is_open(db, doc_id):
        # A page with text is counted when its thumbnail lands; the embed that follows does not count it again
        # (`importer.scale.prepare-pages-counts-what-lands`). Its status stays `pending` until the embed ends.
        # ponytail: the embed job's row is read when this thumbnail lands; an embed that ends in that instant counts it too.
        _counted_at_thumbnail.add(doc_id)
        ends_the_page.append(True)

    thumb: Path | None = None
    error: str | None = None
    if needs_derivative(doc):
        # Before the decode, not after: an unreadable source blocks INSIDE the
        # renderer, and this pool has two workers. Two blocked reads and the
        # queue stops dead with the progress bar at 0% (#4574 follow-up).
        if source_error := _source_error(doc, db, library):
            _record_source_failure(db, doc_id, library, source_error)
            if source_error.endswith(MISSING_ORIGINAL_TAIL):
                raise SourceMissing(source_error)
            return None
        try:
            # A very large image takes longer than the stall deadline to decode (#5183): work, not a stall.
            with _in_flight(library, "Making a page picture"):
                thumb = ensure_thumbnail(doc, package_path=Path(library), db=db)
            if thumb is None:
                error = "Thumbnail generation produced no image"
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            logger.warning(
                "Derivative generation failed for %s: %s", doc_id, error
            )

    if doc.file_type == FileType.pdf and not error:
        _pdf_page_pictures(doc, db, library)

    # RE-READ before writing (same guard as the embed stage): never save a
    # stage-start copy over a row deleted while the thumbnail rendered.
    doc = db.get(Document, doc_id)
    if doc is None or getattr(doc, "deleted_at", None) is not None:
        return thumb

    metadata = dict(doc.metadata or {})
    completed = False
    if error:
        metadata["derivative_error"] = error
    else:
        metadata.pop("derivative_error", None)
        if ends_the_page and doc_id not in _counted_at_thumbnail and doc.status == Status.pending:
            doc.status = Status.completed
            completed = True
    # Save ONLY on a real change: this stage can run concurrently with the
    # same document's embed stage (two pool workers), and an unconditional
    # save here overwrote the embed stage's pending → completed flip with
    # this stage's stale copy.
    if completed or metadata != (doc.metadata or {}):
        doc.metadata = metadata
        try:
            db.save(doc)
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Could not persist thumbnail outcome for %s: %s", doc_id, exc)
            return thumb

    if thumb is not None:
        emit_change(
            library,
            type="document.updated",
            document_ids=[doc_id],
            actor="derivatives",
        )
    return thumb


def _pdf_page_pictures(pdf: Document, db: "Database", library: str) -> None:
    """Make the thumbnail of each page of ``pdf`` and count the page as its picture lands
    (`importer.scale.prepare-pages-counts-what-lands`). The queue was seeded with the PDF alone, so it grows by the
    pages first. A page whose picture fails is still a page the queue is done with: it is counted, and says why
    (`derivative_error`, the key a retry selects on).
    One change event names the pages whose picture landed, not one event a page.
    """
    from fichero_server.api.change_stream import emit_change
    from fichero_server.db.storage import ensure_thumbnail

    pages = [child for child in db.query(Document, parent_id=pdf.id) if child.doc_type == DocType.page]
    _progress_expand(library, len(pages))
    landed: list[str] = []
    # ponytail: each page's thumbnail opens the PDF again; render them from one open file if a long book is slow here.
    for page in pages:
        try:
            if ensure_thumbnail(page, package_path=Path(library), db=db) is not None:
                landed.append(page.id)
        except Exception as exc:
            _record_source_failure(db, page.id, library, f"{type(exc).__name__}: {exc}")
        _progress_tick(library)
    if landed:
        emit_change(library, type="document.updated", document_ids=landed, actor="derivatives")


#: What a row blocked on the search model says (the blocker's short words, once; never the long sentence).
SEARCH_MODEL_BLOCKED = "Waiting for the search model"
SEARCH_MODEL_BROKEN = "The search model could not be loaded"


def wait_for_the_search_model(db, why: str, cause: BaseException | None = None) -> None:
    """The running job cannot go on: Search's model is missing or will not load. The row is BLOCKED on the model's
    download (or on the typed need when no download supplies it): the lane never picks it, never re-defers it every two
    minutes, and the blocker's end unblocks it (`activity.pane.blocked-under-its-blocker`, #6593). Raises `JobBlocked`."""
    from fichero_server.db.embed_process import is_a_load_defect
    from fichero_server.execution import jobs

    blocker = _fetch_the_search_model(db)
    words = SEARCH_MODEL_BROKEN if is_a_load_defect(why) else SEARCH_MODEL_BLOCKED
    raise jobs.JobBlocked(words, blocker) from cause


def _fetch_the_search_model(db) -> str:
    """Search's model is missing: what blocks the work. The id of its `download-model` job: one that waits, runs or is
    paused, else the latest one that ended (a FAILED download is never queued again by itself, decision 15: it stays the
    blocker and carries the fix), else a new one queued in the app. The typed need `model:embeddings:<id>` when no job
    supplies it (the files are cached and the load failed for another reason, or no download can be queued)."""
    import duckdb

    from fichero_server.db import embed_process
    from fichero_server.llm.local_models import DOWNLOAD_KIND, MODELS_BASE, enqueue_download
    from fichero_server.execution import jobs

    need = "model:embeddings:?"
    try:
        model = db._get_embedding_space().source_model_name  # the project's own model (#6122)
        subject = f"embeddings:{model}"
        need = f"model:{subject}"
        if embed_process._cached(model, str(MODELS_BASE / "embeddings")):
            return need
        found = jobs.latest_job_id(db, DOWNLOAD_KIND, subject)
        if found:
            return found
        return enqueue_download(db, "embeddings", model, started_by="automatic") or need
    except (ValueError, ImportError, OSError, duckdb.Error) as exc:  # no such model here, no cache folder, an unreadable job table: blocked on the need
        logger.warning("could not queue the search model's download: %s", exc)
        return need


def _embed_stage(doc_id: str, library: str) -> None:
    """Embed one document's text tree, flip pending → completed (#4225), and
    tick the queue-progress counter that feeds the status island.

    Emits NO per-doc ``document.updated`` change event. Embedding adds a vector
    and nothing the UI renders changes — but a per-doc frame during a bulk
    import (1,600+ pages) FLOODED the app: each event ticked the library
    revision and re-fired the in-flight ``loadChildren?level=content``, so a
    single folder click took 34s of supersede-thrash instead of 400ms (Daniel's
    console, 2026-09-06). Live progress rides the coalesced ``backend.work.*``
    queue events (every 5th + final) instead; the completed status is persisted
    and shows on the next load. Thumbnails still emit — a landed thumbnail IS a
    render change ([[user-machine-always-useful]]).
    """
    _progress_touch(library)
    try:
        opened = _open_stage_db(library, doc_id)
        if opened is None:
            return
        db, doc = opened

        # No source probe here, deliberately: this stage embeds TEXT, which it
        # reads from the database. It needs no bytes, so an unreadable file
        # must not stop a document's text from being embedded — and a document
        # with no file at all (a note, an extracted entry) is not a failure.
        # The probe belongs in the thumbnail stage, which is the one that
        # decodes, and therefore the one that can block.
        #
        # Gate the CPU-heavy embed so at most embed_concurrency() run at once —
        # keeps a bulk import from stacking multiple all-core ONNX passes and
        # pegging the machine ([[user-machine-always-useful]]).
        from fichero_server.db.embed_process import EmbedderUnavailable

        try:
            with _embed_gate:
                embed_error = _embed_document_tree(doc, db, library)
        except EmbedderUnavailable as exc:

            # Search cannot index yet (its model is missing): the row WAITS with the sentence as its reason, and comes
            # back later; the download clears it (P2, 436). Not "done", and not a count in the document's metadata.
            wait_for_the_search_model(db, str(exc), exc)

        # RE-READ before writing (manifest-drop repro, 2026-08-20): embedding
        # takes seconds, and saving the copy read at stage START resurrected
        # rows deleted in between — the stale save clobbered deleted_at. A
        # row deleted mid-stage needs no status flip at all.
        doc = db.get(Document, doc_id)
        if doc is None or getattr(doc, "deleted_at", None) is not None:
            return

        metadata = dict(doc.metadata or {})
        if embed_error:
            metadata["embedding_error"] = embed_error
        else:
            metadata.pop("embedding_error", None)
        if "derivative_error" not in metadata and doc.status == Status.pending:
            # The status model, pinned (#4225): ingest records a row as
            # `pending` and the derivative stage is what clears it. A document
            # that already moved on (failed, completed) is left alone.
            doc.status = Status.completed
        doc.metadata = metadata

        try:
            db.save(doc)
        except Exception as exc:  # pragma: no cover - defensive
            logger.error(
                "Could not persist derivative outcome for %s: %s", doc_id, exc
            )
            return
        if embed_error and LOUD.get():
            # Loud, never silent (owner 2026-11-13): the embed JOB ends failed with a plain sentence; the raw error is on the
            # document's metadata (`embedding_error`) for Copy Details. An inline call (an import's own derivative pass,
            # `generate_derivative`) records the error and goes on: the import is not the thing that failed.
            raise DerivativeFailed(f"Search could not index {doc.name}. Try again; if it fails again, the page's text may "
                                   "be unreadable.")

        # NO per-doc document.updated here — see the docstring. The bulk-embed
        # flood re-fired heavy content loads and made the UI unusable.
    finally:
        if doc_id in _counted_at_thumbnail:
            _counted_at_thumbnail.discard(doc_id)  # its thumbnail already counted this page
        else:
            _progress_tick(library)


#: One page's names draft at a time: the import's NLP job and a run's `read-names-again` can reach one page at once on
#: two lanes, and each saw no `nlp_processed_at` and drafted the same text. ponytail: striped in-process locks (a
#: hash collision only serialises two pages); the engine is one process, a second process would need a row claim.
_NLP_PAGE_LOCKS = tuple(threading.Lock() for _ in range(64))


def _nlp_stage(doc_id: str, library: str, *, after_correction: bool = False) -> None:
    # Keyed by the page alone: the two callers spell the library differently (`_library_of(db)`, `db.path.parent`).
    with _NLP_PAGE_LOCKS[hash(doc_id) % len(_NLP_PAGE_LOCKS)]:
        _nlp_stage_one_page(doc_id, library, after_correction=after_correction)


def _nlp_stage_one_page(doc_id: str, library: str, *, after_correction: bool = False) -> None:
    """Free NLP draft pass for one document (#4823): NER + SVO, written
    through the same KG writer the LLM extraction tools use, so curation
    rules apply automatically. See ``importers/nlp_draft.py`` for the design
    rationale — this function is the derivatives-queue plumbing around it,
    mirroring ``_thumbnail_stage``'s pattern (open, stage-specific work,
    re-read-before-write, error recorded in metadata, no progress-counter
    tick — only the embed stage ticks the document-progress counter today).

    Never raises. A stranded ``Status.pending`` document is re-queued
    through the SAME ``queue_derivatives`` call on library open
    (``db/manager.py``), which re-submits this stage too — no separate
    recovery path needed. Skips a document already marked
    ``nlp_processed_at``, unless ``after_correction`` and its text is no longer
    the text the draft was read from (``nlp_text_sha``; a draft from before the
    hash was kept counts as changed). Then the page's draft rows nobody touched
    are taken back through ``entity.purge_nlp_draft`` and the page is read
    again (#5361); rows a person checked, linked or annotated survive the
    purge and are marked ``text_changed_at`` for the person to look at.
    """
    import hashlib
    from fichero_server.core.timeutil import utc_now
    from fichero_server.importers.nlp_draft import run_nlp_draft

    opened = _open_stage_db(library, doc_id)
    if opened is None:
        return
    db, doc = opened

    text_sha = hashlib.sha256((doc.page_content or "").encode()).hexdigest()
    if (doc.metadata or {}).get("nlp_processed_at"):
        if not after_correction or (doc.metadata or {}).get("nlp_text_sha") == text_sha:
            return
        error, held_entities = _set_aside_draft_read_from_old_text(db, doc_id, library)
        doc = db.get(Document, doc_id)
        if doc is None or getattr(doc, "deleted_at", None) is not None:
            return
        if error:
            # Not re-read: the old draft would stand beside the new one. Visible on the page.
            doc.metadata = {**(doc.metadata or {}), "nlp_error": error}
            db.save(doc)
            return
    else:
        held_entities = []

    try:
        result = run_nlp_draft(db, doc)
    except Exception as exc:  # pragma: no cover - defensive, run_nlp_draft
        # already catches its own extraction errors; this is the outer
        # belt-and-suspenders floor so a bug here never fails the import.
        logger.warning("nlp_draft stage crashed for %s: %s", doc_id, exc)
        result = None
    _return_held_entity_ids(db, held_entities)

    # RE-READ before writing — same guard every other stage in this module
    # uses: a document deleted while this stage ran must not be resurrected
    # by saving a stage-start copy over it.
    doc = db.get(Document, doc_id)
    if doc is None or getattr(doc, "deleted_at", None) is not None:
        return

    metadata = dict(doc.metadata or {})
    if result is None:
        metadata["nlp_error"] = "NLP draft stage failed unexpectedly"
    elif result.error:
        metadata["nlp_error"] = result.error
    else:
        metadata.pop("nlp_error", None)
        metadata["nlp_processed_at"] = utc_now().isoformat()
        metadata["nlp_text_sha"] = text_sha
        # S2 (team-lead review): visible, never silent, when the per-
        # document entity cap dropped surviving draft entities.
        if result.truncated:
            metadata["nlp_truncated"] = True
        else:
            metadata.pop("nlp_truncated", None)

    if metadata != (doc.metadata or {}):
        doc.metadata = metadata
        try:
            db.save(doc)
        except Exception as exc:  # pragma: no cover - defensive
            logger.error("Could not persist NLP draft outcome for %s: %s", doc_id, exc)


def _set_aside_draft_read_from_old_text(db: "Database", doc_id: str, library: str) -> tuple[str | None, list]:
    """Before re-reading a corrected page: purge its untouched draft rows (audited, the same
    action a person can run), and mark every claim that survives -- checked, linked, or from
    another extractor -- as read from text that has since changed (#5361). Returns why the old
    draft could not be taken back (or None), and the purged entities, which
    `_return_held_entity_ids` gives their old ids back to when the re-read names them again (#8610)."""
    from fichero_server.actions.registry import ActionContext, registry
    from fichero_server.api.routes.kg.nlp_draft_purge import find_draft_only_rows
    from fichero_server.core.timeutil import utc_now
    from fichero_server.models.knowledge import KnowledgeClaim

    held = find_draft_only_rows(db, document_id=doc_id)[0]
    try:
        registry.invoke(
            db,
            "entity.purge_nlp_draft",
            {"document_id": doc_id, "dry_run": False},
            ActionContext(actor="fichero", library_path=library),
        )
    except Exception as exc:  # noqa: BLE001 -- returned: the caller records it on the page
        return f"Could not take back the names read from the old text: {exc}", []
    now = utc_now().isoformat()
    for claim in db.query(KnowledgeClaim, source_document_id=doc_id):
        metadata = dict(claim.metadata or {})
        metadata["text_changed_at"] = now
        claim.metadata = metadata
        db.save(claim)
    return None, held


def _return_held_entity_ids(db: "Database", held: list) -> None:
    """A name the re-read found again is the entity it was before: the purged entity comes back under its id and
    the claims of the entity the re-read just made move to it. A name the corrected text no longer holds stays gone."""
    from fichero_server.models.knowledge import KnowledgeEntity
    from fichero_server.workflows.tools._entity_writer import (
        _repoint_claim_entity_references,
        index_entity_removed,
        index_entity_written,
    )

    for old in held:
        made = [e for e in db.query(KnowledgeEntity, canonical_name=old.canonical_name, entity_type=old.entity_type)
                if e.id != old.id and e.merged_into_id is None]
        if not made:
            continue
        new = made[0]
        _repoint_claim_entity_references(db, duplicate_ids={new.id}, survivor_id=old.id)
        old.aliases = sorted({*(old.aliases or []), *(new.aliases or [])})
        db.delete(new)
        index_entity_removed(new.id)
        db.save(old)
        index_entity_written(old)


def generate_derivative(doc_id: str, library_path: str | Path) -> Path | None:
    """Both stages, synchronously — thumbnail then embed.

    Kept as the one-call form for direct callers and tests; the queued path
    submits the stages separately so a batch's thumbnails all land before its
    embeds start.
    """
    library = str(library_path)
    thumb = _thumbnail_stage(doc_id, library)
    _embed_stage(doc_id, library)
    return thumb


def shutdown(wait: bool = True, *, cancel_pending: bool = False) -> None:
    """Stand the stall watchdog down (engine shutdown, and at the end of a test session).

    The stages used to run on a pool whose worker threads were not daemons, so Python's exit
    JOINED them after running every queued stage: a test session that imported a folder sat at
    exit embedding pages of libraries already deleted (#5223). The stages are jobs now, on the
    scheduler's daemon threads, so exit never waits for them; a stage not yet run stays a
    `waiting` row and runs when its library next opens. The arguments are kept for callers."""
    _disarm_stall_watchdog()


def _library_of(db: "Database") -> str:
    return str(Path(db.path).parent)


def enqueue_edited_picture(db: "Database", doc_id: str) -> str:
    """Queue the job that makes a page's edited picture (a waiting job for the page is reused)."""
    from fichero_server.execution import jobs

    return jobs.enqueue(db, EDITED_KIND, doc_id)


def _edited_picture_job(db: "Database", doc_id: str) -> None:
    """Make the page's edited picture, then remake its thumbnail and, if one exists, its display picture from it."""
    from fichero_server.api.change_stream import emit_change
    from fichero_server.db.storage import _display_path, ensure_display, ensure_thumbnail, resolve_edited_source

    doc = db.get(Document, doc_id)
    if doc is None or getattr(doc, "deleted_at", None) is not None:
        return
    library = _library_of(db)
    resolve_edited_source(doc, db)
    ensure_thumbnail(doc, force=True, package_path=Path(library), db=db)
    if _display_path(doc_id, Path(library)).exists():
        ensure_display(doc, force=True, package_path=Path(library), db=db)
    emit_change(library, type="document.updated", document_ids=[doc_id], actor="derivatives")


def _thumbnail_job(db: "Database", doc_id: str) -> Path | None:
    """The thumbnail kind: the stage, and a missing original fails the job in words (#5818)."""
    thumb = _thumbnail_stage(doc_id, _library_of(db))
    doc = db.get(Document, doc_id)
    error = str((doc.metadata or {}).get("derivative_error") or "") if doc is not None else ""
    if error.endswith(MISSING_ORIGINAL_TAIL):
        raise SourceMissing(error)
    if error:
        # Loud, never silent (owner 2026-11-13): the job ends failed with a plain sentence and its fix, shown in Activity, and
        # is not run again at the next open (`queue_derivatives` skips a document whose derivative failed).
        raise DerivativeFailed(
            f"The thumbnail for {doc.name if doc is not None else 'this page'} could not be made. "
            "Try again, or open the file to check it is a readable image.")
    return thumb


def _embed_job(db: "Database", doc_id: str) -> None:
    """The embed kind: the stage, loud (a failure ends the job failed in words, owner 2026-11-13)."""
    token = LOUD.set(True)
    try:
        _embed_stage(doc_id, _library_of(db))
    finally:
        LOUD.reset(token)


def _embed_knowledge_job(db: "Database", subject: str) -> None:
    from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity

    worker = db._embed_worker()
    if subject == "entities":
        worker.embed_entities(db.all(KnowledgeEntity))  # unchanged ones are skipped inside
    else:
        worker.embed_claims(db.all(KnowledgeClaim))


def queue_knowledge_backfill(db: "Database", what: str) -> bool:
    """Queue the backfill of the vectors of `what` ("claims" or "entities", `activity.read.claims-backfill-is-a-lane-job`)
    unless one already waits or runs: once, not once per GET. Returns whether this call queued it."""
    from fichero_server.execution import jobs

    jobs.load_kinds()
    jobs._ensure(db)
    if jobs.is_queued_or_running(db, EMBED_KNOWLEDGE_KIND, what):
        return False
    jobs.enqueue(db, EMBED_KNOWLEDGE_KIND, what)
    return True


def keep_failed_embeds(db: "Database", labels: list[str], exc: Exception) -> None:
    """A refused or failed embed batch is never dropped (#8473): the lane job that embeds what has no vector is queued,
    so the records are embedded when the model frees (a busy model defers the job) and a failure ends that job with its reason."""
    for label in labels:
        logger.warning("Embed of %s records failed (%s); queued to embed again", label, exc)
        queue_knowledge_backfill(db, "entities" if label == "entity" else "claims")


_kinds_registered = False


def register_job_kinds() -> None:
    """Register the stages as job kinds. Lazily, on first use: this module is imported when the
    engine starts, and the job scheduler need not be (#3950 import budget)."""
    global _kinds_registered
    if _kinds_registered:
        return
    _kinds_registered = True
    from fichero_server.execution import jobs

    jobs.register_kind(THUMBNAIL_KIND, _thumbnail_job,
                       model=None, lane="images", name="Make thumbnails",
                       # Cheap, and what the person sees: made before the heavy local work queued
                       # after them (`activity.lane.thumbnails-first`, #5585).
                       first=True)
    jobs.register_kind(EDITED_KIND, _edited_picture_job, model=None, lane="images", name="Make edited pictures", first=True)
    jobs.register_kind(EMBED_KIND, lambda db, doc_id: _embed_job(db, doc_id),
                       model="embedder", name="Embed for search",
                       # Its own lane (#5847: the embedder is a child process): an embed beside a Kraken page must not
                       # unload Kraken's models at the end of a step and reload them for the next.
                       lane="embed")
    jobs.register_kind(EMBED_KNOWLEDGE_KIND, _embed_knowledge_job, model="embedder", name="Embed claims and entities for search",
                       lane="embed")  # the backfill a search GET or an auto-embed in a GET asks for; it embeds only what has no vector
    jobs.register_kind(NLP_KIND, lambda db, doc_id: _nlp_stage(doc_id, _library_of(db)),
                       model="spacy", name="Read names (NLP draft)",
                       lane="embed")  # a small model: runs beside the big ones, never the heavy lane
    # The import's "Processing imported pages" row (`background_jobs_snapshot`, id `derivatives`)
    # stands for these stages: its Pause and Stop reach them, its details show each (#5621, #5623).
    jobs.register_queue("derivatives", (THUMBNAIL_KIND, EMBED_KIND, NLP_KIND), "Processing imported pages")
