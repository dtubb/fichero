"""
Workflow Execution Core Routes

Execute, stream, resume, and status-check workflows.
"""

import asyncio
import json
import logging
import queue
import threading
from typing import Any, AsyncGenerator, Literal, TYPE_CHECKING
from uuid import uuid4

from fastapi import (
    APIRouter,
    HTTPException,
    Depends,
    BackgroundTasks,
    Query,
    Request,
)
from fastapi.responses import StreamingResponse

from fichero_server.db import Database
from fichero_server.security.revocation import end_on_revoke
from fichero_server.api.errors import ErrorDetail
from fichero_server.api.library_header import require_library_path
from fichero_server.api.main import (
    get_library_database, get_library_database_for_write, input_document_ids, read_check, recipe_check, write_check,
)
from fichero_server.models import Workflow
from fichero_server.workflows.activity import get_activity_tracker
from fichero_server.workflows.workflow_store import WorkflowStore


from .schemas import (
    DryRunResponse,
    DryRunStep,
    ExecuteAcceptedResponse,
    ExecuteWorkflowRequest,
    ExecutionStatusResponse,
    ReadAgainResponse,
    ResumeWorkflowRequest,
    RunToolAloneRequest,
    format_sse,
    workflow_internal_error,
)
from fichero_server.api.lazy_routes import lazy_function
_get_workflow_state = lazy_function("fichero_server.execution.runner", "_get_workflow_state")
_run_workflow_in_background = lazy_function("fichero_server.execution.runner", "_run_workflow_in_background")
_set_workflow_state = lazy_function("fichero_server.execution.runner", "_set_workflow_state")

# NOTE: checkpointer / runtime / builder / validation are imported at CALL time,
# not here (#3950). Between them they pull langgraph and every tool (Quartz,
# MCP) — the engine paid all of it just to register this router at startup.
#
# AsyncDuckDBCheckpointer stays reachable as a MODULE ATTRIBUTE via __getattr__
# below, because tests patch
# `...workflow_execution.core.AsyncDuckDBCheckpointer.from_db_path`. That patch
# does a getattr on this module, which fires __getattr__, imports the real
# class and patches it — so the call-time imports inside the handlers below
# resolve to the same (patched) class object. Deferring the import must not
# break the seam the tests hold onto.
if TYPE_CHECKING:  # pragma: no cover - import-time typing only
    from fichero_server.workflows.checkpointer import AsyncDuckDBCheckpointer


def __getattr__(name: str):
    """Resolve the heavy workflow-execution names on first access (PEP 562)."""
    if name == "AsyncDuckDBCheckpointer":
        from fichero_server.workflows.checkpointer import AsyncDuckDBCheckpointer as _cls

        globals()[name] = _cls
        return _cls
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================================================
# Helper Functions
# =============================================================================


def _sanitize_for_json(value: Any) -> Any:
    """Recursively convert LangGraph/runtime values to JSON-safe data."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, dict):
        return {str(k): _sanitize_for_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_sanitize_for_json(v) for v in value]
    if hasattr(value, "model_dump"):
        return _sanitize_for_json(value.model_dump())
    try:
        json.dumps(value)
        return value
    except (TypeError, ValueError):
        return str(value)


def _build_workflow_with_checkpointer(
    workflow: Workflow,
    checkpointer: "AsyncDuckDBCheckpointer",
    interrupt_before: list[str] | None = None,
    interrupt_after: list[str] | None = None,
    enable_parallel: bool = True,
):
    """
    Build a workflow with checkpointing using the shared runtime path.
    """
    # Imported here rather than at module scope: pulls langgraph (#3950).
    from fichero_server.workflows.runtime import (  # noqa: PLC0415
        create_compiled_app_with_checkpointer,
        to_workflow_def,
    )

    workflow_def = to_workflow_def(workflow)
    return create_compiled_app_with_checkpointer(
        workflow_def,
        checkpointer=checkpointer,
        enable_parallel=enable_parallel,
        interrupt_before=interrupt_before,
        interrupt_after=interrupt_after,
    )


def validate_workflow_for_execution(
    workflow: Workflow,
    request: "ExecuteWorkflowRequest | None" = None,
    db: "Database | None" = None,
) -> None:
    """Fail fast on malformed workflows before spawning a background run (400 with every problem)."""
    errors = _execution_problems(workflow, request, db)
    if errors:
        detail = f"Workflow validation failed: {'; '.join(errors)}"
        logger.warning(
            "Workflow validation failed for id=%s name=%r: %s",
            workflow.id,
            workflow.name,
            detail,
        )
        raise HTTPException(
            status_code=400,
            detail=detail,
        )


def _execution_problems(
    workflow: Workflow,
    request: "ExecuteWorkflowRequest | None" = None,
    db: "Database | None" = None,
) -> list[str]:
    """Every reason this workflow cannot be run as asked, in words; empty when it can. No run is started and no model is
    called: a real run and a dry run (`workflows.canvas.dry-run`, #4370) ask this one function, so they cannot disagree.

    ``db`` resolves sub-workflow children the same way the list response does,
    so preflight sees the child THIS library holds — a user who edits a shared
    component edits a DB row, and validating the shipped JSON instead would
    pass a run that then executes something else.
    """
    # Imported here rather than at module scope: pulls langgraph + every tool (#3950).
    from fichero_server.workflows.builder import build_graph  # noqa: PLC0415
    from fichero_server.workflows.runtime import to_workflow_def  # noqa: PLC0415
    from fichero_server.workflows.subworkflow import (  # noqa: PLC0415
        sub_workflow_resolver_for_db,
    )
    from fichero_server.workflows.validation import (  # noqa: PLC0415
        apply_run_model_override_to_def,
        validate_run_eligibility,
        validate_workflow_connections,
        validate_workflow_preflight,
    )

    # #5402: preflight checks the models the run will USE. The run's provider/model choice is stamped
    # onto the nodes it can serve, with the runner's own rule, before the policy check; validating the
    # stored workflow's provider refused `--model openrouter/...` on a workflow stored as openai.
    provider_override = getattr(request, "provider_override", None)
    model_override = getattr(request, "model_override", None)
    workflow_def = apply_run_model_override_to_def(to_workflow_def(workflow), provider_override, model_override)
    stored_resolver = sub_workflow_resolver_for_db(db) if db is not None else None
    resolver = stored_resolver and (
        lambda ref: apply_run_model_override_to_def(stored_resolver(ref), provider_override, model_override)
    )
    errors = [
        *validate_workflow_connections(workflow_def),
        *validate_workflow_preflight(workflow_def, workflow_resolver=resolver),
        # #3804: the menu used to be the ONLY thing checking these, so every
        # other client could run an internal component, or ask for a
        # provider/model override the engine would silently discard. Checked
        # here so no client can bypass it.
        *validate_run_eligibility(
            name=workflow.name,
            config=getattr(workflow, "config", None),
            nodes=workflow.nodes,
            provider_override=provider_override,
            model_override=model_override,
            # The stored children, as the preflight sees them before the run's choice: since R-11 the
            # choice reaches a child's nodes, so the refusal must count them or it refuses a run the
            # engine can now honestly perform.
            workflow_resolver=stored_resolver,
        ),
    ]

    if not workflow_def.nodes:
        errors.append("Workflow has no nodes")

    if not errors:
        try:
            build_graph(workflow_def, enable_parallel=True)
        except ValueError as exc:
            errors.append(str(exc))

    return errors


# =============================================================================
# Endpoints
# =============================================================================


@router.get("/stream/{thread_id}")
async def stream_workflow_events(thread_id: str, http_request: Request) -> StreamingResponse:
    """
    Subscribe to SSE events for a running workflow.

    This endpoint returns a Server-Sent Events stream for a workflow
    that was started via POST /execute. Connect to this endpoint
    immediately after receiving the 202 Accepted response.

    Events include:
    - start: Workflow execution started
    - node_begin: A node started executing
    - node_end: A node finished executing
    - parallel_complete: Parallel file processing completed
    - complete: Workflow finished successfully
    - error: An error occurred
    - systemic_error: The run stopped because its failures are a fundamental problem, not a few bad scans: five
      pages in a row failed on a batch of fewer than ten, or more than half the pages failed on a batch of ten or
      more (a refusal that applies to every page stops at the first)

    Args:
        thread_id: The thread ID returned from /execute

    Returns:
        StreamingResponse with SSE events
    """
    from fichero_server.execution.runner import WorkflowEventHub  # on first use: off the app import (#7225)
    # Check if workflow is being tracked
    state = _get_workflow_state(thread_id)
    if not state:
        raise HTTPException(
            status_code=404,
            detail=f"Workflow thread not found: {thread_id}. It may have already completed.",
        )
    # A stream is not a library read the dependency sees, and the caller need not name a project: the run's own library
    # (where it was started) is checked as for any other library-level read, so a person shared only a folder, or a member
    # of another project, never subscribes to a run's events by its id; a header naming another library is refused too
    # (reviews 705, 707; `sharing.share-sheet-chooses-what`, #5967).
    from pathlib import Path

    from fichero_server.api.library_header import optional_library_path
    from fichero_server.api.main import assert_library_read_authorized
    from fichero_server.security.authz import normalize_library_path

    run_library = str(Path(state["db_path"]).parent) if state.get("db_path") else None
    if run_library is None:
        raise HTTPException(status_code=404, detail=f"Workflow thread not found: {thread_id}. It may have already completed.")
    named = optional_library_path(http_request)
    if named and normalize_library_path(named) != normalize_library_path(run_library):
        raise HTTPException(status_code=404, detail=f"Workflow thread not found: {thread_id}. It may have already completed.")
    assert_library_read_authorized(http_request, run_library)

    async def event_generator() -> AsyncGenerator[str, None]:
        """Generate SSE events from the workflow's event hub.

        ``state["events"]`` is a :class:`WorkflowEventHub` (#2546). We take
        a PRIVATE subscriber queue via ``.subscribe()`` so multiple watchers
        (the Workflow editor AND the Activity panel, late or concurrent) each
        receive EVERY event instead of competing for a single destructive
        ``.get()``. The hub replays buffered events so a late subscriber
        catches up. The workflow runs on a dedicated worker thread (#1000),
        so the blocking ``.get()`` is offloaded via ``run_in_executor`` to
        keep the API event loop free.
        """
        hub: WorkflowEventHub = state["events"]
        subscriber = hub.subscribe()
        loop = asyncio.get_running_loop()

        try:
            while True:
                try:
                    # Wait for next event with timeout, off the event loop.
                    event = await loop.run_in_executor(
                        None, subscriber.get, True, 60.0
                    )

                    if event is None:
                        # Sentinel value - stream is complete
                        break

                    yield format_sse(event)

                except queue.Empty:
                    # Send keepalive comment to prevent connection timeout
                    yield ": keepalive\n\n"
        finally:
            # Stop feeding this subscriber once the client disconnects.
            hub.unsubscribe(subscriber)

    return StreamingResponse(
        end_on_revoke(http_request, event_generator()),  # a revoked guest's stream ends (#5913)
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/dry-run", response_model=DryRunResponse)
async def dry_run_workflow(
    request: ExecuteWorkflowRequest,
    http_request: Request,
    db: Database = Depends(get_library_database),
    library_path: str = Depends(require_library_path),
) -> DryRunResponse:
    """Test a workflow before spending a real run (`workflows.canvas.dry-run`, #4370).

    Asks the same checks `/execute` makes (connections, models, privacy policy, run eligibility, the graph building) and
    answers every problem in words, with the steps the run would take and which of them call a model. It starts no run,
    calls no model, and writes nothing.
    """
    from fichero_server.workflows.runtime import to_workflow_def  # noqa: PLC0415
    from fichero_server.workflows.validation import SCOPE_SENTENCES, node_uses_llm, workflow_scope  # noqa: PLC0415

    # The documents the inputs and the selection name must be readable by the caller, as for a real run.
    named = input_document_ids(request.inputs)
    if request.selection is not None:
        from fichero_server.workflows.selection import SelectionRefused, selection_document_ids  # noqa: PLC0415

        try:
            named += selection_document_ids(db, request.selection)
        except SelectionRefused:  # a segment that is not there: the checks below say so in words
            pass
    if named:
        await read_check(http_request, library_path, db, list(dict.fromkeys(named)))
    workflow = WorkflowStore(db).get(request.workflow_id)
    if not workflow:
        from fichero_server.workflows.default_workflows import resolve_default_workflow  # noqa: PLC0415

        workflow = resolve_default_workflow(request.workflow_id)
    if not workflow:
        raise HTTPException(status_code=404, detail=f"Workflow not found in this library: {request.workflow_id}")
    problems = _execution_problems(workflow, request, db)
    nodes = to_workflow_def(workflow).nodes
    steps = [DryRunStep(node_id=n.id, name=n.label or n.tool, tool=n.tool, uses_model=node_uses_llm(n)) for n in nodes]
    scope = workflow_scope(getattr(workflow, "config", None), workflow.nodes)
    return DryRunResponse(
        workflow_id=workflow.id, workflow_name=workflow.name, ok=not problems, problems=problems, steps=steps,
        model_steps=sum(1 for s in steps if s.uses_model), scope=scope, scope_sentence=SCOPE_SENTENCES[scope],
    )


async def refuse_at_the_door(http_request: Request, library_path: str, db: Database, workflow: Workflow,
                             request: ExecuteWorkflowRequest) -> None:
    """The checks every run of a recipe passes before it starts, shared by `/execute` and `/run-tool`: the workflow's own
    validation (a cloud refusal answered with the words and the typed refusal), the recipe access check (#6325) and the
    selection check (#5604). Raises the HTTP or access error the caller sends."""
    from fichero_server.llm import EgressRefusedError  # noqa: PLC0415
    from fichero_server.llm.spend import CloudSpendRefusedError  # noqa: PLC0415

    try:
        validate_workflow_for_execution(workflow, request, db)
    except (EgressRefusedError, CloudSpendRefusedError) as refused:
        # A cloud refusal at the door (`ai.cloud.hand-run-refused-before-it-starts`): the words AND the typed refusal, so a
        # client offers the fixes as buttons and reads no sentence. `detail` is an object the app's error reader already takes.
        raise HTTPException(status_code=400, detail={"message": str(refused),
                                                     "refusal": refused.refusal.model_dump() if refused.refusal else None}) from refused

    await recipe_check(http_request, library_path, db, workflow)  # ... and so does the recipe (#6325)

    # #5604: a run on segments or a group is checked against the project and the workflow's
    # steps before it starts; a step that runs on pages is refused in words, never run on the
    # whole page it was pointed into.
    from fichero_server.workflows.selection import (  # noqa: PLC0415
        SelectionRefused,
        refuse_unfit_selection,
    )

    try:
        refuse_unfit_selection(db, workflow.nodes, request.selection)
    except SelectionRefused as refused:
        # A typed refusal carries its reason beside the words, so the app shows the words and a client can branch on the reason.
        detail = {"message": str(refused), "reason": refused.reason} if refused.reason else str(refused)
        raise HTTPException(status_code=400, detail=detail) from refused


@router.post("/execute", status_code=202, responses={400: {"model": ErrorDetail, "description": (
    "the run is refused at the door; for a cloud refusal `detail` carries `message` and the typed `refusal` with its fixes")}})
async def execute_workflow(
    request: ExecuteWorkflowRequest,
    http_request: Request,
    background_tasks: BackgroundTasks,
    db: Database = Depends(get_library_database_for_write),
    library_path: str = Depends(require_library_path),
) -> ExecuteAcceptedResponse:
    """
    Execute a workflow (non-blocking).

    This endpoint starts workflow execution in the background and returns
    immediately with a 202 Accepted response. Use the stream_url to
    subscribe to real-time progress events via SSE.

    Flow:
    1. POST /execute → 202 Accepted with thread_id and stream_url
    2. GET /stream/{thread_id} → SSE stream with progress events
    3. Events: start, node_begin, node_end, parallel_complete, complete, error

    Args:
        request: Execution parameters including workflow_id and inputs

    Returns:
        202 Accepted with thread_id and stream_url for SSE subscription

    Raises:
        404: Workflow not found
    """
    # A run reads and writes the documents its inputs name, which the write dependency (path and query only) never sees (#6320).
    # The typed `selection` is read the same way, and the app sends only that field (segments: the pages they are on).
    named = input_document_ids(request.inputs)
    if request.selection is not None:
        from fichero_server.workflows.selection import SelectionRefused, selection_document_ids  # noqa: PLC0415

        try:
            named += selection_document_ids(db, request.selection)
        except SelectionRefused:  # a segment that is not there: the run refuses it in words below
            pass
    if named:
        await write_check(http_request, library_path, db, list(dict.fromkeys(named)))
    try:
        # Load workflow. The recipe may live in this library, or be a shipped
        # DEFAULT resolved from the global library (#4450/#4102): defaults are
        # app-level and runnable in every library, while the run itself stays
        # pinned to `db` — the target library's engine — so documents, events,
        # and activity all land in the library the user is working in (#4277).
        store = WorkflowStore(db)
        workflow = store.get(request.workflow_id)
        if not workflow:
            from fichero_server.workflows.default_workflows import (
                resolve_default_workflow,
            )

            workflow = resolve_default_workflow(request.workflow_id)
        if not workflow:
            raise HTTPException(
                status_code=404,
                detail=f"Workflow not found in this library: {request.workflow_id}",
            )

        await refuse_at_the_door(http_request, library_path, db, workflow, request)

        logger.debug(
            "[EXECUTE] workflow=%s id=%s nodes=%s edges=%s",
            workflow.name,
            workflow.id,
            len(workflow.nodes),
            len(workflow.edges),
        )
        for i, node in enumerate(workflow.nodes[:3]):  # Log first 3 nodes
            logger.debug(
                "[EXECUTE] node[%s] tool=%s id=%s",
                i,
                node.get("tool", "?"),
                str(node.get("id", "?"))[:8],
            )
        if not workflow.nodes:
            logger.debug("[EXECUTE] workflow has no nodes; execution would complete instantly")

        # Generate thread ID if not provided or if force_new is True
        if request.force_new or not request.thread_id:
            thread_id = f"thread-{uuid4().hex[:12]}"
        else:
            thread_id = request.thread_id

        # The one way a run starts (#5374): its event hub, its record and its worker thread.
        from fichero_server.execution.runner import AlreadyReading, start_run

        try:
            await start_run(db, workflow, request, thread_id)
        except AlreadyReading as live:  # joins the run already reading these pages (#5848)
            thread_id = live.thread_id

        # Build stream URL. The live SSE handler is `stream_workflow_events`,
        # registered on THIS router (`@router.get("/stream/{thread_id}")`), which
        # is mounted at `/api/workflow-execution` (see main.py). The previous
        # `/api/workflows/stream/...` path had no handler — the `workflows`
        # router exposes no `/stream` route — so the advertised URL 404'd. The
        # SwiftUI client hardcoded the correct path; this makes the advertised
        # `stream_url` honest so any consumer can use it directly (#2546).
        base_url = str(http_request.base_url).rstrip("/")
        stream_url = f"{base_url}/api/workflow-execution/stream/{thread_id}"

        logger.debug("[EXECUTE] started background execution stream_url=%s", stream_url)

        return ExecuteAcceptedResponse(
            thread_id=thread_id,
            workflow_id=request.workflow_id,
            workflow_name=workflow.name,
            status="accepted",
            stream_url=stream_url,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(f"Failed to start workflow {request.workflow_id}")
        raise workflow_internal_error("Failed to start workflow")


def _missing_model_reason(display_name: str, model_kind: str, config: dict[str, Any]) -> str | None:
    """In words, why the kind of model this tool needs is not installed; None when it is, or needs none.
    ponytail: only a speech model is looked for on disk; a text or vision model is refused by the run's own preflight
    (no key, no model configured), and an embedding or line reader kind is not yet a `model_kind`."""
    if model_kind != "speech" or config.get("audio_mode", "local_whisper") != "local_whisper":
        return None
    from fichero_server.llm.whisper_runtime import is_installed  # noqa: PLC0415

    size = str(config.get("whisper_model_size", "base"))  # an unknown size is refused by the tool's schema enum first
    if is_installed(size):
        return None
    return (f"{display_name} needs a speech model and none is installed: the Whisper model '{size}' is not on this Mac. "
            "Add one in the Models window, or pick another speech setting.")


def _one_tool_recipe(tool: Any, config: dict[str, Any]) -> Workflow:
    """The recipe a tool run alone is: the selected pages' readings (for a tool that takes text) or the pages (for any
    other) feeding the tool, named for the tool so its one Activity row is. Made for the run and kept nowhere."""
    from fichero_server.workflows.registry import get_tool_def  # noqa: PLC0415
    from fichero_server.workflows.types import DataType  # noqa: PLC0415

    reads_text = any(p.required and p.data_type == DataType.TEXT for p in tool.input_ports)
    source = get_tool_def("artifacts_source" if reads_text else "files")
    fed = {p.id for p in source.output_ports} & {p.id for p in tool.input_ports}
    name = tool.display_name or tool.name
    return Workflow(
        id=f"tool-alone-{tool.name}", name=name, format="nodes", steps=[],
        nodes=[{"id": "source", "tool": source.name, "label": source.display_name, "inputs": {}, "config": {}},
               {"id": tool.name, "tool": tool.name, "label": name, "inputs": {}, "config": config}],
        edges=[{"id": f"source-{port}", "source": "source", "target": tool.name, "source_port": port, "target_port": port}
               for port in sorted(fed)],
    )


def _refuse_wide_config(tool: Any, config: dict[str, Any]) -> None:
    """A run-alone config is bounded by the tool's own schema: only its settings, each of the kind it declares. A model tool's
    schema is a flat map of settings (`llm_base.merge_config_schema`); a built-in tool's is a JSON Schema object, read by its
    `properties`. The request model bounds the body's size."""
    import jsonschema  # noqa: PLC0415

    schema = tool.config_schema or {}
    settings = schema.get("properties", {}) if schema.get("type") == "object" else schema
    problems = [f"'{key}' is not a setting of {tool.display_name or tool.name}" for key in config if key not in settings]
    for key, value in config.items():
        if key in settings:
            try:
                jsonschema.validate(value, {k: v for k, v in settings[key].items() if k in ("type", "enum", "items", "additionalProperties")})
            except jsonschema.ValidationError as bad:
                problems.append(f"'{key}': {bad.message}")
    if problems:
        raise HTTPException(status_code=400, detail="; ".join(problems))


@router.post("/run-tool", status_code=202, responses={400: {"model": ErrorDetail, "description": (
    "the tool cannot run on this selection: its kind of model is not installed, or its settings are refused")}})
async def run_tool_alone(
    request: RunToolAloneRequest,
    http_request: Request,
    db: Database = Depends(get_library_database_for_write),
    library_path: str = Depends(require_library_path),
) -> ExecuteAcceptedResponse:
    """Run ONE tool alone on the selected pages: a one-step run named for the tool, so the Activity window shows one row
    (`recipe-tools.surface.run-alone-from-the-bar-and-the-menu`). It starts through `start_run`, as `/execute` does; the
    tool's recipe is made here and kept nowhere. Refused (400), in words, for a tool whose kind of model is not installed."""
    from fichero_server.workflows.run_scope import PATH_WRITING_TOOLS  # on first use: off the app import (#7225)
    from fichero_server.api.routes.workflow.workflows import model_kind  # noqa: PLC0415
    from fichero_server.workflows.registry import get_tool_def  # noqa: PLC0415
    from fichero_server.workflows.selection import SelectionRefused, selection_document_ids  # noqa: PLC0415

    tool = get_tool_def(request.tool_name)
    if tool is None:
        raise HTTPException(status_code=404, detail=f"Unknown tool: {request.tool_name}")
    try:
        named = selection_document_ids(db, request.selection)
    except SelectionRefused as refused:
        raise HTTPException(status_code=400, detail=str(refused)) from refused
    if named:
        await write_check(http_request, library_path, db, list(dict.fromkeys(named)))
    if tool.name in PATH_WRITING_TOOLS:  # writes a path or runs a program: a recipe may hold it, one click may not start it
        raise HTTPException(status_code=400, detail=f"{tool.display_name or tool.name} writes to a path or runs a program, so it cannot be run alone on pages. Use it in a recipe.")
    _refuse_wide_config(tool, request.config)
    config = {**(tool.config_defaults or {}), **request.config}
    if missing := _missing_model_reason(tool.display_name, model_kind(tool), config):
        raise HTTPException(status_code=400, detail=missing)
    workflow = _one_tool_recipe(tool, config)
    execute = ExecuteWorkflowRequest(workflow_id=workflow.id, selection=request.selection)
    await refuse_at_the_door(http_request, library_path, db, workflow, execute)  # the door `/execute` uses
    thread_id = f"thread-{uuid4().hex[:12]}"
    from fichero_server.execution.runner import AlreadyReading, start_run  # noqa: PLC0415

    try:
        await start_run(db, workflow, execute, thread_id)
    except AlreadyReading as live:  # joins the run already reading these pages
        thread_id = live.thread_id
    base_url = str(http_request.base_url).rstrip("/")
    return ExecuteAcceptedResponse(thread_id=thread_id, workflow_id=workflow.id, workflow_name=workflow.name, status="accepted",
                                   stream_url=f"{base_url}/api/workflow-execution/stream/{thread_id}")


def _resume_argument(request: "ResumeWorkflowRequest | None") -> Any:
    """Pick the LangGraph resume argument for a paused run (#2529).

    - A human-in-the-loop answer → ``Command(resume=answer)`` so the value is
      delivered back to the ``interrupt()`` call (a plain dict would not reach
      it).
    - Otherwise continue from the checkpoint with the optional new inputs (or
      ``None`` to just resume).
    """
    if request is not None and request.answer is not None:
        from langgraph.types import Command

        return Command(resume=request.answer)
    return request.inputs if request is not None else None


@router.post("/threads/{thread_id}/resume")
async def resume_workflow(
    thread_id: str,
    http_request: Request,
    request: ResumeWorkflowRequest | None = None,
    db: Database = Depends(get_library_database_for_write),
    library_path: str = Depends(require_library_path),
) -> ExecutionStatusResponse:
    """
    Resume a paused workflow from checkpoint (non-blocking, #4317).

    Continues execution from the last checkpoint, optionally with new inputs
    or an interrupt() answer. The run is dispatched to the SAME dedicated
    worker-thread path as ``/execute`` — it streams SSE via
    ``GET /stream/{thread_id}``, honors pause/cancel, and hits the document
    completion boundary — instead of blocking the FastAPI event loop with a
    synchronous ``ainvoke`` that emitted no events and force-wrote
    ``completed``.

    Args:
        thread_id: Thread ID from original execution
        request: Optional new inputs / interrupt answer

    Returns:
        Execution status with status="running" once dispatched

    Raises:
        404: Thread not found
        500: Resume error
    """
    from fichero_server.execution.runner import WorkflowEventHub  # on first use: off the app import (#7225)
    try:
        # Get checkpointer
        # Imported here rather than at module scope: pulls langgraph (#3950).
        from fichero_server.workflows.checkpointer import AsyncDuckDBCheckpointer  # noqa: PLC0415

        checkpointer = AsyncDuckDBCheckpointer.from_db_path(db.path)

        # A run that is live is not resumed again: two workers on one checkpoint thread
        # (`activity.run.resume-once`, #5373).
        from fichero_server.execution.runner import _running_workflows  # noqa: PLC0415

        # ponytail: checks this process's registry only, so a race between two near-simultaneous
        # resumes can still pass both; a lock per thread id if that is ever seen.
        live = _running_workflows.get(thread_id)
        if live and live.get("status") in ("accepted", "running"):
            raise HTTPException(status_code=409, detail=f"The run {thread_id} is already running")

        # Continue forgets what the run was paused for (the cap, a rate limit, no credit or a refused key), so its first call
        # is a real probe and a cause still in force pauses it again (#6569).
        from fichero_server.llm.retry import forget_provider_pause  # noqa: PLC0415

        forget_provider_pause(thread_id)

        # Get checkpoint
        config = {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}
        checkpoint_tuple = await checkpointer.aget_tuple(config)

        if not checkpoint_tuple:
            raise HTTPException(
                status_code=404, detail=f"No checkpoint found for thread: {thread_id}"
            )

        # workflow_id is stored in channel_values (CheckpointMetadata is
        # LangGraph-internal and cannot carry user fields — see #1079).
        resume_state = checkpoint_tuple.checkpoint.get("channel_values", {})
        workflow_id = (
            (resume_state.get("workflow_id") if isinstance(resume_state, dict) else None)
            or checkpoint_tuple.metadata.get("workflow_id")
            or "unknown"
        )

        # Load workflow to rebuild graph
        store = WorkflowStore(db)
        workflow = store.get(workflow_id) if workflow_id != "unknown" else None
        if not workflow and workflow_id != "unknown":
            # A shipped default lives in the global library, as /execute finds it (#5373).
            from fichero_server.workflows.default_workflows import resolve_default_workflow  # noqa: PLC0415

            workflow = resolve_default_workflow(workflow_id)

        if not workflow:
            raise HTTPException(
                status_code=404,
                detail=f"Cannot resume - workflow not found: {workflow_id}",
            )

        activity_tracker = get_activity_tracker(str(db.path))
        # The run continues on the documents it started with and the ones this call adds; the caller must be able to write
        # them all, and is shown none of the run's state otherwise (#6320).
        # (the run's own record is checked by the router, `run_routes_checked`)
        named = (input_document_ids(resume_state if isinstance(resume_state, dict) else None)
                 + input_document_ids(request.inputs if request else None))
        if named:
            await write_check(http_request, library_path, db, list(dict.fromkeys(named)))
        await activity_tracker.store.update_workflow_run(
            thread_id=thread_id,
            status="running",
        )

        # A run paused on a LangGraph interrupt() (human-in-the-loop, #2529)
        # must be resumed with Command(resume=answer) so the answer reaches
        # the interrupt() call; a normal pause continues with None / new
        # inputs.
        resume_arg = _resume_argument(request)

        # Register the run in the live registry with a fresh event hub so
        # GET /stream/{thread_id} works and cancel/pause reach it (#4317).
        event_hub = WorkflowEventHub()
        _set_workflow_state(
            thread_id,
            {
                "workflow_id": workflow_id,
                "workflow_name": workflow.name,
                "db_path": str(db.path),
                "status": "accepted",
                "events": event_hub,
                "error": None,
                "final_state": None,
            },
        )

        # The run keeps the provider and model its person chose when it started
        # (`activity.run.resume-keeps-model`, #5373), as read-again does.
        started = await activity_tracker.store.get_workflow_run(thread_id)
        snapshot = started.workflow_snapshot if started and isinstance(started.workflow_snapshot, dict) else {}
        # ... and the graph it started with, from the same snapshot (`activity.run.resume-from-snapshot`, #5373).
        from fichero_server.workflows.resume_snapshot import as_started  # noqa: PLC0415

        workflow = as_started(workflow, snapshot)
        started_with = snapshot.get("request") if isinstance(snapshot.get("request"), dict) else {}
        exec_request = ExecuteWorkflowRequest(
            workflow_id=workflow_id,
            inputs=(request.inputs if request and request.inputs else {}),
            thread_id=thread_id,
            provider_override=started_with.get("provider_override"),
            model_override=started_with.get("model_override"),
            allow_cloud_once=bool(request and request.allow_cloud_once),
            over_cap_once=bool(request and request.over_cap_once),
        )

        def _resume_workflow_thread() -> None:
            asyncio.run(
                _run_workflow_in_background(
                    thread_id=thread_id,
                    workflow=workflow,
                    request=exec_request,
                    db=db,
                    resume_input=resume_arg,
                    is_resume=True,
                )
            )

        threading.Thread(
            target=_resume_workflow_thread,
            name=f"workflow-resume-{thread_id}",
            daemon=True,
        ).start()

        return ExecutionStatusResponse(
            thread_id=thread_id,
            workflow_id=workflow_id,
            workflow_name=workflow.name if workflow else "Unknown",
            status="running",
            checkpoint_id=checkpoint_tuple.checkpoint["id"],
            current_state=_sanitize_for_json(resume_state),
            error=None,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(f"Failed to resume workflow thread {thread_id}")
        raise workflow_internal_error("Failed to resume workflow")


@router.get("/threads/{thread_id}/status")
async def get_thread_status(
    thread_id: str,
    view: Literal["full", "summary"] = Query(
        "full",
        description="`summary` leaves out the run's whole state (hundreds of KB for a fanned-out "
        "run) and keeps `progress`: the current step and per-file outcome counts (#5401).",
    ),
    db: Database = Depends(get_library_database),
) -> ExecutionStatusResponse:
    """
    Get status of a workflow execution thread.

    Retrieves the current state and checkpoint information for a thread, and the run's
    progress (the current step, files done, succeeded, failed and cancelled per fanned-out
    step, the first failures by file), counted from the state and the checkpoint's pending
    writes so a running fan-out is counted as it goes.

    Args:
        thread_id: Thread ID
        view: `full` (the whole state) or `summary` (progress only)

    Returns:
        Current execution status

    Raises:
        404: Thread not found
    """
    from fichero_server.workflows.run_progress import summarize_run_state  # on first use: off the app import (#7225)
    try:
        # Get checkpointer
        # Imported here rather than at module scope: pulls langgraph (#3950).
        from fichero_server.workflows.checkpointer import AsyncDuckDBCheckpointer  # noqa: PLC0415

        checkpointer = AsyncDuckDBCheckpointer.from_db_path(db.path)

        # Get checkpoint
        config = {"configurable": {"thread_id": thread_id, "checkpoint_ns": ""}}
        checkpoint_tuple = await checkpointer.aget_tuple(config)

        if not checkpoint_tuple:
            raise HTTPException(
                status_code=404, detail=f"No checkpoint found for thread: {thread_id}"
            )

        # Extract workflow info. CheckpointMetadata is LangGraph-internal
        # (source/step/parents/run_id) — workflow_id is stored in the graph
        # state's channel_values (#1079). Fall back to metadata for compat
        # with any future LangGraph version that does propagate it.
        current_state = checkpoint_tuple.checkpoint.get("channel_values", {})
        workflow_id = (
            (current_state.get("workflow_id") if isinstance(current_state, dict) else None)
            or checkpoint_tuple.metadata.get("workflow_id")
            or "unknown"
        )

        # Try to get workflow name
        store = WorkflowStore(db)
        workflow = store.get(workflow_id) if workflow_id != "unknown" else None
        workflow_name = workflow.name if workflow else "Unknown"
        has_pending_writes = len(checkpoint_tuple.pending_writes) > 0

        # Check for error in state
        workflow_error = (
            current_state.get("error") if isinstance(current_state, dict) else None
        )
        try:
            run = await get_activity_tracker(str(db.path)).store.get_workflow_run(
                thread_id
            )
        except Exception as run_status_exc:
            logger.debug(
                "Could not load workflow run status for %s: %s",
                thread_id,
                run_status_exc,
            )
            run = None

        if run and run.status:
            from fichero_server.workflows.run_status import normalize_status  # noqa: PLC0415

            status = normalize_status(run.status)
            workflow_error = run.error or workflow_error
            workflow_name = run.workflow_name or workflow_name
            workflow_id = run.workflow_id or workflow_id
        elif has_pending_writes:
            status = "paused"
        elif workflow_error:
            status = "failed"
        else:
            status = "completed"

        failure = run.failure if run is not None and status in ("failed", "paused") else None
        account = None
        if run is not None:
            # The run's account (#5555), the one Activity shows: read from what was just read here.
            from fichero_server.workflows.run_account import run_account  # noqa: PLC0415

            account = await run_account(db, thread_id, run=run, state=current_state,
                                        pending_writes=checkpoint_tuple.pending_writes)

        return ExecutionStatusResponse(
            thread_id=thread_id,
            workflow_id=workflow_id,
            workflow_name=workflow_name,
            status=status,
            checkpoint_id=checkpoint_tuple.checkpoint["id"],
            current_state=None if view == "summary" else _sanitize_for_json(current_state),
            error=workflow_error,
            failure=failure,
            progress=summarize_run_state(current_state, checkpoint_tuple.pending_writes),
            account=account,
        )

    except HTTPException:
        raise
    except Exception:
        logger.exception(f"Failed to get status for thread {thread_id}")
        raise workflow_internal_error("Failed to get workflow status")


@router.post("/threads/{thread_id}/read-again", status_code=202)
async def read_pages_again(
    thread_id: str,
    http_request: Request,
    db: Database = Depends(get_library_database_for_write),
) -> ReadAgainResponse:
    """Read the pages a run did not do: the pages that failed, or after an interruption the pages not
    done (#5555, the run's account's `offer`). One new run of the same workflow, with the same model,
    over those pages only; the pages it did are not read again.

    Raises:
        404: no record of the run, or its workflow is gone
        409: the run has nothing to read again (it is still going, or every page was done)
    """
    new_thread, workflow, pages = await read_again(db, thread_id)
    base_url = str(http_request.base_url).rstrip("/")
    return ReadAgainResponse(
        thread_id=new_thread, from_thread_id=thread_id, workflow_id=workflow.id, workflow_name=workflow.name,
        pages=pages, stream_url=f"{base_url}/api/workflow-execution/stream/{new_thread}")


async def retry_page_in_run(db: Database, page_job_id: str) -> tuple[str, str]:
    """Retry on a page a run handed in: the page is read again WITHIN its run, not as a new run
    (`activity.retry.page-within-run`). A run that has ended reopens for that page: the same run id goes back to running
    and reads the page. A run still going takes the page into its queue: the page row waits ("Retried by you; waits in
    its run") and the run reads it as soon as its pass ends, so there is no 409 for a live run. Returns (run id, "reopened"
    or "queued"). HTTPException 404 for a page that is no run's."""
    from fichero_server.execution import jobs as job_queue  # noqa: PLC0415

    run_id = job_queue.run_of_page(db, page_job_id)
    if run_id is None:
        raise HTTPException(status_code=404, detail=f"{page_job_id} is not a page of a run")
    page = job_queue.read_job(db, page_job_id)
    if page["state"] not in ("failed", "cancelled"):
        # A done page has its reading (the cache would hit, so a retry would do nothing); a waiting or running one is
        # already going. Said in words, not a silent no-op.
        raise HTTPException(status_code=409, detail=(
            "This page is already read; Retry is for a page that failed or was stopped"
            if page["state"] == "done" else f"This page is {page['state']}; Retry is for a page that failed or was stopped"))
    document = page["subject"]  # a page job's subject is its document
    run = await get_activity_tracker(str(db.path)).store.get_workflow_run(run_id)
    status = ((run.status if run else "") or "").lower()
    if status in ("running", "accepted", "paused") or run_id in job_queue.live_run_ids():
        job_queue.queue_page_retry(db, page_job_id, run_id, document)
        # The run may have ended between the look above and the queue: its end already took the queued pages (none were
        # there yet), so look again, and if it is over take them now (the take is atomic: one of the two gets them).
        run = await get_activity_tracker(str(db.path)).store.get_workflow_run(run_id)
        if ((run.status if run else "") or "").lower() in ("completed", "failed", "cancelled") \
                and run_id not in job_queue.live_run_ids():
            documents = job_queue.take_page_retries(run_id)
            if documents:
                await read_again(db, run_id, documents=documents, reopen=True)
                return run_id, "reopened"
        return run_id, "queued"
    if status in ("cancelled", "stopped"):
        # A stopped run never read some of its pages; reopening it over all of them would read those too. It reopens
        # over the pages it DID read plus this one: the done pages are cache hits (no model call), the never-read ones
        # are left out, and the run's checkpoint is never touched (its account, and the offer to read the rest, are
        # built from it; review 305).
        done = await _done_documents(db, run_id)
        await read_again(db, run_id, documents=[*done, document], reopen=True, only_these=True)
        return run_id, "reopened"
    await read_again(db, run_id, documents=[document], reopen=True)
    return run_id, "reopened"


async def _done_documents(db: Database, run_id: str) -> list[str]:
    """The documents a run read: those of its snapshot's selection that its account does not list as not done."""
    from fichero_server.workflows import run_account as accounts  # noqa: PLC0415

    run = await get_activity_tracker(str(db.path)).store.get_workflow_run(run_id)
    snapshot = run.workflow_snapshot if run is not None and isinstance(run.workflow_snapshot, dict) else {}
    chosen = list((snapshot.get("inputs") or {}).get("selected_doc_ids") or [])
    account = await accounts.run_account(db, run_id, run=run)
    left = set(account.not_done_ids) if account is not None else set()
    return [d for d in chosen if d not in left]


async def reopen_run_for_pages(db: Database, run_id: str, documents: list[str]) -> None:
    """A run that took retried pages into its queue has ended: it reopens for them (the same run id)."""
    await read_again(db, run_id, documents=documents, reopen=True)


def run_inputs(snapshot_inputs: Any, *, documents: list[str] | None, reopen: bool, only_these: bool,
               not_done: list[str]) -> dict[str, Any]:
    """The inputs a run read again starts with: the snapshot's, then the ones this reading sets. `only_doc_ids` is the
    snapshot's from an earlier Retry of a stopped run, so it is dropped first: it must never narrow the next one."""
    inputs = dict(snapshot_inputs) if isinstance(snapshot_inputs, dict) else {}
    inputs.pop("only_doc_ids", None)
    if reopen and only_these:
        # A stopped run's retried page with the pages it read: the run's own selection stays (its checkpoint keeps the
        # file list), and the fan-out is told to read only these (`State.only_doc_ids`), the done ones as cache hits.
        inputs["only_doc_ids"] = list(documents or [])
    elif reopen:
        # A reopened run is the SAME run over ALL its pages, with the node cache on: the pages it did are cache hits
        # (no model call, their readings and the run's counts stay), and only the retried page, which has no result
        # yet, is read.
        inputs["selected_doc_ids"] = list(inputs.get("selected_doc_ids") or documents or [])
    else:
        inputs["selected_doc_ids"] = list(documents) if documents is not None else not_done
    return inputs


def edges_among(edges: list[dict[str, Any]], nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The workflow's own edges whose endpoints (and route targets) are all among the nodes a run ran with: a workflow
    edited since its run (a node removed or renamed) must not hand validation an edge to a node that is no longer there."""
    ids = {n.get("id") for n in nodes}
    kept = [e for e in edges
            if e.get("source") in ids and (not e.get("target") or e["target"] in ids)
            and all(t in ids for t in (e.get("route_map") or {}).values())]
    for dropped in (e for e in edges if e not in kept):
        logger.info("read again: left out edge %s -> %s: a node it names is not among the run's nodes",
                    dropped.get("source"), dropped.get("target") or dropped.get("route_map"))
    return kept


async def read_again(db: Database, thread_id: str, *, documents: list[str] | None = None,
                     reopen: bool = False, only_these: bool = False) -> tuple[str, Any, int]:
    """Start a run that reads the pages a run did not do: (its thread id, the workflow, how many pages). The one way a
    run is run again, from `read-again` and from Retry on the run's row in Activity (`activity.retry.one-row`).
    HTTPException 404 for no such run or workflow, 409 for a run with nothing to read again."""
    from fichero_server.execution.runner import AlreadyReading, start_run  # noqa: PLC0415
    from fichero_server.workflows import run_account as accounts  # noqa: PLC0415
    from fichero_server.workflows.default_workflows import resolve_default_workflow  # noqa: PLC0415

    run = await get_activity_tracker(str(db.path)).store.get_workflow_run(thread_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"No run {thread_id} in this project")
    account = await accounts.run_account(db, thread_id, run=run)
    if not reopen and (account is None or account.offer is None):
        state = account.state if account else "unknown"
        raise HTTPException(status_code=409, detail=(
            f"The run is still {state}; read its pages again when it ends"
            if state in ("running", "waiting", "paused")
            else "The run did every page; there is nothing to read again"))
    workflow = WorkflowStore(db).get(run.workflow_id) or resolve_default_workflow(run.workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail=f"The run's workflow {run.workflow_name!r} is gone")
    snapshot = run.workflow_snapshot if isinstance(run.workflow_snapshot, dict) else {}
    if isinstance(snapshot.get("nodes"), list) and snapshot["nodes"]:
        # The nodes the run ran with (a recipe step's settings laid over the preset), so its reader key matches the
        # recipe's and a Retry joins a resuming recipe's live read (#5848, review 261).
        # Only the nodes: a recipe's settings lie on nodes, and the snapshot's edges can carry ones the run added for
        # itself, which fail validation again ("Edge references unknown source port 'output' on node 'files-source'",
        # the M4's real-graph retry). The workflow's own edges name the same node ids.
        workflow = workflow.model_copy(update={"nodes": snapshot["nodes"],
                                               "edges": edges_among(workflow.edges, snapshot["nodes"])})
    started_with = snapshot.get("request") if isinstance(snapshot.get("request"), dict) else {}
    inputs = run_inputs(snapshot.get("inputs"), documents=documents, reopen=reopen, only_these=only_these,
                        not_done=account.not_done_ids if account is not None else [])
    new_thread = thread_id if reopen else f"thread-{uuid4().hex[:12]}"  # a reopened run keeps its id
    request = ExecuteWorkflowRequest(
        workflow_id=workflow.id, inputs=inputs, thread_id=new_thread,
        provider_override=started_with.get("provider_override"),
        model_override=started_with.get("model_override"),
        skip_cache=bool(started_with.get("skip_cache")) and not reopen,
        force_recompute=bool(started_with.get("force_recompute")) and not reopen,
    )
    validate_workflow_for_execution(workflow, request, db)
    try:
        await start_run(db, workflow, request, new_thread,
                        started_by=None if reopen else f"{READ_AGAIN_PREFIX}{thread_id}")
    except AlreadyReading as live:  # a live run already reads these pages: Retry joins it (#5848)
        new_thread = live.thread_id
    accounts.forget(thread_id)
    return new_thread, workflow, len(inputs["selected_doc_ids"])


#: How a run started by reading another's pages again says so (`started_by`): the run it reads again follows.
READ_AGAIN_PREFIX = "read-again:"
