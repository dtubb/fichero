"""
Workflow Builder

Builds and executes LangGraph workflows from JSON definitions.

The builder:
1. Takes a WorkflowDef (JSON-serializable)
2. Creates a LangGraph StateGraph
3. Resolves inputs for each node using the resolver
4. Executes tools with resolved inputs
5. Uses Send API for parallel file processing (fan-out/fan-in)
"""

from __future__ import annotations

from langgraph.errors import GraphBubbleUp
import asyncio
import logging
import os
import time
import uuid
from contextlib import asynccontextmanager
from contextvars import ContextVar
from pathlib import Path
from typing import Any

from fichero_server.execution.cancellation import WorkflowCancelled, WorkflowPaused, cancellation_requested
from fichero_server.workflows.types import State, WorkflowDef, NodeDef
from fichero_server.workflows.node_context import set_current_node
from fichero_server.workflows.document_refs import REF_AWARE_TOOLS, hydrate_documents, slim_documents
from fichero_server.workflows.registry import get_tool, get_tool_def
from fichero_server.workflows.resolver import resolve_inputs, evaluate_condition
from fichero_server.workflows.cache import (
    get_node_cache,
    compute_cache_key,
    compute_batch_cache_key,
    is_sequentially_cacheable,
    CACHEABLE_TOOLS,
    IMAGE_READING_TOOLS,
    TEXT_READING_TOOLS,
    text_fingerprint,
)
from fichero_server.workflows.tools.output_quality import (
    assess_result_quality,
    detect_page_contamination_warnings,
)
from fichero_server.llm import LLMConfig

logger = logging.getLogger(__name__)

# Concurrency cap for parallel vision fan-out (#2221).
# Bounds the number of simultaneously in-flight LLM/image calls so a batch
# of multi-page PDFs processes steadily instead of exhausting RAM all at once.
# Overridable via FICHERO_VISION_FAN_OUT_CONCURRENCY (same shape as
# FICHERO_SOURCE_MAX_FILES, #2544): this cap is THE throughput ceiling for a
# multi-page transcription run, and a machine fronting a hosted LLM can hold
# far more in-flight calls than one running local MLX. Unset/blank/invalid or
# < 1 falls back to the default with a loud warning — the cap must never
# silently become unbounded.
# A model this engine serves on this Mac is bounded again at the call, by its memory need and this
# Mac's memory (`llm.model_call_slot`, `local_inference.local_reads_at_once`, #5537): on an 8 GB Mac
# a 3B vision model reads one page at a time whatever this cap says.
_DEFAULT_VISION_FAN_OUT_CONCURRENCY = 4
# A node whose model is a HOSTED provider (#5264): pages wait on the network, not this machine,
# and local inference is serialized anyway (MLX job lock, Kraken inference lock). Measured with a
# 2 s model: 48 pages took 28.2 s at the shared cap of 4 and 10.2 s at 16. Overridable via
# FICHERO_REMOTE_VISION_FAN_OUT_CONCURRENCY; the provider's own 429s are the circuit breaker's.
_DEFAULT_REMOTE_VISION_FAN_OUT_CONCURRENCY = 12


def _vision_fan_out_concurrency(
    env: str = "FICHERO_VISION_FAN_OUT_CONCURRENCY",
    default: int = _DEFAULT_VISION_FAN_OUT_CONCURRENCY,
) -> int:
    raw = os.environ.get(env)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        value = 0
    if value < 1:
        logger.warning(
            "%s=%r is not a positive integer — using default cap %d", env, raw, default
        )
        return default
    return value


VISION_FAN_OUT_CONCURRENCY: int = _vision_fan_out_concurrency()
REMOTE_VISION_FAN_OUT_CONCURRENCY: int = _vision_fan_out_concurrency(
    "FICHERO_REMOTE_VISION_FAN_OUT_CONCURRENCY", _DEFAULT_REMOTE_VISION_FAN_OUT_CONCURRENCY
)
_vision_fan_out_sem: asyncio.Semaphore | None = None
_vision_fan_out_sem_loop: asyncio.AbstractEventLoop | None = None
_remote_vision_sem: asyncio.Semaphore | None = None
_remote_vision_sem_loop: asyncio.AbstractEventLoop | None = None


def _get_vision_semaphore() -> asyncio.Semaphore:
    """Return the shared vision/LLM fan-out concurrency semaphore.

    The semaphore is a module global so a single cap (VISION_FAN_OUT_CONCURRENCY)
    governs every concurrently in-flight vision/LLM call within a run — whether
    they arrive via the graph-level Send fan-out (_make_parallel_node_function)
    or the in-tool bounded path (vision_base). asyncio.Semaphore binds its
    internal waiter Futures to whatever loop is running on first contention, so
    a semaphore created on run A's event loop and reused (uncontended-or-not) on
    run B's fresh loop can surface "got Future attached to a different loop".
    The run path builds a fresh per-run event loop, so guard against it: rebind
    the semaphore whenever the running loop differs from the one it was created
    on. Within a single run (one loop) it is created once and shared, so the
    cap-4 throttle is preserved; across runs/loops it is recreated cleanly.
    """
    global _vision_fan_out_sem, _vision_fan_out_sem_loop
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if _vision_fan_out_sem is None or _vision_fan_out_sem_loop is not loop:
        _vision_fan_out_sem = asyncio.Semaphore(VISION_FAN_OUT_CONCURRENCY)
        _vision_fan_out_sem_loop = loop
    return _vision_fan_out_sem


def _get_remote_vision_semaphore() -> asyncio.Semaphore:
    """The hosted-provider twin of ``_get_vision_semaphore`` (#5264), rebound per loop the same way."""
    global _remote_vision_sem, _remote_vision_sem_loop
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        loop = None
    if _remote_vision_sem is None or _remote_vision_sem_loop is not loop:
        _remote_vision_sem = asyncio.Semaphore(REMOTE_VISION_FAN_OUT_CONCURRENCY)
        _remote_vision_sem_loop = loop
    return _remote_vision_sem


# True while the current task already holds the shared vision slot (#4553).
# Each Send branch runs in its own asyncio Task, and asyncio.gather copies the
# context into each per-file task, so this is per-branch state, not global.
_vision_slot_held: ContextVar[bool] = ContextVar(
    "fichero_vision_slot_held", default=False
)


#: Local pages in flight now, and how often a page waits to re-read the Mac's memory (#5758).
_local_in_flight = 0
_GATE_POLL_SECONDS = 1.0


async def _wait_for_memory() -> None:
    """A local page starts only when the Mac's spare memory, read now, holds one more page in flight beside the
    others; the first page always goes (`kraken_runtime.page_fan_out`). A hosted reader draws from its own pool."""
    from fichero_server.llm.kraken_runtime import page_fan_out

    while _local_in_flight and _local_in_flight >= page_fan_out(VISION_FAN_OUT_CONCURRENCY):
        await asyncio.sleep(_GATE_POLL_SECONDS)


@asynccontextmanager
async def vision_slot(remote: bool = False, neural: bool = False):
    """Hold exactly ONE shared vision/LLM concurrency slot, RE-ENTRANTLY.

    ``asyncio.Semaphore`` is not reentrant, and two layers both wrap vision
    work in the *same* module-global semaphore:

      * ``_make_parallel_node_function`` wraps each fan-out branch's tool call
      * ``vision_base.process_vision._run_one`` wraps each per-file coroutine

    A fan-out branch therefore acquired the semaphore, then tried to acquire it
    again from inside the tool. With ``VISION_FAN_OUT_CONCURRENCY == 4`` that
    self-deadlocks the moment a run fans out to 4 or more branches: the first
    four take the last four permits and then block forever on their own inner
    acquire, and the remaining branches block on the outer one. The run emits
    no node output, no error and no terminal event — it simply stops (#4553).
    Fan-outs of 1-3 files never hit it, which is why it survived: a 10-page PDF
    hangs, a 3-page PDF does not.

    Re-entering this context manager inside a task that already holds the slot
    is a no-op, so a branch holds exactly one permit for its whole lifetime and
    the cap still means "at most N vision calls in flight".
    """
    if _vision_slot_held.get():
        yield
        return
    # A hosted model's branch draws from its own, wider pool (#5264). So does an Apple Vision page, which runs on the
    # Neural Engine: it is not a Kraken page, so it neither waits for Kraken's memory fan-out nor counts against it
    # (`activity.lane.each-unit-its-own-lane`); `vision_base._APPLE_VISION_GATE` bounds it.
    semaphore = _get_remote_vision_semaphore() if remote or neural else _get_vision_semaphore()
    global _local_in_flight
    token = _vision_slot_held.set(True)
    try:
        async with semaphore:
            if remote or neural:
                yield
            else:
                await _wait_for_memory()
                _local_in_flight += 1
                try:
                    yield
                finally:
                    _local_in_flight -= 1
    finally:
        _vision_slot_held.reset(token)


_IN_PROCESS_READERS = frozenset({"kraken", "mlx", "apple"})


def _is_neural_model(config: LLMConfig | None) -> bool:
    """A node read by Apple Vision runs on the Neural Engine, beside Kraken's CPU work."""
    return config is not None and str(getattr(config, "provider", "") or "").lower() == "apple"


def _is_remote_model(config: LLMConfig | None) -> bool:
    """A node whose model runs off this Mac waits on the network, not this machine (#5264): by its
    address, so an Ollama on another machine is remote (#5586)."""
    if config is None or not getattr(config, "provider", None):
        return False
    # Readers that run inside this engine have no provider record to say so (#5758: all 5 pages of a Kraken read took
    # the hosted pool and never met the memory gate).
    if str(config.provider).lower() in _IN_PROCESS_READERS:
        return False
    from fichero_server.llm.places import runs_on_this_mac

    return not runs_on_this_mac(config)


def _required_llm_capability_for_category(category: str | None) -> str:
    category_key = str(category or "").strip().lower()
    if category_key in {"vision", "audio", "video"}:
        return category_key
    return "text"


def _reads_without_a_model(config: dict) -> bool:
    """A reading node set to Apple Vision, or to Kraken reading its own lines, calls no model: it needs
    none, so it is never refused for lacking one (`ai.where.no-first-provider-fallback`, #5368). Kraken
    asks for a model only when a vision model reads the lines it found and no Kraken reader is named."""
    mode = config.get("vision_mode")
    if mode == "apple":
        return True
    return mode == "kraken" and not (config.get("lines_read_by") == "model" and not config.get("kraken_model"))


def _resolve_node_llm_config(
    node_def: NodeDef, workflow_llm_config: LLMConfig
) -> LLMConfig:
    """Node-context wrapper around ``_resolve_node_llm_config_inner``.

    Resolution failures surface in the run-validation error list (and in
    mid-run errors), which previously carried a bare "Model X is not marked
    as vision-capable" with no clue WHICH node failed (#4187). The preflight
    path (validation.py) already prefixes the node; this makes the
    build-graph path agree. Message-only — the validation rule is untouched.
    """
    from fichero_server.llm.places import with_row_address

    try:
        # The provider row's Server URL reaches the run, as it reaches chat and the model list (#5587).
        return with_row_address(_resolve_node_llm_config_inner(node_def, workflow_llm_config))
    except ValueError as exc:
        node_label = node_def.label or node_def.id or node_def.tool
        raise ValueError(f"Node '{node_label}' ({node_def.tool}): {exc}") from exc


def _resolve_node_llm_config_inner(
    node_def: NodeDef, workflow_llm_config: LLMConfig
) -> LLMConfig:
    """Resolve the effective LLM config for a node.

    Priority order:
      1. Node-specific provider_name/model_name (from node or node.config)
      2. Workflow-level default (workflow_llm_config)
      3. Category default from app settings (if tool is_llm), then the text default

    With none of these, the node refuses, naming what to set
    (`ai.where.no-first-provider-fallback`, #5368). It once took the first
    enabled provider with a model (#704), which could be a cloud one the
    person never chose for this step; the factory AI defaults are seeded on
    first launch and on Reset (#5520), so a fresh install has a default.
    """
    node_provider = node_def.provider_name or node_def.config.get("provider_name", "")
    node_model = node_def.model_name or node_def.config.get("model_name", "")
    tool_def = get_tool_def(node_def.tool)
    required_capability = None
    if tool_def and tool_def.uses_llm:
        required_capability = _required_llm_capability_for_category(tool_def.category)

    profile_ref = (
        node_def.config.get("model_profile_id")
        or node_def.config.get("profile_id")
        or node_def.config.get("model_profile")
    )
    if not profile_ref:
        from fichero_server.llm import extract_model_profile_reference

        profile_ref = extract_model_profile_reference(node_provider)
    if profile_ref:
        from fichero_server.llm import (
            is_model_record_id,
            resolve_model_profile_for_capability,
        )
        from fichero_server.llm.model_profiles import ModelProfileNotFoundError

        try:
            return resolve_model_profile_for_capability(
                str(profile_ref),
                base_config=workflow_llm_config,
                required_capability=required_capability,
            )
        except ModelProfileNotFoundError as exc:
            if not is_model_record_id(str(profile_ref)):
                raise
            # A step's chosen model whose record was deleted: said as that, never as an unknown provider (#8494).
            raise ValueError(
                "the model chosen for this step is missing (its saved model no longer exists). "
                "Choose a model for this step again in its settings."
            ) from exc

    if node_provider or node_model:
        provider = node_provider or workflow_llm_config.provider
        model = node_model or workflow_llm_config.model
        # Alias resolution against app-level defaults (#810/#2200).
        # Lets shipped presets stay portable across users with different
        # configured providers — the node declares a tier, the user picks
        # the concrete model in Settings.
        from fichero_server.llm import resolve_model_alias_for_capability
        provider, model = resolve_model_alias_for_capability(
            provider,
            model,
            required_capability=required_capability,
        )
        return LLMConfig(provider=provider, model=model)

    if not (tool_def and tool_def.uses_llm) or _reads_without_a_model(node_def.config):
        return workflow_llm_config

    try:
        from fichero_server.db.app import get_app_db
        app_db = get_app_db()

        from fichero_server.llm import extract_model_profile_reference

        workflow_profile_ref = extract_model_profile_reference(
            workflow_llm_config.provider
        )
        if workflow_profile_ref:
            from fichero_server.llm import resolve_model_profile_for_capability

            return resolve_model_profile_for_capability(
                workflow_profile_ref,
                base_config=workflow_llm_config,
                required_capability=required_capability,
            )

        if workflow_llm_config.provider and workflow_llm_config.model:
            return workflow_llm_config

        cat_default = app_db.get_default_model_for_category(tool_def.category)
        if cat_default:
            return LLMConfig(provider=cat_default[0], model=cat_default[1])

        generic_default = app_db.get_default_model()
        if generic_default:
            logger.info(
                "Node %s (tool=%s) falling back to generic default provider %s/%s",
                node_def.id, node_def.tool, generic_default[0], generic_default[1],
            )
            return LLMConfig(provider=generic_default[0], model=generic_default[1])
    except Exception as e:
        logger.debug("Default model lookup failed for %s: %s", node_def.tool, e)
        return workflow_llm_config

    # No model on the node, the workflow or Settings: refuse rather than take whichever provider
    # happens to be first, which may send pages to a cloud the person did not choose (#5368).
    category = tool_def.category or "text"
    raise ValueError(
        f"No model is set for this step. Choose one on the step, or set the {category} "
        "default in Settings > AI > Defaults."
    )


# =============================================================================
# Parallel Execution Configuration
# =============================================================================

# Default concurrency limit for parallel file processing
DEFAULT_MAX_CONCURRENT = 10

# Tools that support parallel file processing. Names must resolve via
# registry.get_tool (directly or through TOOL_ALIASES) — a name that doesn't
# match a registered tool silently disables fan-out for it ("entities" sat
# here for months while the tool was registered as "extract_entities", so a
# source→extract_entities edge ran as one batch call instead of per-file
# Sends). test_parallel_and_source_tool_names_resolve guards this.
PARALLEL_TOOLS = {
    "transcribe",
    "describe",
    "summarize",
    "extract_entities",
    "detect_regions",
}


def _result_worth_caching(result: Any) -> bool:
    """Decide whether to write a parallel-node result to the durable cache.

    An empty transcribe / extract / summary cached forever poisons every
    subsequent run on the same file with the same key — the user sees an
    instant 5ms 'completion' that returns nothing, and there's no way to
    recover short of manually clearing the cache. Better to skip caching
    on empty: the node will redo the work next time.

    Heuristic: cache anything that has either non-empty `text`, non-empty
    `value`, or any artifacts/results. Skip when all of those are empty,
    none, or missing.
    """
    if not isinstance(result, dict):
        return bool(result)
    text = result.get("text")
    if isinstance(text, str) and text.strip():
        return True
    value = result.get("value")
    if isinstance(value, dict) and any(value.values()):
        return True
    if isinstance(value, list) and value:
        return True
    if result.get("results"):
        return True
    if result.get("artifacts"):
        return True
    return False

# Source tools that output files (triggers parallel processing when connected to PARALLEL_TOOLS)
SOURCE_TOOLS = {"files", "collection", "folder", "search"}


def _stream_elementwise_enabled() -> bool:
    """Per-page pipelining bring-up gate (lane step 2, 2026-08-12): when on,
    consecutive ELEMENTWISE stages chain Sends so items stream node-to-node
    instead of re-batching at every hop. Semantics proven in
    test_send_chaining_semantics.py; default OFF until a live large-folder
    soak passes, then the flag flips and dies (dead-simple-UX rule)."""
    import os

    return os.environ.get("FICHERO_STREAM_ELEMENTWISE", "").strip().lower() in {
        "1", "true", "yes", "on",
    }

# =============================================================================
# Error Detection Configuration
# =============================================================================

# Maximum consecutive errors before aborting (indicates systemic issue)
MAX_CONSECUTIVE_ERRORS = 5

# Error rate threshold - if more than this fraction fails, abort (0.5 = 50%)
ERROR_RATE_THRESHOLD = 0.5

# Minimum files before checking error rate (avoid aborting on small batches)
MIN_FILES_FOR_ERROR_RATE = 10


class WorkflowExecutionError(Exception):
    """Base exception for workflow execution errors."""

    pass


class SystemicErrorDetected(WorkflowExecutionError):
    """Raised when too many consecutive or rate-based errors indicate a systemic issue.

    This typically means:
    - API key is invalid
    - Network is down
    - Service is unavailable
    - Rate limiting in effect
    """

    def __init__(
        self,
        message: str = "",
        error_count: int = 0,
        total_count: int = 0,
        errors: list[dict] | None = None,
    ):
        super().__init__(message)
        self.error_count = error_count
        self.total_count = total_count
        self.errors = errors or []


def _is_quota_error(exception: Exception) -> bool:
    """Detect if an exception is a quota/rate-limit error.

    Delegates to the LLM error taxonomy rather than substring-matching.
    The old bare-"403" match labelled every auth failure a quota problem —
    a DeepL pro key on the free host ("DeepL translate failed (403):
    Forbidden") surfaced as "Provider quota or rate limit reached. Top up
    account…", pointing the user at billing instead of the key (2026-09-03).
    """
    from fichero_server.llm import _is_provider_quota_error  # noqa: PLC0415

    is_quota, _status, _detail = _is_provider_quota_error(exception)
    return is_quota


def _generate_node_names(workflow: WorkflowDef) -> dict[str, str]:
    """Generate human-readable node names from workflow definition.

    Uses label if available, otherwise tool name. Ensures uniqueness by
    appending numbers if needed.

    Args:
        workflow: The workflow definition

    Returns:
        Dictionary mapping node ID (UUID) to human-readable name
    """
    node_names: dict[str, str] = {}
    name_counts: dict[str, int] = {}

    for node in workflow.nodes:
        # Use label if available, otherwise capitalize tool name
        base_name = node.label or node.tool.replace("_", " ").title()

        # Ensure uniqueness
        if base_name in name_counts:
            name_counts[base_name] += 1
            unique_name = f"{base_name} {name_counts[base_name]}"
        else:
            name_counts[base_name] = 1
            unique_name = base_name

        node_names[node.id] = unique_name

    return node_names


#: Tools that only route or combine — an "exit" that is one of these is not the
#: workflow's real deliverable, so the recompute rule looks past it.
_PASSTHROUGH_TOOLS = {"aggregate", "route", "merge", "collect", "sub_workflow"}


def _should_recompute(
    state: dict, node_id: str, node_tool: str, workflow_config: dict | None
) -> bool:
    """Whether this node must redo its work rather than reuse a cached result.

    Two ways in, and they are different intents:

    * a FORCED run (Option-held) — everything recomputes, no exceptions;
    * an ordinary explicit run — the workflow's terminal deliverable
      recomputes, while upstream dependencies may still reuse.

    The second is what makes "rerun Detect Regions" mean something. Without it
    the only honest options were "reuse everything and report 0ms" or "redo
    everything including a transcription nobody asked to redo".
    """
    if state.get("force_recompute"):
        return True
    if node_tool in _PASSTHROUGH_TOOLS:
        return False
    exits = (workflow_config or {}).get("exit_node_ids") or set()
    return node_id in exits


#: Pages of a fan-out inside the function now, by run (thread) id. The runner keeps driving its event stream while a paused
#: run still has pages reading, so the pause is raised by the fan-out and no page is cancelled mid-read (#5932).
_PAGES_READING: dict[str, int] = {}

#: The run the runner is driving, set by the runner before it streams. A sub-workflow's fan-out keys its pages by the CHILD's
#: task id, so they are counted under this one instead: a Pause during a child's fan-out does not cut them either (#5933).
TOP_RUN: ContextVar[str | None] = ContextVar("fichero_top_run", default=None)


def pages_reading(run_id: str) -> int:
    return _PAGES_READING.get(run_id, 0)


def _count_page_reading(run_id: str, delta: int) -> str:
    """Count a page in or out under the top run (else its own run); returns the key it was counted under."""
    key = TOP_RUN.get() or run_id or ""
    left = _PAGES_READING.get(key, 0) + delta
    if left > 0:
        _PAGES_READING[key] = left
    else:
        _PAGES_READING.pop(key, None)
    return key


def build_graph(
    workflow: WorkflowDef,
    enable_parallel: bool = True,
    event_callback: Any | None = None,
    checkpointer: Any | None = None,
    interrupt_before: list[str] | None = None,
    interrupt_after: list[str] | None = None,
    skip_cache: bool = False,
) -> Any:
    """Build a LangGraph StateGraph from a workflow definition.

    Args:
        workflow: The workflow definition
        enable_parallel: Whether to enable parallel file processing (default: True)
        event_callback: Optional async callback for emitting SSE events during parallel
            processing. Signature: async def callback(event_type: str, data: dict) -> None
        checkpointer: Optional LangGraph checkpointer for state persistence
        skip_cache: If True, bypass node result cache (still writes to cache)

    Returns:
        Compiled LangGraph ready for execution
    """
    from langgraph.graph import StateGraph, START, END  # noqa: PLC0415

    # Generate human-readable node names for the graph
    node_names = _generate_node_names(workflow)

    # Create state graph
    graph = StateGraph(State)

    # Build LLM config from workflow defaults
    llm_config = LLMConfig(
        provider=workflow.provider,
        model=workflow.model,
    )

    # Workflow-level config for resolver
    # THE WORKFLOW'S TERMINAL DELIVERABLE (2026-08-23). Daniel, running the
    # Detect Regions workflow: "if we rerun region it should redo it."
    #
    # An explicit run of a workflow recomputes what that workflow is FOR.
    # Upstream nodes may still reuse — that is what reuse is for, and a
    # transcription feeding a regions pass should not be redone to satisfy a
    # regions re-run. So the rule is scoped to the exit node(s): the ones no
    # edge leaves.
    #
    # A fan-in aggregator sitting after the real tool would make "exit" the
    # wrong node, so the set is narrowed to nodes that actually DO work —
    # a pure router or aggregator at the end is skipped and its upstream tool
    # nodes take its place, per branch.
    _edge_sources = {edge.source for edge in workflow.edges}
    _exit_node_ids = {
        node.id for node in workflow.nodes if node.id not in _edge_sources
    }

    workflow_config = {
        "provider": workflow.provider,
        "model": workflow.model,
        "timeout": workflow.timeout_seconds,
        "workflow_id": workflow.id,
        "skip_cache": skip_cache,
        "exit_node_ids": _exit_node_ids,
    }

    # Validate edge references before any downstream node_names lookup.
    valid_node_ids = {node.id for node in workflow.nodes}
    for edge in workflow.edges:
        if edge.route_map:
            if edge.source not in valid_node_ids:
                raise ValueError(
                    f"Route-map edge source {edge.source!r} is not in workflow nodes"
                )
            unknown_targets = [v for v in edge.route_map.values() if v not in valid_node_ids]
            if unknown_targets:
                raise ValueError(
                    f"Route-map edge targets are not in workflow nodes: {unknown_targets}"
                )
            continue
        if edge.source not in valid_node_ids or edge.target not in valid_node_ids:
            raise ValueError(
                "Edge references unknown node "
                f"(source={edge.source!r}, target={edge.target!r}); "
                f"known nodes: {sorted(valid_node_ids)}"
            )

    # Build edge lookup for auto-wiring (route_map edges have no single target)
    edges_by_target = {}
    for edge in workflow.edges:
        if edge.route_map or not edge.target:
            continue
        if edge.target not in edges_by_target:
            edges_by_target[edge.target] = []
        edges_by_target[edge.target].append(
            {
                "source": edge.source,
                "source_port": edge.source_port,
                "target_port": edge.target_port,
            }
        )

    # Identify parallel processing edges (source -> batch tool)
    parallel_edges = set()
    if enable_parallel:
        for edge in workflow.edges:
            target_node = workflow.get_node(edge.target)
            if target_node and target_node.tool in PARALLEL_TOOLS:
                # Check if source outputs files
                source_node = workflow.get_node(edge.source)
                if source_node and source_node.tool in SOURCE_TOOLS:
                    parallel_edges.add((edge.source, edge.target))
                    logger.info(
                        f"Parallel edge detected: {edge.source} -> {edge.target}"
                    )

    # Identify route_map edges whose targets are PARALLEL_TOOLS (#2236).
    # Example: classify → route_map → {typescript: transcribe-ts, ...}
    # These need the same per-file Send fan-out as direct SOURCE→PARALLEL edges.
    # Maps routed_target_id → files_source_id. The files source comes from the
    # edge's explicit ``route_files_source`` declaration when present (#4324);
    # otherwise the legacy inference walks one hop upstream of the routing node
    # looking for a SOURCE_TOOL (kept for user-authored workflows that predate
    # the explicit field).
    route_map_parallel: dict[str, str] = {}
    if enable_parallel:
        for edge in workflow.edges:
            if not edge.route_map:
                continue
            declared_source = getattr(edge, "route_files_source", None)
            if declared_source:
                declared_node = workflow.get_node(declared_source)
                if not (declared_node and declared_node.tool in SOURCE_TOOLS):
                    raise ValueError(
                        f"Route-map edge {edge.id!r} declares "
                        f"route_files_source={declared_source!r}, which is not "
                        f"a source node (files/collection/folder/search)"
                    )
            for target_id in edge.route_map.values():
                target_node = workflow.get_node(target_id)
                if not (target_node and target_node.tool in PARALLEL_TOOLS):
                    continue
                if declared_source:
                    route_map_parallel[target_id] = declared_source
                    logger.info(
                        "Route-map fan-out declared: %s → %s (files from %s)",
                        edge.source, target_id, declared_source,
                    )
                    continue
                # Walk one hop upstream to find the SOURCE_TOOL providing files
                for upstream in workflow.edges:
                    if upstream.target != edge.source:
                        continue
                    up_node = workflow.get_node(upstream.source)
                    if up_node and up_node.tool in SOURCE_TOOLS:
                        route_map_parallel[target_id] = upstream.source
                        logger.info(
                            "Route-map fan-out detected: %s → %s (files from %s)",
                            edge.source, target_id, upstream.source,
                        )
                        break

    # Per-page pipelining (lane step 2): chain Sends through consecutive
    # ELEMENTWISE stages. A chain edge A→B replaces B's batch call with a
    # per-item _process/_aggregate pair fed by Command(goto=Send) from A's
    # branches — the item payload (upstream text/value) travels WITH the
    # Send, so B consumes A's per-item output without an aggregation hop.
    chain_successors: dict[str, list[str]] = {}
    chained_targets: set[str] = set()
    chain_edges: set[tuple[str, str]] = set()
    if enable_parallel and _stream_elementwise_enabled():
        from fichero_server.workflows.registry import get_tool_def  # noqa: PLC0415

        def _parallelism_of(node_id_: str) -> str:
            node_ = workflow.get_node(node_id_)
            tool_def_ = get_tool_def(node_.tool) if node_ else None
            return tool_def_.parallelism if tool_def_ else "batch"

        stage_frontier = {t for (_, t) in parallel_edges} | set(route_map_parallel)
        staged = set(stage_frontier)
        while stage_frontier:
            next_frontier: set[str] = set()
            for edge in workflow.edges:
                if edge.route_map or edge.condition:
                    continue
                if edge.source not in stage_frontier:
                    continue
                if (edge.source, edge.target) in parallel_edges:
                    continue
                if _parallelism_of(edge.source) != "elementwise":
                    continue
                if _parallelism_of(edge.target) != "elementwise":
                    continue
                targets = chain_successors.setdefault(edge.source, [])
                if edge.target not in targets:
                    targets.append(edge.target)
                chain_edges.add((edge.source, edge.target))
                if edge.target not in staged:
                    staged.add(edge.target)
                    chained_targets.add(edge.target)
                    next_frontier.add(edge.target)
            stage_frontier = next_frontier
        if chain_edges:
            logger.info(
                "Elementwise Send-chaining active for edges: %s",
                sorted(chain_edges),
            )

    # Add nodes using human-readable names
    for node_def in workflow.nodes:
        tool_fn = get_tool(node_def.tool)
        if tool_fn is None:
            raise ValueError(f"Unknown tool: {node_def.tool}")

        incoming_edges = edges_by_target.get(node_def.id, [])
        node_name = node_names[node_def.id]  # Human-readable name

        # Check if this node receives parallel fan-out (direct edge OR route_map)
        is_parallel_target = (
            any((e["source"], node_def.id) in parallel_edges for e in incoming_edges)
            or node_def.id in route_map_parallel
            or node_def.id in chained_targets
        )

        if is_parallel_target:
            # Create single-file processing node for parallel execution
            node_fn = _make_parallel_node_function(
                node_def, tool_fn, llm_config, workflow_config, event_callback,
                chain_process_names=[
                    f"{node_names[t]}_process"
                    for t in chain_successors.get(node_def.id, [])
                ],
                step_name=node_name,
            )
            # Add aggregation node
            agg_fn = _make_aggregation_function(node_def.id)
            graph.add_node(f"{node_name}_process", node_fn)
            graph.add_node(f"{node_name}_aggregate", agg_fn)
        else:
            # Standard node
            node_fn = _make_node_function(
                node_def,
                tool_fn,
                llm_config,
                workflow_config,
                incoming_edges,
                event_callback,
                step_name=node_name,
            )
            graph.add_node(node_name, node_fn)

    # Add edges
    # Group parallel edges by source node (one conditional edge per source).
    # A source may connect to the SAME parallel target through more than one
    # port (e.g. files-source → transcribe carries both `files` and the
    # per-page `documents` port, #2523). The fan-out is per (source, target),
    # not per port, so the target must appear ONCE — otherwise the per-file
    # Send list is duplicated and every page is transcribed twice.
    parallel_by_source: dict[str, list[str]] = {}
    for edge in workflow.edges:
        if (edge.source, edge.target) in parallel_edges:
            targets = parallel_by_source.setdefault(edge.source, [])
            if edge.target not in targets:
                targets.append(edge.target)

    # Add fan-out conditional edges (one per source node)
    for source_id, target_ids in parallel_by_source.items():
        source_name = node_names[source_id]
        source_node = workflow.get_node(source_id)
        fan_out_fn = _make_fan_out_function(
            source_id,
            target_ids,
            node_names,
            source_tool=source_node.tool if source_node else None,
        )
        target_process_names = [f"{node_names[t]}_process" for t in target_ids]
        graph.add_conditional_edges(source_name, fan_out_fn, target_process_names)
        # Connect each process node to its aggregate
        for target_id in target_ids:
            target_name = node_names[target_id]
            graph.add_edge(f"{target_name}_process", f"{target_name}_aggregate")

    # Chained stages get the same process→aggregate pairing; their _process
    # is fed by Command(goto=Send) from the upstream stage's branches.
    for chained_id in chained_targets:
        chained_name = node_names[chained_id]
        graph.add_edge(f"{chained_name}_process", f"{chained_name}_aggregate")

    def _source_graph_name(source_id: str) -> str:
        source_name = node_names[source_id]
        source_is_parallel = (
            any(
                (e.source, e.target) in parallel_edges and e.target == source_id
                for e in workflow.edges
            )
            or source_id in route_map_parallel
            or source_id in chained_targets
        )
        if source_is_parallel:
            return f"{source_name}_aggregate"
        return source_name

    unconditional_by_target: dict[str, list[Any]] = {}
    for edge in workflow.edges:
        if edge.route_map or edge.condition or (edge.source, edge.target) in parallel_edges:
            continue
        if (edge.source, edge.target) in chain_edges:
            continue  # wired by Command(goto=Send) from the upstream branch
        unconditional_by_target.setdefault(edge.target, []).append(edge)

    # Node ids that were registered as _process + _aggregate (not bare name).
    # Any edge whose TARGET is in this set must route to "{name}_process".
    parallel_target_node_ids: set[str] = (
        {target for (_, target) in parallel_edges}
        | set(route_map_parallel.keys())
        | chained_targets
    )

    def _target_graph_name(target_id: str) -> str:
        name = node_names[target_id]
        if target_id in parallel_target_node_ids:
            return f"{name}_process"
        return name

    waiting_edge_targets: set[str] = set()
    for target_id, incoming in unconditional_by_target.items():
        source_names = list(dict.fromkeys(_source_graph_name(edge.source) for edge in incoming))
        if len(source_names) <= 1:
            continue
        graph.add_edge(source_names, _target_graph_name(target_id))
        waiting_edge_targets.add(target_id)

    # Add non-parallel edges
    added_simple_edges: set[tuple[str, str]] = set()
    for edge in workflow.edges:
        source_name = node_names[edge.source]

        if edge.route_map:
            # Route_map targets that are PARALLEL_TOOLS need combined route+fan-out.
            has_parallel_targets = any(
                tid in route_map_parallel for tid in edge.route_map.values()
            )
            if has_parallel_targets and enable_parallel:
                fan_out_fn = _make_route_map_fan_out_function(
                    edge.route_key, edge.route_map, node_names, route_map_parallel,
                    source_tool_by_id={n.id: n.tool for n in workflow.nodes},
                )
                path_map = {}
                for tid in edge.route_map.values():
                    if tid in route_map_parallel:
                        path_map[f"{node_names[tid]}_process"] = f"{node_names[tid]}_process"
                        # #4345: the direct SOURCE→PARALLEL wiring above pairs
                        # every _process with its _aggregate; the route_map
                        # fan-out never did. The routed branch therefore ran
                        # its _process node and then dead-ended — no aggregate,
                        # no outputs, no exit-node completion, and the run died
                        # with "stream ended before exit node(s) completed".
                        graph.add_edge(
                            f"{node_names[tid]}_process",
                            f"{node_names[tid]}_aggregate",
                        )
                    else:
                        path_map[node_names[tid]] = node_names[tid]
                graph.add_conditional_edges(source_name, fan_out_fn, path_map)
            else:
                route_fn = _make_route_function(edge.route_key, edge.route_map, node_names)
                path_map = {node_names[tid]: node_names[tid] for tid in edge.route_map.values()}
                graph.add_conditional_edges(source_name, route_fn, path_map)
            continue

        target_name = _target_graph_name(edge.target)

        if (edge.source, edge.target) in parallel_edges:
            continue  # Already handled above
        elif (edge.source, edge.target) in chain_edges:
            continue  # Wired by Command(goto=Send) from the upstream branch
        elif edge.target in waiting_edge_targets and not edge.condition:
            continue  # Already handled as a fan-in waiting edge above
        elif edge.condition:
            # Conditional edge (for branching)
            condition_fn = _make_condition_function(edge.condition, workflow_config)
            graph.add_conditional_edges(
                source_name, condition_fn, {True: target_name, False: END}
            )
        else:
            graph_source_name = _source_graph_name(edge.source)
            edge_key = (graph_source_name, target_name)
            if edge_key in added_simple_edges:
                continue
            graph.add_edge(graph_source_name, target_name)
            added_simple_edges.add(edge_key)

    # Connect START to entry nodes
    entry_nodes = workflow.get_entry_nodes()
    if not entry_nodes:
        raise ValueError("Workflow has no entry nodes")

    for entry_id in entry_nodes:
        entry_name = node_names[entry_id]
        graph.add_edge(START, entry_name)

    # Connect exit nodes to END
    exit_nodes = workflow.get_exit_nodes()
    for exit_id in exit_nodes:
        exit_name = node_names[exit_id]
        # Check if this exit node was parallelized (direct edge OR route_map fan-out)
        is_parallel = (
            any(
                (e.source, e.target) in parallel_edges and e.target == exit_id
                for e in workflow.edges
            )
            or exit_id in route_map_parallel
            or exit_id in chained_targets
        )
        if is_parallel:
            graph.add_edge(f"{exit_name}_aggregate", END)
        else:
            graph.add_edge(exit_name, END)

    return graph.compile(
        checkpointer=checkpointer,
        interrupt_before=interrupt_before,
        interrupt_after=interrupt_after,
    )


def _make_node_function(
    node_def: NodeDef,
    tool_fn: callable,
    llm_config: LLMConfig,
    workflow_config: dict[str, Any] | None = None,
    incoming_edges: list[dict] | None = None,
    event_callback: Any | None = None,
    step_name: str = "",
):
    """Create a node function that wraps a tool.

    The node function:
    1. Resolves inputs using path syntax ($.nodes.x.y, etc.)
    2. Calls the tool with resolved inputs
    3. Updates state with tool output

    Args:
        node_def: The node definition
        tool_fn: The tool function to call
        llm_config: LLM configuration
        workflow_config: Workflow-level configuration
        incoming_edges: List of edges where this node is the target (for auto-wiring)
    """
    node_llm_config = _resolve_node_llm_config(node_def, llm_config)

    # Pre-compute caching eligibility once (closure over node_def + workflow_config).
    workflow_id = workflow_config.get("workflow_id", "") if workflow_config else ""
    skip_cache = workflow_config.get("skip_cache", False) if workflow_config else False
    _is_seq_cacheable = is_sequentially_cacheable(node_def.tool)

    async def node_function(state: State) -> dict:
        """Execute the tool and update state."""
        node_id = node_def.id
        node_label = node_def.label or node_def.tool

        # Stamp node identity for artifact provenance (#4313): save_artifact
        # reads it via workflows.node_context to fill step_name/workflow_id.
        set_current_node(node_id, node_label, workflow_id, run_id=state.get("task_id") or "", step=step_name,
                         tool=node_def.tool)

        # Episode-ledger attribution (2026-08-12): every model call made
        # under this node records with the run's identity. ContextVars flow
        # into the awaited tool and its child tasks; recording itself is
        # auxiliary and a no-op when the state has no library.
        from fichero_server.observability import episodes

        episodes.set_library(state.get("library_path") or None)
        episodes.set_run_context({
            "thread_id": state.get("task_id"),
            "workflow_id": workflow_id or state.get("workflow_id"),
            "node": node_def.tool,
            "node_id": node_id,
        })

        completed_nodes = state.get("completed_nodes") or []
        if node_id in completed_nodes:
            logger.info("Skipping already-completed node: %s", node_id)
            return {}

        # A node's start is a boundary too (`workflows.stop-cancels-at-every-boundary`, #4402): a serial node with no
        # per-item loop reports no progress, so a Stop or Pause pressed while the node before it ran must land here, not
        # after this node's single long call. Stop is checked first: a run both paused and stopped is stopped.
        from fichero_server.execution.cancellation import (  # noqa: PLC0415
            WorkflowCancelled,
            WorkflowPaused,
            cancellation_requested,
            pause_requested,
        )

        entry_run_id = state.get("task_id", "")
        if cancellation_requested(entry_run_id):
            raise WorkflowCancelled(entry_run_id)
        if pause_requested(entry_run_id):
            raise WorkflowPaused(entry_run_id)

        if incoming_edges:
            outputs = state.get("outputs", {}) or {}
            missing_sources = sorted(
                {
                    source_node
                    for edge in incoming_edges
                    if (source_node := edge.get("source") or edge.get("source_node_id"))
                    and source_node not in outputs
                }
            )
            if missing_sources:
                logger.info(
                    "Deferring %s until upstream output(s) exist: %s",
                    node_id,
                    ", ".join(missing_sources),
                )
                return {}

        logger.info(
            f"Running: {node_label} (tool: {node_def.tool}, provider: {node_llm_config.provider or 'NOT SET'})"
        )

        try:
            # Convert input_mappings to inputs dict for resolver
            # input_mappings: [{port_id: "files", source_path: "$.nodes.x.files"}]
            # -> inputs: {"files": "$.nodes.x.files"}
            inputs_from_mappings = {}
            for mapping in node_def.input_mappings:
                inputs_from_mappings[mapping.port_id] = mapping.source_path

            # AUTO-WIRE: If no explicit input_mappings, use edges to wire inputs
            # This allows visual connections to automatically pass data
            if incoming_edges and not inputs_from_mappings:
                for edge in incoming_edges:
                    source_node = edge.get("source") or edge.get("source_node_id")
                    source_port = edge.get(
                        "source_port", "files"
                    )  # Default to "files" for source tools
                    target_port = edge.get(
                        "target_port", "files"
                    )  # Default to "files" for input
                    if source_node:
                        # Create automatic path reference: $.nodes.{source_node}.{source_port}
                        source_path = f"$.nodes.{source_node}.{source_port}"
                        existing = inputs_from_mappings.get(target_port)
                        if existing is None:
                            inputs_from_mappings[target_port] = source_path
                        elif isinstance(existing, list):
                            existing.append(source_path)
                        else:
                            inputs_from_mappings[target_port] = [existing, source_path]
                        logger.info(
                            f"Auto-wired: {target_port} <- $.nodes.{source_node}.{source_port}"
                        )

            # Merge: input_mappings take precedence over static inputs
            all_inputs = {**node_def.inputs, **inputs_from_mappings}

            # Resolve inputs from paths ($.nodes.x.y -> actual value)
            resolved_inputs = resolve_inputs(
                all_inputs,
                state,
                workflow_config,
            )

            # The terminal deliverable of an explicit run redoes its work;
            # upstream dependencies may still reuse. Node config still wins —
            # a node deliberately set force_ocr=False stays that way.
            if (
                _should_recompute(state, node_id, node_def.tool, workflow_config)
                and "force_ocr" not in resolved_inputs
                and "force_ocr" not in node_def.config
            ):
                resolved_inputs["force_ocr"] = True

            # Merge with static config (config takes precedence)
            tool_kwargs = {**resolved_inputs, **node_def.config}
            if node_def.tool == "sub_workflow":
                tool_kwargs.setdefault("__node_id", node_id)
            if event_callback:
                async def emit_tool_progress(
                    event_type: str,
                    data: dict[str, Any],
                ) -> None:
                    # #4402: the per-item cancellation boundary.
                    #
                    # Stop was previously honoured in only two places: the
                    # parallel fan-out (builder, #4317) and between LangGraph
                    # events in the runner. But most tools do NOT fan out —
                    # they loop over documents INSIDE one node, emitting no
                    # graph events until the whole node finishes. So a 200-page
                    # transcribe consulted the flag exactly once, at the end,
                    # and Stop appeared to do nothing while provider calls kept
                    # burning.
                    #
                    # Every such loop already calls this callback once per item
                    # to report progress, which makes it the one place that is
                    # both a genuine work boundary and shared by every
                    # per-item tool. Checking here reaches all of them without
                    # editing thirty loops, and cannot drift out of sync with
                    # them the way thirty separate checks would.
                    from fichero_server.execution.cancellation import (  # noqa: PLC0415
                        WorkflowCancelled,
                        WorkflowPaused,
                        cancellation_requested,
                        pause_requested,
                    )

                    run_id = state.get("task_id", "")
                    if cancellation_requested(run_id):
                        raise WorkflowCancelled(run_id)
                    # #4402 second half: Pause shares the same per-item
                    # boundary. Checked AFTER cancel on purpose — a run that
                    # was both paused and stopped is stopped.
                    if pause_requested(run_id):
                        raise WorkflowPaused(run_id)

                    payload = dict(data)
                    payload.setdefault("node_id", node_id)
                    await event_callback(event_type, payload)

                tool_kwargs["__progress_callback"] = emit_tool_progress

            # --- Sequential-node batch cache check (#2246) ---
            # Mirrors the per-file parallel cache but keys on the whole
            # input-files batch so catalogue/extract_all/cleanup re-runs
            # against unchanged files skip the LLM call entirely.
            seq_cache = None
            seq_cache_key = None
            if _is_seq_cacheable and not skip_cache:
                library_path = state.get("library_path", "")
                if library_path:
                    try:
                        db_path = Path(library_path) / "fichero.duckdb"
                        if db_path.exists():
                            seq_cache = get_node_cache(db_path)
                            file_paths = list(state.get("files") or [])
                            seq_cache_key = compute_batch_cache_key(
                                workflow_id=workflow_id,
                                node_id=node_id,
                                tool=node_def.tool,
                                config=node_def.config,
                                provider=node_llm_config.provider,
                                model=node_llm_config.model,
                                file_paths=file_paths,
                                text_fingerprint=(
                                    text_fingerprint(
                                        seq_cache._db, list(state.get("selected_doc_ids") or [])
                                    )
                                    if node_def.tool not in IMAGE_READING_TOOLS
                                    else ""
                                ),
                            )
                            # Unwrap the CacheEntry: the guard must judge the
                            # RESULT dict, not the wrapper (bool(entry) is
                            # always True, so a poisoned empty entry passed).
                            cached_result = seq_cache.get(seq_cache_key)
                            if cached_result is not None and not _result_worth_caching(
                                cached_result.result
                            ):
                                logger.info(
                                    "Stale empty sequential cache entry for %s; ignoring",
                                    node_label,
                                )
                                cached_result = None
                            if cached_result is not None:
                                logger.info(
                                    "Sequential cache HIT: %s (%d files)",
                                    node_label,
                                    len(file_paths),
                                )
                                outputs = dict(state.get("outputs", {}))
                                outputs[node_id] = cached_result.result
                                completed = list(state.get("completed_nodes", []))
                                completed.append(node_id)
                                return {
                                    "outputs": outputs,
                                    "completed_nodes": completed,
                                    "current_node": node_id,
                                }
                    except Exception as cache_err:
                        logger.warning(
                            "Sequential cache check failed for %s: %s",
                            node_label,
                            cache_err,
                        )

            # #4390: references become full documents for this one call only (not stored back in state).
            call_state = state
            if node_def.tool not in REF_AWARE_TOOLS:
                lib = state.get("library_path")
                if isinstance(tool_kwargs.get("documents"), list):
                    tool_kwargs["documents"] = hydrate_documents(tool_kwargs["documents"], lib)
                if isinstance(state.get("documents"), list):
                    call_state = {**state, "documents": hydrate_documents(state["documents"], lib)}

            # Call the tool with resolved inputs
            result = await tool_fn(
                inputs=tool_kwargs,
                state=call_state,
                llm_config=node_llm_config,
            )

            # Check if tool returned an error (tools return {"error": "..."} on failure).
            # Raise SystemicErrorDetected to ABORT the workflow rather than
            # silently set state.error and let downstream nodes proceed on
            # empty data (#839). The historical behaviour was to return-with-
            # error and continue, which produced indistinguishable-from-
            # success runs that hung waiting on missing inputs (e.g. extract_all
            # 100% guardrail-refused → empty entity context → catalogue
            # narrative call hung indefinitely).
            #
            # Tools that legitimately surface partial-success without aborting
            # should NOT return an "error" key — they should return their
            # partial result and rely on downstream consumers to handle missing
            # data. Setting "error" is now a hard abort signal.
            if isinstance(result, dict) and result.get("error"):
                error_msg = result["error"]
                print(f"[STEP] ✗ FAILED: {node_label}")
                print(f"[STEP]   Error: {error_msg}")
                logger.error(f"Node {node_id} tool returned error: {error_msg}")
                raise SystemicErrorDetected(
                    message=(f"Step '{node_label}' has no text to work on: the page has not been read yet. "
                             "Read it first (Set Up, Read), then run this again."
                             if error_msg == "No text provided" else f"Step '{node_label}' failed: {error_msg}"),
                    error_count=1,
                    total_count=1,
                    errors=[{"node": node_id, "error": error_msg}],
                )

            # #2613: a node that intentionally has nothing to do (e.g. an
            # empty-query Reference Corpus Search) reports a clear skip and
            # lets the pipeline continue with empty outputs. It must NOT be
            # treated as a failure or run through the quality gate.
            if isinstance(result, dict) and result.get("skipped"):
                skip_reason = result.get("skip_reason", "skipped")
                print(f"[STEP] ⊘ SKIPPED: {node_label} — {skip_reason}")
                logger.info("Node %s skipped: %s", node_id, skip_reason)

            # Quality gate (#1029): a node can return without raising yet
            # produce garbage — a page that OCR'd to box glyphs, a
            # transcription that is mostly [ilegible]. Advancing the
            # pipeline on that noise yields a "successful" but empty run
            # the user can't diagnose. When the node's quality_gate config
            # is on (default), abort so the failure is visible and the
            # cached re-run is cheap.
            #
            # The gate stops the run only when EVERY page the node
            # produced is garbage — a few bad pages in an otherwise-fine
            # multi-page document do not abort it. Gates on garbage, NOT
            # on empty output — emptiness is each tool's own concern.
            if isinstance(result, dict) and node_def.config.get(
                "quality_gate", True
            ):
                should_stop, reason = assess_result_quality(result)
                if should_stop:
                    print(f"[STEP] ✗ QUALITY GATE: {node_label}")
                    print(f"[STEP]   {reason}")
                    logger.error(
                        f"Node {node_id} failed quality gate: {reason}"
                    )
                    raise SystemicErrorDetected(
                        message=(
                            f"Step '{node_label}' produced unreadable "
                            f"output — {reason}"
                        ),
                        error_count=1,
                        total_count=1,
                        errors=[{"node": node_id, "error": reason}],
                    )

            # Page-level cross-document contamination heuristic (#1399):
            # flag suspicious outlier pages (language/jurisdiction mismatch)
            # without aborting the run.
            if isinstance(result, dict):
                contamination = detect_page_contamination_warnings(result)
                if contamination:
                    logger.warning(
                        "Node %s flagged %d possible mis-filed page(s)",
                        node_id,
                        len(contamination),
                    )
                    existing_warnings = result.get("quality_warnings")
                    if isinstance(existing_warnings, list):
                        result["quality_warnings"] = [
                            *existing_warnings,
                            *contamination,
                        ]
                    else:
                        result["quality_warnings"] = contamination

            # --- Sequential-node batch cache write (#2246) ---
            if (
                seq_cache is not None
                and seq_cache_key is not None
                and isinstance(result, dict)
                and _result_worth_caching(result)
            ):
                try:
                    seq_cache.set(
                        cache_key=seq_cache_key,
                        result=result,
                        workflow_id=workflow_id,
                        node_id=node_id,
                        tool=node_def.tool,
                        file_path=None,
                    )
                    logger.debug(
                        "Sequential cache SET: %s (%s)", node_label, seq_cache_key[:16]
                    )
                except Exception as cache_err:
                    logger.warning(
                        "Sequential cache write failed for %s: %s", node_label, cache_err
                    )

            # #4390: a source's output carries references, not page text; `documents_as: "full"` keeps the dump.
            if (
                node_def.tool in SOURCE_TOOLS
                and isinstance(result, dict)
                and isinstance(result.get("documents"), list)
                and (node_def.config or {}).get("documents_as") != "full"
            ):
                result = {**result, "documents": slim_documents(result["documents"])}

            # Update outputs
            outputs = dict(state.get("outputs", {}))
            outputs[node_id] = result

            # Track output files if tool produced any
            output_files = list(state.get("output_files", []))
            if isinstance(result, dict) and "output_files" in result:
                output_files.extend(result["output_files"])

            # Update completed nodes
            completed = list(state.get("completed_nodes", []))
            completed.append(node_id)

            print(f"[STEP] ✓ Completed: {node_label}")

            update = {
                "outputs": outputs,
                "output_files": output_files,
                "completed_nodes": completed,
                "current_node": node_id,
            }

            # #4283/#4379: publish a SOURCE node's resolved file list at run
            # level. `state["files"]` was only ever set on the per-file fan-out
            # path (the `Send` sub-states), so a preset that fans out per
            # DOCUMENT instead — every entity-extraction preset — finished with
            # no `files` in its terminal state at all. The run-level
            # empty-output detector short-circuits to "not empty" the moment
            # `files` is falsy (the deliberate no-input-workflow exemption from
            # #2244/#2245), so it could never fire on a named-entity run: a NER
            # run that extracted NOTHING reported a green `completed`. #4283
            # was fixed for the vision/transcription surface and silently open
            # for the entity surface. A source node already resolves this list;
            # this only makes it visible to the run boundary.
            if node_def.tool in SOURCE_TOOLS and isinstance(result, dict):
                source_files = result.get("files")
                if source_files:
                    update["files"] = list(source_files)

            return update

        except WorkflowCancelled:
            # #4402: a user pressing Stop is not a failure. Propagate
            # untouched so the runner reports the run as CANCELLED; falling
            # into the generic handler below would mark it 'failed' and
            # surface the cancellation as an error.
            raise
        except WorkflowPaused:
            # #4402 second half: same contract for Pause — the runner must
            # settle the run as PAUSED (resumable), not failed.
            raise
        except GraphBubbleUp:
            # LangGraph's own control flow (an interrupt() asking a person, a parent command) is
            # an ordinary Exception subclass; the catch-all below turned a review step's pause
            # into a failed run (#5371). It must reach LangGraph untouched.
            raise
        except SystemicErrorDetected:
            # Hard-abort signal — must propagate, not be reduced to a dict.
            # The aggregator + node-error paths raise this when the workflow
            # genuinely cannot continue; LangGraph propagates it to the
            # executor which marks the run as failed and stops the spinners
            # (#839).
            raise
        except Exception as e:
            error_msg = str(e)
            print(f"[STEP] ✗ FAILED: {node_label}")
            print(f"[STEP]   Error: {error_msg}")
            logger.error(f"Node {node_id} failed: {e}")

            # All unhandled node exceptions abort the workflow (#1347).
            # Prior behaviour: return {"error": ...} which set state.error
            # but let LangGraph advance to the next node — downstream nodes
            # (catalogue, kg_writer) then ran on empty data and silently
            # persisted nothing, reporting 'completed' with an empty KG.
            #
            # Fix: raise SystemicErrorDetected so LangGraph propagates the
            # exception and the runner marks the run as failed immediately.
            # Quota/rate-limit errors are detected and logged with more
            # specific context before raising; all others use a generic message.
            if _is_quota_error(e):
                logger.warning(
                    f"Quota/rate-limit error detected in {node_label}: {error_msg}"
                )
                raise SystemicErrorDetected(
                    message=f"Quota/rate-limit error in step '{node_label}': {error_msg}",
                    error_count=1,
                    total_count=1,
                )

            raise SystemicErrorDetected(
                message=f"Step '{node_label}' failed: {error_msg}",
                error_count=1,
                total_count=1,
                errors=[{"node": node_id, "error": error_msg}],
            )

    return node_function


def _make_fan_out_function(
    source_node_id: str,
    target_node_ids: list[str],
    node_names: dict[str, str],
    source_tool: str | None = None,
):
    """Create a function that fans out to parallel processing using Send API.

    For each file from the source node, creates Send() objects to process it
    in parallel across all target nodes.

    Args:
        source_node_id: UUID of source node
        target_node_ids: List of target node UUIDs
        node_names: Mapping from UUID to human-readable name
    """

    from langgraph.types import Send  # noqa: PLC0415

    # NOTE: no `-> list[Send]` return annotation. langgraph's
    # add_conditional_edges calls get_type_hints() on this function, which
    # evaluates annotations in the module namespace — where `Send` is NOT
    # defined (it's a function-local import to keep langgraph out of module
    # import time, per the May-18 lazy-import refactor). Annotating the return
    # re-introduced `NameError: name 'Send' is not defined` at graph-build.
    def fan_out(state: State):
        """Fan out to parallel file processing. Returns list[Send]."""
        # Get files from source node output (still uses UUID as key in outputs)
        source_output = state.get("outputs", {}).get(source_node_id, {})
        files = source_output.get("files", [])
        documents = source_output.get("documents", [])

        if not files:
            # Daniel's ruling (2026-08-11): a run over ZERO files FAILS
            # loudly instead of completing green — absence read as success
            # hid dead runs. The one deliberate exception is a search
            # source: an index-backed query legitimately finding nothing is
            # a result, not a failure (sources.py returns empty for it by
            # design). Every other source RAISES on an empty selection
            # (#4467), so reaching here without files means the run state
            # is broken — refuse to pretend the work happened.
            if source_tool == "search":
                logger.warning(
                    "Search source %s matched no files; workflow completes "
                    "with zero fan-out by design",
                    source_node_id,
                )
                return []
            raise ValueError(
                f"Fan-out from {node_names.get(source_node_id, source_node_id)} "
                f"received 0 files — refusing to complete a run that would do "
                f"nothing (source tool: {source_tool!r})"
            )

        total = len(files)
        logger.info(f"Fanning out {total} files to {len(target_node_ids)} targets")

        # Create Send for each file × each target
        sends = []
        for target_node_id in target_node_ids:
            target_name = node_names[target_node_id]
            for i, file_path in enumerate(files):
                # Find matching document metadata
                doc = None
                if i < len(documents):
                    doc = documents[i]
                elif documents:
                    # Try to match by path
                    for d in documents:
                        if isinstance(d, dict) and d.get("path") == file_path:
                            doc = d
                            break

                sends.append(
                    Send(
                        f"{target_name}_process",
                        {
                            # Pass single file info for this branch
                            "parallel_file": file_path,
                            "parallel_document": doc,
                            "parallel_index": i,
                            "parallel_total": total,
                            # Preserve essential state. Intentionally NOT
                            # copying the whole "outputs" dict here (#2532):
                            # _make_parallel_node_function reads only
                            # parallel_file/document/index/total + library_path,
                            # and its tool reads library_path/task_id from
                            # state — none read "outputs". At thousands of files
                            # this Send list materialises one payload per file
                            # BEFORE the vision semaphore throttles anything, so
                            # duplicating the full outputs-blob per Send was a
                            # multiplicative RAM cost for data nobody consumed.
                            # The aggregator runs in the main graph and still
                            # sees the full outputs channel.
                            "task_id": state.get("task_id", ""),
                            "workflow_id": state.get("workflow_id", ""),
                            "library_path": state.get("library_path", ""),
                            "only_doc_ids": state.get("only_doc_ids") or [],
                        },
                    )
                )

        # Memory bound at large fan-out widths (#2532/#2541 C3). Three costs,
        # only one of which is dangerous and it is already capped:
        #
        #  1. HEAVY in-flight work (image bytes, LLM request/response buffers).
        #     This is the OOM risk. It is bounded NOT here but at execution
        #     time: _make_parallel_node_function wraps each tool call in the
        #     module-global vision semaphore (_get_vision_semaphore, cap
        #     VISION_FAN_OUT_CONCURRENCY=4). LangGraph creates a coroutine per
        #     Send, but all but ~4 block on the semaphore before allocating any
        #     heavy buffer, so peak heavy memory is O(4), independent of file
        #     count. test_parallel_fan_out_bounds_concurrency locks this.
        #
        #  2. This Send list: O(files) lightweight descriptors. Each payload was
        #     trimmed (above) to a handful of small fields — NO "outputs" blob —
        #     so 5,000 files is a few MB of dict descriptors, not the
        #     multiplicative outputs-per-Send cost that motivated the trim.
        #
        #  3. parallel_results retention until the aggregator barrier — see the
        #     ponytail note in _make_aggregation_function. That is the genuine
        #     remaining O(files) ceiling; bounding it means streaming the
        #     barrier, which is the invasive "needs its own design" change.
        #
        # ponytail: chunking files into multi-file Sends would shrink (2) but is
        # deliberately NOT done — the per-file Send is a hard contract
        # (exactly-once per-page resume + distinct per-page cache keys, #896,
        # locked by test_parallel_checkpointer_resume), and a multi-file Send
        # loses per-file checkpoint/resume granularity. (2) is cheap; the real
        # throttle is the semaphore in (1).
        return sends

    return fan_out


def _make_route_map_fan_out_function(
    route_key: str,
    route_map: dict[str, str],
    node_names: dict[str, str],
    route_map_parallel: dict[str, str],
    source_tool_by_id: dict[str, str] | None = None,
):
    """Create a combined route + fan-out conditional edge function (#2236).

    When the route_key resolves to a PARALLEL_TOOL target, returns Send() objects
    (one per file from the upstream SOURCE_TOOL) instead of a string node name.
    For non-parallel targets, returns the target node name (standard routing).

    NOTE: no return type annotation — add_conditional_edges calls get_type_hints()
    in the module namespace where local Send import is not defined.
    """
    from langgraph.types import Send  # noqa: PLC0415

    first_target_id = next(iter(route_map.values()), "")
    first_is_parallel = first_target_id in route_map_parallel
    first_fallback = (
        f"{node_names[first_target_id]}_process"
        if first_is_parallel and first_target_id in node_names
        else node_names.get(first_target_id, "")
    )
    parts = route_key.rsplit(".", 1)
    needs_human_key = parts[0] + ".needs_human_selection" if len(parts) == 2 else ""

    def route_and_fan_out(state: State):
        from fichero_server.workflows.resolver import resolve_value  # noqa: PLC0415

        val = resolve_value(route_key, state, None)
        val_str = str(val) if val is not None else ""
        human_target = route_map.get("needs_human_selection")
        needs_human = bool(
            needs_human_key and resolve_value(needs_human_key, state, False)
        )
        if needs_human and human_target in node_names:
            logger.info(
                "route_map_fan_out: %r → needs_human_selection=True; routing to %s",
                route_key,
                node_names[human_target],
            )
            return node_names[human_target]

        target_id = route_map.get(val_str)

        if not target_id or target_id not in node_names:
            if human_target in node_names:
                logger.info(
                    "route_map_fan_out: key %r resolved to unknown value %r; routing to %s",
                    route_key,
                    val_str,
                    node_names[human_target],
                )
                return node_names[human_target]
            logger.warning(
                "route_map_fan_out: key %r resolved to unknown value %r; "
                "falling back to %s", route_key, val_str, first_fallback,
            )
            return first_fallback

        target_name = node_names[target_id]

        if target_id not in route_map_parallel:
            return target_name

        # Fan out: one Send per file from the upstream SOURCE_TOOL
        files_source_id = route_map_parallel[target_id]
        source_output = state.get("outputs", {}).get(files_source_id, {})
        files = source_output.get("files", [])
        documents = source_output.get("documents", [])

        if not files:
            # Same zero-file ruling as fan_out (2026-08-11): fail loudly
            # rather than routing to a _process node with no parallel_file —
            # that Send-less hop either errored downstream or no-opped into
            # a green run. Search sources keep the deliberate empty pass.
            files_source_tool = (source_tool_by_id or {}).get(files_source_id)
            if files_source_tool == "search":
                logger.warning(
                    "route_map_fan_out: search source %s matched no files "
                    "for %s; completing with zero fan-out by design",
                    files_source_id,
                    target_id,
                )
                return f"{target_name}_process"
            raise ValueError(
                f"route_map fan-out to {target_name} received 0 files from "
                f"{node_names.get(files_source_id, files_source_id)} — "
                f"refusing to complete a run that would do nothing "
                f"(source tool: {files_source_tool!r})"
            )

        total = len(files)
        sends = []
        for i, file_path in enumerate(files):
            doc = None
            if i < len(documents):
                doc = documents[i]
            elif documents:
                for d in documents:
                    if isinstance(d, dict) and d.get("path") == file_path:
                        doc = d
                        break
            sends.append(
                Send(
                    f"{target_name}_process",
                    {
                        "parallel_file": file_path,
                        "parallel_document": doc,
                        "parallel_index": i,
                        "parallel_total": total,
                        # No "outputs" blob per Send — see _make_fan_out_function
                        # (#2532): the parallel worker + its tool read only the
                        # parallel_* keys + library_path/task_id, never outputs.
                        "task_id": state.get("task_id", ""),
                        "workflow_id": state.get("workflow_id", ""),
                        "library_path": state.get("library_path", ""),
                        "only_doc_ids": state.get("only_doc_ids") or [],
                    },
                )
            )
        return sends

    return route_and_fan_out


def _make_parallel_node_function(
    node_def: NodeDef,
    tool_fn: callable,
    llm_config: LLMConfig,
    workflow_config: dict[str, Any] | None = None,
    event_callback: Any | None = None,
    chain_process_names: list[str] | None = None,
    step_name: str = "",
):
    """Create a node function that processes a single file in parallel.

    This is used with the Send API - each invocation processes one file.

    Args:
        event_callback: Optional async callback for emitting SSE events.
            Signature: async def callback(event_type: str, data: dict) -> None
    """
    node_llm_config = _resolve_node_llm_config(node_def, llm_config)

    # Extract caching config
    workflow_id = workflow_config.get("workflow_id", "") if workflow_config else ""
    skip_cache = workflow_config.get("skip_cache", False) if workflow_config else False
    is_cacheable = node_def.tool in CACHEABLE_TOOLS

    # Set by the first page whose failure holds for every page (`page_retry.is_refusal_for_every_page`): the pages
    # not yet read do not start, and the node fails on it at once instead of trying page after page.
    refused_for_all: list[str] = []

    #: How many pages of this node are inside the function now, and how many of those hold a pause they raised (#5919).
    reading = {"active": 0, "parked": 0}
    PAUSE_WAITS_FOR_READING_SECONDS = 600.0

    async def parallel_node_function(state: State) -> dict:
        """One page; a page the run's Pause cut short waits until every page still reading has finished, then raises the pause.

        Raised at once, the fan-out aborts and cancels the page that is mid-read: its paid result is lost and Resume reads it
        again. Held until the readers are done, their results are kept with the checkpoint and only undone pages are read
        on Resume (`activity.durable.paused-stays-paused`, `nothing-twice`; #5919)."""
        reading["active"] += 1
        run_key = _count_page_reading(state.get("task_id", "") or "", +1)
        parked = False
        try:
            try:
                return await _read_one_page(state)
            except WorkflowPaused:
                parked = True
                reading["parked"] += 1
                deadline = time.monotonic() + PAUSE_WAITS_FOR_READING_SECONDS
                run_id = state.get("task_id", "")
                while reading["active"] > reading["parked"] and time.monotonic() < deadline:
                    if cancellation_requested(run_id):  # a Stop while the pause waits stops at once (## 607)
                        raise WorkflowCancelled(run_id)
                    await asyncio.sleep(0.05)
                raise
        finally:
            reading["active"] -= 1
            _count_page_reading(run_key, -1)
            if parked:
                reading["parked"] -= 1

    async def _read_one_page(state: State) -> dict:
        """Process a single file in parallel."""
        node_id = node_def.id

        # Stamp node identity for artifact provenance (#4313). Each Send runs
        # in its own asyncio task (own context copy), so parallel branches
        # can't clobber each other.
        set_current_node(node_id, node_def.label or node_def.tool, workflow_id,
                         run_id=state.get("task_id") or "", step=step_name, tool=node_def.tool)

        # Get single file info from state (set by Send)
        file_path = state.get("parallel_file", "")
        document = state.get("parallel_document")
        index = state.get("parallel_index", 0)
        total = state.get("parallel_total", 1)
        # The passing cause of a first attempt that was read again (#5555).
        retried_after: str | None = None

        # Per-page pipelining (lane step 2): when this stage has chained
        # elementwise successors, EVERY branch outcome — success, cache hit,
        # error, cancel — must Send exactly one packet onward, or the next
        # stage's deferred-emission barrier (#837) waits for a count that
        # never arrives. Failures travel as markers the next stage
        # short-circuits on.
        from langgraph.types import Command, Send  # noqa: PLC0415

        def _with_chaining(update: dict, *, failed: bool = False, error: str | None = None, skipped: bool = False):
            # Each result names its page, so the run's account can offer to read
            # the pages it did not do (#5555, `run_account`); and says when the
            # page was read a second time after a passing cause.
            for item in update.get("parallel_results", {}).get(node_id, []):
                if isinstance(document, dict) and document.get("id"):
                    item.setdefault("document_id", str(document["id"]))
                if retried_after:
                    item.setdefault("retried", retried_after)
            if not chain_process_names:
                return update
            if failed:
                payload_upstream: dict[str, Any] = {
                    "tool": node_def.tool,
                    "error": error or "upstream failed",
                }
                if skipped:  # left out of a reopen, not failed: the next stage leaves it out too
                    payload_upstream["skipped"] = True
            else:
                results_for_node = update.get("parallel_results", {}).get(node_id, [])
                branch_result = (
                    results_for_node[0].get("result") if results_for_node else None
                )
                payload_upstream = {
                    "tool": node_def.tool,
                    "text": (
                        branch_result.get("text", "")
                        if isinstance(branch_result, dict)
                        else ""
                    ),
                    "value": (
                        branch_result.get("value")
                        if isinstance(branch_result, dict)
                        else None
                    ),
                }
            sends = [
                Send(
                    name,
                    {
                        "parallel_file": file_path,
                        "parallel_document": document,
                        "parallel_index": index,
                        "parallel_total": total,
                        "parallel_upstream": payload_upstream,
                        "task_id": state.get("task_id", ""),
                        "workflow_id": state.get("workflow_id", ""),
                        "library_path": state.get("library_path", ""),
                    },
                )
                for name in chain_process_names
            ]
            return Command(update=update, goto=sends)

        def _skipped_result() -> dict:
            return {"parallel_results": {node_id: [{"file": file_path, "index": index, "total": total, "success": False,
                                                    "cancelled": True, "skipped": True,
                                                    "error": "not part of this reopen"}]}}

        upstream = state.get("parallel_upstream")
        if isinstance(upstream, dict) and upstream.get("skipped"):
            return _with_chaining(_skipped_result(), failed=True, error="not part of this reopen", skipped=True)
        if isinstance(upstream, dict) and upstream.get("error"):
            # An upstream chained stage failed for THIS item — propagate the
            # marker so every later stage's aggregate still reaches `total`.
            logger.info(
                "Chained branch %s [%s/%s] skipped: upstream %s failed (%s)",
                node_id, index + 1, total,
                upstream.get("tool", "?"), upstream["error"],
            )
            return _with_chaining(
                {
                    "parallel_results": {
                        node_id: [
                            {
                                "file": file_path,
                                "index": index,
                                "total": total,
                                "success": False,
                                "upstream_failed": True,
                                "error": (
                                    f"upstream {upstream.get('tool', '?')}: "
                                    f"{upstream['error']}"
                                ),
                            }
                        ]
                    }
                },
                failed=True,
                error=str(upstream["error"]),
            )
        chained_input = isinstance(upstream, dict) and not upstream.get("error")

        # #4317: per-file cancellation boundary. The Send fan-out materialises
        # one branch per file up front; without this check a cancel only lands
        # between LangGraph events on the main loop, so a long multi-file node
        # kept burning provider calls. task_id is the run id (thread_id on the
        # live path, item thread_id in batches).
        run_id_for_cancel = state.get("task_id", "")

        def _run_cancelled() -> bool:
            from fichero_server.execution.cancellation import (  # noqa: PLC0415
                cancellation_requested,
            )

            return cancellation_requested(run_id_for_cancel)

        def _cancelled_result() -> dict:
            logger.info(
                "Parallel branch %s [%s/%s] skipped: run %s cancelled",
                node_id,
                index + 1,
                total,
                run_id_for_cancel,
            )
            return {
                "parallel_results": {
                    node_id: [
                        {
                            "file": file_path,
                            "index": index,
                            "total": total,
                            "success": False,
                            "cancelled": True,
                            "error": "cancelled",
                        }
                    ]
                },
            }

        if _run_cancelled():
            return _with_chaining(_cancelled_result(), failed=True, error="cancelled")

        # A reopened run reads only the documents it names (`State.only_doc_ids`): the others stay as they were, and
        # are not read, whatever file list the run's checkpoint still holds (Retry on a stopped run's page).
        only_docs = state.get("only_doc_ids") or []
        if only_docs and isinstance(document, dict) and not ({document.get("id"), document.get("parent_id")} & set(only_docs)):
            return _with_chaining(_skipped_result(), failed=True, error="not part of this reopen", skipped=True)

        event_document_meta: dict[str, Any] = {}
        if isinstance(document, dict):
            leaf_id = document.get("id")
            parent_id = document.get("parent_id")
            display_name = document.get("name")
            sequence = document.get("sequence")
            if isinstance(parent_id, str) and parent_id and isinstance(leaf_id, str) and leaf_id:
                event_document_meta["document_id"] = parent_id
                event_document_meta["page_id"] = leaf_id
            elif isinstance(leaf_id, str) and leaf_id:
                event_document_meta["document_id"] = leaf_id
            if isinstance(display_name, str) and display_name:
                event_document_meta["display_name"] = display_name
            if isinstance(sequence, int):
                event_document_meta["sequence"] = sequence

        # Get library path for cache access
        library_path = state.get("library_path", "")

        # --- Cache Check ---
        cache = None
        cache_key = None
        if is_cacheable and library_path and not skip_cache and not chained_input:
            try:
                db_path = Path(library_path) / "fichero.duckdb"
                if db_path.exists():
                    cache = get_node_cache(db_path)
                    # Pass document.id so per-page PDF fan-out gets
                    # distinct cache keys even though all six page
                    # children share the parent PDF's path. (#896 root
                    # cause: shared key meant the page-1 result was
                    # returned for pages 2-6, producing Davidson ×6.)
                    doc_id_for_cache: str | None = None
                    if isinstance(document, dict):
                        doc_id_for_cache = document.get("id")
                    cache_key = compute_cache_key(
                        workflow_id=workflow_id,
                        node_id=node_id,
                        tool=node_def.tool,
                        config=node_def.config,
                        provider=node_llm_config.provider,
                        model=node_llm_config.model,
                        file_path=file_path,
                        document_id=doc_id_for_cache,
                        # A text reader's result depends on the words, not the image (#5361).
                        text_fingerprint=(
                            text_fingerprint(cache._db, [doc_id_for_cache])
                            if node_def.tool in TEXT_READING_TOOLS and doc_id_for_cache
                            else ""
                        ),
                        page_fingerprint=cache.page_fingerprint(doc_id_for_cache),
                    )

                    # Check cache. Treat empty/unusable cached entries as
                    # misses so existing poisoned entries from prior runs
                    # don't block recovery — pairs with the cache-write
                    # gate below that no longer stores empties (#834,
                    # #837 follow-up). Without this, libraries that
                    # cached an empty Apple Vision result while a
                    # bug was active stay broken until manually cleared.
                    # cache.get returns a CacheEntry WRAPPER; the tool result
                    # dict is entry.result. Both the worth-caching guard and
                    # the parallel_results item must see the RESULT, not the
                    # wrapper: feeding the entry through made the guard
                    # vacuously true (bool(entry)) and made the aggregator's
                    # isinstance(result, dict) miss every field — a cache HIT
                    # "completed" with empty text and downstream nodes died
                    # with "No text provided" (2026-09-02, Marshall sample).
                    cached_entry = cache.get(cache_key)
                    cached_result = (
                        cached_entry.result if cached_entry is not None else None
                    )
                    if cached_result is not None and not _result_worth_caching(cached_result):
                        logger.info(
                            f"Stale empty cache entry for {file_path}; ignoring + redoing"
                        )
                        cached_result = None
                    if cached_result is not None:
                        print(f"[PARALLEL] [{index + 1}/{total}] CACHE HIT: {file_path}")
                        logger.info(f"Cache hit for {file_path}")
                        reused = cache.reuse_note(cached_entry)
                        if event_callback:
                            try:
                                await event_callback(
                                    "file_complete",
                                    {
                                        "node_id": node_id,
                                        "file_path": file_path,
                                    "file_index": index,
                                    "file_total": total,
                                    "progress": float(index + 1) / max(total, 1),
                                    "cached": True,
                                    "reuse_note": reused,
                                    **event_document_meta,
                                },
                            )
                            except Exception as cb_err:
                                logger.warning(
                                    f"Failed to emit cached file_complete event: {cb_err}"
                                )

                        # Return cached result — chained successors still
                        # receive this item's Send (a cache hit is a success).
                        return _with_chaining({
                            "parallel_results": {
                                node_id: [
                                    {
                                        "file": file_path,
                                        "index": index,
                                        "total": total,
                                        "result": cached_result,
                                        "success": True,
                                        "cached": True,
                                        "reuse_note": reused,
                                    }
                                ]
                            },
                        })
            except Exception as cache_err:
                logger.warning(f"Cache check failed: {cache_err}")

        # Emit file_start event via callback
        if event_callback:
            try:
                await event_callback(
                    "file_start",
                    {
                        "node_id": node_id,
                        "file_path": file_path,
                        "file_index": index,
                        "file_total": total,
                        "progress": float(index) / max(total, 1),
                        **event_document_meta,
                    },
                )
            except Exception as e:
                logger.warning(f"Failed to emit file_start event: {e}")

        print(f"[PARALLEL] [{index + 1}/{total}] Processing: {file_path}")
        logger.info(f"Parallel processing file {index + 1}/{total}: {file_path}")

        try:
            # Build inputs for single file
            tool_inputs = {
                "files": [file_path],  # Single file as list
                "documents": (
                    [document] if node_def.tool in REF_AWARE_TOOLS
                    else hydrate_documents([document], state.get("library_path"))
                ) if document else [],
                **node_def.config,  # Static config
            }
            # The elementwise fan-out builds its inputs here rather than through
            # resolve_inputs, so the rule has to be honoured in both places or
            # a re-run would redo sequential nodes and silently not per-file
            # ones. Explicit node config still wins.
            if (
                _should_recompute(state, node_id, node_def.tool, workflow_config)
                and "force_ocr" not in tool_inputs
            ):
                tool_inputs["force_ocr"] = True
            # Chained stage: the item's payload is the upstream branch's
            # OUTPUT — a text-consuming tool (extract_entities, summarize)
            # reads it as its `text` input instead of erroring on a bare file.
            if chained_input:
                if isinstance(upstream.get("text"), str) and upstream["text"]:
                    tool_inputs.setdefault("text", upstream["text"])
                if upstream.get("value") is not None:
                    tool_inputs.setdefault("upstream_value", upstream["value"])
            if event_callback:
                async def emit_tool_progress(
                    event_type: str,
                    data: dict[str, Any],
                ) -> None:
                    payload = dict(data)
                    payload.setdefault("node_id", node_id)
                    payload.setdefault("file_path", file_path)
                    payload.setdefault("file_index", index)
                    payload.setdefault("file_total", total)
                    for meta_key, meta_value in event_document_meta.items():
                        payload.setdefault(meta_key, meta_value)
                    await event_callback(event_type, payload)

                tool_inputs["__progress_callback"] = emit_tool_progress

            # Cap concurrent in-flight vision/LLM calls to avoid OOM when a
            # large batch dispatches dozens of Sends simultaneously (#2221).
            # #4553: re-entrant slot — the tool acquires the same shared
            # semaphore internally, and a plain `async with semaphore` here
            # self-deadlocked every fan-out of 4+ files.
            # A page that fails for a passing cause (its model still loading,
            # memory short, the model server not ready) is read once more
            # before it counts as failed (#5555, `page_retry`).
            from fichero_server.workflows import page_retry  # noqa: PLC0415

            tries_left = 1
            while True:
                caught: Exception | None = None
                if refused_for_all:  # an earlier page's refusal holds for this page too: it does not try
                    result, error_msg = None, refused_for_all[0]
                    break
                async with vision_slot(remote=_is_remote_model(node_llm_config), neural=_is_neural_model(node_llm_config)):
                    # #4317: branches queued behind the semaphore re-check after
                    # acquiring it, so a cancel stops the queue within one file
                    # boundary instead of draining every waiting branch.
                    if _run_cancelled():
                        return _with_chaining(
                            _cancelled_result(), failed=True, error="cancelled"
                        )
                    if refused_for_all:  # refused while this page waited for its slot: it does not try (M4: all 26 tried)
                        result, error_msg = None, refused_for_all[0]
                        break
                    if event_callback:  # the file has its slot: its own time counts from here (#6178)
                        try:
                            await event_callback("file_running", {"node_id": node_id, "file_path": file_path})
                        except Exception as e:
                            logger.warning(f"Failed to emit file_running event: {e}")
                    try:
                        result = await tool_fn(
                            inputs=tool_inputs,
                            state=state,
                            llm_config=node_llm_config,
                        )
                    except Exception as exc:  # noqa: BLE001 -- judged below, re-raised unless read again
                        caught = exc

                # Check for errors - both top-level and in results array
                error_msg = None
                if caught is None and isinstance(result, dict):
                    # Check top-level error
                    if result.get("error"):
                        error_msg = result["error"]
                    # Also check results array for errors (defensive)
                    elif result.get("results"):
                        for r in result.get("results", []):
                            if isinstance(r, dict) and r.get("error"):
                                error_msg = r["error"]
                                # A refusal of the run's own language holds for every page; one of this page's own
                                # language holds for this page only (`VisionLocaleRefused.source`).
                                if (r.get("refusal") or {}).get("source") == "run" and not refused_for_all:
                                    refused_for_all.append(str(error_msg))
                                break
                cause = str(caught) if caught is not None else error_msg
                if (
                    tries_left
                    and page_retry.is_passing_cause(cause)
                    and not (caught is not None and _is_quota_error(caught))
                    and not _run_cancelled()
                ):
                    tries_left -= 1
                    retried_after = str(cause)
                    logger.info(
                        "Reading %s again after a passing cause: %s", file_path, cause
                    )
                    if event_callback:
                        try:
                            await event_callback(
                                "file_retry",
                                {
                                    "node_id": node_id,
                                    "file_path": file_path,
                                    "file_index": index,
                                    "file_total": total,
                                    "error": str(cause),
                                    **event_document_meta,
                                },
                            )
                        except Exception as cb_err:
                            logger.warning(f"Failed to emit file_retry event: {cb_err}")
                    await asyncio.sleep(page_retry.RETRY_AFTER_SECONDS)
                    continue
                if caught is not None:
                    from fichero_server.llm.spend import RefusedForTheRun  # noqa: PLC0415

                    if isinstance(caught, RefusedForTheRun) and not refused_for_all:
                        refused_for_all.append(str(caught))  # the cap or an unpriced model holds for every page: said once
                    raise caught
                break

            if error_msg:
                print(f"[PARALLEL] [{index + 1}/{total}] FAILED: {error_msg}")
                # Emit file_error event
                if event_callback:
                    try:
                        await event_callback(
                            "file_error",
                            {
                                "node_id": node_id,
                                "file_path": file_path,
                                "file_index": index,
                                "file_total": total,
                                "error": error_msg,
                                "progress": float(index + 1) / max(total, 1),
                                **event_document_meta,
                            },
                        )
                    except Exception as cb_err:
                        logger.warning(f"Failed to emit file_error event: {cb_err}")
                return _with_chaining({
                    "parallel_results": {
                        node_id: [
                            {
                                "file": file_path,
                                "index": index,
                                "total": total,  # Include total for SSE
                                "error": error_msg,
                                "success": False,
                                "refused_for_all": bool(refused_for_all) and error_msg == refused_for_all[0],
                            }
                        ]
                    },
                }, failed=True, error=error_msg)

            print(f"[PARALLEL] [{index + 1}/{total}] Completed: {file_path}")

            # --- Cache Write ---
            # Skip caching when the result has no usable content. An empty
            # transcribe returning "" gets cached forever and poisons every
            # subsequent run on the same file (#834 / #837 follow-up). Better
            # to re-do the work next time and hope for non-empty.
            if cache and cache_key and is_cacheable and _result_worth_caching(result):
                try:
                    cache.set(
                        cache_key=cache_key,
                        result=result,
                        workflow_id=workflow_id,
                        node_id=node_id,
                        tool=node_def.tool,
                        file_path=file_path,
                    )
                    logger.debug(f"Cached result for {file_path}")
                except Exception as cache_err:
                    logger.warning(f"Cache write failed: {cache_err}")
            elif cache and cache_key and is_cacheable:
                logger.info(
                    f"Skipping cache write for {file_path}: empty/unusable result"
                )

            # Emit file_complete event
            if event_callback:
                try:
                    await event_callback(
                        "file_complete",
                        {
                            "node_id": node_id,
                            "file_path": file_path,
                            "file_index": index,
                            "file_total": total,
                            "progress": float(index + 1) / max(total, 1),
                            **event_document_meta,
                        },
                    )
                except Exception as cb_err:
                    logger.warning(f"Failed to emit file_complete event: {cb_err}")

            # Return result for aggregation; chained successors get this
            # item's Send with the branch OUTPUT as their payload.
            return _with_chaining({
                "parallel_results": {
                    node_id: [
                        {
                            "file": file_path,
                            "index": index,
                            "total": total,  # Include total for SSE
                            "result": result,
                            "success": True,
                        }
                    ]
                },
            })

        except Exception as e:
            from fichero_server.execution.jobs import JobCancelled

            if isinstance(e, WorkflowPaused):
                # A page the run's Pause cut short is not a page that failed (#5919, `activity.durable.paused-stays-paused`):
                # returned as an error result it is recorded as this task's outcome, and Resume re-runs only the tasks that
                # have none, so the page was never read and the run "completed". Raised, the checkpoint keeps it undone.
                raise
            if isinstance(e, (WorkflowCancelled, JobCancelled)) or _run_cancelled():
                # The page was stopped (with its run, or alone: a person's Stop on the page; or its project closing,
                # #5608) while it waited for the lane: not done, not a page that failed. A page stopped alone skips,
                # and the run's next pages go on.
                return _with_chaining(_cancelled_result(), failed=True, error="cancelled")
            from fichero_server.workflows.circuit_breaker import RUN_PAUSING_ERRORS

            if isinstance(e, RUN_PAUSING_ERRORS):
                # The provider's credit fits fewer calls at once (#6671): the run was asked to pause with that cause. The page
                # is not one that failed, so the systemic-error rule never counts it and Continue reads it again.
                from fichero_server.workflows.node_context import get_current_node

                node = get_current_node()
                if node and node.run_id:
                    raise WorkflowPaused(node.run_id) from e
            error_msg = str(e)
            print(f"[PARALLEL] [{index + 1}/{total}] ERROR: {error_msg}")
            logger.error(f"Parallel processing failed for {file_path}: {e}")

            from fichero_server.llm import failure as _failure
            from fichero_server.llm.retry import _pause_the_run_for_credit

            # No credit or a refused key pauses the run (#6675, the table): ask it to pause with that cause and raise the
            # pause, not a systemic failure.
            if _failure.kind_of(e)[0] in ("no-credit", "key-refused"):
                provider_of = getattr(e, "provider", None) or "provider"
                if _pause_the_run_for_credit(provider_of, e):
                    from fichero_server.workflows.node_context import get_current_node

                    node = get_current_node()
                    raise WorkflowPaused(node.run_id) from e

            # Detect quota/rate-limit errors and pause workflow (#1222)
            if _is_quota_error(e):
                logger.warning(f"Quota/rate-limit error detected in parallel processing: {error_msg}")
                raise SystemicErrorDetected(
                    message=f"Quota/rate-limit error in {node_id}: {error_msg}",
                    error_count=1,
                    total_count=total,
                )

            # Emit file_error event for exception
            if event_callback:
                try:
                    await event_callback(
                        "file_error",
                        {
                            "node_id": node_id,
                            "file_path": file_path,
                            "file_index": index,
                            "file_total": total,
                            "error": error_msg,
                            "progress": float(index + 1) / max(total, 1),
                            **event_document_meta,
                        },
                    )
                except Exception as cb_err:
                    logger.warning(f"Failed to emit file_error event: {cb_err}")
            return _with_chaining({
                "parallel_results": {
                    node_id: [
                        {
                            "file": file_path,
                            "index": index,
                            "total": total,  # Include total for SSE
                            "error": error_msg,
                            "success": False,
                            "refused_for_all": bool(refused_for_all) and error_msg == refused_for_all[0],
                        }
                    ]
                },
            }, failed=True, error=error_msg)

    return parallel_node_function


def is_systemic(total: int, error_count: int, max_consecutive: int, refused_all: bool = False) -> bool:
    """Whether a run of failures is a fundamental problem rather than a few bad scans (`activity.run.systemic-error-rule`):
    five in a row (blank versos, a damaged folder) on a batch under MIN_FILES_FOR_ERROR_RATE, OR more than half of a batch
    of that many or more. A large batch is judged by its rate alone, so the verdict does not depend on the page order."""
    if refused_all:  # the same for every page: stop at the first
        return True
    if total < MIN_FILES_FOR_ERROR_RATE:
        return max_consecutive >= MAX_CONSECUTIVE_ERRORS
    return error_count / total > ERROR_RATE_THRESHOLD


def systemic_reason(total: int, error_count: int, max_consecutive: int, refused_all: bool = False) -> str:
    """Which rule of `is_systemic` fired, in words for the stop message: a refusal that holds for every page, five in a row
    on a small batch, or more than half of a large one."""
    if refused_all:
        return "the same refusal applies to every page"
    if total < MIN_FILES_FOR_ERROR_RATE:
        return f"{max(max_consecutive, 1)} pages in a row failed"
    return f"{error_count} of {total} pages failed"


def _make_aggregation_function(node_id: str):
    """Create a function that aggregates results from parallel processing.

    Collects all parallel results and combines them into a single output.
    Detects systemic errors (consecutive failures or high error rate) and raises
    SystemicErrorDetected to abort the workflow early.
    """

    async def aggregate(state: State) -> dict:
        """Aggregate parallel processing results.

        Defers emission until all parallel sends have landed (#837). Each
        parallel sub-node carries its `total` count alongside its result;
        we use it as a barrier — until len(parallel_results) >= total,
        return {} (no state update) so LangGraph re-fires the aggregator
        on the next per-Send arrival without committing partial output
        to downstream consumers.

        Without this barrier, the auto-aggregator was firing on the first
        Send dispatch with empty parallel_results and silently emitting
        an empty aggregate, which downstream user-aggregate nodes then
        consumed — leaving catalogue/extract_all with no text input even
        though transcribe was still running (#837, full trace in the
        issue). The deferred-emission pattern lets LangGraph's Send fan-
        out work as a true barrier.
        """
        # ponytail (#2541 C3 aggregator ceiling): this barrier holds ALL branch
        # results in State until the last Send lands — parallel_results[node_id]
        # is a list of `total` entries, each carrying the branch's full `result`
        # dict (transcription text, page_records, artifacts). At thousands of
        # files this is the dominant retained memory: O(files × result_size),
        # e.g. ~5,000 pages × a few KB of text/records ≈ tens of MB, plus the
        # per-Send checkpoint write-amplification the checkpointer must persist.
        # Bounding it requires STREAMING aggregation (persist + drop each branch
        # result as it lands, emit downstream incrementally) instead of the
        # all-at-once barrier — but the barrier is a correctness contract:
        # downstream nodes (catalogue, kg_writer) consume the COMPLETE aggregate,
        # and the deferred-emission barrier is exactly what fixed #837. Streaming
        # it is a separate design (incremental reducers + a downstream that can
        # consume partial input) and is intentionally NOT half-done here. Ceiling
        # for now: a run fans out at most one PARALLEL node's worth of pages at a
        # time, so peak retention is bounded by the largest single fan-out's
        # total page count, not the whole library.
        parallel_results = state.get("parallel_results", {}).get(node_id, [])

        if not parallel_results:
            logger.warning(f"No parallel results to aggregate for {node_id}")
            return {}

        # Determine expected count from the first result that carries one.
        # Returns 0 when no result carries `total` — defensive, would mean
        # every parallel_node_function forgot to thread `total` through.
        expected_total = 0
        for item in parallel_results:
            t = item.get("total") if isinstance(item, dict) else None
            if isinstance(t, int) and t > 0:
                expected_total = t
                break
        if expected_total > 0 and len(parallel_results) < expected_total:
            logger.info(
                f"Aggregator {node_id}: deferring — got "
                f"{len(parallel_results)}/{expected_total} results so far"
            )
            return {}

        # Sort by index to maintain order. A file a reopen left out (`only_doc_ids`) is neither read nor failed: it is not
        # counted at all, so it can neither fail the run nor raise the error rate.
        sorted_results = sorted((r for r in parallel_results if not r.get("skipped")), key=lambda x: x.get("index", 0))

        # Aggregate results
        all_texts = []
        all_results = []
        all_artifacts = []
        all_page_records: list[dict] = []
        errors = []
        success_count = 0
        # What the node did over all its pages (#5691: the Kraken node said 0 after reading 91 pages).
        processed_count = reused_count = 0

        # Track consecutive errors for systemic error detection
        consecutive_errors = 0
        max_consecutive_errors = 0
        refused_all = False

        for item in sorted_results:
            if item.get("success"):
                success_count += 1
                consecutive_errors = 0  # Reset on success
                result = item.get("result", {})
                if isinstance(result, dict):
                    if result.get("text"):
                        all_texts.append(result["text"])
                    if result.get("results"):
                        all_results.extend(result["results"])
                    if result.get("artifacts"):
                        all_artifacts.extend(result["artifacts"])
                    processed_count += int(result.get("processed_count") or 0)
                    reused_count += int(result.get("reused_count") or 0)
                    page_recs = result.get("page_records")
                    if isinstance(page_recs, list):
                        for rec in page_recs:
                            if isinstance(rec, dict) and rec.get("text"):
                                all_page_records.append(rec)
            else:
                consecutive_errors += 1
                max_consecutive_errors = max(max_consecutive_errors, consecutive_errors)
                if item.get("refused_for_all"):
                    refused_all = True  # the same for every page: stop at the first
                errors.append(
                    {
                        "file": item.get("file"),
                        "error": item.get("error"),
                    }
                )

        total = len(sorted_results)
        error_count = len(errors)
        error_rate = error_count / total if total > 0 else 0

        print(
            f"[AGGREGATE] {node_id}: {success_count}/{total} succeeded, {error_count} errors"
        )
        print(
            f"[AGGREGATE] Error rate: {error_rate:.1%}, Max consecutive errors: {max_consecutive_errors}"
        )

        # Check for systemic errors - these indicate fundamental issues that won't resolve
        # by continuing (e.g., invalid API key, network down, rate limiting)
        if is_systemic(total, error_count, max_consecutive_errors, refused_all):
            # Neutral wording on purpose: the wrapper used to say "…or rate
            # limiting", and _classify_provider_error keyword-matched the
            # WRAPPER, reporting "Provider quota reached" for 92 iCloud-evicted
            # files run through free on-device Apple Vision (2026-08-27).
            # The first underlying error is the classifiable content.
            error_msg = (
                f"Systemic error detected: {systemic_reason(total, error_count, max_consecutive_errors, refused_all)}"
                f" ({', '.join(str(e['file']) for e in errors[:3])}). "
                f"First error: {errors[0]['error'] if errors else 'unknown'}"
            )
            logger.error(error_msg)
            raise SystemicErrorDetected(
                message=error_msg,
                error_count=error_count,
                total_count=total,
                errors=errors[:10],  # Include first 10 errors for diagnosis
            )

        # Check error rate for larger batches
        if total >= MIN_FILES_FOR_ERROR_RATE and error_rate > ERROR_RATE_THRESHOLD:
            error_msg = (
                f"High error rate detected: {error_rate:.1%} ({error_count}/{total} failed). "
                f"Threshold is {ERROR_RATE_THRESHOLD:.0%}. "
                f"Common error: {errors[0]['error'] if errors else 'unknown'}"
            )
            logger.error(error_msg)
            raise SystemicErrorDetected(
                message=error_msg,
                error_count=error_count,
                total_count=total,
                errors=errors[:10],
            )

        if success_count == 0 and error_count > 0:
            error_msg = (
                f"All parallel branches failed for {node_id}. "
                f"First error: {errors[0]['error'] if errors else 'unknown'}"
            )
            logger.error(error_msg)
            raise SystemicErrorDetected(
                message=error_msg,
                error_count=error_count,
                total_count=total,
                errors=errors[:10],
            )

        # Build aggregated output. `records` carries per-page provenance
        # for the records port (extract_all, page_cleanup) — flat list of
        # {doc_id, text} across all parallel files, in the same parallel-
        # index order as `texts`. See vision_base._build_page_records_for_file.
        aggregated = {
            "text": "\n\n".join(all_texts),
            "texts": all_texts,
            "records": all_page_records,
            "results": all_results,
            "artifacts": all_artifacts,
            "success_count": success_count,
            "error_count": error_count,
            "processed_count": processed_count,
            "reused_count": reused_count,
            "errors": errors if errors else None,
            "max_consecutive_errors": max_consecutive_errors,
        }

        # Update outputs
        outputs = dict(state.get("outputs", {}))
        outputs[node_id] = aggregated

        # Update completed nodes
        completed = list(state.get("completed_nodes", []))
        if node_id not in completed:
            completed.append(node_id)

        return {
            "outputs": outputs,
            "completed_nodes": completed,
            "current_node": node_id,
        }

    return aggregate


def _make_condition_function(
    condition: str, workflow_config: dict[str, Any] | None = None
):
    """Create a condition function from a path-based expression.

    Supports:
    - $.nodes.x.success == true
    - $.nodes.x.count > 10
    - $.inputs.skip_step == true
    """

    def evaluate(state: State) -> bool:
        """Evaluate the condition expression."""
        return evaluate_condition(condition, state, workflow_config)

    return evaluate


def _make_route_function(
    route_key: str,
    route_map: dict[str, str],
    node_names: dict[str, str],
):
    """Create a routing function for multi-way conditional edges.

    Resolves route_key from state, looks up the result in route_map (value →
    node ID), and returns the corresponding graph node name.

    Behaviour when the value is unknown or needs_human_selection=True:
    - If the route_map has a "needs_human_selection" branch AND the source node
      set needs_human_selection=True (or the value is not in the route_map),
      the workflow is routed there so the condition is surfaced explicitly
      rather than silently continuing down an arbitrary branch.
    - If no such branch exists, falls back to the first route_map entry and
      logs at ERROR level so the missing branch is discoverable. (#2238)

    NOTE: no return type annotation — add_conditional_edges calls
    get_type_hints() in the module namespace where local imports are not
    defined.  See the fan_out function for the same pattern.
    """
    from fichero_server.workflows.resolver import resolve_value  # noqa: PLC0415

    first_node_name = node_names.get(next(iter(route_map.values()), ""), "")
    # Derive the needs_human_selection key from the same JSONPath namespace
    # as route_key so we don't need to hard-code the source node name.
    # e.g. "$.nodes.classify.script_type" → "$.nodes.classify.needs_human_selection"
    parts = route_key.rsplit(".", 1)
    needs_human_key = parts[0] + ".needs_human_selection" if len(parts) == 2 else ""

    def route(state: State):
        val = resolve_value(route_key, state, None)
        val_str = str(val) if val is not None else ""
        human_target = route_map.get("needs_human_selection")

        # Honour the needs_human_selection signal from the source node (#2238).
        # Prefer a dedicated "needs_human_selection" branch when available.
        needs_human = bool(
            needs_human_key and resolve_value(needs_human_key, state, False)
        )
        if needs_human and human_target in node_names:
            logger.info(
                "route_map: %r → needs_human_selection=True; routing to %s",
                route_key,
                node_names[human_target],
            )
            return node_names[human_target]

        target_id = route_map.get(val_str)
        if target_id and target_id in node_names:
            return node_names[target_id]
        if human_target in node_names:
            logger.info(
                "route_map: key %r resolved to unknown value %r; routing to %s",
                route_key,
                val_str,
                node_names[human_target],
            )
            return node_names[human_target]

        logger.error(
            "route_map: key %r resolved to unknown value %r "
            "(needs_human_selection=%r); falling back to %s. "
            "Add a '%s' or 'needs_human_selection' branch to the workflow route_map.",
            route_key,
            val_str,
            needs_human,
            first_node_name,
            val_str,
        )
        return first_node_name

    return route


async def execute_workflow(
    workflow: WorkflowDef,
    inputs: dict[str, Any],
    input_files: list[str] | None = None,
    library_path: str | None = None,
) -> State:
    """Execute a workflow with the given inputs.

    Args:
        workflow: The workflow definition
        inputs: Initial inputs to the workflow
        input_files: Optional list of input file paths
        library_path: Path to the .fichero library package (required for source tools)

    Returns:
        Final execution state
    """
    # Scheduled and file-triggered runs pass the STORED workflow, whose nodes are plain dicts;
    # build_graph needs a WorkflowDef, so every such run crashed before it started (#5372).
    from fichero_server.workflows.runtime import to_workflow_def  # noqa: PLC0415

    workflow = to_workflow_def(workflow)

    # Build the graph
    graph = build_graph(workflow)

    # Create initial state
    task_id = str(uuid.uuid4())
    initial_state: State = {
        "task_id": task_id,
        "workflow_id": workflow.id,
        "library_path": library_path or "",  # Required for source tools to access DB
        "inputs": inputs,
        "outputs": {},
        "current_node": "",
        "completed_nodes": [],
        "error": None,
        "input_files": input_files or [],
        "output_files": [],
        # Parallel execution state
        "parallel_results": {},
        "parallel_index": 0,
        "parallel_total": 0,
        "parallel_file": "",
        "parallel_document": None,
    }

    logger.info(f"Executing workflow: {workflow.name} (task_id: {task_id})")

    # Execute the graph
    final_state = await graph.ainvoke(initial_state)

    if final_state.get("error"):
        logger.error(f"Workflow failed: {final_state['error']}")
    else:
        logger.info(
            f"Workflow completed: {len(final_state.get('completed_nodes', []))} nodes"
        )

    return final_state
