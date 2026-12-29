"""Request/response models and SSE event types for workflow execution."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator

from fichero_server.workflows.run_account import RunAccount
from fichero_server.workflows.run_progress import RunProgress
from fichero_server.workflows.run_status import RunStatus
from fichero_server.workflows.selection import SelectionKind, WorkflowSelection
from fichero_server.llm.failure import RunFailure

logger = logging.getLogger(__name__)

# Keys a client might plausibly use to target documents in execute `inputs`,
# none of which any node reads from there. fichero-mcp shipped
# `inputs={"files": [doc_id]}` and every run "completed" green on zero
# documents (#4467). Targets ride in `selection` (or the legacy
# `inputs["selected_doc_ids"]`); anything else is rejected at the boundary
# so a mistargeted run fails loudly instead of succeeding at nothing.
UNREAD_TARGET_INPUT_KEYS = ("files", "documents", "docs", "doc_ids", "document_ids")


class ExecuteWorkflowRequest(BaseModel):
    """Request to execute a workflow."""

    workflow_id: str = Field(description='The workflow to run.')
    inputs: dict[str, Any] = Field(default_factory=dict, description="The workflow's inputs, a JSON object.")
    thread_id: str | None = Field(default=None, description="Continue this run's thread; made up when not given.")  # Optional - generated if not provided
    checkpoint_ns: str = Field(default="", description='Checkpoint namespace, for a sub-workflow.')  # Checkpoint namespace for sub-workflows
    interrupt_before: list[str] = Field(
        default_factory=list
    )  # Node IDs to pause before
    interrupt_after: list[str] = Field(default_factory=list)  # Node IDs to pause after
    force_new: bool = (
        False  # If True, ignore provided thread_id and create a fresh execution
    )
    skip_cache: bool = (
        False  # If True, bypass node result cache (still writes new results)
    )
    #: "Run it again for real" — bypass every cache, including the ARTIFACT
    #: cache that `skip_cache` does not touch (2026-08-23).
    #:
    #: These are deliberately separate flags because they defeat different
    #: caches. `skip_cache` bypasses the node-result cache, and sub-workflows
    #: set it unconditionally; widening it to mean this as well would make
    #: every child run re-OCR its pages, which is minutes of work nobody asked
    #: for. A user holding Option to force a recompute is a different intent
    #: from the runtime declining to reuse a node result.
    force_recompute: bool = Field(default=False, description='Run it again for real: bypass every cache.')
    provider_override: str | None = Field(default=None, description='Run every step on this provider.')  # Optional run-level provider override
    model_override: str | None = Field(default=None, description='Run every step with this model.')  # Optional run-level model override
    allow_cloud_once: bool = Field(default=False, description=(
        "Let THIS run's calls go to a cloud model although the project keeps its pages on this Mac; written to no setting, ended with "
        "the run (`ai.cloud.one-run-overrides`)"))
    over_cap_once: bool = Field(default=False, description=(
        "Let THIS run's calls go past a cloud spend cap; the spend is still booked, so the next refusal counts it; written to no "
        "setting, ended with the run (`ai.cloud.one-run-overrides`)"))

    # What the user pointed at (#4397/#4396). Before this there was NO schema
    # for the selection at all — `selected_doc_ids` rode untyped inside
    # `inputs` — which is why a client sending a whole folder for a one-file
    # selection could not be rejected: there was no contract to violate.
    selection: WorkflowSelection | None = Field(default=None, description='What the run reads: the documents or folder pointed at.')

    @model_validator(mode="after")
    def _derive_selection(self) -> "ExecuteWorkflowRequest":
        """Adapt a legacy `inputs["selected_doc_ids"]` into the typed field.

        ONE adapter, at the boundary, so everything downstream sees only the
        typed selection — not a try-new-then-old chain threaded through each
        use site. It exists solely so the server can start validating and
        recording scope before the client sends the new field, and it is
        removable in a single edit once the client does.

        It cannot launder a bad request into a good one. A flat list of ids is
        described as exactly what it is — `kind=documents`, an explicit set —
        so the legacy path can never *claim* to be a folder run. Only a client
        that sends `selection` explicitly can say `kind=folder`, and that claim
        is validated.
        """
        if self.selection is not None:
            return self
        raw = self.inputs.get("selected_doc_ids") if self.inputs else None
        if isinstance(raw, list) and raw:
            self.selection = WorkflowSelection(
                kind=SelectionKind.documents, ids=[str(i) for i in raw]
            )
        return self

    @model_validator(mode="after")
    def _keep_a_trained_model_id_whole(self) -> "ExecuteWorkflowRequest":
        """`fichero-trained/<name>` split on its slash is the local model, not a provider (#5567)."""
        from fichero_server.llm.mlx_model_store import run_model_choice  # noqa: PLC0415

        self.provider_override, self.model_override = run_model_choice(
            self.provider_override, self.model_override
        )
        return self

    @model_validator(mode="after")
    def _reject_unread_target_keys(self) -> "ExecuteWorkflowRequest":
        """Fail loudly when doc targets ride under a key nothing reads (#4467).

        Runs after ``_derive_selection``: a request that also carried a real
        selection is fine — only a request whose ONLY targeting is an unread
        key is rejected, because that run would complete having processed
        nothing and report success.
        """
        if self.selection is not None or not self.inputs:
            return self
        stray = [k for k in UNREAD_TARGET_INPUT_KEYS if self.inputs.get(k)]
        if stray:
            raise ValueError(
                f"inputs[{stray!r}] is not read by any workflow node — the run "
                "would complete without processing anything. Pass the target "
                "documents as `selection` (or legacy "
                "`inputs['selected_doc_ids']`). (#4467)"
            )
        return self


class ExecutionStatusResponse(BaseModel):
    """Response with workflow execution status."""

    thread_id: str
    workflow_id: str
    workflow_name: str
    # One vocabulary (#4316): accepted|running|paused|completed|failed|
    # cancelled (+ the soft-delete marker). Exported through OpenAPI so the
    # app can replace its hand-rolled status enums with this generated one.
    status: RunStatus
    checkpoint_id: str | None = None
    # The whole LangGraph state: hundreds of KB for a fanned-out run (#5401). Left out when the
    # caller asks for `view=summary`; `progress` says how far the run has got either way.
    current_state: dict[str, Any] | None = None
    error: str | None = None
    # Why a failed run failed, what to do, and the buttons for it (`run.fail.run-carries-its-failure`, #6354): the engine's one
    # table (`llm/failure.py`), beside `error`'s words. Also on a run paused at a cap or by the images rule. Null for any other run.
    failure: RunFailure | None = None
    progress: RunProgress | None = None
    # The run's account (#5555): pages done, failed and left, each failure's reason, what it waits for,
    # the estimate, its peak memory, interrupted, and the offer to read the pages it did not do. Activity
    # shows this same account.
    account: RunAccount | None = None


class ResumeWorkflowRequest(BaseModel):
    """Request to resume a paused workflow."""

    inputs: dict[str, Any] | None = Field(default=None, description='New inputs for the paused run.')  # Optional new inputs
    # The human's answer to a workflow that paused on a LangGraph interrupt()
    # (human-in-the-loop, #2529). When set, the run is resumed via
    # Command(resume=answer) so the value is delivered back to the interrupt()
    # call — a plain inputs dict would NOT reach it.
    answer: Any | None = Field(default=None, description='The answer to the question the run paused on.')
    allow_cloud_once: bool = Field(default=False, description="Let this resumed run's calls go to a cloud model once (`ai.cloud.one-run-overrides`).")
    over_cap_once: bool = Field(default=False, description="Let this resumed run's calls go past a cloud spend cap once (`ai.cloud.one-run-overrides`).")


class CancelWorkflowRequest(BaseModel):
    """Request to cancel a running workflow."""

    pass  # No parameters needed


class ThreadListResponse(BaseModel):
    """Response with list of execution threads."""

    threads: list[ExecutionStatusResponse]


class DryRunStep(BaseModel):
    """One step a run would take."""

    node_id: str
    name: str
    tool: str
    uses_model: bool = Field(description="The step calls a language or vision model, so it is where a run spends.")


class DryRunResponse(BaseModel):
    """What a test of a workflow found, with nothing run (`workflows.canvas.dry-run`, #4370)."""

    workflow_id: str
    workflow_name: str
    ok: bool = Field(description="True when `/execute` would accept this run as asked.")
    problems: list[str] = Field(default_factory=list, description="Every reason it would be refused, in words.")
    steps: list[DryRunStep] = Field(default_factory=list)
    model_steps: int = Field(0, description="How many of the steps call a model.")
    scope: str = Field("per_file", description="per_file or once_per_folder (`workflows.defaults.declared-scope`).")
    scope_sentence: str = ""


#: The most settings, and the most characters of settings, one run-alone request may carry.
MAX_RUN_ALONE_SETTINGS = 64
MAX_RUN_ALONE_CONFIG_CHARS = 20_000


class RunToolAloneRequest(BaseModel):
    """Run one tool alone on the pages pointed at (`recipe-tools.surface.run-alone-from-the-bar-and-the-menu`)."""

    tool_name: str = Field(max_length=100, pattern=r"^[a-z0-9_-]+$",
                           description="The tool's registry name, as `GET /api/workflows/tools` lists it.")
    selection: WorkflowSelection = Field(description='What the tool reads: the documents pointed at.')
    config: dict[str, Any] = Field(default_factory=dict, max_length=MAX_RUN_ALONE_SETTINGS,
                                   description="The tool's settings; its defaults where not given.")

    @field_validator("config")
    @classmethod
    def _config_is_small(cls, config: dict[str, Any]) -> dict[str, Any]:
        if len(json.dumps(config, default=str)) > MAX_RUN_ALONE_CONFIG_CHARS:
            raise ValueError(f"the settings are over {MAX_RUN_ALONE_CONFIG_CHARS} characters")
        return config


class ExecuteAcceptedResponse(BaseModel):
    """Response when workflow execution has been accepted (202)."""

    thread_id: str
    workflow_id: str
    workflow_name: str
    status: RunStatus = RunStatus.accepted  # Will transition to "running"
    stream_url: str  # URL to subscribe for SSE events


class ReadAgainResponse(BaseModel):
    """A new run reading the pages another run did not do (#5555)."""

    thread_id: str = Field(description="The new run.")
    from_thread_id: str = Field(description="The run whose pages it reads again.")
    workflow_id: str
    workflow_name: str
    pages: int = Field(description="How many pages it reads.")
    stream_url: str


class SSEEvent(BaseModel):
    """Server-Sent Event for workflow execution updates."""

    # Events: "start", "node_begin", "node_end", "complete", "error", "pause"
    #         "parallel_start", "file_start", "file_complete", "file_error", "parallel_complete"
    event: str
    thread_id: str
    workflow_id: str
    data: dict[str, Any] = Field(default_factory=dict)
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    # Parallel execution fields
    node_id: str | None = None
    file_path: str | None = None
    file_index: int | None = None
    file_total: int | None = None
    progress: float | None = None  # 0.0 to 1.0
    document_id: str | None = None
    page_id: str | None = None
    display_name: str | None = None
    sequence: int | None = None


def format_sse(event: SSEEvent) -> str:
    """Format an SSE event for streaming."""
    data = event.model_dump_json()
    formatted = f"event: {event.event}\ndata: {data}\n\n"
    logger.debug("[SSE-YIELD] %s: %s", event.event, str(event.data)[:80])
    return formatted


def workflow_internal_error(message: str) -> HTTPException:
    """Shared 500 shape for workflow-execution routes.

    ponytail: keep the client-visible body stable and generic; the route logger
    already has the real exception text.
    """
    return HTTPException(status_code=500, detail=message)


def sanitize_state_for_json(state: Any) -> dict[str, Any]:
    """
    Sanitize state values for JSON serialization.

    Removes non-serializable objects and converts complex types to strings.
    """
    if not isinstance(state, dict):
        return {"value": str(state) if state else None}

    result = {}
    for key, value in state.items():
        try:
            # Try to serialize - if it works, keep it
            json.dumps(value)
            result[key] = value
        except (TypeError, ValueError):
            # If not serializable, convert to string representation
            if hasattr(value, "__dict__"):
                result[key] = str(value)
            elif isinstance(value, (list, tuple)):
                result[key] = [str(v) for v in value]
            else:
                result[key] = str(value)
    return result
