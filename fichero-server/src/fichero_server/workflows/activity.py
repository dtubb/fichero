"""
Activity Tracking System for Fichero Workflows.

Provides comprehensive activity logging and real-time streaming:
- Activity logging for workflow and batch events
- WebSocket streaming for real-time updates
- Query interface for historical activity
- Aggregated metrics and statistics
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections import deque
from datetime import datetime
from fichero_server.core.timeutil import utc_now
from typing import TYPE_CHECKING, Any, AsyncIterator, Optional

from fichero_server.workflows.activity_types import (
    Activity,
    ActivityFilter,
    ActivityLevel,
    ActivityStats,
    ActivityType,
)
from fichero_server.workflows import run_account
from fichero_server.workflows.activity_store import ActivityStore

if TYPE_CHECKING:
    from fichero_server.db import Database

logger = logging.getLogger(__name__)

# Re-export all public names so existing imports continue to work
__all__ = [
    "Activity",
    "ActivityFilter",
    "ActivityLevel",
    "ActivityStats",
    "ActivityStore",
    "ActivityTracker",
    "ActivityType",
    "close_activity_tracker",
    "get_activity_tracker",
]


def paused_words(workflow_name: str | None, why: str, failure_words: str = "") -> str:
    """The log line for a paused run (#8377): `why` is "user" (a person pressed Pause), "all" (Pause All holds every run) or
    "failure" (a named kind paused it; `failure_words` says which). "paused by user" is said only for a person."""
    name = f"Workflow '{workflow_name}'" if workflow_name else "Workflow"
    if why == "answer":
        return f"{name} paused for a person's answer"
    if why == "all":
        return f"{name} waiting: all runs paused (Continue All lets them go)"
    if why == "failure":
        return f"{name} paused: {failure_words}"
    return f"{name} paused by user"


def pause_why(db: "Database", run_id: str, reason: str, paused_failure: dict | None) -> tuple[str, str]:
    """(why, failure words) for a run settling as paused: "answer" (a person's answer is awaited), "failure", "all" or "user"."""
    from fichero_server.execution import jobs, pause_all  # noqa: PLC0415

    if reason != "user_requested":
        return "answer", ""
    if paused_failure:
        return "failure", str(paused_failure.get("words") or "")
    if jobs.is_paused() or pause_all.held_by_pause_all(db, run_id):
        return "all", ""
    return "user", ""


class ActivityTracker:
    """
    Central activity tracking service.

    Combines persistent storage with real-time streaming capabilities.
    """

    def __init__(self, db_path: str, max_recent: int = 1000):
        """
        Initialize activity tracker.

        Args:
            db_path: Path to DuckDB database
            max_recent: Maximum number of recent activities to keep in memory
        """
        self.store = ActivityStore(db_path)
        self._recent: deque[Activity] = deque(maxlen=max_recent)
        self._subscribers: dict[str, asyncio.Queue[Activity]] = {}
        self._running = False
        try:
            self._event_loop: asyncio.AbstractEventLoop | None = (
                asyncio.get_running_loop()
            )
        except RuntimeError:
            self._event_loop = None
        # Fire-and-forget DB saves scheduled by log() (see below) have no
        # ordering guarantee relative to a caller's immediate follow-up query
        # — a caller that needs durability before proceeding (tests asserting
        # on persisted activities, graceful shutdown) awaits
        # `wait_for_pending_saves()` instead of racing the background task.
        self._pending_save_tasks: set[asyncio.Task] = set()

    def log(
        self,
        type: ActivityType,
        message: str,
        level: ActivityLevel = ActivityLevel.INFO,
        workflow_id: Optional[str] = None,
        batch_id: Optional[str] = None,
        thread_id: Optional[str] = None,
        node_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        duration_ms: Optional[float] = None,
        error: Optional[str] = None,
    ) -> Activity:
        """
        Log an activity event.

        Returns the created Activity object.
        """
        activity = Activity(
            id=str(uuid.uuid4()),
            type=type,
            level=level,
            timestamp=utc_now(),
            message=message,
            workflow_id=workflow_id,
            batch_id=batch_id,
            thread_id=thread_id,
            node_id=node_id,
            metadata=metadata or {},
            duration_ms=duration_ms,
            error=error,
        )

        # Add to recent buffer
        self._recent.appendleft(activity)

        # Save to database (fire and forget). Tracked in _pending_save_tasks
        # so a caller that needs the write to have landed can await
        # wait_for_pending_saves() instead of assuming completion order.
        self._schedule_activity(activity)

        # Log to Python logger as well
        log_level = getattr(logging, level.value.upper(), logging.INFO)
        logger.log(log_level, f"[{type.value}] {message}")

        return activity

    def _schedule_activity(self, activity: Activity) -> None:
        """Schedule persistence and delivery on the tracker's event loop."""
        try:
            running_loop = asyncio.get_running_loop()
        except RuntimeError:
            running_loop = None

        if self._event_loop is None or self._event_loop.is_closed():
            self._event_loop = running_loop

        if self._event_loop is None:
            # A job or timer thread, and no loop to hand the save to: save it here, on this thread
            # (`activity.persists-from-any-thread`; before, the row was lost with "no running event loop").
            # Nobody can be subscribed without a loop, so there is no one to tell.
            try:
                self.store.save_now(activity)
            except Exception:  # noqa: BLE001 -- a status row must never fail the work it describes
                logger.exception("Activity could not be saved: %s", activity.message)
            return

        if self._event_loop is not running_loop:
            self._event_loop.call_soon_threadsafe(self._create_activity_tasks, activity)
            return

        self._create_activity_tasks(activity)

    def _create_activity_tasks(self, activity: Activity) -> None:
        """Create activity tasks while running on the tracker event loop."""
        save_task = asyncio.create_task(self._save_activity(activity))
        self._pending_save_tasks.add(save_task)
        save_task.add_done_callback(self._pending_save_tasks.discard)

        # Notify subscribers
        asyncio.create_task(self._notify_subscribers(activity))

    async def wait_for_pending_saves(self) -> None:
        """Wait for all in-flight fire-and-forget activity DB saves to land.

        `log()` schedules its DB write as a background task so callers are
        never blocked on activity-store I/O. That means there is no ordering
        guarantee that a just-logged activity is queryable yet. Call this
        when durability matters — before asserting on persisted activities,
        or before a graceful shutdown — to wait for every save scheduled so
        far to complete.
        """
        pending = list(self._pending_save_tasks)
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)

    async def _save_activity(self, activity: Activity) -> None:
        """Save activity to persistent storage."""
        try:
            logger.info(
                f"Saving activity to DB: {activity.type.value} - {activity.message[:50]}"
            )
            await self.store.save(activity)
            logger.info(f"Activity saved successfully: {activity.id}")
        except Exception as e:
            logger.error(f"Failed to save activity: {e}", exc_info=True)

    async def _notify_subscribers(self, activity: Activity) -> None:
        """Notify all subscribers of new activity."""
        for queue in self._subscribers.values():
            try:
                await queue.put(activity)
            except asyncio.QueueFull:
                # Drop oldest if queue is full
                try:
                    queue.get_nowait()
                    await queue.put(activity)
                except asyncio.QueueEmpty:
                    pass

    def subscribe(self, filter: Optional[ActivityFilter] = None) -> str:
        """
        Subscribe to activity stream.

        Returns subscription ID for use with unsubscribe and stream.
        """
        sub_id = str(uuid.uuid4())
        self._subscribers[sub_id] = asyncio.Queue(maxsize=100)
        return sub_id

    def unsubscribe(self, subscription_id: str) -> None:
        """Unsubscribe from activity stream."""
        if subscription_id in self._subscribers:
            del self._subscribers[subscription_id]

    async def stream(
        self,
        subscription_id: str,
        filter: Optional[ActivityFilter] = None,
    ) -> AsyncIterator[Activity]:
        """
        Stream activities for a subscription.

        Yields Activity objects as they occur.
        """
        if subscription_id not in self._subscribers:
            raise ValueError(f"Invalid subscription ID: {subscription_id}")

        queue = self._subscribers[subscription_id]

        try:
            while True:
                activity = await queue.get()

                # Apply filter if provided
                if filter:
                    if filter.types and activity.type not in filter.types:
                        continue
                    if filter.levels and activity.level not in filter.levels:
                        continue
                    if (
                        filter.workflow_id
                        and activity.workflow_id != filter.workflow_id
                    ):
                        continue
                    if filter.batch_id and activity.batch_id != filter.batch_id:
                        continue

                yield activity
        finally:
            self.unsubscribe(subscription_id)

    def get_recent(self, limit: int = 50) -> list[Activity]:
        """Get recent activities from memory buffer."""
        return list(self._recent)[:limit]

    async def query(self, filter: ActivityFilter) -> list[Activity]:
        """Query historical activities."""
        return await self.store.query(filter)

    async def get_stats(
        self,
        since: Optional[datetime] = None,
        until: Optional[datetime] = None,
    ) -> ActivityStats:
        """Get activity statistics."""
        return await self.store.get_stats(since, until)

    # Convenience methods for common activity types

    def workflow_started(
        self,
        workflow_id: str,
        thread_id: str,
        workflow_name: str,
        **metadata,
    ) -> Activity:
        """Log workflow started event."""
        return self.log(
            type=ActivityType.WORKFLOW_STARTED,
            message=f"Workflow '{workflow_name}' started",
            workflow_id=workflow_id,
            thread_id=thread_id,
            metadata={"workflow_name": workflow_name, **metadata},
        )

    def workflow_completed(
        self,
        workflow_id: str,
        thread_id: str,
        workflow_name: str,
        duration_ms: float,
        **metadata,
    ) -> Activity:
        """Log workflow completed event."""
        return self.log(
            type=ActivityType.WORKFLOW_COMPLETED,
            message=f"Workflow '{workflow_name}' completed in {duration_ms:.0f}ms",
            workflow_id=workflow_id,
            thread_id=thread_id,
            duration_ms=duration_ms,
            metadata={"workflow_name": workflow_name, **metadata},
        )

    def workflow_failed(
        self,
        workflow_id: str,
        thread_id: str,
        workflow_name: str,
        error: str,
        duration_ms: Optional[float] = None,
        failure: Optional[dict[str, Any]] = None,
        **metadata,
    ) -> Activity:
        """Log workflow failed event. `failure`: the run's `RunFailure` (`run.fail.failed-stream-event`, #6354), carried in the
        event's metadata as JSON text, since a served event's metadata values are strings; a client on the stream need not poll."""
        if failure:
            metadata["failure"] = json.dumps(failure)
        return self.log(
            type=ActivityType.WORKFLOW_FAILED,
            level=ActivityLevel.ERROR,
            message=f"Workflow '{workflow_name}' failed: {error}",
            workflow_id=workflow_id,
            thread_id=thread_id,
            error=error,
            duration_ms=duration_ms,
            metadata={"workflow_name": workflow_name, **metadata},
        )

    def workflow_cancelled(
        self,
        workflow_id: str,
        thread_id: str,
        workflow_name: Optional[str] = None,
        duration_ms: Optional[float] = None,
        **metadata,
    ) -> Activity:
        """Log workflow cancelled event (#1127).

        Emitted when a user-initiated cancellation interrupts the
        astream_events loop in the runner. Partial results (artifacts
        already written, entities/claims already extracted) are
        intentionally NOT rolled back — the comparison loop can still
        inspect what got done before the cancel. metadata may carry
        `partial_results_preserved=True` for downstream consumers
        that want to surface that to the user.
        """
        return self.log(
            type=ActivityType.WORKFLOW_CANCELLED,
            level=ActivityLevel.WARNING,
            message=(
                f"Workflow '{workflow_name}' cancelled by user"
                if workflow_name
                else "Workflow cancelled by user"
            ),
            workflow_id=workflow_id,
            thread_id=thread_id,
            duration_ms=duration_ms,
            metadata={"workflow_name": workflow_name, **metadata},
        )

    def workflow_paused(
        self,
        workflow_id: str,
        thread_id: str,
        workflow_name: Optional[str] = None,
        duration_ms: Optional[float] = None,
        why: str = "user",
        failure_words: str = "",
        **metadata,
    ) -> Activity:
        """Log workflow paused event; `why` as in `paused_words`."""
        return self.log(
            type=ActivityType.WORKFLOW_PAUSED,
            level=ActivityLevel.WARNING,
            message=paused_words(workflow_name, why, failure_words),
            workflow_id=workflow_id,
            thread_id=thread_id,
            duration_ms=duration_ms,
            metadata={"workflow_name": workflow_name, **metadata},
        )

    def workflow_resumed(
        self,
        workflow_id: str,
        thread_id: str,
        workflow_name: Optional[str] = None,
        **metadata,
    ) -> Activity:
        """Log workflow resumed event."""
        return self.log(
            type=ActivityType.WORKFLOW_RESUMED,
            message=(
                f"Workflow '{workflow_name}' resumed"
                if workflow_name
                else "Workflow resumed"
            ),
            workflow_id=workflow_id,
            thread_id=thread_id,
            metadata={"workflow_name": workflow_name, **metadata},
        )

    def workflow_deleted(
        self,
        workflow_id: str,
        thread_id: str,
        workflow_name: Optional[str] = None,
        **metadata,
    ) -> Activity:
        """Log workflow run history deletion."""
        return self.log(
            type=ActivityType.WORKFLOW_DELETED,
            message=(
                f"Workflow run '{workflow_name}' deleted"
                if workflow_name
                else "Workflow run deleted"
            ),
            workflow_id=workflow_id,
            thread_id=thread_id,
            metadata={"workflow_name": workflow_name, **metadata},
        )

    def node_started(
        self,
        workflow_id: str,
        thread_id: str,
        node_id: str,
        node_name: str,
        **metadata,
    ) -> Activity:
        """Log node started event."""
        from fichero_server.execution import jobs

        # The step's row, a child of its run's, follows the step (#5353, `activity.jobs-are-a-tree`).
        jobs.record_step(self.store.db_path, thread_id, node_id, status="running", name=node_name, reason=None)
        return self.log(
            type=ActivityType.NODE_STARTED,
            level=ActivityLevel.DEBUG,
            message=f"Node '{node_name}' started",
            workflow_id=workflow_id,
            thread_id=thread_id,
            node_id=node_id,
            metadata={"node_name": node_name, **metadata},
        )

    def node_completed(
        self,
        workflow_id: str,
        thread_id: str,
        node_id: str,
        node_name: str,
        duration_ms: float,
        **metadata,
    ) -> Activity:
        """Log node completed event."""
        from fichero_server.execution import jobs

        # The step's row, a child of its run's, follows the step (#5353, `activity.jobs-are-a-tree`).
        jobs.record_step(self.store.db_path, thread_id, node_id, status="completed", name=node_name, reason=None)
        return self.log(
            type=ActivityType.NODE_COMPLETED,
            level=ActivityLevel.DEBUG,
            message=f"Node '{node_name}' completed in {duration_ms:.0f}ms",
            workflow_id=workflow_id,
            thread_id=thread_id,
            node_id=node_id,
            duration_ms=duration_ms,
            metadata={"node_name": node_name, **metadata},
        )

    def node_failed(
        self,
        workflow_id: str,
        thread_id: str,
        node_id: str,
        node_name: str,
        error: str,
        **metadata,
    ) -> Activity:
        """Log node failed event."""
        from fichero_server.execution import jobs

        # The step's row, a child of its run's, follows the step (#5353, `activity.jobs-are-a-tree`).
        jobs.record_step(self.store.db_path, thread_id, node_id, status="failed", name=node_name, reason=error)
        return self.log(
            type=ActivityType.NODE_FAILED,
            level=ActivityLevel.ERROR,
            message=f"Node '{node_name}' failed: {error}",
            workflow_id=workflow_id,
            thread_id=thread_id,
            node_id=node_id,
            error=error,
            metadata={"node_name": node_name, **metadata},
        )

    def batch_started(
        self,
        batch_id: str,
        workflow_id: str,
        total_items: int,
        **metadata,
    ) -> Activity:
        """Log batch started event."""
        return self.log(
            type=ActivityType.BATCH_STARTED,
            message=f"Batch started with {total_items} items",
            batch_id=batch_id,
            workflow_id=workflow_id,
            metadata={"total_items": total_items, **metadata},
        )

    def batch_created(
        self,
        batch_id: str,
        workflow_id: str,
        total_items: int,
        **metadata,
    ) -> Activity:
        """Log batch created event."""
        return self.log(
            type=ActivityType.BATCH_CREATED,
            message=f"Batch created with {total_items} items",
            batch_id=batch_id,
            workflow_id=workflow_id,
            metadata={"total_items": total_items, **metadata},
        )

    def batch_completed(
        self,
        batch_id: str,
        workflow_id: str,
        total_items: int,
        completed_items: int,
        failed_items: int,
        duration_ms: float,
        **metadata,
    ) -> Activity:
        """Log batch completed event."""
        return self.log(
            type=ActivityType.BATCH_COMPLETED,
            message=f"Batch completed: {completed_items}/{total_items} successful, {failed_items} failed",
            batch_id=batch_id,
            workflow_id=workflow_id,
            duration_ms=duration_ms,
            metadata={
                "total_items": total_items,
                "completed_items": completed_items,
                "failed_items": failed_items,
                **metadata,
            },
        )

    def batch_failed(
        self,
        batch_id: str,
        workflow_id: str,
        total_items: int,
        failed_items: int,
        error: str,
        duration_ms: float | None = None,
        **metadata,
    ) -> Activity:
        """Log batch failed event."""
        return self.log(
            type=ActivityType.BATCH_FAILED,
            level=ActivityLevel.ERROR,
            message=f"Batch failed: {failed_items}/{total_items} failed",
            batch_id=batch_id,
            workflow_id=workflow_id,
            duration_ms=duration_ms,
            error=error,
            metadata={
                "total_items": total_items,
                "failed_items": failed_items,
                **metadata,
            },
        )

    def batch_paused(self, batch_id: str, workflow_id: str, **metadata) -> Activity:
        """Log batch paused event."""
        return self.log(
            type=ActivityType.BATCH_PAUSED,
            message="Batch paused",
            batch_id=batch_id,
            workflow_id=workflow_id,
            metadata=metadata,
        )

    def batch_resumed(self, batch_id: str, workflow_id: str, **metadata) -> Activity:
        """Log batch resumed event."""
        return self.log(
            type=ActivityType.BATCH_RESUMED,
            message="Batch resumed",
            batch_id=batch_id,
            workflow_id=workflow_id,
            metadata=metadata,
        )

    def batch_cancelled(self, batch_id: str, workflow_id: str, **metadata) -> Activity:
        """Log batch cancelled event."""
        return self.log(
            type=ActivityType.BATCH_CANCELLED,
            level=ActivityLevel.WARNING,
            message="Batch cancelled",
            batch_id=batch_id,
            workflow_id=workflow_id,
            metadata=metadata,
        )

    def batch_item_started(
        self,
        batch_id: str,
        thread_id: str,
        item_index: int,
        workflow_id: str | None = None,
        **metadata,
    ) -> Activity:
        """Log batch item started event."""
        return self.log(
            type=ActivityType.BATCH_ITEM_STARTED,
            level=ActivityLevel.DEBUG,
            message=f"Batch item {item_index} started",
            batch_id=batch_id,
            workflow_id=workflow_id,
            thread_id=thread_id,
            metadata={"item_index": item_index, **metadata},
        )

    def batch_item_completed(
        self,
        batch_id: str,
        thread_id: str,
        item_index: int,
        duration_ms: float,
        workflow_id: str | None = None,
        **metadata,
    ) -> Activity:
        """Log batch item completed event."""
        return self.log(
            type=ActivityType.BATCH_ITEM_COMPLETED,
            level=ActivityLevel.DEBUG,
            message=f"Batch item {item_index} completed",
            batch_id=batch_id,
            workflow_id=workflow_id,
            thread_id=thread_id,
            duration_ms=duration_ms,
            metadata={"item_index": item_index, **metadata},
        )

    def batch_item_failed(
        self,
        batch_id: str,
        thread_id: str,
        item_index: int,
        error: str,
        workflow_id: str | None = None,
        **metadata,
    ) -> Activity:
        """Log batch item failed event."""
        return self.log(
            type=ActivityType.BATCH_ITEM_FAILED,
            level=ActivityLevel.ERROR,
            message=f"Batch item {item_index} failed: {error}",
            batch_id=batch_id,
            workflow_id=workflow_id,
            thread_id=thread_id,
            error=error,
            metadata={"item_index": item_index, **metadata},
        )


# Per-library activity tracker instances
# Key: database path string, Value: ActivityTracker instance
_activity_trackers: dict[str, ActivityTracker] = {}
_tracker_lock = __import__("threading").Lock()


async def _recover_stale_runs_bg(tracker: "ActivityTracker", db_path: str) -> None:
    """Fire-and-forget coroutine: recover zombie runs for a newly-opened library.

    Called once per library when its ActivityTracker is first created (#1350).
    Any exception is caught and logged so it can never break startup or
    library-open.

    ``max_age_hours=0`` carries #2223 across from the deleted startup sweep
    (#3920): a run that died five minutes ago is still stale. The "nothing in
    this process can be in flight" assumption of #2223 broke when a library is
    CLOSED and REOPENED mid-run (close_activity_tracker + reopen recreates the
    tracker while the worker thread is alive) — that flipped LIVE runs to
    'failed' then back to 'completed' (F5/#4316). The fix keeps the zero
    cutoff but EXCLUDES every run this process is actively tracking in the
    runner registry; #4316 also widened the sweep to every non-terminal
    status ('running', 'accepted', 'paused').

    Flipping the run row is only HALF of a terminal transition. #4315 requires
    every terminal path to settle the run's documents, and process death is the
    one terminal path where no in-process finalizer can run — so the documents
    a killed run left at ``Status.processing`` used to stay there forever:
    permanent spinner, and the document could never be re-run. The sweep now
    settles them too, through the same ``finalize_run_documents`` every other
    terminal path uses (#4379).
    """
    try:
        # Runs alive in THIS process must never be flipped by the sweep.
        from fichero_server.execution.runner import _running_workflows  # noqa: PLC0415
        from fichero_server.workflows.run_status import is_terminal  # noqa: PLC0415

        live_thread_ids = tuple(
            tid
            for tid, state in list(_running_workflows.items())
            if not is_terminal(state.get("status"))
        )
        await asyncio.to_thread(run_account.hold_interrupted_runs, tracker.store.db, live_thread_ids)  # #6732
        recovered = await tracker.store.recover_stale_runs(
            max_age_hours=0, exclude_thread_ids=live_thread_ids
        )
        await _resume_quit_paused_bg(tracker, db_path)
        if recovered:
            logger.info(
                "recover_stale_runs: recovered %d stale run(s) for library %s",
                len(recovered),
                db_path,
            )
            await _settle_recovered_run_documents(recovered, db_path)
    except Exception:
        logger.exception(
            "recover_stale_runs failed for %s (ignored — library open continues)",
            db_path,
        )


async def resume_quit_paused_runs(store: Any, db: Any, thread_ids: list[str] | None = None) -> list[str]:
    """Carry on the runs the last quit paused (#5357, `activity.run.quit-pauses`) THAT THE PERSON CHOSE (`thread_ids`,
    from the launch alert's Continue, `activity.launch.nothing-starts-one-alert`): the launch itself resumes nothing
    (owner 2026-11-13; `thread_ids` None), the runs stay paused with the quit's marker for the alert to list. A run a
    person paused is never resumed here. A run the open held after the engine stopped under it (`run_account.held_at_open`)
    is resumed the same way. The marker is cleared first, so a later pause is not taken for a quit; a resume that fails
    leaves a quit-paused run paused with the reason as its error, and FAILS a held one with that reason, its rows and
    documents settled (owner 2026-11-21: only a resume that cannot proceed is failed). Returns the thread ids resumed."""
    if thread_ids is None:
        return []
    from fichero_server.api.routes.workflow_execution import core  # noqa: PLC0415
    from fichero_server.execution.runner import QUIT_PAUSED_ERROR  # noqa: PLC0415

    from fichero_server.execution.runner import _running_workflows  # noqa: PLC0415

    resumed: list[str] = []
    for run in await store.list_workflow_runs(statuses=["paused"], limit=500):
        held = run_account.held_at_open(run.error)
        if run.thread_id not in thread_ids or not (run.error == QUIT_PAUSED_ERROR or held) or _running_workflows.get(
                run.thread_id, {}).get("status") in ("accepted", "running"):  # winding down here: not yet resumable
            continue
        await store.update_workflow_run(run.thread_id, error="Resumed after the app reopened")
        try:
            await core.resume_workflow(run.thread_id, None, db=db)
        except Exception as exc:  # noqa: BLE001 -- the run says why; the launch goes on
            if held:
                await asyncio.to_thread(_fail_held_run, db, run.thread_id, f"Could not resume after the engine stopped: {exc}")
            else:
                await store.update_workflow_run(run.thread_id, error=f"Could not resume after the app reopened: {exc}")
            continue
        resumed.append(run.thread_id)
    return resumed


def _fail_held_run(db: Any, thread_id: str, reason: str) -> None:
    """A held run whose resume cannot proceed ends failed with `reason`: its record, its rows, and its documents released."""
    from fichero_server.execution import jobs  # noqa: PLC0415
    from fichero_server.workflows import activity_store  # noqa: PLC0415

    activity_store.mark_run_failed(db, thread_id, reason)
    jobs.fail_run_rows(db, thread_id, reason)
    run_account.forget(thread_id)
    from fichero_server.execution.runner import on_background_loop  # noqa: PLC0415

    on_background_loop(_settle_recovered_run_documents([thread_id], str(db.path)))


async def _resume_quit_paused_bg(tracker: "ActivityTracker", db_path: str) -> None:
    from pathlib import Path  # noqa: PLC0415

    from fichero_server.db.manager import db_manager  # noqa: PLC0415

    await resume_quit_paused_runs(tracker.store, db_manager.get_database(Path(db_path).parent))  # resumes nothing: lists


async def _settle_recovered_run_documents(
    thread_ids: list[str], db_path: str
) -> None:
    """Release the documents stranded by each run the sweep just failed (#4379).

    Per-run isolation is deliberate: one run with an unreadable checkpoint must
    not stop the others from being settled. The whole helper is best-effort for
    the same reason the sweep is — a recovery pass must never break
    library-open — but every skip is logged by name, so a document left
    spinning is always traceable to a run rather than silently dropped.
    """
    from pathlib import Path  # noqa: PLC0415

    from fichero_server.db.manager import db_manager  # noqa: PLC0415
    from fichero_server.workflows.completion import (  # noqa: PLC0415
        RECOVERED_REASON,
        settle_documents_for_dead_run,
    )

    # The tracker's db_path is the library's `fichero.duckdb`; the manager is
    # keyed by the enclosing `.fichero` package. This returns the ALREADY-OPEN
    # shared Database for the library the sweep just ran against — never a
    # second read-write connection, which DuckDB would refuse.
    db = db_manager.get_database(Path(db_path).parent)

    for thread_id in thread_ids:
        try:
            await settle_documents_for_dead_run(
                db,
                thread_id,
                "failed",
                workflow_run={
                    "thread_id": thread_id,
                    "result": {
                        "status": "failed",
                        "reason": RECOVERED_REASON,
                    },
                },
            )
        except Exception:
            logger.exception(
                "settle documents for recovered run %s failed (run is still "
                "marked failed; its documents may remain at 'processing')",
                thread_id,
            )


def get_activity_tracker(db_path: Optional[str] = None) -> ActivityTracker:
    """Get or create activity tracker for a library.

    Each library has its own ActivityTracker storing activities in that
    library's database. This ensures activity data is kept with the library.

    Args:
        db_path: Path to the library's database file. REQUIRED for proper
                 per-library tracking. If None, falls back to app database
                 (not recommended).

    Returns:
        ActivityTracker instance for the specified library
    """
    if db_path is None:
        # Fallback to app database - not ideal but maintains backward compatibility
        from fichero_server.db.app import get_db_path

        db_path = get_db_path()
        logger.warning(
            "get_activity_tracker() called without db_path - using app database. "
            "Activity data should be stored per-library."
        )

    # Ensure we're using the string path
    db_path = str(db_path)
    # DEBUG, not INFO (2026-08-10): this fired per stream (re)subscription and
    # was the loudest line in a quiet log.
    logger.debug(f"get_activity_tracker called with db_path: {db_path}")

    with _tracker_lock:
        if db_path not in _activity_trackers:
            logger.info(f"Creating NEW ActivityTracker for: {db_path}")
            tracker = ActivityTracker(db_path)
            _activity_trackers[db_path] = tracker
            # Recover stale 'running' rows left by a previous crash/restart (#1350).
            # Fire-and-forget: wrap in try/except so a DB error never blocks
            # library-open or startup.
            try:
                # On the engine's one background loop (Fable review #15), not on whatever loop is running here: a recipe
                # step's `asyncio.run` ends with its step and cancels the sweep half-way, and with no loop at all the
                # sweep used to be skipped. `on_background_loop` also starts the sweep free of a GET's mark.
                from fichero_server.execution.runner import on_background_loop

                on_background_loop(_recover_stale_runs_bg(tracker, db_path))
            except Exception:
                logger.exception(
                    "recover_stale_runs scheduling failed for %s (ignored)", db_path
                )
        else:
            logger.debug(f"Reusing existing ActivityTracker for: {db_path}")
        tracker = _activity_trackers[db_path]
    # A WAL this process set aside when it opened the file: one Activity note, once per file (#8775).
    from fichero_server.core.duckdb_session import take_wal_set_aside_activity

    if (aside_note := take_wal_set_aside_activity(db_path)) is not None:
        tracker.log(ActivityType.SYSTEM_WARNING, aside_note, level=ActivityLevel.WARNING)
    return tracker


def close_activity_tracker(db_path: str) -> None:
    """Close and remove activity tracker for a library.

    Call when closing a library to clean up resources.
    """
    with _tracker_lock:
        if db_path in _activity_trackers:
            del _activity_trackers[db_path]
            logger.info(f"Closed ActivityTracker for: {db_path}")
