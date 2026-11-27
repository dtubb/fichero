"""Background workflow execution engine.

Contains:
- In-memory workflow state tracking
- Python code generation for workflows
- Background runner that streams SSE events
"""

from __future__ import annotations

import json
import logging
import queue
import re
import threading
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TYPE_CHECKING

from fichero_server.db import Database
from fichero_server.execution.cancellation import (
    WorkflowCancelled,
    WorkflowPaused,
    cancellation_requested,
    clear_cancellation,
    clear_pause,
    pause_requested,
)
from fichero_server.execution.run_log import BoundedLog, bounded_final_state
from fichero_server.models import Workflow
from fichero_server.workflows.activity import get_activity_tracker
from fichero_server.workflows.run_account import partial_words
from fichero_server.workflows.run_steps import close_open_steps

logger = logging.getLogger(__name__)

# NOTE: builder / runtime are imported at CALL time, not here (#3950). Between
# them they pull langgraph (via workflows.checkpointer) and every tool. This
# module is reachable from api/routes/workflow_execution at engine startup, so
# those imports ran before the HTTP socket was ever bound.
if TYPE_CHECKING:  # pragma: no cover - import-time typing only
    # The route schemas are imported where they are used, not here: importing any route module imports api.main
    # first (#3950), which imports the routes that import this module, so a cold `import runner` (the library
    # open marking runs interrupted, #5608) found this module half made (#5645).
    from fichero_server.api.routes.workflow_execution.schemas import ExecuteWorkflowRequest
    from fichero_server.llm.usage import UsageTotals
    from fichero_server.workflows.builder import SystemicErrorDetected


def file_duration_ms(entry: dict, now: datetime) -> float:
    """How long a file really took, in ms: from when it got its slot (`running_at`), else from `started_at`.
    Every file of a fan-out starts at once and most wait for a slot, so counting from `started_at` showed the
    run's cumulative time as each file's (6,541,168 ms for one file, #6178)."""
    since = datetime.fromisoformat(entry.get("running_at") or entry["started_at"])
    return (now - since).total_seconds() * 1000


#: A step's pages climbing over a run is a bug even with every test green (owner's north star, #6236; the M4 run went
#: 1 s -> 300 s a page). The median of a node's last CLIMB_PAGES pages past CLIMB_FACTOR times its first ones, and a
#: second or more slower, says so once; the node then takes a new baseline, so a further climb says so again. Kept per
#: node for the process, so a run split into folder batches is one series. Bounded: 2 x CLIMB_PAGES times a node.
CLIMB_PAGES = 10
CLIMB_FACTOR = 3.0
_PAGE_TIMES: dict[str, tuple[list[float], deque[float]]] = {}


def note_page_time(node_id: str, ms: float, node_name: str) -> None:
    from statistics import median

    first, recent = _PAGE_TIMES.setdefault(node_id, ([], deque(maxlen=CLIMB_PAGES)))
    if len(first) < CLIMB_PAGES:
        first.append(ms)
        return
    recent.append(ms)
    if len(recent) < CLIMB_PAGES:
        return
    base, now = median(first), median(recent)
    if now > CLIMB_FACTOR * base and now - base > 1000:
        logger.warning("per-page time climbing: %s now takes %.1f s a page (median of its last %d), %.1f s at its "
                       "start: something grows with the run", node_name, now / 1000, CLIMB_PAGES, base / 1000)
        _PAGE_TIMES.pop(node_id, None)


def build_graph(*args, **kwargs):
    """Build a workflow graph, importing the builder on first call.

    A passthrough wrapper, NOT a deferred import inside the caller, and that is
    deliberate: tests do `monkeypatch.setattr(runner, "build_graph", fake)` and
    the call site resolves `build_graph` as a module global. Importing it
    locally inside `_run_workflow_in_background` would bind a LOCAL name that
    shadows the patched global — the fake would be silently ignored and those
    tests would still pass while exercising the real builder. Keeping the name
    a module attribute preserves that seam exactly (#3950).
    """
    from fichero_server.workflows.builder import build_graph as _build_graph  # noqa: PLC0415

    return _build_graph(*args, **kwargs)


# Passthrough wrappers for the runtime entry points (#3950).
#
# Deferring these imports must not remove them as MODULE ATTRIBUTES: tests
# patch `fichero_server.execution.runner.<name>`, which requires (1) the attribute to exist for
# mock.patch to find, and (2) the call site to resolve it as a module GLOBAL so
# the patch actually takes effect. A function-local import at the call site
# satisfies neither — it would let those tests pass while silently running the
# real runtime. A module __getattr__ satisfies only (1), since LOAD_GLOBAL
# inside this module never consults it. Hence wrappers.


def to_workflow_def(*args, **kwargs):
    """Passthrough to fichero_server.workflows.runtime.to_workflow_def; imports it on first call (#3950)."""
    from fichero_server.workflows.runtime import to_workflow_def as _impl  # noqa: PLC0415

    return _impl(*args, **kwargs)


def create_compiled_app(*args, **kwargs):
    """Passthrough to fichero_server.workflows.runtime.create_compiled_app; imports it on first call (#3950)."""
    from fichero_server.workflows.runtime import create_compiled_app as _impl  # noqa: PLC0415

    return _impl(*args, **kwargs)


def build_initial_state(*args, **kwargs):
    """Passthrough to fichero_server.workflows.runtime.build_initial_state; imports it on first call (#3950)."""
    from fichero_server.workflows.runtime import build_initial_state as _impl  # noqa: PLC0415

    return _impl(*args, **kwargs)


__all__ = [
    "WorkflowEventHub",
    "_classify_provider_error",
    "_detect_empty_text_output",
    "_generate_workflow_python_code",
    "_get_workflow_state",
    "_is_internal_langchain_node",
    "_exit_node_expectations",
    "_missing_exit_nodes",
    "_unrouted_exit_nodes",
    "_unsatisfied_exit_nodes",
    "_remove_workflow_state",
    "_run_workflow_in_background",
    "_set_workflow_state",
    "_systemic_failure_message",
]

# =============================================================================
# Background Task State
# =============================================================================

# Key: thread_id, Value: dict with workflow state and a WorkflowEventHub
# for events (the workflow runs on a worker thread — #1000)
_running_workflows: dict[str, dict[str, Any]] = {}
_RUNNING_WORKFLOWS_LIMIT = 100
_EXITED_WORKFLOW_STATUSES = {"completed", "failed", "cancelled"}


def refused_event(thread_id: str, workflow_id: str) -> Any:
    """The single `refused` stream event of a run paused at a cloud spend cap (`ai.cloud.hand-run-refused-before-it-starts`, #6349):
    `data` is the typed refusal (words, figures, fixes) the engine kept when it asked the run to pause; None for any other pause."""
    from fichero_server.api.routes.workflow_execution.schemas import SSEEvent  # noqa: PLC0415
    from fichero_server.llm import spend  # noqa: PLC0415

    refusal = (spend.stopped_at_cap([thread_id]) or {}).get("refusal")
    return SSEEvent(event="refused", thread_id=thread_id, workflow_id=workflow_id, data=refusal) if refusal else None


class WorkflowEventHub:
    """Fan-out pub/sub for a single workflow thread's SSE events (#2546).

    Previously ``state["events"]`` was a bare ``queue.Queue`` and the SSE
    endpoint drained it with a destructive ``.get()``. That made the stream
    **single-consumer**: whichever subscriber drained first stole the events,
    so a *second* concurrent subscriber (e.g. the Workflow editor that
    launched the run AND the Activity panel watching it) was starved — its
    live progress sat at 0%% and its log stayed empty. A subscriber that
    connected *late* (after the producer had pushed early events that another
    consumer already drained) likewise got nothing.

    This hub keeps the producer interface identical — the runner still calls
    ``.put(event)`` from its worker thread — but every SSE subscriber gets its
    OWN queue via ``.subscribe()`` and receives EVERY event. A bounded replay
    buffer lets a late subscriber catch up on what it missed. ``put(None)``
    (the existing end-of-stream sentinel) closes the hub; subscribers that
    connect after close still receive the full replay followed by the
    sentinel so their generator terminates cleanly.

    Thread-safe: the producer runs on a dedicated worker thread (#1000) and
    subscribers drain from the API event loop via ``run_in_executor``.
    """

    # Cap the replay buffer so a thousands-of-files run (each file emits
    # file_start/file_complete + log lines) can't grow it without bound. A
    # late subscriber still gets file_total/progress from recent file events,
    # which is what the live progress bar needs.
    _REPLAY_LIMIT = 2000

    def __init__(self, replay_limit: int | None = None) -> None:
        self._lock = threading.Lock()
        self._subscribers: list["queue.Queue"] = []
        self._buffer: list[Any] = []
        # The run's record (#5376, `activity.run.record-keeps-all-history`): every event but the log lines, in order, for
        # the saved timeline; `_buffer_seq` numbers the replay window so the two merge. ponytail: no cap, an event is
        # a few hundred bytes and a 10,000-page run emits tens of thousands; cap if a run ever outgrows memory.
        self._seq = 0
        self._buffer_seq: list[int] = []
        self._record: list[tuple[int, Any]] = []
        self._closed = False
        self._replay_limit = (
            replay_limit if replay_limit is not None else self._REPLAY_LIMIT
        )

    def put(self, event: Any) -> None:
        """Publish an event to every subscriber and the replay buffer.

        ``None`` is the end-of-stream sentinel: it closes the hub and is
        broadcast so active subscribers terminate, but it is NOT retained in
        the replay buffer (it is re-appended on subscribe-after-close).
        """
        with self._lock:
            if event is None:
                self._closed = True
            else:
                self._seq += 1
                self._buffer.append(event)
                self._buffer_seq.append(self._seq)
                if getattr(event, "event", None) != "log":
                    self._record.append((self._seq, event))
                if len(self._buffer) > self._replay_limit:
                    # Drop oldest; keep the most recent window.
                    del self._buffer[: -self._replay_limit]
                    del self._buffer_seq[: -self._replay_limit]
            for subscriber in self._subscribers:
                subscriber.put(event)

    def is_closed(self) -> bool:
        """Whether the end-of-stream sentinel has already been published."""
        with self._lock:
            return self._closed

    def subscribe(self) -> "queue.Queue":
        """Register a new subscriber and return its private queue.

        The queue is pre-loaded with the replay buffer so a late subscriber
        catches up on events it missed. If the run already finished, the
        end-of-stream sentinel is appended after the replay.
        """
        sub: "queue.Queue" = queue.Queue()
        with self._lock:
            for event in self._buffer:
                sub.put(event)
            if self._closed:
                sub.put(None)
            else:
                self._subscribers.append(sub)
        return sub

    def unsubscribe(self, sub: "queue.Queue") -> None:
        """Remove a subscriber (on SSE disconnect) so we stop feeding it."""
        with self._lock:
            try:
                self._subscribers.remove(sub)
            except ValueError:
                pass

    def snapshot(self) -> list[Any]:
        """Return the currently buffered replay events."""
        with self._lock:
            return list(self._buffer)

    def record(self) -> list[Any]:
        """The run's whole record in order: every step and page event from the start, and the log lines still in the
        replay window (#5376)."""
        with self._lock:
            merged = dict(self._record)
            merged.update(zip(self._buffer_seq, self._buffer))
            return [merged[k] for k in sorted(merged)]


def _get_workflow_state(thread_id: str) -> dict[str, Any] | None:
    """Get the current state of a running workflow."""
    return _running_workflows.get(thread_id)


#: A run in one of these is reading its pages now. A paused run is not: it reads nothing until resumed, so a new run
#: on its pages reads them (#5848, review 259).
LIVE_RUN_STATUSES = ("accepted", "running")

#: Held from the check for a live read to the run's registration, by `start_run` (the loop) and a recipe step (a
#: worker thread), so two starts on the same pages cannot both pass the check.
LIVE_CHECK_LOCK = threading.Lock()


def reader_key(workflow: Workflow, request: ExecuteWorkflowRequest) -> str:
    """What reads the pages: every node's tool and settings plus the run's provider and model. A run with another
    reader (Kraken model B beside a run with model A) is a different read, never joined (#5848, review 259)."""
    import hashlib  # noqa: PLC0415

    nodes = [[n.get("id"), n.get("tool"), n.get("config")] for n in workflow.nodes]
    raw = json.dumps([nodes, request.provider_override, request.model_override], sort_keys=True, default=str)
    return hashlib.sha1(raw.encode()).hexdigest()  # noqa: S324 -- a comparison key, not a secret


def live_run_reading(db_path: str, workflow_id: str, documents: list[str] | None, reader: str, *,
                     exclude: str | None = None) -> tuple[str, set[str]] | None:
    """(the thread id of a live run of `workflow_id` reading with the same `reader` in this project, which of
    `documents` it reads), else None (#5848): a second run joins what a live one reads and reads the rest itself.
    A run records its pages as `documents`; one that recorded none is not matched."""
    wanted = set(documents or [])
    if not wanted:
        return None
    for thread_id, state in list(_running_workflows.items()):
        if (thread_id != exclude and state.get("db_path") == db_path and state.get("workflow_id") == workflow_id
                and state.get("reader") == reader and state.get("status") in LIVE_RUN_STATUSES):
            covered = wanted & set(state.get("documents") or ())
            if covered:
                return thread_id, covered
    return None


def close_all_event_hubs_for_shutdown() -> int:
    """End every live workflow SSE stream so uvicorn can drain and exit.

    The workflow SSE generator is ``while True`` around a blocking
    ``subscriber.get(timeout=60)``: it emits keepalives forever and NEVER ends
    on its own, because a run's stream is long-lived by design. uvicorn's
    graceful shutdown waits for open connections to close, so a single live
    subscriber blocked the drain indefinitely — and the app then SIGKILLs the
    child after a 2-second SIGTERM grace
    (``EmbeddedBackendService+Lifecycle.swift``). Twelve engine spawns in one
    session, each preceded by::

        INFO:     Shutting down
        INFO:     Waiting for connections to close. (CTRL+C to force quit)

    Every one of those kills orphaned an in-flight run with no terminal event,
    leaving the zombie ``workflow_runs`` rows that #4554's recovery then failed
    to clean. The drops, the orphaned spinners and the recovery failure are one
    causal chain, and it starts here.

    ``put(None)`` is the hub's EXISTING end-of-stream sentinel, so the
    generator's ``if event is None: break`` fires immediately and the response
    completes. Clients already treat a stream that ends without a terminal
    frame as "reconcile against the persisted record" (#4346/#4349/#4457), so
    this uses a path they handle rather than inventing a new one.

    The change-stream SSE already participates in shutdown via
    ``signal_sse_shutdown``; the workflow stream simply never did.

    Returns the number of hubs closed, so the caller can log it.
    """
    closed = 0
    for state in list(_running_workflows.values()):
        hub = state.get("events")
        if isinstance(hub, WorkflowEventHub) and not hub.is_closed():
            hub.put(None)
            closed += 1
    return closed


#: The reason a quit records on the runs it pauses; the next launch resumes the runs that carry it (#5357).
QUIT_PAUSED_ERROR = "Paused: the app quit"
#: How long a quit waits for paused runs to reach their boundary (the app kills the engine soon after).
BOUNDARY_GRACE_SECONDS = 1.0


async def pause_live_runs_for_shutdown() -> int:
    """Quit pauses the runs in flight, they do not fail (#5357, `activity.run.quit-pauses`): each live run that has a
    checkpoint on disk is asked to pause (the pause request every run checks at its boundary, so it settles as `paused`
    through its own path) and is recorded `paused` here as the fallback for a worker that does not reach a boundary
    before the process ends. A run with no checkpoint yet has nothing to resume from and is left for the reopen sweep.
    Returns how many."""
    import asyncio  # noqa: PLC0415
    import time  # noqa: PLC0415

    if not _running_workflows:
        return 0  # no run is tracked: the checkpointer import below loads langgraph, seconds of a quit (#7105)

    from fichero_server.execution.cancellation import pause_requested, request_pause  # noqa: PLC0415
    from fichero_server.workflows.checkpointer import AsyncDuckDBCheckpointer  # noqa: PLC0415

    asked: list[str] = []
    checkpointers: dict[str, AsyncDuckDBCheckpointer] = {}
    try:
        for thread_id, state in list(_running_workflows.items()):
            db_path = state.get("db_path")
            if not db_path or state.get("status") not in ("accepted", "running"):
                continue
            if db_path not in checkpointers:
                checkpointers[db_path] = AsyncDuckDBCheckpointer.from_db_path(db_path)
            saved = await checkpointers[db_path].aget_tuple(
                {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}})
            if saved is None:
                continue
            # A pause the person already asked for is theirs: no marker, so the next open leaves it for Resume.
            by_person = pause_requested(thread_id)
            request_pause(thread_id)
            await get_activity_tracker(db_path).store.update_workflow_run(
                thread_id=thread_id, status="paused", error=None if by_person else QUIT_PAUSED_ERROR)
            asked.append(thread_id)
    finally:
        for checkpointer in checkpointers.values():
            checkpointer.__exit__(None, None, None)  # closes its own connection under its lock
    # Give the workers their boundary: the app kills the engine after a short grace, so the wait is bounded, and a
    # worker that has not stopped by then is covered by the `paused` record written above.
    deadline = time.monotonic() + BOUNDARY_GRACE_SECONDS
    while time.monotonic() < deadline and any(
            _running_workflows.get(t, {}).get("status") in ("accepted", "running") for t in asked):
        await asyncio.sleep(0.05)
    return len(asked)


def _workflow_event_timeline(events: WorkflowEventHub) -> list[dict[str, Any]]:
    """Serialize the buffered SSE events for run replay."""
    timeline: list[dict[str, Any]] = []
    for event in events.record():
        if event is None:
            continue
        timeline.append(event.model_dump(mode="json"))
    return timeline


def _set_workflow_state(thread_id: str, state: dict[str, Any]) -> None:
    """Update the state of a running workflow."""
    from fichero_server.workflows.run_account import run_started

    run_started(thread_id)  # a run (again) on this thread: a close before it no longer holds its record (#5608)
    _running_workflows[thread_id] = state
    _cap_workflow_state_registry()


def _cap_workflow_state_registry() -> None:
    """Bound the in-memory workflow state registry."""
    while len(_running_workflows) > _RUNNING_WORKFLOWS_LIMIT:
        # Only a run that has exited is dropped: a live one is never evicted
        # (`activity.run.live-run-never-evicted`, #5376), or the reopen sweep fails it.
        evict_id = next(
            (
                tid
                for tid, state in _running_workflows.items()
                if state.get("status") in _EXITED_WORKFLOW_STATUSES
            ),
            None,
        )
        if evict_id is None:
            return
        _running_workflows.pop(evict_id, None)


def _remove_workflow_state(thread_id: str) -> None:
    """Remove a workflow from tracking (after completion)."""
    _running_workflows.pop(thread_id, None)


# Internal LangChain LCEL runnables whose on_chain_start / on_chain_end
# events should NOT surface to the SSE workflow stream. (#1002)
#
# LangChain composes a single user-authored "Catalogue / Extract All"
# node out of ~10 internal Runnable nodes (RunnableSequence,
# RunnableLambda, RunnableParallel<…>, RunnableAssign<…>,
# RunnableWithFallbacks). Each fires its own start/end event ~doubling
# (with the paired log SSE) the wire volume per user node. The frontend
# already filters them out via ``activityHumanNodeName()``; we drop
# them at the source so we're not paying for the round trip.
_INTERNAL_LANGCHAIN_NAME_PREFIXES: tuple[str, ...] = ("Runnable",)


def _is_internal_langchain_node(name: str) -> bool:
    """Return True for framework-internal LCEL runnables.

    Catches ``RunnableSequence``, ``RunnableLambda``,
    ``RunnableParallel<parsed,parsing_error>``,
    ``RunnableAssign<parsed,parsing_error>``, and
    ``RunnableWithFallbacks`` — every Runnable subclass LangChain
    composes inside a single user-authored workflow node. (#1002)
    """
    return name.startswith(_INTERNAL_LANGCHAIN_NAME_PREFIXES)


def _typed_failure(exc: BaseException | None) -> dict[str, Any] | None:
    """A failure's category from the exception the runtime raised, never from its message
    (`runtime.errors-are-typed`, #5353): memory, unavailable in this build, a model that is not here,
    egress refused, quota. None for an exception with no type of its own (the message words decide then)."""
    if exc is None:
        return None
    from fichero_server.execution.throttle import MemoryShortError
    from fichero_server.llm import (
        AppleUnavailableError, LocalOnlyViolationError, ProviderQuotaError,
    )
    from fichero_server.llm.local_inference import (
        LocalInferenceRuntimeMissingError, LocalModelMemoryUnavailableError, LocalModelNotInstalledError,
    )

    if isinstance(exc, ProviderQuotaError):
        return {"category": "quota", "message": "Provider quota or rate limit reached.",
                "action": "Top up account or switch provider/model."}
    from fichero_server.llm.spend import CloudSpendRefusedError

    if isinstance(exc, CloudSpendRefusedError):  # a cap refused the call (`ai.cloud.one-typed-refusal`): the fixes ride along
        out: dict[str, Any] = {"category": "spend_refused", "message": "A cloud spend cap refused this call.",
                               "action": "Raise the cap, or run past it once."}
        if exc.refusal is not None:
            out["refusal"] = exc.refusal.model_dump()
        return out
    if isinstance(exc, LocalOnlyViolationError):
        out = {"category": "egress_refused", "message": "This project keeps its pages on this Mac.",
               "action": "Allow cloud models for the project (one click, recorded), or choose a model on this Mac."}
        if getattr(exc, "refusal", None) is not None:
            out["refusal"] = exc.refusal.model_dump()
        return out
    if isinstance(exc, (MemoryShortError, LocalModelMemoryUnavailableError)):
        return {"category": "memory", "message": "This Mac does not have the memory for this model now.",
                "action": "Close other work, or choose a smaller model."}
    if isinstance(exc, LocalModelNotInstalledError):
        return {"category": "model_missing", "message": "The model is not downloaded to this Mac.",
                "action": "Download it in Settings, or choose another model."}
    if isinstance(exc, (LocalInferenceRuntimeMissingError, AppleUnavailableError)):
        return {"category": "unavailable_in_this_build", "message": "This runtime is not available in this build or on this Mac.",
                "action": "Choose another model or runtime."}
    return None


def _classify_provider_error(error_text: str, exc: BaseException | None = None) -> dict[str, Any]:
    """Classify provider-facing failures into stable UI categories (#732). The exception's own type decides
    first (`_typed_failure`); its message words only when it has none."""
    typed = _typed_failure(exc)
    if typed is not None:
        return _with_kind(typed, exc, error_text)
    return _with_kind(_classify_by_words(error_text), exc, error_text)


def _with_kind(category: dict[str, Any], exc: BaseException | None, error_text: str) -> dict[str, Any]:
    """The legacy category, plus the `kind` the one table (`llm/failure.classify`) gives the same failure, so a page's reason
    and the run's agree."""
    from fichero_server.llm.failure import classify

    return {**category, "kind": classify(exc, error_text or "").kind}


def _run_failure(exc: BaseException | None, text: str, workflow: Any, *, done: int | None = None, total: int | None = None) -> dict[str, Any]:
    """The failure a run that ended failed carries (`llm/failure.classify`), as the JSON the run row, the status route, the jobs
    list and the stream serve. Never raises: a run's end must not fail over its explanation."""
    from fichero_server.llm.failure import classify

    try:
        return classify(exc, text, step=getattr(workflow, "name", None), provider=getattr(workflow, "provider", None),
                        model=getattr(workflow, "model", None), done=done, total=total).model_dump(mode="json")
    except Exception:  # noqa: BLE001
        logger.exception("could not classify the run's failure")
        return {}


def _classify_by_words(error_text: str) -> dict[str, Any]:
    text = (error_text or "").lower()

    # Before any provider category: failures that are about the FILES, not
    # the provider ("Provider quota reached" for iCloud-evicted pages sent
    # a user to top up an account that was never called, 2026-08-27).
    if any(token in text for token in ("stored in icloud", "not downloaded locally", ".icloud", "is in icloud")):
        return {
            "category": "file_unavailable",
            "message": "Source files are not available locally.",
            "action": "Copy the pages into the project, or download them from iCloud in Finder, then run again.",
        }
    # #5019: a plain missing file is NOT an iCloud eviction; say only what is known.
    if "no such file" in text or "file not found" in text:
        # #5019: name the file and the folder the engine could not reach; an empty path names nothing.
        found = re.search(r"['\"]([^'\"]+)['\"]", error_text or "")
        where = ""
        if found:
            folder, _, name = found.group(1).rpartition("/")
            where = f" ({name} in {folder})" if folder else f" ({name})"
        return {
            "category": "file_unavailable",
            "message": f"A source file could not be found at its recorded location{where}.",
            "action": "Check the file still exists there (moved, renamed or folder access lost) and re-run.",
        }
    if any(token in text for token in ("402", "429", "insufficient_quota", "quota", "rate limit", "rate_limit")):
        return {
            "category": "quota",
            "message": "Provider quota or rate limit reached.",
            "action": "Top up account or switch provider/model.",
        }
    if any(token in text for token in ("401", "403", "unauthorized", "invalid api key", "forbidden", "api key")):
        return {
            "category": "auth",
            "message": "Provider authentication failed.",
            "action": "Update API key in Settings.",
        }
    if any(token in text for token in ("404", "model_not_found", "model not found", "unknown model")):
        return {
            "category": "model_not_found",
            "message": "Requested model is unavailable on this provider.",
            "action": "Choose a different model.",
        }
    if any(token in text for token in ("dns", "connection", "timeout", "timed out", "network", "unreachable")):
        return {
            "category": "network",
            "message": "Could not reach provider service.",
            "action": "Check connectivity and provider status.",
        }
    if re.search(r"\b5\d\d\b", text) or "internal server error" in text:
        return {
            "category": "server",
            "message": "Provider service error.",
            "action": "Retry later or switch provider.",
        }
    return {
        "category": "unknown",
        "message": "Provider call failed.",
        "action": "Inspect detailed error and retry.",
    }


# Per-file token assumptions for the pre-flight estimate — the SAME defaults the
# estimate-cost route prices with (WorkflowCostEstimateRequest), so the figure
# stored at run start is the estimate the bar showed, now paired with the actual.
_ESTIMATE_INPUT_TOKENS_PER_FILE = 1200
_ESTIMATE_OUTPUT_TOKENS_PER_FILE = 300


def _estimate_run_cost(workflow: Workflow, resolved_count: int) -> float | None:
    """A single per-run cost estimate, computed at run START.

    Anchored on the run's FIRST paid model — the nodes here already carry the
    run-level override, so this is the model the run will really call — priced
    over the RESOLVED page count with the estimate route's per-file token
    assumptions. Stored beside ``run_usage`` so the run row carries
    "est → actual" as one fact.

    None when the anchor model cannot be priced (unpriced) — never a stand-in
    zero. Never raises: a run must not fail because its cost could not be
    estimated.
    """
    try:
        from fichero_server.llm import resolve_model_alias_for_capability
        from fichero_server.workflows.model_comparison import estimate_cost
        from fichero_server.workflows.validation import node_uses_llm

        count = max(1, int(resolved_count or 0))
        for node in getattr(workflow, "nodes", None) or []:
            if not node_uses_llm(node):
                continue
            config = node.get("config") if isinstance(node, dict) else {}
            config = config if isinstance(config, dict) else {}
            provider = (
                node.get("provider_name")
                or config.get("provider_name")
                or workflow.provider
            )
            model = (
                node.get("model_name")
                or config.get("model_name")
                or workflow.model
            )
            try:
                resolved_provider, resolved_model = (
                    resolve_model_alias_for_capability(
                        str(provider or ""),
                        str(model or ""),
                        required_capability=None,
                    )
                )
            except Exception:
                # An unconfigured tier is a real answer: try the next node
                # rather than guessing a model the run would not use.
                continue
            if not resolved_model:
                continue
            return estimate_cost(
                resolved_model,
                count * _ESTIMATE_INPUT_TOKENS_PER_FILE,
                count * _ESTIMATE_OUTPUT_TOKENS_PER_FILE,
            )
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("run cost estimate failed: %s", exc)
    return None


def _systemic_failure_message(e: "SystemicErrorDetected") -> tuple[str, dict[str, str]]:
    """Build a user-facing workflow failure message from a systemic error.

    #2612: provider/auth/quota failures (e.g. 402 out of credits) must
    surface a clear, actionable message in the Activity / workflow_failed
    payload, not just the generic systemic summary.
    """
    raw = str(e)
    cls = _classify_provider_error(raw, e)
    if cls["category"] == "unknown":
        return raw, cls
    return (
        f"{cls['message']} {cls['action']} Details: {raw}",
        cls,
    )


def _missing_exit_nodes(
    exit_node_ids: set[str],
    completed_exit_nodes: set[str],
) -> set[str]:
    """Return graph exit nodes that never completed.

    LangGraph can end the event stream without raising even when a downstream
    user node started but never produced an ``on_chain_end`` event. Treating
    that as success hides missing artifacts/KG rows from SwiftUI, so the
    runner must fail loud before recording workflow_completed.
    """
    if not exit_node_ids:
        return set()
    return set(exit_node_ids) - set(completed_exit_nodes)


def _exit_node_expectations(
    nodes: list[dict],
    edges: list[dict],
) -> tuple[set[str], list[set[str]]]:
    """Split graph exit nodes into unconditional ones and route-branch groups.

    A ``route_map`` edge (#4324) picks exactly ONE branch at runtime. Every
    other branch legitimately produces nothing, so requiring all four exits of
    Transcribe (Auto-Detect) to complete failed every honest run with
    "stream ended before exit node(s) completed" (#4345).

    Returns ``(unconditional, groups)`` in EVENT-NAME space (label or id, what
    LangGraph emits):

    * ``unconditional`` — exits on no conditional branch. Each must complete.
    * ``groups`` — one set per route_map edge, holding the exits reachable
      only through that edge's branches. At least ONE member of each group
      must complete: a route that selected nothing ran nothing, and that is
      still a failure, not a quiet pass.
    """
    name_of = {
        n.get("id", ""): (n.get("label") or n.get("id", ""))
        for n in nodes
        if n.get("id")
    }

    plain_targets: dict[str, list[str]] = {}
    route_edges: list[list[str]] = []
    source_ids: set[str] = set()
    for edge in edges:
        source = edge.get("source") or edge.get("source_node_id", "")
        source_ids.add(source)
        route_map = edge.get("route_map") or {}
        if route_map:
            route_edges.append([t for t in route_map.values() if t in name_of])
            continue
        target = edge.get("target", "")
        if target:
            plain_targets.setdefault(source, []).append(target)

    exit_ids = {node_id for node_id in name_of if node_id not in source_ids}

    def _reachable(roots: list[str]) -> set[str]:
        seen: set[str] = set()
        stack = list(roots)
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.add(current)
            stack.extend(plain_targets.get(current, []))
        return seen

    groups: list[set[str]] = []
    conditional_ids: set[str] = set()
    for roots in route_edges:
        branch_exits = _reachable(roots) & exit_ids
        if not branch_exits:
            continue
        conditional_ids |= branch_exits
        groups.append({name_of[node_id] for node_id in branch_exits})

    unconditional = {
        name_of[node_id] for node_id in exit_ids - conditional_ids
    }
    return unconditional, groups


def _unsatisfied_exit_nodes(
    unconditional: set[str],
    groups: list[set[str]],
    completed_exit_nodes: set[str],
) -> set[str]:
    """Exit nodes whose absence means the run did NOT reach a terminal state.

    Unconditional exits must all complete. A route-branch group is satisfied
    by any single completed member; when none completed the whole group is
    reported, because the route chose no branch at all.
    """
    missing = _missing_exit_nodes(unconditional, completed_exit_nodes)
    for group in groups:
        if not (group & set(completed_exit_nodes)):
            missing |= group
    return missing


def _unrouted_exit_nodes(
    groups: list[set[str]],
    completed_exit_nodes: set[str],
) -> set[str]:
    """Branch exits that were skipped because the route picked a sibling.

    Recorded on the run so "nothing ran here" is visible in the timeline
    rather than inferred from an absence.
    """
    unrouted: set[str] = set()
    for group in groups:
        taken = group & set(completed_exit_nodes)
        if taken:
            unrouted |= group - taken
    return unrouted


# Marker the runner uses to escalate an empty run to status="failed" when the
# emptiness is caused by every file erroring (#4283) — kept as one constant so
# the reason string and the status escalation can't drift apart.
_ALL_FILES_FAILED_MARKER = "every file failed"


def _detect_empty_text_output(final_state: dict) -> tuple[bool, str]:
    """Return (is_empty, reason) when a workflow ran files but produced no text.

    Only fires when files were actually processed — a no-input workflow
    legitimately produces nothing and must not be flagged (#2244/#2245).
    """
    if not isinstance(final_state, dict):
        return False, ""
    files = final_state.get("files", [])
    if not files:
        return False, ""
    outputs = final_state.get("outputs", {})
    if not outputs:
        return True, f"Workflow processed {len(files)} file(s) but produced no output"
    node_errors: list[str] = []
    for node_output in outputs.values():
        if not isinstance(node_output, dict):
            continue
        if (node_output.get("text") or "").strip():
            return False, ""
        if node_output.get("artifacts"):
            return False, ""
        if node_output.get("page_records"):
            return False, ""
        results = node_output.get("results")
        if results:
            # #4283: vision tools append a {"file", "error"} result row for
            # every FAILED file (error isolation) — a results list made
            # entirely of error rows is a run where nothing happened, not
            # output. Only an entry without an error counts as real output.
            if any(
                not entry.get("error")
                for entry in results
                if isinstance(entry, dict)
            ):
                return False, ""
        # #4379: entity-shaped output. The extraction tools produce no text, no
        # artifacts and no results rows — their observable product is rows in
        # the knowledge graph, reported in `summary`. Without this the guard
        # would flag every SUCCESSFUL named-entity run the moment it became
        # reachable, turning #4283's signal into noise.
        #
        # Deliberately counting entity/claim work and NOT `documents_processed`:
        # a run that read every document and produced zero entities is exactly
        # the "ran but nothing observable happened" shape this guard exists to
        # catch, so it must stay catchable.
        summary = node_output.get("summary")
        if isinstance(summary, dict):
            produced = 0
            for key in (
                "entity_mentions_processed",
                "entities_created",
                "entities_reused",
                "claims_extracted",
                "claims_created",
                "claims_reused",
            ):
                try:
                    produced += int(summary.get(key) or 0)
                except (TypeError, ValueError):
                    continue
            if produced > 0:
                return False, ""
        if node_output.get("error"):
            node_errors.append(str(node_output["error"]))
    reason = f"Workflow processed {len(files)} file(s) but produced no text output"
    if node_errors:
        # Name the failure so a paleography run where every page failed
        # (non-vision provider, missing key, open circuit breaker) reads as
        # WHAT went wrong instead of a silent green "completed" (#4283).
        reason += f" — {_ALL_FILES_FAILED_MARKER}: {node_errors[0]}"
    return True, reason


# =============================================================================
# Python Code Generation
# =============================================================================


def _generate_workflow_python_code(workflow: Workflow) -> str:
    """
    Generate Python code for a workflow.

    Creates runnable Python code that builds and executes the workflow
    using LangGraph primitives.
    """
    # Build code
    lines = [
        '"""',
        f"Workflow: {workflow.name}",
        f"Description: {workflow.description or 'No description'}",
        f"Generated from Fichero workflow ID: {workflow.id}",
        '"""',
        "",
        "from typing import Any, TypedDict",
        "from langgraph.graph import StateGraph, START, END",
        "",
        "# Import Fichero tools (adjust imports for your environment)",
        "from fichero_server.workflows.registry import get_tool",
        "from fichero_server.llm import LLMConfig",
        "",
        "",
        "# =============================================================================",
        "# State Definition",
        "# =============================================================================",
        "",
        "class State(TypedDict, total=False):",
        '    """Workflow state passed between nodes."""',
        "    files: list[str]  # Input files",
        "    results: list[Any]  # Processing results",
        "    artifacts: list[dict]  # Generated artifacts",
        "    errors: list[str]  # Error messages",
        "    library_path: str  # Library database path",
        "",
        "",
        "# =============================================================================",
        "# Node Functions",
        "# =============================================================================",
        "",
    ]

    # Generate node functions
    for node in workflow.nodes:
        node_id = node.get("id", "unknown")
        tool_name = node.get("tool", "unknown")
        label = node.get("label", tool_name)
        config = node.get("config", {})

        # Create safe function name
        func_name = f"node_{node_id.replace('-', '_')[:20]}"

        lines.extend(
            [
                f"def {func_name}(state: State) -> dict[str, Any]:",
                '    """',
                f"    Node: {label}",
                f"    Tool: {tool_name}",
                '    """',
                f'    tool_fn = get_tool("{tool_name}")',
                "    if tool_fn is None:",
                f'        return {{"errors": state.get("errors", []) + ["Tool not found: {tool_name}"]}}',
                "    ",
                "    # Get inputs from state",
                "    inputs = {",
                '        "files": state.get("files", []),',
                '        "results": state.get("results", []),',
            ]
        )

        # Add config values
        for key, value in config.items():
            if isinstance(value, str):
                lines.append(f'        "{key}": "{value}",')
            else:
                lines.append(f'        "{key}": {value!r},')

        lines.extend(
            [
                "    }",
                "    ",
                "    # Execute tool",
                "    try:",
                "        result = tool_fn(inputs)",
                "        return result",
                "    except Exception as e:",
                '        return {"errors": state.get("errors", []) + [str(e)]}',
                "",
                "",
            ]
        )

    # Build graph
    lines.extend(
        [
            "# =============================================================================",
            "# Build Graph",
            "# =============================================================================",
            "",
            "def build_workflow() -> StateGraph:",
            f'    """Build the {workflow.name} workflow graph."""',
            "    graph = StateGraph(State)",
            "    ",
            "    # Add nodes",
        ]
    )

    # Add nodes
    for node in workflow.nodes:
        node_id = node.get("id", "unknown")
        func_name = f"node_{node_id.replace('-', '_')[:20]}"
        lines.append(f'    graph.add_node("{node_id}", {func_name})')

    lines.append("    ")
    lines.append("    # Add edges")

    # Determine entry nodes (nodes with no incoming edges)
    target_nodes = set(
        e.get("target") or e.get("target_node_id", "") for e in workflow.edges
    )
    source_nodes = set(
        e.get("source") or e.get("source_node_id", "") for e in workflow.edges
    )
    all_node_ids = set(n.get("id", "") for n in workflow.nodes)
    entry_nodes = all_node_ids - target_nodes

    # Add START edges
    for entry_node in entry_nodes:
        if entry_node:
            lines.append(f'    graph.add_edge(START, "{entry_node}")')

    # Add workflow edges
    for edge in workflow.edges:
        source = edge.get("source") or edge.get("source_node_id", "")
        target = edge.get("target") or edge.get("target_node_id", "")
        if source and target:
            lines.append(f'    graph.add_edge("{source}", "{target}")')

    # Determine exit nodes (nodes with no outgoing edges)
    exit_nodes = all_node_ids - source_nodes

    # Add END edges
    for exit_node in exit_nodes:
        if exit_node:
            lines.append(f'    graph.add_edge("{exit_node}", END)')

    lines.extend(
        [
            "    ",
            "    return graph",
            "",
            "",
            "# =============================================================================",
            "# Main Execution",
            "# =============================================================================",
            "",
            'if __name__ == "__main__":',
            "    # Build and compile the graph",
            "    graph = build_workflow()",
            "    app = graph.compile()",
            "    ",
            "    # Example execution",
            "    initial_state = {",
            '        "files": [],  # Add your input files here',
            '        "results": [],',
            '        "artifacts": [],',
            '        "errors": [],',
            '        "library_path": "",  # Set your library path',
            "    }",
            "    ",
            "    # Run the workflow",
            "    final_state = app.invoke(initial_state)",
            "    ",
            "    # Print results",
            '    print("Results:", final_state.get("results", []))',
            '    print("Artifacts:", final_state.get("artifacts", []))',
            '    if final_state.get("errors"):',
            '        print("Errors:", final_state["errors"])',
        ]
    )

    return "\n".join(lines)


# =============================================================================
# Background Execution
# =============================================================================


class AlreadyReading(Exception):
    """A live run is already reading these pages (#5848); `thread_id` is that run."""

    def __init__(self, thread_id: str) -> None:
        super().__init__(f"Run {thread_id} is already reading these pages")
        self.thread_id = thread_id


#: `started_by` values of runs nobody is waiting for; their worker thread drops to background QoS (#4740).
UNATTENDED_STARTERS = ("schedule", "trigger")


async def start_run(db: Database, workflow: Workflow, request: ExecuteWorkflowRequest, thread_id: str,
                    *, parent_job: str | None = None, started_by: str | None = None) -> threading.Event:
    """Start a run: the one way every run starts, by hand or as a batch's item (#5374,
    `activity.run.one-way-to-run`). Registers its event hub, writes its run record, and runs it on
    a DEDICATED WORKER THREAD with its own event loop (#1000): a tool node's blocking work can
    never freeze the API's loop. `parent_job` makes its job row a child of that job (a batch's).
    Returns an event set when the run's thread ends."""
    import asyncio  # noqa: PLC0415

    # Pages a live run of the same reader already reads are joined, not read again (#5848): when every page is
    # covered the caller says it joined that run; otherwise this run reads only the rest.
    documents = [str(i) for i in (request.inputs or {}).get("selected_doc_ids") or []]
    reader = reader_key(workflow, request)
    # A WorkflowEventHub (#2546) fans events out to every SSE subscriber (editor + Activity, late
    # or concurrent); the producer side is thread-safe.
    event_hub = WorkflowEventHub()
    with LIVE_CHECK_LOCK:
        live = live_run_reading(str(db.path), request.workflow_id, documents, reader)
        if live and live[1] >= set(documents):
            raise AlreadyReading(live[0])
        if live:
            documents = [d for d in documents if d not in live[1]]
            request.inputs = {**request.inputs, "selected_doc_ids": documents}
        _set_workflow_state(
            thread_id,
            {
                "workflow_id": request.workflow_id,
                "workflow_name": workflow.name,
                "db_path": str(db.path),
                "documents": documents,
                "reader": reader,
                "status": "accepted",
                "events": event_hub,
                "error": None,
                "final_state": None,
            },
        )
    await get_activity_tracker(str(db.path)).store.save_workflow_run(
        thread_id=thread_id,
        workflow_id=request.workflow_id,
        workflow_name=workflow.name,
        status="accepted",
        workflow_snapshot={
            "nodes": workflow.nodes,
            "edges": workflow.edges,
            "inputs": request.inputs,
        },
    )
    if parent_job or started_by:
        from fichero_server.execution import jobs  # noqa: PLC0415

        if parent_job:
            jobs.set_parent(db, thread_id, parent_job)
        if started_by:  # a schedule, a trigger (`started_by` on the job)
            jobs.set_started_by(db, thread_id, started_by)
    finished = threading.Event()

    def _run_workflow_thread() -> None:
        try:
            if started_by in UNATTENDED_STARTERS:  # nobody waits: yield the CPU to the foreground app (#4740)
                from fichero_server.core.background_compute import set_background_qos  # noqa: PLC0415

                set_background_qos()
            asyncio.run(
                _run_workflow_in_background(
                    thread_id=thread_id,
                    workflow=workflow,
                    request=request,
                    db=db,
                )
            )
        finally:
            finished.set()

    threading.Thread(
        target=_run_workflow_thread,
        name=f"workflow-{thread_id}",
        daemon=True,
    ).start()
    return finished


_background_loop: Any = None
_background_loop_lock = threading.Lock()


def on_background_loop(coro: Any) -> Any:
    """Run a coroutine on the engine's one background event loop, a daemon thread of its own, off
    the API's loop (#1000) and not tied to the request that asked for it: a schedule run now, the
    work a file trigger's events start. Callable from any thread (a watcher's included). Returns a
    `concurrent.futures.Future`, cancellable."""
    import asyncio  # noqa: PLC0415

    global _background_loop
    with _background_loop_lock:
        if _background_loop is None or not _background_loop.is_running():
            loop = asyncio.new_event_loop()
            started = threading.Event()

            def serve() -> None:
                asyncio.set_event_loop(loop)
                loop.call_soon(started.set)
                loop.run_forever()

            threading.Thread(target=serve, name="engine-background-loop", daemon=True).start()
            started.wait(10)
            _background_loop = loop
    from fichero_server.core.no_model_in_get import spawn_free

    return spawn_free(asyncio.run_coroutine_threadsafe, coro, _background_loop)  # not the GET that opened a project


async def run_and_wait(db: Database, workflow: Workflow, inputs: dict[str, Any], *,
                       thread_id: str | None = None, parent_job: str | None = None,
                       started_by: str | None = None) -> tuple[str, str | None]:
    """Run a workflow through `start_run` and wait for it, for a caller that is itself background
    work (a schedule, a file trigger, a batch's item): the same run a person starts by hand, with
    its record, steps, usage and job row. The inputs go through the execute route's own validator.
    Returns the run's final status and its error, if any."""
    import asyncio  # noqa: PLC0415
    from uuid import uuid4  # noqa: PLC0415

    from fichero_server.api.routes.workflow_execution.schemas import ExecuteWorkflowRequest  # noqa: PLC0415

    thread_id = thread_id or f"thread-{uuid4().hex[:12]}"
    request = ExecuteWorkflowRequest(workflow_id=workflow.id, inputs=dict(inputs or {}), thread_id=thread_id)
    finished = await start_run(db, workflow, request, thread_id, parent_job=parent_job, started_by=started_by)
    await asyncio.to_thread(finished.wait)
    run = await get_activity_tracker(str(db.path)).store.get_workflow_run(thread_id)
    status = getattr(run, "status", None) or "failed"
    error = getattr(run, "error", None) or (None if status == "completed" else f"the run ended {status}")
    return status, error


def _ran_with(workflow: Workflow, request: ExecuteWorkflowRequest) -> tuple[str | None, str | None]:
    """(provider, model) a run ran with, as its documents record it (#5615): the run's own choice when it made one
    (a recipe step's model), else the workflow's. A run that names neither left both empty."""
    provider = (getattr(request, "provider_override", None) or "").strip() or workflow.provider or None
    model = (getattr(request, "model_override", None) or "").strip() or workflow.model or None
    return provider, model


async def _run_workflow_in_background(
    thread_id: str,
    workflow: Workflow,
    request: ExecuteWorkflowRequest,
    db: Database,
    *,
    resume_input: Any = None,
    is_resume: bool = False,
) -> None:
    """Run a workflow in the background (see `_run_workflow_body`), every model call it makes for this project: the gate reads
    the project's own rule (`ai.where.egress-at-every-call`, #5368). The workflow bar, a recipe, a schedule and MCP all run here."""
    from fichero_server.llm import run_overrides  # noqa: PLC0415
    from fichero_server.recipes.places import bound_project  # noqa: PLC0415

    # "Allow cloud once" / "run past the cap once": this run's calls only, kept nowhere else, gone when the run ends or pauses.
    run_overrides.set_for_run(thread_id, allow_cloud=request.allow_cloud_once, over_cap=request.over_cap_once)
    try:
        with bound_project(db.path.parent if hasattr(db, "path") else None):
            await _run_workflow_body(thread_id, workflow, request, db, resume_input=resume_input, is_resume=is_resume)
    finally:
        run_overrides.clear(thread_id)


async def _run_workflow_body(
    thread_id: str,
    workflow: Workflow,
    request: ExecuteWorkflowRequest,
    db: Database,
    *,
    resume_input: Any = None,
    is_resume: bool = False,
) -> None:
    """
    Run a workflow in the background, publishing events to the event hub.

    Runs on a dedicated worker thread with its own event loop (#1000),
    spawned from the /execute route. Events go into
    ``_running_workflows[thread_id]["events"]`` — a thread-safe
    :class:`WorkflowEventHub` that fans them out to every SSE subscriber
    (#2546). The producer interface is unchanged: ``.put(event)``.

    #4317: resume runs on this SAME path. With ``is_resume=True`` the stream
    input is ``resume_input`` (``None`` to continue the checkpoint, new
    inputs, or ``Command(resume=answer)`` for an interrupt() answer) instead
    of a fresh initial state — so a resumed run streams SSE, honors
    pause/cancel, and hits the completion/finalize document boundary exactly
    like a live run, instead of blocking the FastAPI loop with ``ainvoke``.
    """
    # Bound here, so every closure below finds it (see the TYPE_CHECKING import above).
    from fichero_server.api.routes.workflow_execution.schemas import SSEEvent  # noqa: PLC0415

    # SystemicErrorDetected is caught below; an `except` clause is a global
    # lookup, so it must be bound in this scope. The runtime entry points are
    # NOT imported here — they are module-level passthroughs above, because
    # tests patch them (#3950).
    from fichero_server.workflows.builder import SystemicErrorDetected  # noqa: PLC0415

    # Re-acquire the Database on THIS worker thread. The `db` passed in
    # belongs to the API thread, and a DuckDB Connection is not
    # thread-safe — db_manager keys connections by thread, so this
    # returns a fresh connection to the same file for the worker. Tool
    # nodes likewise get their own connection via db_manager. (#1000)
    if hasattr(db, "path"):
        from fichero_server.db.manager import db_manager
        db = db_manager.get_database(db.path.parent)

    # Get the event hub for this thread
    state = _get_workflow_state(thread_id)
    if not state:
        logger.error(f"No workflow state found for thread {thread_id}")
        return

    event_queue: "WorkflowEventHub" = state["events"]
    workflow_id = request.workflow_id

    # Activity tracking
    activity_tracker = get_activity_tracker(str(db.path))
    start_time = datetime.now(timezone.utc)
    node_start_times: dict[str, datetime] = {}
    execution_log_lines = BoundedLog()  # the run's log, bounded in memory (#5376)
    # How many of those lines the node-boundary flush has written (#5645): None until the first flush, which replaces
    # the stored log as before; each later flush appends only the lines since, so a flush stays the same size however
    # long the run's log grows.
    log_lines_flushed: list[int | None] = [None]
    progress_timeline: dict[str, Any] = {
        "nodes": {},
        "steps": [],
    }  # Capture progress for historical viewing

    def _close_in_flight_steps(status: str, error: str | None) -> None:
        """Settle timeline entries still marked running when the run ends.

        #4284: a run that dies or is cancelled inside a node leaves that
        node's entry at status='running'. The record then claims a step is
        running for a run that ended, and — worse — the step that actually
        broke looks exactly like every step that never started. Best-effort:
        this is bookkeeping and must never be the thing that fails a run.
        """
        try:
            closed = close_open_steps(
                progress_timeline,
                status=status,
                error=error,
                completed_at=datetime.now(timezone.utc),
            )
            if closed:
                logger.info(
                    "Closed %d in-flight timeline step(s) as %s for %s",
                    closed,
                    status,
                    thread_id,
                )
        except Exception as close_exc:  # pragma: no cover - defensive
            logger.warning(
                "Could not close in-flight timeline steps for %s: %s",
                thread_id,
                close_exc,
            )

    async def log_execution(message: str) -> None:
        """Log a message to both console and execution log, and stream via SSE."""
        timestamp = datetime.now(timezone.utc).strftime("%H:%M:%S.%f")[:-3]
        log_line = f"[{timestamp}] {message}"
        execution_log_lines.append(log_line)
        print(log_line)
        # Stream log line to frontend
        event_queue.put(
            SSEEvent(
                event="log",
                thread_id=thread_id,
                workflow_id=workflow_id,
                data={"line": log_line},
            )
        )

    # Predeclared so the terminal-path document finalizer (#4315) can reach the
    # checkpointer/config even when the failure happened before graph build.
    checkpointer = None
    config: dict[str, Any] = {
        "configurable": {
            "thread_id": thread_id,
            "checkpoint_ns": request.checkpoint_ns,
        }
    }

    # Live token accounting, declared HERE rather than beside the stream loop
    # so the cancel/pause finishers below can report what a stopped run had
    # already spent. A run that was cancelled after three paid nodes cost
    # money, and a record that omits it says otherwise (2026-09-03).
    usage_bucket: list[dict[str, Any]] = []
    # Model SUBSTITUTIONS this run performed (Daniel, 2026-09-05). Declared
    # beside the usage bucket and for the same reason: a fact the run
    # produced that used to exist only in a log line nobody reads. A
    # fallback is allowed to happen silently in the code and must never
    # happen silently in the RECORD — that visibility is the entire price of
    # the exemption from never-substitute.
    fallback_bucket: list[dict[str, Any]] = []
    # Declared out here, not beside its assignment: the `finally` that clears
    # it runs for every exit path, including one that fails before the run
    # choice is set, and a NameError in a cleanup block would mask the real
    # failure with an accounting one.
    run_choice_token: Any = None
    # Sampled while the run runs; stopped in the run's `finally` (#5537).
    from fichero_server.execution.throttle import PeakMemory

    peak_memory = PeakMemory()

    def _run_usage_totals() -> "UsageTotals":
        """Everything the run spent so far, across every node."""
        from fichero_server.llm.usage import aggregate_usage

        return aggregate_usage(usage_bucket)

    def _run_fallback_record() -> list[dict[str, Any]] | None:
        """The substitutions this run made, or None when it made none.

        None rather than [] for the same reason `_run_usage_record` returns
        None for a run that called no model: an empty list reads as a claim
        that something was checked and found absent, and the column showing
        nothing is the honest shape when nothing happened.
        """
        return list(fallback_bucket) or None

    def _run_usage_record() -> dict[str, Any] | None:
        """The persisted `run_usage` payload, or None when nothing ran.

        None is "no model call was made", NOT "free" — the column stays null
        and the client shows no cost rather than a confident $0.00.
        """
        totals = _run_usage_totals()
        # The engine's and the model servers' peak memory over the run (#5537): what the run took,
        # carried even by a run that called no model (a Kraken-only run is still memory).
        peaks = peak_memory.record()
        if not totals.model_calls and not peaks:
            return None
        return {**totals.model_dump(exclude={"calls"}), **peaks}

    async def _finish_as_cancelled() -> None:
        """Record the run as cancelled and settle its documents (#4402).

        Shared by BOTH ways a run can stop: the between-events check in
        the stream loop, and a `WorkflowCancelled` raised from inside a
        long node's per-item loop. Extracted rather than duplicated so
        the two paths cannot disagree about what a cancelled run records
        — in particular the #4315 document settle, which is what stops a
        stopped run leaving rows stuck at Processing.
        """
        state["status"] = "cancelled"
        await log_execution(
            f"Workflow '{workflow.name}' cancelled by user "
            f"(thread_id={thread_id}) — partial results "
            f"preserved"
        )
        event_queue.put(
            SSEEvent(
                event="cancelled",
                thread_id=thread_id,
                workflow_id=workflow_id,
                data={"reason": "user_requested"},
            )
        )
        activity_tracker.workflow_cancelled(
            workflow_id=workflow_id,
            thread_id=thread_id,
            workflow_name=workflow.name,
            duration_ms=(
                datetime.now(timezone.utc) - start_time
            ).total_seconds()
            * 1000,
            partial_results_preserved=True,
            **_run_usage_totals().to_activity_metadata(),
        )
        # #4284: the node that was in flight when the user hit stop must not
        # stay 'running' in the record forever — a cancelled run whose steps
        # all still claim to be running cannot tell you where it stopped.
        _close_in_flight_steps("cancelled", None)
        progress_timeline["events"] = _workflow_event_timeline(event_queue)
        await activity_tracker.store.update_workflow_run(
            thread_id=thread_id,
            status="cancelled",
            execution_log=execution_log_lines.text(),
            progress_timeline=progress_timeline,
            duration_ms=(
                datetime.now(timezone.utc) - start_time
            ).total_seconds()
            * 1000,
            completed_at=datetime.now(timezone.utc),
            run_usage=_run_usage_record(),
        )
        # #4315: cancelled runs must not strand documents at
        # Status.processing — revert them to pending with provenance.
        await _finalize_documents("cancelled", reason="user_requested")

    async def _finalize_documents(final_status: str, **result_extra: Any) -> None:
        """Settle this run's documents on a non-success terminal path (#4315).

        Cancelled/failed runs used to skip complete_run_documents entirely,
        stranding every touched document at Status.processing forever.
        Best-effort: a finalize failure must never mask the terminal outcome.
        """
        try:
            from fichero_server.workflows.completion import (  # noqa: PLC0415
                collect_processed_document_ids,
                finalize_run_documents,
            )

            terminal_state: dict[str, Any] = {}
            if checkpointer is not None:
                try:
                    tup = await checkpointer.aget_tuple(config)
                    if tup:
                        terminal_state = (
                            tup.checkpoint.get("channel_values") or {}
                        )
                except Exception as ckpt_exc:
                    logger.warning(
                        "finalize(%s): checkpoint read failed for %s: %s",
                        final_status,
                        thread_id,
                        ckpt_exc,
                    )
            doc_ids = collect_processed_document_ids(terminal_state)
            settled = finalize_run_documents(
                db,
                doc_ids,
                final_status,
                workflow_run={
                    "thread_id": thread_id,
                    "workflow_id": workflow_id,
                    "workflow_name": workflow.name,
                    "provider": _ran_with(workflow, request)[0],
                    "model": _ran_with(workflow, request)[1],
                    "result": {"status": final_status, **result_extra},
                    "started_at": start_time,
                    "completed_at": datetime.now(timezone.utc),
                },
            )
            if settled:
                logger.info(
                    "Run %s %s: settled %d document(s) out of processing",
                    thread_id,
                    final_status,
                    settled,
                )
        except Exception as finalize_exc:  # pragma: no cover - defensive
            logger.warning(
                "Terminal document finalize (%s) failed for %s: %s",
                final_status,
                thread_id,
                finalize_exc,
            )

    async def _finish_as_paused(reason: str = "user_requested", review: list | None = None, kept_failure: dict | None = None) -> None:
        """Record the run as paused (#4402).

        Shared by BOTH ways a run can pause: the between-events check in the
        stream loop, and a `WorkflowPaused` raised from inside a long node's
        per-item loop — extracted (mirroring `_finish_as_cancelled`) so the
        two paths cannot disagree about what a paused run records. A paused
        run is NOT terminal: documents are not finalized and the checkpoint
        stays resumable. The shared pause signal is cleared here so a later
        resume of this thread does not instantly re-pause.
        """
        state["status"] = "paused"
        clear_pause(thread_id)
        await log_execution(
            f"Workflow '{workflow.name}' paused "
            + ("by user" if reason == "user_requested" else "for a person's answer")
            + f" (thread_id={thread_id})"
        )
        event_queue.put(
            SSEEvent(
                event="pause",
                thread_id=thread_id,
                workflow_id=workflow_id,
                data={"reason": reason, **({"review": review} if review else {})},
            )
        )
        if refused := refused_event(thread_id, workflow_id):  # paused at a cap: the typed refusal, so the app need not read a sentence
            event_queue.put(refused)
        paused_failure = None
        if refused is not None:
            from fichero_server.llm.failure import from_refusal

            paused_failure = from_refusal(refused.data, step=workflow.name).model_dump(mode="json")
        else:
            from fichero_server.llm import retry as llm_retry  # noqa: PLC0415

            if kept_failure is not None:  # a pausing kind the table names (`failure.PAUSES`), settled from an error (#6675)
                paused_failure = kept_failure
            elif out_of_credit := llm_retry.paused_for_credit([thread_id]):  # paused because its provider has no credit (#6675)
                from fichero_server.llm.failure import credit_pause_failure  # noqa: PLC0415

                paused_failure = credit_pause_failure(out_of_credit, step=workflow.name).model_dump(mode="json")
            elif short := llm_retry.paused_for_memory([thread_id]):  # a page held for memory past its patience (#6075)
                from fichero_server.llm.failure import memory_pause_failure  # noqa: PLC0415

                paused_failure = memory_pause_failure(short, step=workflow.name).model_dump(mode="json")
            elif limited := llm_retry.paused_for_rate_limit([thread_id]):  # paused because its provider is rate-limiting
                from fichero_server.llm.failure import _build  # noqa: PLC0415

                paused_failure = _build("rate-limited", None, None, "", step=workflow.name,
                                        provider=limited["provider"]).model_dump(mode="json")
        if paused_failure:  # what the run finished is kept, and the words say how many (`activity.failure.partial-results-kept`)
            from fichero_server.llm.failure import with_pages_kept  # noqa: PLC0415
            from fichero_server.workflows.run_account import run_account  # noqa: PLC0415

            account = await run_account(db, thread_id)
            if account is not None:
                paused_failure = with_pages_kept(paused_failure, account.pages_done, account.pages_total)
        activity_tracker.workflow_paused(
            workflow_id=workflow_id,
            thread_id=thread_id,
            workflow_name=workflow.name,
        )
        progress_timeline["events"] = _workflow_event_timeline(event_queue)
        await activity_tracker.store.update_workflow_run(
            thread_id=thread_id,
            status="paused",
            execution_log=execution_log_lines.text(),
            progress_timeline=progress_timeline,
            run_usage=_run_usage_record(),
            failure=paused_failure,
        )

    peak_memory.start()
    # The run's account reads the peaks so far while it runs (#5555, `run_account._live_peaks`).
    state["peak_memory"] = peak_memory
    try:
        # Mark as running
        state["status"] = "running"

        await log_execution(
            f"Resuming workflow '{workflow.name}' from checkpoint"
            if is_resume
            else f"Starting workflow '{workflow.name}'"
        )

        # Log activity: workflow started / resumed
        if is_resume:
            activity_tracker.workflow_resumed(
                workflow_id=workflow_id,
                thread_id=thread_id,
                workflow_name=workflow.name,
            )
        else:
            activity_tracker.workflow_started(
                workflow_id=workflow_id,
                thread_id=thread_id,
                workflow_name=workflow.name,
                input_count=len(request.inputs),
            )
        await activity_tracker.store.update_workflow_run(
            thread_id=thread_id,
            status="running",
        )

        # Send start event
        event_queue.put(
            SSEEvent(
                event="start",
                thread_id=thread_id,
                workflow_id=workflow_id,
                data={"workflow_name": workflow.name, "inputs": request.inputs},
            )
        )

        # The run-level provider/model choice (#797, reshaped by R-11 on
        # 2026-09-04). Applied only to nodes it can HONESTLY serve: a text
        # model never lands on a vision step and a recognition-only OCR route
        # never lands on a step that parses a prompt — an incompatible node is
        # left alone and resolves its own tier default. Precedence, run-wide:
        # step pin > this choice > tier default.
        #
        # Daniel, 2026-09-04: "the model chosen is not the model used." The
        # old loop stamped every uses_llm node unconditionally and reached no
        # sub-workflow child at all, which is why a Catalogue run under a
        # claude-opus-5 chip wrote artifacts stamped apple-intelligence.
        provider_override = (request.provider_override or "").strip()
        model_override = (request.model_override or "").strip()
        if provider_override or model_override:
            from fichero_server.workflows.validation import apply_run_model_override

            reached = apply_run_model_override(
                workflow.nodes, provider_override, model_override
            )
            await log_execution(
                f"Run model override {provider_override}/{model_override} applied to "
                f"{len(reached)} node(s); capability-incompatible nodes keep their "
                "configured default"
            )

        # Build workflow using the shared runtime conversion path.
        workflow_def = to_workflow_def(workflow)

        # Generate and save Python code
        await log_execution("Generating Python code for workflow")
        python_code = _generate_workflow_python_code(workflow)

        # Create workflow snapshot for historical visualization (even if workflow is deleted)
        await log_execution("Creating workflow snapshot")
        # #4314: persist the FULL node shape, not a trimmed {id, tool, label}
        # projection. This snapshot upserts over the one /execute saved (via
        # COALESCE), and it is the only durable record of the per-node
        # config/prompt and the provider/model actually used (run-level
        # overrides were applied to workflow.nodes above, so these are the
        # effective values) — editing the live Workflow later must not change
        # what the run record reports.
        workflow_snapshot = {
            "nodes": [
                {
                    "id": n["id"],
                    "tool": n["tool"],
                    "label": n.get("label", ""),
                    "config": n.get("config", {}) or {},
                    "inputs": n.get("inputs", {}) or {},
                    "provider_name": (
                        n.get("provider_name") or n.get("providerName") or ""
                    ),
                    "model_name": n.get("model_name") or n.get("modelName") or "",
                }
                for n in workflow.nodes
            ],
            "edges": [
                {
                    "source": e.get("source") or e.get("source_node_id", ""),
                    "target": e.get("target") or e.get("target_node_id", ""),
                }
                for e in workflow.edges
            ],
            "inputs": request.inputs,
            # What the run was started with beyond its inputs, so reading its pages again
            # (`read-again`, #5555) uses the same model.
            "request": {
                "provider_override": request.provider_override,
                "model_override": request.model_override,
                "skip_cache": request.skip_cache,
                "force_recompute": request.force_recompute,
            },
        }

        # Build node name mapping (UUID → readable name)
        await log_execution("Building node name mapping")
        node_name_map = {}
        name_counts = {}
        for node in workflow.nodes:
            node_id = node["id"]
            base_name = node.get("label") or node["tool"].replace("_", " ").title()

            # Handle duplicate names with numbering
            if base_name in name_counts:
                name_counts[base_name] += 1
                unique_name = f"{base_name} {name_counts[base_name]}"
            else:
                name_counts[base_name] = 1
                unique_name = base_name

            node_name_map[node_id] = unique_name

        # Generate Mermaid diagram for historical viewing
        await log_execution("Generating workflow diagram")
        try:
            app_preview = build_graph(
                workflow_def, enable_parallel=True, checkpointer=None
            )
            diagram_mermaid = app_preview.get_graph().draw_mermaid()
        except Exception as e:
            logger.warning(f"Could not generate diagram: {e}")
            diagram_mermaid = None

        # #4384/#4396: record what this run is actually scoped to. A run knew
        # which workflow executed and when, but never what it executed ON —
        # which is why Activity cannot report scope, and why an over-scoped
        # run stayed invisible until its effects showed up in the data.
        # Best-effort: a run must not fail because its scope could not be
        # described, and a failure is recorded IN the scope record rather than
        # leaving an unexplained empty one.
        #
        # The selection is read from the REQUEST, not from `state`. `state`
        # here is the run registry entry — {workflow_id, workflow_name,
        # status, events, error, final_state} — and never held
        # `selected_doc_ids`, so every run recorded an empty scope while
        # appearing to record one. The graph state that does carry the
        # selection is not built until ~200 lines below this point.
        try:
            from fichero_server.workflows.run_scope import (  # noqa: PLC0415
                resolve_run_scope,
            )

            selection = request.selection
            # "This folder" runs on the folder itself, not its files — the run
            # inputs carry the flag, so the recorded scope must honor it too or
            # Activity would claim the run touched every descendant (2026-09-06).
            expand_folders = bool((request.inputs or {}).get("expand_folders", True))
            from fichero_server.workflows.selection import (  # noqa: PLC0415
                SelectionKind,
                selection_document_ids,
            )

            resolved_scope = resolve_run_scope(
                db,
                selection_document_ids(db, selection) if selection else None,
                expand_folders=expand_folders,
            )
            if selection is not None and selection.kind is SelectionKind.segments:
                # The pages are the scope; the segments are what was pointed at on them (#5604).
                resolved_scope["segment_ids"] = list(selection.ids)
            if selection is not None:
                # What the user pointed AT, as declared. `kinds` records what
                # each requested id turned out to be in the DB; this records
                # the claim the request made — and the pair is what makes a
                # client that says "folder" while sending 47 documents
                # legible in the run record (#4396/#4427).
                resolved_scope["requested_kind"] = selection.kind.value
        except Exception as scope_exc:
            logger.warning("could not resolve run scope for %s: %s", thread_id, scope_exc)
            resolved_scope = {"resolution_error": str(scope_exc)}

        # Estimate the cost NOW, at start, from the model the run will really
        # call (nodes carry the run-level override by here) and the page count
        # the scope just resolved — the same estimate the bar showed, stored so
        # the run row can later read "est → actual" as one fact.
        estimated_cost = _estimate_run_cost(
            workflow, resolved_scope.get("resolved_count", 0)
        )

        # Save workflow run with all metadata
        await activity_tracker.store.save_workflow_run(
            thread_id=thread_id,
            workflow_id=workflow_id,
            workflow_name=workflow.name,
            python_code=python_code,
            workflow_snapshot=workflow_snapshot,
            node_name_map=node_name_map,
            diagram_mermaid=diagram_mermaid,
            started_at=start_time,
            resolved_scope=resolved_scope,
            estimated_cost=estimated_cost,
        )
        await log_execution("Saved workflow run record with snapshot")

        # Create event callback for parallel processing events
        async def emit_parallel_event(event_type: str, data: dict) -> None:
            """Callback to emit SSE events from parallel node processing."""
            if event_type == "log":
                await log_execution(str(data.get("message") or data.get("line") or ""))
                return

            event_payload = {
                k: v
                for k, v in data.items()
                if k
                not in {
                    "node_id",
                    "file_path",
                    "file_index",
                    "file_total",
                    "progress",
                    "document_id",
                    "page_id",
                    "display_name",
                    "sequence",
                }
            }
            if event_type == "file_error":
                cls = _classify_provider_error(str(data.get("error", "")))
                event_payload["error_category"] = cls["category"]
                event_payload["error_hint"] = cls["message"]
                event_payload["error_action"] = cls["action"]

            # Emit SSE event (existing behavior)
            event_queue.put(
                SSEEvent(
                    event=event_type,
                    thread_id=thread_id,
                    workflow_id=workflow_id,
                    node_id=data.get("node_id", ""),
                    file_path=data.get("file_path"),
                    file_index=data.get("file_index"),
                    file_total=data.get("file_total"),
                    progress=data.get("progress"),
                    document_id=data.get("document_id"),
                    page_id=data.get("page_id"),
                    display_name=data.get("display_name"),
                    sequence=data.get("sequence"),
                    data=event_payload,
                )
            )

            # Capture file-level timeline for historical viewing and log to console
            if event_type == "file_start":
                file_index = data.get("file_index", 0)
                file_total = data.get("file_total", 0)
                file_path = data.get("file_path", "")
                # Extract just the filename for cleaner logging
                file_name = file_path.split("/")[-1] if file_path else "unknown"
                await log_execution(
                    f"  Processing file {file_index}/{file_total}: {file_name}"
                )

                progress_timeline["steps"].append(
                    {
                        "type": "file",
                        "node_id": data.get("node_id", ""),
                        "file_path": file_path,
                        "document_id": data.get("document_id"),
                        "page_id": data.get("page_id"),
                        "file_index": file_index,
                        "file_total": file_total,
                        "started_at": datetime.now(timezone.utc).isoformat(),
                        "status": "running",
                    }
                )
            elif event_type == "file_running":
                for entry in reversed(progress_timeline["steps"]):
                    if (entry.get("type") == "file" and entry.get("node_id") == data.get("node_id", "")
                            and entry.get("file_path") == data.get("file_path", "") and entry.get("status") == "running"):
                        entry["running_at"] = datetime.now(timezone.utc).isoformat()  # got its slot: the time counted from here
                        break
            elif event_type == "file_complete":
                file_index = data.get("file_index", 0)
                file_total = data.get("file_total", 0)
                file_path = data.get("file_path", "")
                file_name = file_path.split("/")[-1] if file_path else "unknown"

                # Find and update the matching file entry
                duration_ms = 0
                for entry in reversed(progress_timeline["steps"]):
                    if (
                        entry.get("type") == "file"
                        and entry.get("node_id") == data.get("node_id", "")
                        and entry.get("page_id") == data.get("page_id")
                        and entry.get("file_path") == file_path
                        and entry.get("status") == "running"
                    ):
                        entry["completed_at"] = datetime.now(timezone.utc).isoformat()
                        entry["status"] = "success"
                        duration_ms = file_duration_ms(entry, datetime.now(timezone.utc))
                        entry["duration_ms"] = duration_ms
                        note_page_time(f"{workflow.id}/{entry['node_id']}", duration_ms,
                                       f"{workflow.name} ({entry['node_id']})")
                        break

                await log_execution(
                    f"  File {file_index}/{file_total} completed: {file_name} ({duration_ms:.0f}ms)"
                )
            elif event_type == "file_error":
                file_path = data.get("file_path", "")
                file_name = file_path.split("/")[-1] if file_path else "unknown"
                error_msg = data.get("error", "Unknown error")
                cls = _classify_provider_error(str(error_msg))
                await log_execution(
                    f"  ERROR processing {file_name}: {error_msg} [{cls['category']}]"
                )

                # Find and update the matching file entry
                for entry in reversed(progress_timeline["steps"]):
                    if (
                        entry.get("type") == "file"
                        and entry.get("node_id") == data.get("node_id", "")
                        and entry.get("page_id") == data.get("page_id")
                        and entry.get("file_path") == file_path
                        and entry.get("status") == "running"
                    ):
                        entry["completed_at"] = datetime.now(timezone.utc).isoformat()
                        entry["status"] = "error"
                        entry["error"] = error_msg
                        entry["error_category"] = cls["category"]
                        break
            elif event_type == "parallel_complete":
                # Save aggregate stats for the node
                progress_timeline["nodes"][data.get("node_id", "")] = {
                    "total_files": data.get("total", 0),
                    "success_count": data.get("success_count", 0),
                    "error_count": data.get("error_count", 0),
                }

        # Build graph with shared runtime path (same engine used by batch execution).
        app, checkpointer = create_compiled_app(
            workflow_def,
            db_path=db.path,
            # Graph-level parallel fan-out is now ON for the live run path
            # (#2532/#2541 C3). The #1665/#1668 fear — the Send fan-out
            # checkpointing a completed aggregate but never scheduling the
            # downstream node under astream_events — is covered by a
            # checkpointer-backed regression suite that drives the REAL fan-out
            # through the SAME astream_events v2 entry point this runner uses:
            # tests/unit/workflows/test_parallel_checkpointer_resume.py proves
            # downstream scheduling (minimal + real Catalogue topology),
            # mid-fan-out resume (each branch exactly once), and the per-page
            # save contract. Peak heavy memory is bounded by the vision
            # semaphore (builder._get_vision_semaphore, cap 4), so this scales
            # to thousands of files. (model_comparison.py is intentionally left
            # sequential — out of scope for this flip.)
            enable_parallel=True,
            event_callback=emit_parallel_event,
            interrupt_before=request.interrupt_before or None,
            interrupt_after=request.interrupt_after or None,
            skip_cache=request.skip_cache,
        )

        # Execute with streaming
        config = {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": request.checkpoint_ns,
            }
        }

        # Build initial state with library_path. Include workflow_id so it
        # survives into checkpoint["channel_values"] — CheckpointMetadata is
        # LangGraph-internal (source/step/parents/run_id) and never carries
        # user data, so this is the only durable place for it (#1079).
        initial_state = build_initial_state(
            request.inputs,
            library_path=str(db.path.parent) if hasattr(db, "path") else "",
        )
        initial_state["workflow_id"] = request.workflow_id
        # The user's framing for the whole run (Daniel, 2026-08-30: "this is
        # a historical diary"). Context-scoped, so every prompt this run
        # assembles carries it first — and concurrent runs never share it.
        user_context = str(request.inputs.get("user_context") or "").strip()
        if user_context:
            from fichero_server.workflows.tools.llm_prompting import run_user_context
            run_user_context.set(user_context[:2000])
        # Compare fan-out grouping (Daniel, 2026-08-30): the group id rides
        # every artifact this run writes (llm_base stamps it into data).
        compare_group = str(request.inputs.get("compare_group") or "").strip()
        if compare_group:
            from fichero_server.workflows.tools.llm_prompting import run_compare_group
            run_compare_group.set(compare_group[:64])
        # "Run it again for real" reaches the graph (2026-08-23). Same lesson
        # as `request.selection` below: a field validated at the boundary and
        # never put into the state is a field that does nothing.
        initial_state["force_recompute"] = bool(request.force_recompute)
        # #4397/#4427: the typed selection is what the run is scoped to, so it
        # must reach the graph. Until this line NOTHING in the server read
        # `request.selection` — it was validated at the boundary and then
        # discarded, so a client sending the new field (rather than the legacy
        # `inputs["selected_doc_ids"]`) got a run over zero documents. The
        # #4467 empty-target guard could not catch it either: that guard fires
        # only when there is no selection at all, and here there was one.
        if request.selection is not None:
            # Segments (#5604) are run on the pages they are on, each on its own picture: the pages
            # scope the run, the segment ids say what is read on them (`sources.files_tool`).
            from fichero_server.workflows.selection import (  # noqa: PLC0415
                SelectionKind,
                selection_document_ids,
            )

            initial_state["selected_doc_ids"] = selection_document_ids(db, request.selection)
            if request.selection.kind is SelectionKind.segments:
                initial_state["selected_segment_ids"] = list(request.selection.ids)
        # #4313: the run's thread_id IS the run id. Tools read task_id from
        # state when saving artifacts (Artifact.run_id), and the fan-out Send
        # payloads already propagate it — so every artifact a live run
        # produces is traceable via GET /threads/{id}/run.run_artifacts.
        initial_state["task_id"] = thread_id
        # The choice must reach nodes inside a sub_workflow too, and a child
        # graph is built FRESH at execution time from a separately resolved
        # WorkflowDef — so the choice travels in the state the child inherits
        # (`sub_workflow` copies the parent state), which also carries it to
        # grandchildren without a second mechanism (R-11).
        if provider_override or model_override:
            initial_state["run_model_override"] = {
                "provider": provider_override,
                "model": model_override,
            }
            # Also visible to the FALLBACK ladder (2026-09-05): if a step
            # ends up on Apple anyway — a preset that refuses overrides, or a
            # capability mismatch that sent it to its own tier — and Apple
            # then declines, the user's named model is a better target than
            # any configured default. Same precedence as resolution: explicit
            # choice, then tier.
            from fichero_server.llm import set_run_model_choice
            from fichero_server.workflows.validation import KRAKEN_READER_PROVIDER

            # A Kraken reader is not a language model: the fallback ladder
            # must never be handed it as a model to fall back to.
            if provider_override != KRAKEN_READER_PROVIDER:
                run_choice_token = set_run_model_choice(
                    provider_override, model_override
                )

        # Identify exit nodes (nodes with no outgoing edges). Workflow edges
        # use raw node IDs, but LangGraph events use the display label when one
        # exists, so completion tracking must compare against event names.
        # Exits behind a route_map edge are grouped, not individually required:
        # only one branch of a classify route ever runs (#4345).
        unconditional_exit_names, route_exit_groups = _exit_node_expectations(
            workflow.nodes, workflow.edges
        )
        exit_node_event_names = set(unconditional_exit_names)
        for group in route_exit_groups:
            exit_node_event_names |= group

        def _normalize_node_name(name: str) -> str:
            """Strip LangGraph internal suffixes to get the original node ID."""
            if name.endswith("_aggregate"):
                return name[: -len("_aggregate")]
            if name.endswith("_process"):
                return name[: -len("_process")]
            return name


        logger.debug(f"Exit nodes for completion: {exit_node_event_names}")
        completed_exit_nodes = set()

        # #4317: a resumed run only replays the REMAINING nodes — exit nodes
        # that completed before the pause never fire on_chain_end again, so
        # seed them from the checkpoint or the missing-exit-node guard would
        # fail an honestly-completed resume.
        if is_resume:
            try:
                pre_tuple = await checkpointer.aget_tuple(config)
                pre_state = (
                    pre_tuple.checkpoint.get("channel_values") if pre_tuple else {}
                ) or {}
                id_to_event_name = {
                    n.get("id"): (n.get("label") or n.get("id"))
                    for n in workflow.nodes
                }
                for done_node_id in pre_state.get("completed_nodes") or []:
                    event_name = id_to_event_name.get(done_node_id, done_node_id)
                    if event_name in exit_node_event_names:
                        completed_exit_nodes.add(event_name)
            except Exception as seed_exc:
                logger.warning(
                    "Resume: could not seed completed exit nodes for %s: %s",
                    thread_id,
                    seed_exc,
                )

        stream_input = resume_input if is_resume else initial_state

        # Live token accounting (2026-08-28, Daniel: "we should try to show the
        # actual costs live and tokens live"). Every model call is already
        # recorded — provider, model, in/out/total tokens — and nothing
        # consumed it, so the numbers existed and never left the engine.
        #
        # One collector for the run, with a cursor per node: entries appended
        # since the last node completion belong to that node. ContextVars flow
        # into the graph's tasks, so parallel fan-out lands in the same bucket.
        from fichero_server.llm import (
            begin_fallback_collection,
            begin_usage_collection,
            end_fallback_collection,
            end_usage_collection,
        )

        from fichero_server.workflows.builder import TOP_RUN

        TOP_RUN.set(thread_id)  # this run's task; a sub-workflow's pages count under it (#5933)
        _, usage_token = begin_usage_collection(usage_bucket)
        _, fallback_token = begin_fallback_collection(fallback_bucket)
        usage_cursor = 0

        def _usage_since_last_node() -> dict[str, Any]:
            """Tokens and cost for the calls made since the previous node.

            Pricing lives in `llm/usage.py` — one place that knows a free
            provider from an unpriceable model, so a node never reports $0.00
            for a call nobody could price (2026-09-03).
            """
            nonlocal usage_cursor
            entries = usage_bucket[usage_cursor:]
            usage_cursor = len(usage_bucket)
            if not entries:
                return {}
            from fichero_server.llm.usage import aggregate_usage

            return aggregate_usage(entries).to_activity_metadata()

        # Stream execution events
        async for event in app.astream_events(
            stream_input,
            config=config,
            version="v2",
        ):
            # A run both paused and stopped is stopped (as at the per-item boundary): Stop is checked first, so a Pause
            # waiting for its reading pages ends cancelled, not paused, whichever event reaches this loop first.
            # #1127 — cancellation check. If the user POSTed
            # /threads/{id}/cancel, the cancel endpoint sets
            # state["cancel_requested"]=True. Break out of the stream;
            # the LangGraph checkpointer has already persisted partial
            # results (per the issue invariant: "partial results are
            # NOT rolled back"), and the activity tracker emits a
            # workflow_cancelled event in the surrounding finally.
            # #4317: also honor the shared cancellation event — the one
            # primitive the cancel endpoint, DELETE, and batch cancel all set,
            # reachable even after this run's registry entry was evicted.
            if state.get("cancel_requested") or cancellation_requested(thread_id):
                await _finish_as_cancelled()
                return

            # #4402: honor BOTH pause signals — the registry-entry flag (set
            # by the pause endpoint for a tracked run) and the shared pause
            # event (reachable even after registry eviction, and the one the
            # per-item boundary consults).
            if state.get("pause_requested") or pause_requested(thread_id):
                from fichero_server.workflows.builder import pages_reading

                # Pages of a fan-out still reading are not cut off (#5932): returning here closes the stream and LangGraph
                # cancels them, losing their paid reads and making Resume read them again. Keep driving the stream; the
                # fan-out raises the pause (`except WorkflowPaused` below) once every page still reading has finished.
                if not pages_reading(thread_id):
                    await _finish_as_paused()
                    return

            event_kind = event.get("event", "")
            # A sub-workflow's nodes run inside this run's step, and their events reach this stream
            # too; their state names their own run (#5375). They are that run's steps, written as
            # its rows, not this run's.
            event_input = (event.get("data") or {}).get("input")
            of_a_child_run = isinstance(event_input, dict) and event_input.get("task_id") not in (None, "", thread_id)

            if event_kind == "on_chain_start" and event.get("name"):
                node_name = event.get("name", "")
                if (
                    node_name not in ("__start__", "LangGraph")
                    and not _is_internal_langchain_node(node_name)
                ):
                    node_start_times[node_name] = datetime.now(timezone.utc)
                    original_id = _normalize_node_name(node_name)

                    # Skip node_begin for _aggregate (internal — the node already started with _process)
                    if node_name.endswith("_aggregate"):
                        continue

                    if node_name.endswith("_process"):
                        # Each parallel invocation fires its own on_chain_start.
                        # Extract context from state so the log shows subject + progress.
                        input_state = event.get("data", {}).get("input", {})
                        parallel_file = input_state.get("parallel_file", "")
                        parallel_index = input_state.get("parallel_index")
                        parallel_total = input_state.get("parallel_total")
                        filename = Path(parallel_file).name if parallel_file else ""

                        # Detect entity-based processing: entity names lack "/" (file paths have them).
                        is_entity = parallel_file and "/" not in parallel_file and filename

                        if filename and parallel_index is not None and parallel_total is not None:
                            if is_entity:
                                await log_execution(
                                    f"Node '{original_id}' — Extracting claims: {filename} ({parallel_index + 1}/{parallel_total})"
                                )
                            else:
                                await log_execution(
                                    f"Node '{original_id}' — {filename} ({parallel_index + 1}/{parallel_total})"
                                )
                        else:
                            await log_execution(f"Node '{original_id}' started")
                    else:
                        await log_execution(f"Node '{original_id}' started")

                    # Log activity: node started
                    if of_a_child_run:  # a step of the sub-workflow's run: its row, under that run
                        from fichero_server.execution import jobs as _jobs

                        _jobs.record_step(activity_tracker.store.db_path, event_input["task_id"], original_id,
                                          status="running", name=original_id)
                    else:
                        activity_tracker.node_started(
                            workflow_id=workflow_id,
                            thread_id=thread_id,
                            node_id=original_id,
                            node_name=original_id,
                        )

                    # Capture node start to progress timeline
                    progress_timeline["steps"].append(
                        {
                            "node_id": original_id,
                            "started_at": datetime.now(timezone.utc).isoformat(),
                            "status": "running",
                        }
                    )

                    event_queue.put(
                        SSEEvent(
                            event="node_begin",
                            thread_id=thread_id,
                            workflow_id=workflow_id,
                            node_id=original_id,
                            data={"node": original_id},
                        )
                    )

            elif event_kind == "on_chain_end" and event.get("name"):
                node_name = event.get("name", "")
                output = event.get("data", {}).get("output", {})

                if (
                    node_name not in ("__start__", "LangGraph")
                    and not _is_internal_langchain_node(node_name)
                ):
                    original_id = _normalize_node_name(node_name)

                    # Skip node_end for _process (node isn't done until _aggregate finishes)
                    if node_name.endswith("_process"):
                        continue

                    # Calculate node duration (use _process start time if this is _aggregate)
                    process_name = (
                        f"{original_id}_process"
                        if node_name.endswith("_aggregate")
                        else node_name
                    )
                    node_start = node_start_times.get(
                        process_name,
                        node_start_times.get(node_name, datetime.now(timezone.utc)),
                    )
                    node_duration_ms = (
                        datetime.now(timezone.utc) - node_start
                    ).total_seconds() * 1000

                    # Build activity metadata from output
                    activity_metadata = {}
                    node_status = "success"
                    node_end_data = {
                        "node": original_id,
                        "duration_ms": node_duration_ms,
                    }

                    # Check for parallel processing completion
                    if isinstance(output, dict) and "parallel_results" in output:
                        results = output.get("parallel_results", {})
                        for node_id, file_results in results.items():
                            success_count = sum(
                                1 for r in file_results if r.get("success")
                            )
                            error_count = len(file_results) - success_count
                            event_queue.put(
                                SSEEvent(
                                    event="parallel_complete",
                                    thread_id=thread_id,
                                    workflow_id=workflow_id,
                                    node_id=node_id,
                                    data={
                                        "success_count": success_count,
                                        "error_count": error_count,
                                        "total": len(file_results),
                                    },
                                )
                            )
                            # Add to activity metadata
                            activity_metadata["success_count"] = success_count
                            activity_metadata["error_count"] = error_count
                            activity_metadata["total_files"] = len(file_results)

                    # Extract useful metadata from output
                    if isinstance(output, dict):
                        # Files processed
                        if "files" in output:
                            files = output["files"]
                            if isinstance(files, list):
                                activity_metadata["files_processed"] = len(files)

                        # Artifacts created
                        if "artifacts" in output:
                            artifacts = output["artifacts"]
                            if isinstance(artifacts, list):
                                activity_metadata["artifacts_created"] = len(artifacts)

                        # Text/results count
                        if "results" in output:
                            results = output["results"]
                            if isinstance(results, list):
                                activity_metadata["results_count"] = len(results)

                        # Output files
                        if "output_files" in output:
                            output_files = output["output_files"]
                            if isinstance(output_files, list):
                                activity_metadata["output_files"] = len(output_files)

                        # Error from output
                        if "error" in output and output["error"]:
                            activity_metadata["error"] = str(output["error"])[:200]

                        # #2613: a node that intentionally skipped (e.g. empty-query
                        # reference search) should surface a clear skipped status.
                        if isinstance(output, dict) and output.get("skipped"):
                            node_status = "skipped"
                            skip_reason = str(output.get("skip_reason", "skipped"))
                            activity_metadata["skipped"] = True
                            activity_metadata["skip_reason"] = skip_reason
                            node_end_data["status"] = "skipped"
                            node_end_data["skip_reason"] = skip_reason
                            await log_execution(
                                f"Node '{original_id}' skipped — {skip_reason} "
                                f"({node_duration_ms:.0f}ms)"
                            )
                        else:
                            # A node that REUSED cached work is not the same as
                            # one that did the work instantly, and "completed in
                            # 0ms" cannot tell them apart. Daniel re-ran a page,
                            # saw 0ms on Transcribe, and had no way to learn
                            # whether anything had happened. A run must be
                            # narratable from its log alone.
                            _reused = 0
                            _processed = 0
                            _reused_ids: list = []
                            if isinstance(output, dict):
                                _reused = int(output.get("reused_count") or 0)
                                _processed = int(output.get("processed_count") or 0)
                                _reused_ids = list(
                                    output.get("reused_artifact_ids") or []
                                )
                                activity_metadata["reused_count"] = _reused
                                activity_metadata["processed_count"] = _processed
                                node_end_data["reused_count"] = _reused
                                node_end_data["processed_count"] = _processed

                            if _reused and not _processed:
                                _artifact = (
                                    f" (artifact {_reused_ids[0]})"
                                    if len(_reused_ids) == 1
                                    else ""
                                )
                                await log_execution(
                                    f"Node '{original_id}' reused existing output "
                                    f"for {_reused} item(s){_artifact} — nothing "
                                    f"re-computed ({node_duration_ms:.0f}ms)"
                                )
                            elif _reused:
                                await log_execution(
                                    f"Node '{original_id}' completed in "
                                    f"{node_duration_ms:.0f}ms — {_processed} "
                                    f"processed, {_reused} reused from cache"
                                )
                            else:
                                await log_execution(
                                    f"Node '{original_id}' completed in {node_duration_ms:.0f}ms"
                                )
                            # What the step caught, in words (#5522: "the model repeated
                            # itself on page 7; kept the earlier reading"). A completed step
                            # can still have kept a read off the page; the run says so.
                            _notes = [
                                str(n) for n in (output.get("notes") or []) if n
                            ] if isinstance(output, dict) else []
                            if _notes:
                                activity_metadata["notes"] = _notes
                                node_end_data["notes"] = _notes
                                for _note in _notes:
                                    await log_execution(f"Node '{original_id}': {_note}")

                    # Live usage for THIS node, so a chain reports its cost as
                    # it runs rather than only in hindsight.
                    activity_metadata.update(_usage_since_last_node())

                    # Log activity: node completed/skipped
                    if of_a_child_run:
                        from fichero_server.execution import jobs as _jobs

                        _jobs.record_step(activity_tracker.store.db_path, event_input["task_id"], original_id,
                                          status="completed", name=original_id)
                    else:
                        activity_tracker.node_completed(
                            workflow_id=workflow_id,
                            thread_id=thread_id,
                            node_id=original_id,
                            node_name=original_id,
                            duration_ms=node_duration_ms,
                            **activity_metadata,
                        )

                    # Update progress timeline with node completion
                    for entry in reversed(progress_timeline["steps"]):
                        if (
                            entry.get("node_id") == original_id
                            and entry.get("status") == "running"
                            and entry.get("type") is None
                        ):  # Only update node steps, not file steps
                            entry["completed_at"] = datetime.now(
                                timezone.utc
                            ).isoformat()
                            entry["status"] = node_status
                            entry["duration_ms"] = node_duration_ms
                            # Add metadata
                            if "files_processed" in activity_metadata:
                                entry["files_processed"] = activity_metadata[
                                    "files_processed"
                                ]
                            if "artifacts_created" in activity_metadata:
                                entry["artifacts_created"] = activity_metadata[
                                    "artifacts_created"
                                ]
                            if node_status == "skipped":
                                entry["skip_reason"] = activity_metadata.get(
                                    "skip_reason", ""
                                )
                            # Per-step tokens and cost (2026-09-03) — the
                            # #4343 seam the trace view left open. Copied
                            # only when there WAS a model call, so a step
                            # that called nothing shows nothing rather than
                            # a fabricated zero.
                            for usage_key in (
                                "model_calls",
                                "total_tokens",
                                "cost_usd",
                                "cost_priced",
                            ):
                                if usage_key in activity_metadata:
                                    entry[usage_key] = activity_metadata[usage_key]
                            break

                    event_queue.put(
                        SSEEvent(
                            event="node_end",
                            thread_id=thread_id,
                            workflow_id=workflow_id,
                            node_id=original_id,
                            data=node_end_data,
                        )
                    )

                    # #4314: flush the timeline at every node boundary, not
                    # only at terminal transitions — a crash/kill mid-run used
                    # to lose the WHOLE timeline. Best-effort: a flush failure
                    # must never fail the run.
                    try:
                        flushed = log_lines_flushed[0]
                        count = len(execution_log_lines)
                        await activity_tracker.store.flush_node_boundary(
                            thread_id,
                            progress_timeline=progress_timeline,
                            log_text=(execution_log_lines.text() if flushed is None
                                      else "\n".join(execution_log_lines.since(flushed))),
                            replace=flushed is None,
                        )
                        log_lines_flushed[0] = count
                    except Exception as flush_exc:
                        logger.warning(
                            "progress_timeline node-boundary flush failed for "
                            "%s: %s",
                            thread_id,
                            flush_exc,
                        )

                    # Track exit node completion (using normalized ID)
                    if original_id in exit_node_event_names:
                        completed_exit_nodes.add(original_id)
                        logger.info(
                            f"Exit node completed: {original_id}, {len(completed_exit_nodes)}/{len(exit_node_event_names)}"
                        )

        # A step that asked a person (LangGraph interrupt(), e.g. ask_human) ends the stream with
        # the question pending: that is a pause awaiting an answer, not a run that lost its exit
        # nodes (#5371). Resume with Command(resume=answer) continues from the checkpoint.
        snapshot = await app.aget_state(config) if hasattr(app, "aget_state") else None
        pending_review = [
            getattr(i, "value", i) for i in (getattr(snapshot, "interrupts", None) or ())
        ] or [
            getattr(i, "value", i)
            for task in (getattr(snapshot, "tasks", None) or ())
            for i in (getattr(task, "interrupts", None) or ())
        ]
        if pending_review:
            await _finish_as_paused(reason="awaiting_review", review=pending_review)
            return
        # A breakpoint (interrupt_before / interrupt_after) also ends the stream with work left.
        if (request.interrupt_before or request.interrupt_after) and getattr(snapshot, "next", None):
            await _finish_as_paused(reason="breakpoint")
            return

        # Get final state
        checkpoint_tuple = await checkpointer.aget_tuple(config)
        final_state = (
            checkpoint_tuple.checkpoint.get("channel_values")
            if checkpoint_tuple
            else {}
        )

        missing_exit_nodes = _unsatisfied_exit_nodes(
            unconditional_exit_names,
            route_exit_groups,
            completed_exit_nodes,
        )
        if missing_exit_nodes:
            missing_list = ", ".join(sorted(missing_exit_nodes))
            raise RuntimeError(
                "Workflow stream ended before exit node(s) completed: "
                f"{missing_list}"
            )

        # A branch the route did not select ran nothing. That is legitimate,
        # but it must be RECORDED — an empty branch should be readable in the
        # run log, not inferred from silence (#4345).
        unrouted_exit_nodes = _unrouted_exit_nodes(
            route_exit_groups, completed_exit_nodes
        )
        if unrouted_exit_nodes:
            unrouted_list = ", ".join(sorted(unrouted_exit_nodes))
            logger.info(
                "Run %s: route selected one branch; unrouted exit node(s) "
                "produced nothing: %s",
                thread_id,
                unrouted_list,
            )
            execution_log_lines.append(
                f"Unrouted branch exit node(s) — not selected by the route, "
                f"nothing produced: {unrouted_list}"
            )

        # Store final state
        state["status"] = "completed"
        state["final_state"] = final_state

        # Calculate total duration
        total_duration_ms = (
            datetime.now(timezone.utc) - start_time
        ).total_seconds() * 1000

        # Build completion metadata from final state
        completion_metadata = {
            "nodes_completed": len(completed_exit_nodes),
        }
        if unrouted_exit_nodes:
            completion_metadata["unrouted_exit_nodes"] = sorted(unrouted_exit_nodes)

        # Extract stats from final state
        if isinstance(final_state, dict):
            # Count files processed
            if "files" in final_state:
                files = final_state["files"]
                if isinstance(files, list):
                    completion_metadata["total_files"] = len(files)

            # Count artifacts
            if "artifacts" in final_state:
                artifacts = final_state["artifacts"]
                if isinstance(artifacts, list):
                    completion_metadata["total_artifacts"] = len(artifacts)

            # Count results
            if "results" in final_state:
                results = final_state["results"]
                if isinstance(results, list):
                    completion_metadata["total_results"] = len(results)

        # #2244/#2245: detect runs that processed files but produced no text output
        _empty, _empty_reason = _detect_empty_text_output(final_state or {})
        # #4283: an every-file-failed run (non-vision provider, missing key,
        # open circuit breaker…) used to be recorded status="completed" — the
        # green checkmark for a run that did NOTHING. Record it failed with
        # the aggregated per-file error so every activity surface shows it.
        _all_files_failed = _empty and _ALL_FILES_FAILED_MARKER in _empty_reason
        # What the whole run spent, on the completion event itself — the
        # Activity console shows one line per run, and until now that line
        # could not say what the run cost (2026-09-03).
        completion_metadata.update(_run_usage_totals().to_activity_metadata())
        if _empty:
            completion_metadata["empty_output"] = True
            completion_metadata["empty_output_reason"] = _empty_reason
            await log_execution(f"Warning: {_empty_reason}")

        # Now that the WHOLE workflow has finished, flip the documents this run
        # processed (and their page children) from processing → completed. Tool
        # nodes leave docs in `processing` mid-pipeline so the per-page green
        # check no longer appears after just transcription (#1282). Scoped to
        # this run's own documents so it can't complete a concurrent run's
        # still-in-progress pages.
        try:
            from fichero_server.workflows.completion import (
                collect_created_artifact_ids,
                collect_processed_document_ids,
                complete_run_documents,
            )

            run_doc_ids = collect_processed_document_ids(final_state)
            run_artifact_ids = collect_created_artifact_ids(final_state)
            completed_count = complete_run_documents(
                db,
                run_doc_ids,
                workflow_run={
                    "thread_id": thread_id,
                    "workflow_id": workflow_id,
                    "workflow_name": workflow.name,
                    "provider": _ran_with(workflow, request)[0],
                    "model": _ran_with(workflow, request)[1],
                    "result": {
                        "status": "completed",
                        **completion_metadata,
                    },
                    "started_at": start_time,
                    "completed_at": datetime.now(timezone.utc),
                },
                artifact_ids=run_artifact_ids,
            )
            if completed_count:
                # Status bookkeeping, NOT a result count (S7, 2026-08-23:
                # "Marked 2 documents" after Detect Regions read as the run's
                # output). Say what it is.
                await log_execution(
                    f"Run settled — {completed_count} document(s) marked done processing"
                )
            # The document.updated change-stream broadcast lives inside
            # complete_run_documents (centralised so both the main and batch
            # paths emit) — see completion.py (#2518).
        except Exception as completion_exc:  # pragma: no cover - defensive
            logger.warning(
                f"Per-document completion failed for workflow {workflow_id}: "
                f"{completion_exc}"
            )

        # Log activity: workflow completed
        activity_tracker.workflow_completed(
            workflow_id=workflow_id,
            thread_id=thread_id,
            workflow_name=workflow.name,
            duration_ms=total_duration_ms,
            **completion_metadata,
        )

        await log_execution(
            f"Workflow completed successfully in {total_duration_ms:.0f}ms"
        )

        # A substitution the run performed is part of what the run SAYS
        # (Daniel, 2026-09-05). Written into the execution log, which the run
        # detail already shows, so "Apple declined this content → ran on
        # claude-sonnet-latest" reaches the person who is about to wonder why
        # the output does not look like the model they picked. The structured
        # entries stay in `fallback_bucket` for a column when one exists;
        # this is the surface that needs no migration to be seen tonight.
        if fallback_bucket:
            from fichero_server.llm import model_fallback_summary

            if summary := model_fallback_summary(fallback_bucket):
                await log_execution(f"Model fallback — {summary}")

        # Save execution log and progress timeline to workflow run
        execution_log = execution_log_lines.text()
        complete_data: dict = {
            "checkpoint_id": checkpoint_tuple.checkpoint["id"]
            if checkpoint_tuple
            else None,
            "final_state": bounded_final_state(final_state),
            "duration_ms": total_duration_ms,
        }
        if completion_metadata.get("empty_output"):
            complete_data["empty_output"] = True
            complete_data["empty_output_reason"] = completion_metadata.get(
                "empty_output_reason", ""
            )
        _failure = _run_failure(None, _empty_reason, workflow) if _all_files_failed else None
        if _all_files_failed:
            complete_data["error"] = _empty_reason
            complete_data["failure"] = _failure
        event_queue.put(
            SSEEvent(
                event="complete",
                thread_id=thread_id,
                workflow_id=workflow_id,
                data=complete_data,
            )
        )
        progress_timeline["events"] = _workflow_event_timeline(event_queue)
        await activity_tracker.store.update_workflow_run(
            thread_id=thread_id,
            # #4283: every-file-failed runs are FAILURES in the activity
            # record — never a green "completed" for a run that did nothing.
            status="failed" if _all_files_failed else "completed",
            error=_empty_reason if _all_files_failed else None,
            execution_log=execution_log,
            progress_timeline=progress_timeline,
            duration_ms=total_duration_ms,
            completed_at=datetime.now(timezone.utc),
            run_usage=_run_usage_record(),
            partial=None if _all_files_failed else partial_words(final_state),
            failure=_failure,
        )

    except WorkflowCancelled:
        # #4402: Stop landed INSIDE a long-running node rather than between
        # graph events — a per-item loop saw the flag at its item boundary and
        # raised. Ordered before the handlers below on purpose: a cancelled
        # run is not a failed one, and falling through would mark it 'failed'
        # in Activity and surface the cancellation as an error.
        logger.info(
            "Workflow %s cancelled from inside a node (thread_id=%s)",
            workflow_id,
            thread_id,
        )
        await _finish_as_cancelled()
        return

    except WorkflowPaused:
        # #4402 second half: Pause landed INSIDE a long node at the per-item
        # progress boundary — previously pause was consulted only between
        # graph events, so a pause during a 200-page transcribe waited for
        # the whole node. Same contract as the between-events path: the run
        # settles as paused and stays resumable from its checkpoint.
        logger.info(
            "Workflow %s paused from inside a node (thread_id=%s)",
            workflow_id,
            thread_id,
        )
        await _finish_as_paused()
        return

    except SystemicErrorDetected as e:
        systemic_failure = _run_failure(e, str(e), workflow, done=max(e.total_count - e.error_count, 0), total=e.total_count)
        if systemic_failure.get("pauses"):
            # The table's rule (`runner.kinds.pause-or-fail-is-the-tables`, #6675): a pausing kind settles the run `paused` with its
            # failure, its done pages kept; it never ends `failed`.
            logger.warning(f"Systemic {systemic_failure.get('kind')} error in workflow {workflow_id}: pausing the run: {e}")
            await _finish_as_paused(kept_failure=systemic_failure)
            return
        logger.error(f"Systemic error in background workflow {workflow_id}: {e}")
        state["status"] = "failed"
        state["error"] = str(e)

        # Calculate duration
        total_duration_ms = (
            datetime.now(timezone.utc) - start_time
        ).total_seconds() * 1000

        await log_execution(
            f"SYSTEMIC ERROR: {e.error_count} of {e.total_count} pages failed"
        )
        await log_execution(f"Sample errors: {e.errors[:3] if e.errors else []}")

        # #2612: surface the underlying provider/auth/quota message in Activity.
        failure_message, failure_cls = _systemic_failure_message(e)
        run_failure = _run_failure(e, str(e), workflow, done=max(e.total_count - e.error_count, 0), total=e.total_count)

        # Log activity: workflow failed (systemic error)
        activity_tracker.workflow_failed(
            workflow_id=workflow_id,
            thread_id=thread_id,
            workflow_name=workflow.name,
            error=failure_message,
            duration_ms=total_duration_ms,
            # A failed run still spent what it spent — the Activity line for
            # it says so (2026-09-03).
            **_run_usage_totals().to_activity_metadata(),
        )

        # Save execution log and progress timeline to workflow run
        execution_log = execution_log_lines.text()
        event_queue.put(
            SSEEvent(
                event="systemic_error",
                thread_id=thread_id,
                workflow_id=workflow_id,
                data={
                    "error": str(e),
                    "error_count": e.error_count,
                    "total_count": e.total_count,
                    "sample_errors": e.errors[:5] if e.errors else [],
                    "error_category": failure_cls["category"],
                    "error_message": failure_cls["message"],
                    "error_action": failure_cls["action"],
                    "failure": run_failure,
                },
            )
        )
        # #4284: mark the step that was in flight as failed, so the record
        # names where the systemic failure landed.
        _close_in_flight_steps("failed", failure_message)
        progress_timeline["events"] = _workflow_event_timeline(event_queue)
        await activity_tracker.store.update_workflow_run(
            thread_id=thread_id,
            status="failed",
            execution_log=execution_log,
            progress_timeline=progress_timeline,
            duration_ms=total_duration_ms,
            error=failure_message,
            completed_at=datetime.now(timezone.utc),
            run_usage=_run_usage_record(),
            failure=run_failure,
        )
        # #4315: failed runs revert their processing documents to pending.
        await _finalize_documents("failed", error=str(e)[:500])

    except Exception as e:
        logger.exception("Background workflow error for %s (run %s)", workflow_id, thread_id)
        state["status"] = "failed"
        state["error"] = str(e)

        # Calculate duration
        total_duration_ms = (
            datetime.now(timezone.utc) - start_time
        ).total_seconds() * 1000

        await log_execution(f"ERROR: {str(e)}")
        run_failure = _run_failure(e, str(e), workflow)

        # Log activity: workflow failed
        activity_tracker.workflow_failed(
            workflow_id=workflow_id,
            thread_id=thread_id,
            workflow_name=workflow.name,
            error=str(e),
            duration_ms=total_duration_ms,
            **_run_usage_totals().to_activity_metadata(),
        )

        # Save execution log and progress timeline to workflow run
        execution_log = execution_log_lines.text()
        event_queue.put(
            SSEEvent(
                event="error",
                thread_id=thread_id,
                workflow_id=workflow_id,
                data={
                    "error": str(e),
                    "error_category": _classify_provider_error(str(e), e)["category"],
                    "failure": run_failure,
                },
            )
        )
        # #4284: mark the step that was in flight as failed rather than
        # leaving it 'running' — the failing step must be the one the
        # activity view can point at.
        _close_in_flight_steps("failed", str(e))
        progress_timeline["events"] = _workflow_event_timeline(event_queue)
        await activity_tracker.store.update_workflow_run(
            thread_id=thread_id,
            status="failed",
            execution_log=execution_log,
            progress_timeline=progress_timeline,
            duration_ms=total_duration_ms,
            error=str(e),
            completed_at=datetime.now(timezone.utc),
            run_usage=_run_usage_record(),
            failure=run_failure,
        )
        # #4315: failed runs revert their processing documents to pending.
        await _finalize_documents("failed", error=str(e)[:500])

    finally:
        peak_memory.stop()
        # Stop the usage collector with the run. Guarded because the collector
        # only exists once streaming has begun — an early failure reaches this
        # block without it, and accounting bookkeeping must never be the thing
        # that fails a run.
        try:
            end_usage_collection(usage_token)
            end_fallback_collection(fallback_token)
            if run_choice_token is not None:
                from fichero_server.llm import clear_run_model_choice

                clear_run_model_choice(run_choice_token)
        except (NameError, UnboundLocalError):
            pass
        # Drop the shared cancellation event — but ONLY when the run actually
        # ended. A pause returns through here too, and a paused run must stay
        # cancellable via the same primitive (#4316/#4317).
        if state.get("status") != "paused":
            clear_cancellation(thread_id)
            # The run's image scratch files go with it; a paused run keeps them (#5386).
            from fichero_server.workflows.tools.run_scratch import remove_run_scratch

            remove_run_scratch(thread_id)
        # The pause signal never outlives the worker: whether the run paused
        # (signal already consumed in _finish_as_paused) or ended some other
        # way, a stale pause event must not ambush the next resume (#4402).
        clear_pause(thread_id)

        # Signal end of stream
        event_queue.put(None)  # Sentinel to signal stream end

        # No-op under the single shared connection model (#2508): the worker
        # thread does not own a per-thread connection to release. Kept for the
        # daemon-thread teardown seam; close_current_thread() is a no-op.
        try:
            from fichero_server.db.manager import db_manager
            db_manager.close_current_thread()
        except Exception as exc:
            logger.warning("worker-thread db cleanup failed: %s", exc)
