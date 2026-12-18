"""
Workflow Routes

API endpoints for workflow tools and execution.
Provides tools with port definitions for the visual node editor.
"""

import logging
from typing import Annotated, Any, Optional
from fichero_server.core.timeutil import utc_now

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field

from fichero_server.db.app import get_app_db
from fichero_server.db import Database
from fichero_server.api.library_header import require_library_path
from fichero_server.api.auth import request_actor
from fichero_server.api.change_stream import emit_change
from fichero_server.api.main import get_library_database, get_library_database_for_write, read_check, recipe_save_check
# NOTE: fichero_server.llm is imported inside the one handler that prices a model
# (#3950) — it pulls langchain_core at startup for a cost lookup.
from fichero_server.workflows.types import (
    ToolDef,
    PortDef,
    DataType,
    WorkflowDef,
    NodeDef,
    EdgeDef,
)
from fichero_server.workflows.registry import (
    get_tool_def,
    list_executable_tools,
    list_executable_tools_by_category,
    get_categories,
    create_node_from_tool,
    enrich_node_with_ports,
)
from fichero_server.models import ReinstallDefaultWorkflowsResponse

logger = logging.getLogger(__name__)
# Passthrough wrappers, NOT deferred imports at the call sites (#3950).
#
# These names are part of this module's TEST SURFACE — tests patch
# `fichero_server.api.routes.workflow.workflows.<name>`. Two things must both hold:
#   1. the name exists as a module attribute, or mock.patch raises
#      AttributeError ("module has no attribute ...");
#   2. the call site resolves it as a module GLOBAL, so the patch takes effect.
# A function-local import at the call site satisfies NEITHER: it removes the
# attribute AND binds a local that shadows any patch — letting a test pass
# while silently exercising the real implementation. A module-level __getattr__
# (PEP 562) fixes (1) but not (2), because LOAD_GLOBAL inside this module never
# consults it. The wrapper satisfies both and still keeps fichero_server.llm
# (langchain_core) off the engine startup path.


def get_model_cost(*args, **kwargs):
    """Passthrough to fichero_server.llm.get_model_cost; imports it on first call (#3950)."""
    from fichero_server.llm import get_model_cost as _impl  # noqa: PLC0415

    return _impl(*args, **kwargs)


def resolve_model_alias(*args, **kwargs):
    """Passthrough to fichero_server.llm.resolve_model_alias (#3950 pattern).

    Same test-surface contract as ``get_model_cost``: patchable module global,
    langchain kept off the engine startup path via a first-call import.
    """
    from fichero_server.llm import resolve_model_alias as _impl  # noqa: PLC0415

    return _impl(*args, **kwargs)


router = APIRouter()


# =============================================================================
# Response Models
# =============================================================================


class PortResponse(BaseModel):
    """Port definition for node editor."""

    id: str
    name: str
    port_type: str  # "input" or "output"
    data_type: str
    required: bool = True
    description: str = ""
    default: Any = None  # Default value for optional inputs


class ToolResponse(BaseModel):
    """Tool definition with ports for node editor."""

    name: str
    display_name: str
    description: str
    category: str
    icon: str
    color: str
    input_ports: list[PortResponse]
    output_ports: list[PortResponse]
    config_schema: dict = {}
    config_defaults: dict = {}  # Default config values for new nodes
    default_output_schema: dict = {}
    default_prompt: str = (
        ""  # Default prompt for LLM tools (shown in UI, empty if none)
    )
    uses_llm: bool
    supports_batch: bool
    supports_streaming: bool
    supports_structured_output: bool
    sort_order: int
    tested: bool = False  # False = UNTESTED; only the HTR chain is tested today
    # A HARD requirement (ToolDef.requires_generative_model, #4345): the tool
    # parses the model's ANSWER, so a recognition-only model (Apple Vision OCR
    # returns page text and ignores the prompt) can never satisfy it. Served so
    # the client can pick the right TIER for the step instead of inheriting the
    # selection's vision default — Daniel, 2026-09-01: a chain read "use
    # apple-vision to Translate" because every step took the selection's tier.
    requires_generative_model: bool = False
    # How the tool consumes its batch: elementwise | reducing | batch
    # (ToolDef.parallelism, exposed 2026-08-19 for the ToolInfo model sync).
    parallelism: str = "batch"
    # What the tool writes and where it attaches (#5596, read-only; the
    # vocabularies are in fichero_server.workflows.tool_outputs). Empty /
    # null for a tool with no declaration, which the guard
    # scripts/check_tool_outputs_declared.py refuses.
    writes: list[str] = []
    anchors_at: str | None = None
    # The kind of model the tool needs (`recipe-tools.card.kind-of-model`): none | text | vision | speech.
    model_kind: str = "none"


class CategoryToolsResponse(BaseModel):
    """Tools grouped by category."""

    category: str
    display_name: str
    tools: list[ToolResponse]


class ToolListResponse(BaseModel):
    """All tools by category (standardized {items, count} envelope; items
    are per-category groups)."""

    items: list[CategoryToolsResponse]
    count: int


class NodeResponse(BaseModel):
    """Node created from tool."""

    id: str
    tool: str
    label: str = ""
    description: str = ""
    input_ports: list[PortResponse]
    output_ports: list[PortResponse]
    position_x: float
    position_y: float


class WorkflowResponse(BaseModel):
    """Workflow definition response."""

    id: str
    name: str
    description: str
    provider: str
    model: str
    format: str
    nodes: list[NodeDef]
    edges: list[EdgeDef]
    folder_path: str
    sort_order: int
    # True = shipped preset that has NOT been validated end-to-end. The UI
    # appends "(Untested)" to the name. A preset is trusted only when its JSON
    # config carries `"tested": true` (today: only "Transcribe HTR"). User
    # workflows (is_system=False) are never flagged.
    untested: bool = False
    direct_runnable: bool = True
    # False = a run-level provider/model override would change NOTHING, so the
    # Run menu must not offer one (#3804). The engine refuses such a run rather
    # than discarding the pick, and both answers come from the same function —
    # never re-derive this client-side.
    accepts_model_override: bool = True
    # True = some node in this workflow OR in a sub-workflow it delegates to
    # needs a vision-capable model (#3804). Computed by the engine because the
    # client copy of this rule read the parent's nodes only, so a delegating
    # parent — the case where the whole vision requirement lives in a child —
    # was reported as needing nothing.
    # None = could not be determined (a sub-workflow did not resolve and no node needed vision): the UI treats it as "may need
    # a vision model" (`workflows.requires-vision-unknown`, #4506), never as "does not".
    requires_vision: bool | None = False
    # True = a shipped preset. The server already knows this and enforces it
    # (`_reject_if_read_only` 403s delete and update), but never serialised it,
    # so the client's `isSystem` was a constant False and four surfaces read it
    # wrongly: every preset looked deletable, Delete/Export showed on presets,
    # "Reinstalled N workflows" always said 0, and the System badge never drew
    # (#4495). The client read was correct all along; the wire was silent.
    is_system: bool = False
    # Node/edge counts, so a LIST caller never has to receive the graphs just
    # to count them. `GET /api/workflows?summary=true` omits `nodes`/`edges`
    # (they serialise as empty) and this is what the sidebar reads instead:
    # the full list was 263 KB to name 50 workflows, decoded through
    # AnyCodable on the way to drawing a folder of labels, which is the spin
    # when a workflow folder opens (2026-08-28). The full graph is one
    # `GET /api/workflows/{id}` away, which is what the canvas already does.
    node_count: int = 0
    edge_count: int = 0
    # What this workflow can be pointed at — ["documents"], or
    # ["documents", "text"] when an entry tool consumes text directly and a
    # passage selected in the Reader can be handed straight to it. Computed
    # here for the same reason as requires_vision: a client re-deriving it
    # gets delegating workflows wrong, and the summary payload has no nodes
    # to derive it from at all.
    # Where the workflow runs: "per_file" (once for each document picked) or "once_per_folder" (its output attaches to the
    # folder), with the sentence the run menu shows before anything runs (`workflows.defaults.declared-scope`, #4397).
    scope: str = "per_file"
    scope_sentence: str = ""
    accepted_inputs: list[str] = ["documents"]


def _workflow_untested(wf) -> bool:
    """A shipped preset is untested unless its config opts in with tested=true.

    Tied to the preset definition, not the node tools: several presets reuse
    the same validated HTR tools yet are not themselves validated workflows.
    """
    return bool(getattr(wf, "is_system", False)) and not bool(
        (getattr(wf, "config", None) or {}).get("tested", False)
    )


def _workflow_direct_runnable(wf) -> bool:
    """Internal components are not directly runnable from Run menus.

    Thin wrapper over the engine rule (#3804): this used to be the rule's ONLY
    reader, which made the SwiftUI menu the only enforcement point and let the
    CLI, MCP and a bare POST run components that cannot work standalone. The
    execute path now checks the same function.
    """
    from fichero_server.workflows.validation import workflow_is_direct_runnable

    return workflow_is_direct_runnable(getattr(wf, "config", None))


def _workflow_accepts_model_override(wf, workflow_resolver=None) -> bool:
    """True when a run-level provider/model override would change something.

    Same function the execute path uses to decide whether to refuse the run
    (#3804), so what the menu offers and what the engine honours cannot drift.
    Descends into children with the resolver the response already holds: since
    R-11 the choice reaches them, and a delegating parent that answered "no"
    is what greyed out the Catalogue chip while the run ignored the pick.
    """
    from fichero_server.workflows.validation import workflow_accepts_model_override

    return workflow_accepts_model_override(
        getattr(wf, "nodes", None), workflow_resolver=workflow_resolver
    )


def _workflow_input_kinds(wf, workflow_resolver) -> list[str]:
    """What this workflow can be run on — see workflow_input_kinds."""
    from fichero_server.workflows.validation import workflow_input_kinds

    return workflow_input_kinds(
        getattr(wf, "nodes", None),
        getattr(wf, "edges", None),
        workflow_resolver=workflow_resolver,
    )


def _scope_fields(wf) -> dict[str, str]:
    """The workflow's declared scope and the sentence that names it (`workflows.defaults.declared-scope`)."""
    from fichero_server.workflows.validation import SCOPE_SENTENCES, workflow_scope

    scope = workflow_scope(getattr(wf, "config", None), getattr(wf, "nodes", None))
    return {"scope": scope, "scope_sentence": SCOPE_SENTENCES[scope]}


def _workflow_requires_vision(wf, workflow_resolver) -> bool | None:
    """Whether this workflow — or any sub-workflow it runs — needs vision.

    Served so the app can stop deriving it from the node list: that copy read
    the parent only and answered "no" for every delegating workflow (#3804).
    """
    from fichero_server.workflows.validation import workflow_requires_vision_or_unknown

    return workflow_requires_vision_or_unknown(
        getattr(wf, "nodes", None),
        workflow_resolver=workflow_resolver,
    )


class WorkflowListResponse(BaseModel):
    """Standardized {items, count} envelope for GET /api/workflows."""

    items: list[WorkflowResponse]
    count: int
    total: Optional[int] = Field(default=None, description=(
        "how many match before `limit`/`offset`; null when the list is not paged"))


class WorkflowToolListResponse(BaseModel):
    """Standardized {items, count} envelope for GET /api/workflows/tools."""

    items: list[ToolResponse]
    count: int
    total: Optional[int] = Field(default=None, description=(
        "how many match before `limit`/`offset`; null when the list is not paged"))
    conversions: dict[str, list[str]] = Field(
        default_factory=dict,
        description=(
            "Port data-type conversion table (#4477): output type -> input "
            "types it may connect to, beyond same-type and 'any'. The engine "
            "is the only owner of this rule; the node editor derives edge "
            "legality from it instead of keeping a copy."
        ),
    )


class WorkflowCostEstimateRequest(BaseModel):
    """Inputs for pre-run workflow cost estimation."""

    file_count: int = Field(default=1, description='How many files the run reads (used when no selection is given).')
    estimated_input_tokens_per_file: int = Field(default=1200, description='Tokens sent per file.')
    estimated_output_tokens_per_file: int = Field(default=300, description='Tokens returned per file.')
    provider: str | None = Field(default=None, description='The provider to price.')
    model: str | None = Field(default=None, description='The model to price.')
    # The SELECTION, so the estimate can price what the run will actually touch
    # rather than what the client happened to send. A folder or a PDF is one
    # id but many units of work; counting the selection verbatim priced a
    # 90-page folder as a single file (Daniel, 2026-09-05). When present, the
    # engine's own scope resolver expands these to their leaf count and that
    # becomes the effective file_count — file_count above stays the fallback for
    # a caller that already knows the resolved number.
    selected_doc_ids: list[str] | None = Field(default=None, description='The selection the run will read; a folder counts its pages.')


class WorkflowCostEstimateResponse(BaseModel):
    """Estimated run cost for the workflow execute button."""

    workflow_id: str
    provider: str
    model: str
    file_count: int
    estimated_input_tokens: int
    estimated_output_tokens: int
    estimated_total_tokens: int
    #: Null when the model cannot be priced (`pricing_available` false): unpriced is not free (#5391).
    estimated_cost_usd: float | None
    input_cost_per_million: float
    output_cost_per_million: float
    pricing_available: bool


# =============================================================================
# Helper Functions
# =============================================================================


def _dict_to_node_def(node_dict: dict, enrich_ports: bool = True) -> NodeDef:
    """Convert a node dict from database to NodeDef.

    Args:
        node_dict: Node data from database
        enrich_ports: If True, populate ports from tool registry (default).
                      Set to False if you need the raw stored data.

    Returns:
        NodeDef with ports populated from registry (if enrich_ports=True)
    """
    from fichero_server.workflows.types import InputMapping, OutputSchema

    # Convert input_mappings to InputMapping objects
    input_mappings = [InputMapping(**m) for m in node_dict.get("input_mappings", [])]

    # Convert output_schema if present
    output_schema = None
    if node_dict.get("output_schema"):
        output_schema = OutputSchema(**node_dict["output_schema"])

    # Create node without ports initially (ports come from registry)
    node = NodeDef(
        id=node_dict.get("id", ""),
        tool=node_dict.get("tool", ""),
        label=node_dict.get("label"),
        description=node_dict.get("description"),
        input_ports=[],  # Will be enriched from registry
        output_ports=[],  # Will be enriched from registry
        input_mappings=input_mappings,
        inputs=node_dict.get("inputs"),
        config=node_dict.get("config"),
        output_schema=output_schema,
        position_x=node_dict.get("position_x", 0),
        position_y=node_dict.get("position_y", 0),
        enabled=node_dict.get("enabled", True),
        provider_name=node_dict.get("provider_name"),
        model_name=node_dict.get("model_name"),
        uses_llm=node_dict.get("uses_llm", False),
    )

    # Enrich with ports from tool registry
    if enrich_ports:
        node = enrich_node_with_ports(node)

    return node


def _dict_to_edge_def(edge_dict: dict) -> EdgeDef:
    """Convert a persisted edge dict to a typed EdgeDef.

    Delegates to ``EdgeDef.model_validate`` so the single typed boundary owns
    deserialization: it normalizes the ``source_port``/``source_port_id`` (and
    ``source``/``source_node_id``) drift and preserves conditional-routing
    fields (``condition``/``route_key``/``route_map``) that an explicit
    field-by-field copy previously dropped (#2537).
    """
    return EdgeDef.model_validate(edge_dict)


def _port_to_response(port: PortDef) -> PortResponse:
    """Convert PortDef to API response."""
    return PortResponse(
        id=port.id,
        name=port.name,
        port_type=port.port_type,
        data_type=port.data_type.value
        if isinstance(port.data_type, DataType)
        else str(port.data_type),
        required=port.required,
        description=port.description,
        default=port.default,
    )


def _model_kind(tool: ToolDef) -> str:
    """none for a tool that uses no model; speech for the audio category; vision for a tool that reads images
    (the vision and video categories); text for every other model tool."""
    if not tool.uses_llm:
        return "none"
    return {"audio": "speech", "vision": "vision", "video": "vision"}.get(tool.category, "text")


def _tool_to_response(tool: ToolDef) -> ToolResponse:
    """Convert ToolDef to API response."""
    return ToolResponse(
        name=tool.name,
        display_name=tool.display_name,
        description=tool.description,
        category=tool.category,
        icon=tool.icon,
        color=tool.color,
        input_ports=[_port_to_response(p) for p in tool.input_ports],
        output_ports=[_port_to_response(p) for p in tool.output_ports],
        config_schema=tool.config_schema or {},
        config_defaults=tool.config_defaults or {},
        default_output_schema=tool.default_output_schema or {},
        default_prompt=tool.default_prompt or "",
        uses_llm=tool.uses_llm,
        supports_batch=tool.supports_batch,
        supports_streaming=tool.supports_streaming,
        supports_structured_output=tool.supports_structured_output,
        sort_order=tool.sort_order,
        tested=tool.tested,
        requires_generative_model=tool.requires_generative_model,
        parallelism=tool.parallelism,
        writes=list(tool.writes),
        anchors_at=tool.anchors_at,
        model_kind=_model_kind(tool),
    )


#: What an agent's tool asks for by default (`openapi.mcp.answers-fit-an-agent`): the lean summary. The app calls the
#: route with no parameters and keeps the full answer; the MCP generator reads this mark into the tool's default.
AGENT_SUMMARY = {"x-fichero-agent-defaults": {"summary": True}}
#: The tool lists also page for an agent: 128 tools, even lean, are more than 64 KB.
AGENT_TOOL_PAGE = {"x-fichero-agent-defaults": {"summary": True, "limit": 50}}
_SUMMARY_DOC = ("a lean summary: each item's name, category and one-line description, no ports, schemas or prompts "
                "(the full record is one GET away)")


def one_line(text: str | None, limit: int = 120) -> str:
    """A description's first sentence, at most `limit` characters: what a summary says of an item."""
    first = " ".join((text or "").split())
    if ". " in first:
        first = first.split(". ", 1)[0] + "."
    return first if len(first) <= limit else first[: limit - 1].rstrip() + "…"


def _lean_tool(response: ToolResponse) -> ToolResponse:
    """A tool as a summary lists it: its name, category and one line; ports, schemas and prompt left out."""
    return response.model_copy(update={
        "description": one_line(response.description), "input_ports": [], "output_ports": [],
        "config_schema": {}, "config_defaults": {}, "default_output_schema": {}, "default_prompt": ""})


def _summary_response(answer: BaseModel) -> Any:
    """A summary as sent: every field left at its default left out (the empty ports, schemas and prompt, the flags
    that are off), so a hundred tools fit an agent; what the contract requires is always there."""
    from fastapi.responses import JSONResponse

    return JSONResponse(answer.model_dump(mode="json", exclude_defaults=True))


def _matches(q: str | None, *texts: str | None) -> bool:
    if not q:
        return True
    needle = q.casefold()
    return any(needle in (t or "").casefold() for t in texts)


def _category_display_name(category: str) -> str:
    """Get display name for category."""
    names = {
        "source": "Sources",
        "vision": "Vision",
        "transform": "Transform",
        "llm": "LLM",
        "convert": "Convert",
        "logic": "Logic",
        "sink": "Outputs",
        "utility": "Utility",
    }
    return names.get(category, category.title())


def _resolved_run_model(wf, provider: str, model: str) -> tuple[str, str]:
    """What a run of this workflow would really call: the first AI step's model, resolved by the
    RUNNER's own resolver (`_resolve_node_llm_config`: node model or tier alias, then the workflow's,
    then the category default such as the library's vision model). A separate resolver here missed
    those fallbacks, so a step naming no model priced as free (#5391).
    """
    from fichero_server.llm import LLMConfig
    from fichero_server.workflows.builder import _resolve_node_llm_config
    from fichero_server.workflows.registry import get_tool_def
    from fichero_server.workflows.runtime import to_workflow_def

    base = LLMConfig(provider=provider, model=model)
    for node in to_workflow_def(wf).nodes:
        tool_def = get_tool_def(node.tool)
        if not (tool_def and tool_def.uses_llm):
            continue
        try:
            config = _resolve_node_llm_config(node, base)
        except ValueError:
            # An unconfigured tier is a real answer: leave it unpriced rather than guess.
            continue
        if config.provider and config.model:
            return config.provider, config.model
    return provider, model


def _model_pricing_per_million(provider: str, model: str) -> tuple[float, float] | None:
    """Resolve (input_cost, output_cost) per million tokens, or None.

    None means UNPRICED, and the caller must say so. This returned (0.0, 0.0)
    for an unknown or absent model, which the UI then showed as "≤ US$0.00" —
    a five-image run reported as free (Daniel, 2026-08-28). Zero is a claim
    about price; not knowing is a different fact and has to travel as one.
    """
    if not provider or not model:
        return None

    # Resolve a tier ALIAS ($small, $vision_medium, …) to the concrete
    # provider/model the run would use, with the SAME resolver the runner and
    # R-11 walk — BEFORE the price lookup, which keys concrete ids only. A
    # step pinned to an alias, or a preset whose node carries one, otherwise
    # reached the registry as the literal "$small", missed, and was reported
    # unpriced when it is in fact priceable. An unconfigured alias raises; that
    # is a genuine "cannot price this" and travels as None, not a guess.
    try:
        provider, model = resolve_model_alias(provider, model)
    except Exception:
        return None

    app_db = get_app_db()
    provider_id = None
    for item in app_db.list_providers():
        if item.provider_type.value == provider:
            provider_id = item.id
            break

    if provider_id:
        for item in app_db.list_models(provider_id=provider_id):
            if item.model_id == model:
                return float(item.input_cost or 0.0), float(item.output_cost or 0.0)

    # Fallback: LiteLLM pricing map (per-token), converted to per-million.
    cost_info = get_model_cost(f"{provider}/{model}") or get_model_cost(model)
    if cost_info:
        return (
            float(cost_info.get("input_cost_per_token") or 0.0) * 1_000_000,
            float(cost_info.get("output_cost_per_token") or 0.0) * 1_000_000,
        )
    return None


# =============================================================================
# Tool Routes
# =============================================================================


@router.get("/tools", response_model=WorkflowToolListResponse, openapi_extra=AGENT_TOOL_PAGE)
async def list_workflow_tools(
    summary: Annotated[bool, Query(description=f"answer {_SUMMARY_DOC}, and no conversion table")] = False,
    q: Annotated[Optional[str], Query(description="only tools whose name or description holds these words")] = None,
    category: Annotated[Optional[str], Query(description="only tools of this category")] = None,
    limit: Annotated[Optional[int], Query(ge=1, le=500, description="at most this many tools")] = None,
    offset: Annotated[int, Query(ge=0, description="skip this many tools first")] = 0,
) -> WorkflowToolListResponse:
    """List all available workflow tools with port definitions. ``summary`` (an agent's default) lists each by name,
    category and one line; ``GET /api/workflows/tools/{tool_name}`` gives one tool whole."""
    # Palette contract (#4322): only tools with a loaded implementation
    # (directly or via alias) are offered — a palette tool without an
    # implementation kills the whole graph at build time.
    from fichero_server.workflows.validation import port_conversion_table

    tools = [t for t in list_executable_tools() if (category is None or t.category == category)
             and _matches(q, t.name, t.display_name, t.description)]
    paged = tools[offset: offset + limit] if limit is not None else tools[offset:]
    items = [_tool_to_response(t) for t in paged]
    answer = WorkflowToolListResponse(
        items=[_lean_tool(t) for t in items] if summary else items, count=len(items),
        total=len(tools) if (limit is not None or offset) else None,
        conversions={} if summary else port_conversion_table(),
    )
    return _summary_response(answer) if summary else answer


@router.get("/tools/grouped", openapi_extra=AGENT_TOOL_PAGE)
async def list_tools_grouped(
    summary: Annotated[bool, Query(description=f"answer {_SUMMARY_DOC}")] = False,
    q: Annotated[Optional[str], Query(description="only tools whose name or description holds these words")] = None,
    limit: Annotated[Optional[int], Query(ge=1, le=500, description="at most this many tools, over every category")] = None,
) -> ToolListResponse:
    """List tools grouped by category for the node editor sidebar. ``summary`` (an agent's default) lists each tool
    by name and one line."""
    categories = get_categories()
    result = []

    left = limit
    for cat in categories:
        tools = [t for t in list_executable_tools_by_category(cat)
                 if _matches(q, t.name, t.display_name, t.description)]
        if left is not None:
            tools, left = tools[:left], max(left - len(tools), 0)
        if tools:
            responses = [_tool_to_response(t) for t in tools]
            result.append(
                CategoryToolsResponse(
                    category=cat,
                    display_name=_category_display_name(cat),
                    tools=[_lean_tool(r) for r in responses] if summary else responses,
                )
            )

    answer = ToolListResponse(items=result, count=len(result))
    return _summary_response(answer) if summary else answer


@router.get("/tools/{tool_name}")
async def get_tool(tool_name: str) -> ToolResponse:
    """Get details for a specific tool."""
    tool_def = get_tool_def(tool_name)
    if not tool_def:
        raise HTTPException(status_code=404, detail=f"Tool not found: {tool_name}")

    return _tool_to_response(tool_def)


# /modes (a hardcoded list of EDITOR display modes — a pure UI concern) was
# deleted in the endpoint cleanup (2026-07-27).


class PromptRequest(BaseModel):
    """Request to build a prompt with specific config."""

    config: dict = {}


class PromptResponse(BaseModel):
    """Response with built prompt."""

    prompt: str = ""  # Empty string if no prompt


class WorkflowExportResponse(BaseModel):
    id: str
    name: str
    description: str
    provider: str
    model: str
    format: str
    nodes: list
    edges: list
    exported_at: str


class WorkflowDeletedResponse(BaseModel):
    message: str


class WorkflowReorderResponse(BaseModel):
    status: str
    count: int


@router.post("/tools/{tool_name}/prompt")
async def get_tool_prompt(tool_name: str, request: PromptRequest) -> PromptResponse:
    """Get the default prompt for a tool, optionally customized by config.

    This allows the UI to show users what prompt will be sent to the LLM
    based on their current configuration settings.
    """
    tool_def = get_tool_def(tool_name)
    if not tool_def:
        raise HTTPException(status_code=404, detail=f"Tool not found: {tool_name}")

    # Use the tool's prompt builder if available, otherwise return default
    prompt = tool_def.get_prompt(request.config)
    return PromptResponse(prompt=prompt)


@router.post("/tools/{tool_name}/create-node")
async def create_node(
    tool_name: str,
    position_x: float = 0,
    position_y: float = 0,
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> NodeResponse:
    """Create a new node instance from a tool.

    This generates a unique node ID and copies the tool's ports.
    """
    node = create_node_from_tool(tool_name, position_x, position_y)
    if not node:
        raise HTTPException(status_code=404, detail=f"Tool not found: {tool_name}")

    return NodeResponse(
        id=node.id,
        tool=node.tool,
        label=node.label,
        description=node.description,
        input_ports=[_port_to_response(p) for p in node.input_ports],
        output_ports=[_port_to_response(p) for p in node.output_ports],
        position_x=node.position_x,
        position_y=node.position_y,
    )


# =============================================================================
# Workflow CRUD
# =============================================================================


def _reject_incompatible_edges(workflow: WorkflowDef) -> None:
    """422 on save for edges the engine will refuse to execute (#4477).

    Edge TYPE compatibility only — drafts keep saving (unmapped required
    ports, half-configured nodes are legitimate mid-edit states), but an
    edge between two known ports of incompatible types can never become
    valid by finishing the draft, so failing here keeps the error next to
    the edge the user just drew instead of surfacing at run time.
    """
    from fichero_server.workflows.validation import validate_edge_type_errors

    errors = validate_edge_type_errors(workflow)
    if errors:
        raise HTTPException(status_code=422, detail="; ".join(errors))


def create_workflow_impl(db: Database, workflow: WorkflowDef) -> "Workflow":  # noqa: F821
    """Build + persist a node-based workflow from a WorkflowDef (the proven
    create logic, extracted verbatim from the ``POST /api/workflows`` route).

    Both the route and the ``workflow.create`` action (EPIC #1848) drive this
    same code — iterate-not-replace: the algorithm is wrapped, never re-derived.
    Uses ``model_dump_for_storage()`` so ports (registry-owned) are not persisted.
    """
    from fichero_server.models import Workflow

    _reject_incompatible_edges(workflow)

    # #5402: a request that names no provider/model is stored with neither, so every node follows
    # the library's AI defaults at run time (its vision or text slot), not WorkflowDef's class
    # default `openai / gpt-4o`, which a library with no OpenAI key cannot run.
    named = workflow.model_fields_set
    db_workflow = Workflow(
        name=workflow.name,
        description=workflow.description or "",
        format="nodes",
        provider=(workflow.provider or "") if "provider" in named else "",
        model=(workflow.model or "") if "model" in named else "",
        nodes=[node.model_dump_for_storage() for node in workflow.nodes],
        edges=[edge.model_dump() for edge in workflow.edges],
    )
    db.save(db_workflow)
    return db_workflow


def _workflow_to_response(
    workflow: "Workflow",  # noqa: F821
    db: Database | None = None,
    *,
    workflow_resolver=None,
    summary: bool = False,
) -> WorkflowResponse:
    """Serialize a stored workflow, including the engine's run-eligibility answers.

    ``db`` is what lets ``requires_vision`` see the CHILD workflows this
    library actually holds (a user-edited component is a DB row, not the
    shipped JSON). Pass ``workflow_resolver`` instead when serializing many
    workflows, so the shared children are resolved once rather than per parent.
    """
    from fichero_server.workflows.subworkflow import sub_workflow_resolver_for_db

    if workflow_resolver is None and db is not None:
        workflow_resolver = sub_workflow_resolver_for_db(db)
    return WorkflowResponse(
        id=workflow.id,
        name=workflow.name,
        description=workflow.description,
        provider=workflow.provider,
        model=workflow.model,
        format=workflow.format,
        nodes=[] if summary else [_dict_to_node_def(n) for n in workflow.nodes],
        edges=[] if summary else [_dict_to_edge_def(e) for e in workflow.edges],
        node_count=len(workflow.nodes or []),
        edge_count=len(workflow.edges or []),
        folder_path=workflow.folder_path,
        sort_order=workflow.sort_order,
        untested=_workflow_untested(workflow),
        direct_runnable=_workflow_direct_runnable(workflow),
        accepts_model_override=_workflow_accepts_model_override(
            workflow, workflow_resolver
        ),
        requires_vision=_workflow_requires_vision(workflow, workflow_resolver),
        accepted_inputs=_workflow_input_kinds(workflow, workflow_resolver),
        **_scope_fields(workflow),
        is_system=bool(getattr(workflow, "is_system", False)),
    )


def _workflow_rows_for_list(
    db: Database,
    folder_path: str | None,
) -> list["Workflow"]:  # noqa: F821
    return db.workflow_rows_for_list(folder_path)


def _get_workflow_or_default(db: Database, workflow_id: str) -> "Workflow | None":  # noqa: F821
    """Resolve a workflow id in this library, else as a global DEFAULT.

    #4450: defaults live only in the global library (#4102), so read paths
    must fall back there or every default 404s in a non-global library.
    Only ``is_system`` rows resolve cross-library — a user workflow belongs
    to the library that created it. Mutating routes (update/patch/delete)
    deliberately do NOT use this fallback: a default is read-only everywhere,
    and a user workflow from another library must stay invisible.
    """
    from fichero_server.models import Workflow
    from fichero_server.workflows.default_workflows import resolve_default_workflow

    workflow = db.get(Workflow, workflow_id)
    if workflow is not None:
        return workflow
    return resolve_default_workflow(workflow_id)


@router.post("")
async def create_workflow(
    workflow: WorkflowDef,
    http: Request = None,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> WorkflowResponse:
    """Create and save a workflow definition."""
    recipe_save_check(http, x_fichero_library_path, db, workflow.nodes)
    try:
        db_workflow = create_workflow_impl(db, workflow)

        emit_change(
            x_fichero_library_path,
            type="workflow.created",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )

        return _workflow_to_response(db_workflow, db)
    except Exception as e:
        logger.exception("Failed to create workflow")
        raise HTTPException(status_code=500, detail=str(e))


def import_workflow_impl(
    db: Database, name: str, description: str, workflow_data: dict
) -> "Workflow":  # noqa: F821
    """Validate + persist a workflow from imported JSON (extracted from the
    ``POST /api/workflows/import`` route so the route and the
    ``workflow.import`` action share one implementation).

    Parity with export (#2528): every node/edge is validated against the typed
    NodeDef/EdgeDef models *before* anything is persisted, so a malformed file
    fails loud (HTTP 400) with the offending element — never a silent partial
    import. Export emits the raw stored dicts, so we persist those same dicts
    once they validate (export→import round-trips to an identical graph)."""
    from fichero_server.models import Workflow

    if "nodes" not in workflow_data or "edges" not in workflow_data:
        raise HTTPException(
            status_code=400, detail="Invalid workflow data: missing nodes or edges"
        )

    nodes = workflow_data.get("nodes", [])
    edges = workflow_data.get("edges", [])
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise HTTPException(
            status_code=400,
            detail="Invalid workflow data: 'nodes' and 'edges' must be lists",
        )

    # Validate against the typed models up front — fail loud, persist nothing
    # on a bad element (no silent partial import). enrich_ports=False keeps
    # validation to structure, independent of the live tool registry so a
    # round-tripped export validates regardless of registry state.
    for i, node in enumerate(nodes):
        try:
            _dict_to_node_def(node, enrich_ports=False)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid workflow data: node[{i}] failed validation: {exc}",
            )
    for i, edge in enumerate(edges):
        try:
            _dict_to_edge_def(edge)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid workflow data: edge[{i}] failed validation: {exc}",
            )

    workflow_name = name or workflow_data.get("name", "Imported Workflow")
    workflow_description = description or workflow_data.get("description", "")
    workflow_provider = workflow_data.get("provider", "")
    workflow_model = workflow_data.get("model", "")

    db_workflow = Workflow(
        name=workflow_name,
        description=workflow_description,
        format="nodes",
        provider=workflow_provider,
        model=workflow_model,
        nodes=nodes,
        edges=edges,
    )
    db.save(db_workflow)
    return db_workflow


@router.post("/import")
async def import_workflow(
    name: str = "",
    description: str = "",
    workflow_data: dict = Body(default_factory=dict),
    http: Request = None,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> WorkflowResponse:
    """Import a workflow from JSON data."""
    recipe_save_check(http, x_fichero_library_path, db, workflow_data.get("nodes") if isinstance(workflow_data.get("nodes"), list) else [])
    try:
        db_workflow = import_workflow_impl(db, name, description, workflow_data)

        emit_change(
            x_fichero_library_path,
            type="workflow.created",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )

        return _workflow_to_response(db_workflow, db)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to import workflow")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{workflow_id}/export")
async def export_workflow(
    workflow_id: str,
    db: Database = Depends(get_library_database),
) -> WorkflowExportResponse:
    """Export a workflow as JSON data for sharing/importing."""
    try:
        workflow = _get_workflow_or_default(db, workflow_id)
        if not workflow:
            raise HTTPException(
                status_code=404, detail=f"Workflow not found: {workflow_id}"
            )

        # Return the workflow data as JSON for export
        return WorkflowExportResponse(
            id=workflow.id,
            name=workflow.name,
            description=workflow.description,
            provider=workflow.provider,
            model=workflow.model,
            format=workflow.format,
            nodes=workflow.nodes,
            edges=workflow.edges,
            exported_at=utc_now().isoformat(),
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to export workflow {workflow_id}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/reinstall-defaults",
    response_model=ReinstallDefaultWorkflowsResponse,
)
async def reinstall_default_workflows(
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> ReinstallDefaultWorkflowsResponse:
    """Delete and re-seed the bundled default workflows (Transcribe, Catalogue).

    Used when we ship a new preset version (new nodes, fixed edge schema, etc.)
    and want users to pick it up without manually deleting their old copies.
    Only workflows with is_template=True are touched — user-duplicated or
    renamed workflows are untouched even if the name happens to match.
    """
    from fichero_server.workflows.default_workflows import seed_default_workflows

    try:
        seeded = seed_default_workflows(db, force=True)

        emit_change(
            x_fichero_library_path,
            type="workflow.created",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )
        return ReinstallDefaultWorkflowsResponse(seeded=seeded, status="ok")
    except Exception as exc:
        logger.exception("Failed to reinstall default workflows")
        raise HTTPException(status_code=500, detail=str(exc))


class WorkflowFolderResponse(BaseModel):
    """How a workflow folder should PRESENT: its place in the route and its glyph."""

    path: str
    display_name: str
    sort_order: int
    icon: str


class WorkflowFolderListResponse(BaseModel):
    items: list[WorkflowFolderResponse]
    count: int


@router.get("/folders", response_model=WorkflowFolderListResponse)
async def list_workflow_folders() -> WorkflowFolderListResponse:
    """Presentation metadata for workflow folders — order and glyph.

    Served rather than hard-coded in the client (Daniel, 2026-08-28: "make it
    served, and therefore editable later"). The capability bar draws its verbs
    in the order work actually happens — prepare the image, find the regions,
    read them, clean, translate, extract, catalogue — which is data, not a
    rule, and until now lived as a literal list in Swift. Preset `sort_order`
    could not supply it: every shipped preset carries 0.

    A folder absent from this list is NOT hidden; the client sorts it after
    the known route with a fallback glyph, so a user's own folder appears the
    moment they make one. Backing this with a table later changes only this
    function.
    """
    import json
    from importlib import resources as importlib_resources

    ref = importlib_resources.files("fichero_server.resources") / "workflow_folders.json"
    payload = json.loads(ref.read_text(encoding="utf-8"))
    items = [
        WorkflowFolderResponse(
            path=entry["path"],
            display_name=entry.get("display_name") or entry["path"].strip("/").split("/")[-1],
            sort_order=int(entry.get("sort_order", 0)),
            icon=entry.get("icon", "play.circle"),
        )
        for entry in payload.get("folders", [])
    ]
    return WorkflowFolderListResponse(items=items, count=len(items))


@router.get("", response_model=WorkflowListResponse, openapi_extra=AGENT_SUMMARY)
async def list_workflows(
    folder_path: str | None = None,
    summary: bool = False,
    q: Annotated[Optional[str], Query(description="only workflows whose name or description holds these words")] = None,
    limit: Annotated[Optional[int], Query(ge=1, le=500, description="at most this many workflows")] = None,
    offset: Annotated[int, Query(ge=0, description="skip this many workflows first")] = 0,
    db: Database = Depends(get_library_database),
    x_fichero_library_path: str = Depends(require_library_path),
) -> WorkflowListResponse:
    """List saved workflows, optionally filtered by folder.

    When ``folder_path`` is omitted, all workflows are returned regardless
    of folder. Pass an explicit value (e.g. "/Catalogue") to filter.

    ``summary=true`` omits every workflow's ``nodes`` and ``edges``, leaving
    ``node_count``/``edge_count`` in their place. The full list is 263 KB to
    name 50 workflows because it carries every preset's whole graph; a
    caller that only draws labels — the sidebar, the run menu, a verb
    toolbar — needs about 20 KB of it. Defaults to False so existing
    callers are unaffected; the graph stays one GET /api/workflows/{id}
    away.

    #4450: a non-global library's list additionally includes the shipped
    DEFAULT workflows resolved from the global library (#4102) — defaults
    are app-level and must be offered in every library, while user-authored
    workflows stay scoped to the library that created them.
    """
    try:
        from fichero_server.db.paths import is_global_library_package
        from fichero_server.workflows.default_workflows import (
            list_global_default_workflows,
        )

        workflows = _workflow_rows_for_list(db, folder_path)
        if not is_global_library_package(x_fichero_library_path):
            present = {w.id for w in workflows}
            workflows = workflows + [
                w
                for w in list_global_default_workflows(folder_path)
                if w.id not in present
            ]
        # One resolver for the whole list: the shipped components are shared
        # between parents, and resolving them per parent means a full workflow
        # scan per repeat.
        from fichero_server.workflows.subworkflow import sub_workflow_resolver_for_db

        resolver = sub_workflow_resolver_for_db(db)
        chosen = [w for w in sorted(workflows, key=lambda w: w.sort_order)
                  if _matches(q, w.name, getattr(w, "description", None))]
        paged = chosen[offset: offset + limit] if limit is not None else chosen[offset:]
        items = [
            _workflow_to_response(
                workflow, db, workflow_resolver=resolver, summary=summary
            )
            for workflow in paged
        ]
        if summary:  # an agent's summary says each in one line (`openapi.mcp.answers-fit-an-agent`)
            items = [i.model_copy(update={"description": one_line(i.description)}) for i in items]
        return WorkflowListResponse(items=items, count=len(items),
                                    total=len(chosen) if (limit is not None or offset) else None)
    except Exception as e:
        logger.exception("Failed to list workflows")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{workflow_id}")
async def get_workflow(
    workflow_id: str,
    db: Database = Depends(get_library_database),
) -> WorkflowResponse:
    """Get a saved workflow by ID (falls back to global defaults, #4450)."""
    try:
        workflow = _get_workflow_or_default(db, workflow_id)
        if not workflow:
            raise HTTPException(
                status_code=404, detail=f"Workflow not found: {workflow_id}"
            )

        return _workflow_to_response(workflow, db)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to get workflow {workflow_id}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post(
    "/{workflow_id}/estimate-cost", response_model=WorkflowCostEstimateResponse
)
async def estimate_workflow_cost(
    workflow_id: str,
    request: WorkflowCostEstimateRequest,
    db: Database = Depends(get_library_database),
    http: Request = None,
    library_path: str = Depends(require_library_path),
) -> WorkflowCostEstimateResponse:
    """Estimate run cost from file count and per-file token assumptions."""
    # The count of pages under a selection is itself a read of it (#6320).
    if request.selected_doc_ids:
        await read_check(http, library_path, db, list(request.selected_doc_ids))
    workflow = _get_workflow_or_default(db, workflow_id)
    if not workflow:
        raise HTTPException(
            status_code=404, detail=f"Workflow not found: {workflow_id}"
        )

    file_count = max(1, int(request.file_count))
    # The engine expands a selection to the leaves it will really process — a
    # folder to its files/pages, a PDF to its pages — so pricing counts units of
    # work, not the handful of ids the client selected. Same resolver the run
    # records its scope with, so the estimate and the run agree on "how many".
    # Falls back to the client's file_count when nothing resolves (an id the
    # library does not know, or an empty selection).
    if request.selected_doc_ids:
        from fichero_server.workflows.run_scope import (  # noqa: PLC0415
            resolve_run_scope,
        )

        resolved_count = resolve_run_scope(db, request.selected_doc_ids).get(
            "resolved_count", 0
        )
        if resolved_count > 0:
            file_count = resolved_count
    input_tokens_per_file = max(1, int(request.estimated_input_tokens_per_file))
    output_tokens_per_file = max(1, int(request.estimated_output_tokens_per_file))

    provider = (request.provider or workflow.provider or "").strip()
    model = (request.model or workflow.model or "").strip()
    if not provider or not model:
        # Most shipped presets name no model at workflow level: they carry
        # tier ALIASES on their nodes ($small, $vision_medium) which the runner
        # resolves against AI Defaults. Pricing has to resolve the same thing,
        # or every such preset prices as free.
        provider, model = _resolved_run_model(workflow, provider, model)

    pricing = _model_pricing_per_million(provider, model)
    priced = pricing is not None
    input_cost_per_million, output_cost_per_million = pricing or (0.0, 0.0)

    estimated_input_tokens = file_count * input_tokens_per_file
    estimated_output_tokens = file_count * output_tokens_per_file
    estimated_cost_usd = estimated_input_tokens * (
        input_cost_per_million / 1_000_000
    ) + estimated_output_tokens * (output_cost_per_million / 1_000_000)

    return WorkflowCostEstimateResponse(
        workflow_id=workflow_id,
        provider=provider,
        model=model,
        file_count=file_count,
        estimated_input_tokens=estimated_input_tokens,
        estimated_output_tokens=estimated_output_tokens,
        estimated_total_tokens=estimated_input_tokens + estimated_output_tokens,
        estimated_cost_usd=estimated_cost_usd if priced else None,
        input_cost_per_million=input_cost_per_million,
        output_cost_per_million=output_cost_per_million,
        # The RESOLVER's answer, not an inference from the number: a model
        # genuinely priced at zero (a local one) is priced, and an unknown
        # model is not — `> 0` conflated the two and reported both as free.
        pricing_available=priced,
    )


def _reject_if_read_only(workflow: "Workflow") -> None:  # noqa: F821
    """Raise 403 if ``workflow`` is a global read-only default (#11 Phase 1).

    ``is_system=True`` workflows are the locked "Default Workflows" mirrored
    under the global container (see ``Database._save_workflow_document``).
    They may be read, listed, and duplicated, but never mutated or deleted
    in place — duplicate first, then edit the (unlocked) copy.
    """
    if getattr(workflow, "is_system", False):
        raise HTTPException(
            status_code=403,
            detail="Default workflows are read-only; duplicate to edit.",
        )


def update_workflow_impl(
    db: Database, workflow_id: str, workflow: WorkflowDef
) -> "Workflow":  # noqa: F821
    """Update a node-based workflow's editable fields (extracted from the
    ``PUT /api/workflows/{id}`` route so the route and the ``workflow.update``
    action share one implementation). Raises ``HTTPException(404)`` for an
    unknown id, ``HTTPException(403)`` for a read-only default. Demotes
    ``is_template`` once a user edits a preset (#780).

    Only the fields the request SENT are written (#5403). The CLI leaves out what
    it was not given, and WorkflowDef's defaults turned a missing `nodes`/`edges`
    into empty lists: `workflow update --provider ...` erased every node and edge.
    The app sends the whole definition, so it replaces everything as before.
    Nodes and edges are replaced together or not at all: one without the other
    could leave edges pointing at nodes that are gone, so that is a 422."""
    from fichero_server.models import Workflow

    existing = db.get(Workflow, workflow_id)
    if not existing:
        raise HTTPException(
            status_code=404, detail=f"Workflow not found: {workflow_id}"
        )
    _reject_if_read_only(existing)
    sent = workflow.model_fields_set
    if ("nodes" in sent) != ("edges" in sent):
        raise HTTPException(
            status_code=422,
            detail="Send nodes and edges together: the graph is replaced as a whole. "
            f"This request sent only {'nodes' if 'nodes' in sent else 'edges'}.",
        )
    _reject_incompatible_edges(workflow)

    existing.name = workflow.name
    if "description" in sent:
        existing.description = workflow.description or ""
    existing.format = "nodes"
    if "provider" in sent:
        existing.provider = workflow.provider or ""
    if "model" in sent:
        existing.model = workflow.model or ""
    if "nodes" in sent:
        # Use model_dump_for_storage() to exclude ports (they come from registry)
        existing.nodes = [node.model_dump_for_storage() for node in workflow.nodes]
        existing.edges = [edge.model_dump() for edge in workflow.edges]
    existing.updated_at = utc_now()
    # Once a user edits a preset workflow, it stops being a template —
    # reinstall-defaults must NOT wipe it on next app launch (#780).
    # Same intent as macOS Finder's "user has customized this" flag —
    # auto-restore is for files the user hasn't touched.
    if getattr(existing, "is_template", False):
        existing.is_template = False
    db.save(existing)
    return existing


@router.put("/{workflow_id}")
async def update_workflow(
    workflow_id: str,
    workflow: WorkflowDef,
    http: Request = None,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> WorkflowResponse:
    """Update an existing workflow."""
    if "nodes" in workflow.model_fields_set:
        recipe_save_check(http, x_fichero_library_path, db, workflow.nodes)
    try:
        logger.debug(
            "[UPDATE] workflow=%s received nodes=%s edges=%s",
            workflow_id,
            len(workflow.nodes),
            len(workflow.edges),
        )
        for node in workflow.nodes[:3]:  # Log first 3 nodes
            logger.debug(
                "[UPDATE] node tool=%s id=%s",
                node.tool,
                node.id[:8],
            )

        existing = update_workflow_impl(db, workflow_id, workflow)

        emit_change(
            x_fichero_library_path,
            type="workflow.updated",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )

        logger.debug(
            "[UPDATE] saved nodes=%s edges=%s",
            len(existing.nodes),
            len(existing.edges),
        )

        return _workflow_to_response(existing, db)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to update workflow {workflow_id}")
        raise HTTPException(status_code=500, detail=str(e))


class WorkflowPatchRequest(BaseModel):
    """Request for partial workflow update.

    All fields are optional strings - send only the fields you want to update.
    """

    name: Optional[str] = None
    description: Optional[str] = None
    format: Optional[str] = None
    folder_path: Optional[str] = None
    sort_order: Optional[int] = None

    model_config = ConfigDict(extra="allow")


def patch_workflow_impl(
    db: Database, workflow_id: str, patch: "WorkflowPatchRequest"
) -> "Workflow":  # noqa: F821
    """Apply a partial workflow update — rename, move folder, reorder (extracted
    from the ``PATCH /api/workflows/{id}`` route so the route and the
    ``workflow.patch`` action share one implementation). Only the explicitly
    provided fields are written. Raises ``HTTPException(404)`` for an unknown id."""
    from fichero_server.models import Workflow

    workflow = db.get(Workflow, workflow_id)
    if not workflow:
        raise HTTPException(
            status_code=404, detail=f"Workflow not found: {workflow_id}"
        )
    _reject_if_read_only(workflow)

    if patch.name is not None:
        workflow.name = patch.name
    if patch.description is not None:
        workflow.description = patch.description
    if patch.format is not None:
        workflow.format = patch.format
    if patch.folder_path is not None:
        workflow.folder_path = patch.folder_path
    if patch.sort_order is not None:
        workflow.sort_order = patch.sort_order

    workflow.updated_at = utc_now()
    db.save(workflow)
    return workflow


@router.patch("/{workflow_id}")
async def patch_workflow(
    workflow_id: str,
    patch: WorkflowPatchRequest,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> WorkflowResponse:
    """Partially update a workflow (rename, move to folder, etc.)."""
    try:
        workflow = patch_workflow_impl(db, workflow_id, patch)

        emit_change(
            x_fichero_library_path,
            type="workflow.updated",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )

        return _workflow_to_response(workflow, db)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to patch workflow {workflow_id}")
        raise HTTPException(status_code=500, detail=str(e))


def delete_workflow_impl(db: Database, workflow_id: str) -> "Workflow":  # noqa: F821
    """Delete a saved workflow and return the deleted row (extracted from the
    ``DELETE /api/workflows/{id}`` route so the route and the ``workflow.delete``
    action share one implementation). Returning the row lets the action snapshot
    it as the undo payload. Raises ``HTTPException(404)`` for an unknown id."""
    from fichero_server.models import Workflow

    workflow = db.get(Workflow, workflow_id)
    if not workflow:
        raise HTTPException(
            status_code=404, detail=f"Workflow not found: {workflow_id}"
        )
    _reject_if_read_only(workflow)
    db.delete(workflow)
    return workflow


@router.delete("/{workflow_id}")
async def delete_workflow(
    workflow_id: str,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> WorkflowDeletedResponse:
    """Delete a saved workflow."""
    try:
        delete_workflow_impl(db, workflow_id)

        emit_change(
            x_fichero_library_path,
            type="workflow.deleted",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )

        return WorkflowDeletedResponse(
            message=f"Workflow {workflow_id} deleted successfully"
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Failed to delete workflow {workflow_id}")
        raise HTTPException(status_code=500, detail=str(e))


def duplicate_workflow_impl(db: Database, workflow_id: str) -> "Workflow":  # noqa: F821
    """Duplicate a workflow with a new id and "(Copy)" name (extracted from the
    ``POST /api/workflows/{id}/duplicate`` route so the route and the
    ``workflow.duplicate`` action share one implementation). Raises
    ``HTTPException(404)`` for an unknown id.

    #4450: the original may be a global DEFAULT resolved cross-library; the
    copy is saved into ``db`` (the current library) either way, which is
    exactly the "duplicate a default to edit it here" gesture."""
    from fichero_server.models import Workflow

    original = _get_workflow_or_default(db, workflow_id)
    if not original:
        raise HTTPException(
            status_code=404, detail=f"Workflow not found: {workflow_id}"
        )

    new_workflow = Workflow(
        name=f"{original.name} (Copy)",
        description=original.description,
        is_template=original.is_template,
        # A duplicate is always a personal, editable, library-scoped copy —
        # never inherits is_system (#11 Phase 1: the folded-document mirror
        # derives scope="global"/read_only from is_system, and a locked
        # system preset's copy must land as an unlocked library workflow,
        # not nested under the read-only "Default Workflows" container).
        is_system=False,
        tags=list(original.tags),
        format=original.format,
        config=dict(original.config),
        provider=original.provider,
        model=original.model,
        nodes=original.nodes,
        edges=original.edges,
        folder_path=original.folder_path,  # Keep in same folder
        sort_order=original.sort_order,  # Preserve order preference
    )
    db.save(new_workflow)  # generates a new id
    return new_workflow


@router.post("/{workflow_id}/duplicate")
async def duplicate_workflow(
    workflow_id: str,
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> WorkflowResponse:
    """Duplicate a workflow with a new ID and modified name."""
    try:
        new_workflow = duplicate_workflow_impl(db, workflow_id)

        emit_change(
            x_fichero_library_path,
            type="workflow.created",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )

        return _workflow_to_response(new_workflow, db)
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to duplicate workflow")
        raise HTTPException(status_code=500, detail=str(e))


def reorder_workflows_impl(
    db: Database, workflow_ids: list[str], folder_path: str = "/"
) -> "list[Workflow]":  # noqa: F821
    """Assign ``sort_order = position`` for each workflow in ``workflow_ids``
    (extracted from the ``POST /api/workflows/reorder`` route so the route and
    the ``workflow.reorder`` action share one implementation). Returns the
    updated rows. Raises ``HTTPException(404)`` for an unknown id."""
    from fichero_server.models import Workflow

    updated: list[Workflow] = []
    for i, workflow_id in enumerate(workflow_ids):
        workflow = db.get(Workflow, workflow_id)
        if not workflow:
            raise HTTPException(
                status_code=404, detail=f"Workflow not found: {workflow_id}"
            )
        _reject_if_read_only(workflow)
        workflow.sort_order = i
        db.save(workflow)
        updated.append(workflow)
    return updated


@router.post("/reorder")
async def reorder_workflows(
    workflow_ids: list[str],
    folder_path: str = "/",
    db: Database = Depends(get_library_database_for_write),
    x_fichero_library_path: str = Depends(require_library_path),
    x_fichero_origin_window: str | None = Header(
        default=None, alias="X-Fichero-Origin-Window"
    ),
    actor: str = Depends(request_actor),
) -> WorkflowReorderResponse:
    """Reorder workflows within a folder."""
    try:
        reorder_workflows_impl(db, workflow_ids, folder_path)

        emit_change(
            x_fichero_library_path,
            type="workflow.updated",
            actor=actor,
            run_id=None,
            origin_window=x_fichero_origin_window,
            origin_user=actor,
        )

        return WorkflowReorderResponse(status="reordered", count=len(workflow_ids))
    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Failed to reorder workflows")
        raise HTTPException(status_code=500, detail=str(e))


# ---------------------------------------------------------------------------
# Action layer registration (EPIC #1848 / sweep #2014) — workflow domain
# ---------------------------------------------------------------------------
#
# Every workflow mutation (create / import / update / patch / delete /
# duplicate / reorder / create_node) becomes a registered, audited action that
# WRAPS the proven ``*_impl`` above — the typed routes stay green and untouched;
# the action is the additional uniform path that chat tools / App Intents /
# tests drive via POST /api/actions/invoke. ``before``/``after`` snapshots ARE
# the undo payload.
#
# Undo design: ``db.save`` is an upsert by id, so a single ``workflow.restore``
# (full-snapshot upsert) inverts BOTH a delete (re-inserts the row, same id) and
# an edit (overwrites with the prior snapshot). ``restore`` records whether the
# row pre-existed, so its OWN inverse is ``delete`` (after a recreate) or
# ``restore`` (after an overwrite) — keeping every undo/redo chain sane.
# ``reorder``/``set_sort_orders`` are inverted by re-applying the captured prior
# (id -> sort_order) map. ``create_node`` is a pure factory (no persisted DB
# state) so it is NOT undoable.

from fichero_server.actions.registry import action, ActionContext, ChangeSpec  # noqa: E402


def _snap_workflow(wf) -> dict:
    """JSON-able snapshot of a Workflow row (the undo payload)."""
    return wf.model_dump(mode="json")


class WorkflowUpdateParams(BaseModel):
    """``workflow.update`` params — the full WorkflowDef plus its target id."""

    workflow_id: str
    workflow: WorkflowDef


class WorkflowPatchParams(WorkflowPatchRequest):
    """``workflow.patch`` params — the patch fields plus the target id."""

    workflow_id: str


class WorkflowImportParams(BaseModel):
    name: str = ""
    description: str = ""
    workflow_data: dict = Field(default_factory=dict)


class WorkflowIdParams(BaseModel):
    """Shared params for id-only actions (delete / duplicate)."""

    workflow_id: str


class WorkflowRestoreParams(BaseModel):
    """``workflow.restore`` — re-materialize / overwrite a workflow by snapshot."""

    snapshot: dict


class WorkflowReorderParams(BaseModel):
    workflow_ids: list[str]
    folder_path: str = "/"


class _SortOrderEntry(BaseModel):
    id: str
    sort_order: int


class WorkflowSetSortOrdersParams(BaseModel):
    """Inverse-of-reorder: set explicit (id -> sort_order) for each entry."""

    orders: list[_SortOrderEntry]


class WorkflowCreateNodeParams(BaseModel):
    tool_name: str
    position_x: float = 0
    position_y: float = 0


def _invert_to_delete(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Undo a create/import/duplicate by hard-deleting the row it produced."""
    if not after:
        return None
    wid = after.get("id")
    if not wid:
        return None
    return ("workflow.delete", {"workflow_id": wid})


def _invert_to_restore_before(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Undo an edit/delete by restoring the captured pre-change snapshot."""
    if not before:
        return None
    return ("workflow.restore", {"snapshot": before})


def _invert_restore(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Inverse of restore — depends on whether the row pre-existed.

    If ``before`` is None the restore RE-CREATED a missing row (it was undoing a
    delete) -> redo by deleting again. If ``before`` is a snapshot the restore
    OVERWROTE an existing row (undoing an edit) -> redo by restoring that prior
    snapshot, which re-applies the edit. This keeps delete<->restore and
    edit<->restore redo chains correct."""
    if not after:
        return None
    wid = after.get("id")
    if before is None:
        if not wid:
            return None
        return ("workflow.delete", {"workflow_id": wid})
    return ("workflow.restore", {"snapshot": before})


def _invert_set_sort_orders(
    before: dict | None, after: dict | None, ctx: ActionContext
) -> tuple[str, dict] | None:
    """Undo a reorder / set-sort-orders by re-applying the prior order map."""
    if not before or not before.get("orders"):
        return None
    return ("workflow.set_sort_orders", {"orders": before["orders"]})


@action(
    "workflow.create",
    WorkflowDef,
    domains=["workflow"],
    undoable=True,
    invert=_invert_to_delete,
)
def _action_create_workflow(
    db: Database, params: WorkflowDef, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    wf = create_workflow_impl(db, params)
    after = _snap_workflow(wf)
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[wf.id],
        before=None,
        after=after,
        emit_type="workflow.created",
    )
    return after, spec


@action(
    "workflow.import",
    WorkflowImportParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_to_delete,
)
def _action_import_workflow(
    db: Database, params: WorkflowImportParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    wf = import_workflow_impl(db, params.name, params.description, params.workflow_data)
    after = _snap_workflow(wf)
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[wf.id],
        before=None,
        after=after,
        emit_type="workflow.created",
    )
    return after, spec


@action(
    "workflow.update",
    WorkflowUpdateParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_to_restore_before,
)
def _action_update_workflow(
    db: Database, params: WorkflowUpdateParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.models import Workflow

    existing = db.get(Workflow, params.workflow_id)
    if existing is None:
        raise HTTPException(
            status_code=404, detail=f"Workflow not found: {params.workflow_id}"
        )
    before = _snap_workflow(existing)
    wf = update_workflow_impl(db, params.workflow_id, params.workflow)
    after = _snap_workflow(wf)
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[wf.id],
        before=before,
        after=after,
        emit_type="workflow.updated",
    )
    return after, spec


@action(
    "workflow.patch",
    WorkflowPatchParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_to_restore_before,
)
def _action_patch_workflow(
    db: Database, params: WorkflowPatchParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.models import Workflow

    existing = db.get(Workflow, params.workflow_id)
    if existing is None:
        raise HTTPException(
            status_code=404, detail=f"Workflow not found: {params.workflow_id}"
        )
    before = _snap_workflow(existing)
    patch = WorkflowPatchRequest(
        **params.model_dump(exclude={"workflow_id"}, exclude_unset=True)
    )
    wf = patch_workflow_impl(db, params.workflow_id, patch)
    after = _snap_workflow(wf)
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[wf.id],
        before=before,
        after=after,
        emit_type="workflow.updated",
    )
    return after, spec


@action(
    "workflow.delete",
    WorkflowIdParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_to_restore_before,
)
def _action_delete_workflow(
    db: Database, params: WorkflowIdParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    deleted = delete_workflow_impl(db, params.workflow_id)
    before = _snap_workflow(deleted)
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[params.workflow_id],
        before=before,
        after=None,
        emit_type="workflow.deleted",
    )
    return before, spec


@action(
    "workflow.restore",
    WorkflowRestoreParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_restore,
)
def _action_restore_workflow(
    db: Database, params: WorkflowRestoreParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Upsert a workflow from its snapshot (preserving id). Records whether the
    row pre-existed so its inverse picks delete (recreate) vs restore (edit)."""
    from fichero_server.models import Workflow

    wid = params.snapshot.get("id")
    existing = db.get(Workflow, wid) if wid else None
    before = _snap_workflow(existing) if existing else None
    wf = Workflow(**params.snapshot)
    db.save(wf)
    after = _snap_workflow(wf)
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[wf.id],
        before=before,
        after=after,
        emit_type="workflow.updated" if before else "workflow.created",
    )
    return after, spec


@action(
    "workflow.duplicate",
    WorkflowIdParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_to_delete,
)
def _action_duplicate_workflow(
    db: Database, params: WorkflowIdParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    wf = duplicate_workflow_impl(db, params.workflow_id)
    after = _snap_workflow(wf)
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[wf.id],
        before=None,
        after=after,
        emit_type="workflow.created",
    )
    return after, spec


@action(
    "workflow.reorder",
    WorkflowReorderParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_set_sort_orders,
)
def _action_reorder_workflows(
    db: Database, params: WorkflowReorderParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.models import Workflow

    # Capture prior sort_order for each id BEFORE the impl reassigns them, so the
    # inverse can restore the exact prior ordering (reorder is NOT a contiguous
    # 0..n permutation of the same set — undo must use explicit per-id orders).
    before_orders = []
    for wid in params.workflow_ids:
        wf = db.get(Workflow, wid)
        if wf is not None:
            before_orders.append({"id": wid, "sort_order": wf.sort_order})
    updated = reorder_workflows_impl(db, params.workflow_ids, params.folder_path)
    after_orders = [{"id": w.id, "sort_order": w.sort_order} for w in updated]
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=list(params.workflow_ids),
        before={"orders": before_orders},
        after={"orders": after_orders},
        emit_type="workflow.updated",
    )
    return {"count": len(updated)}, spec


@action(
    "workflow.set_sort_orders",
    WorkflowSetSortOrdersParams,
    domains=["workflow"],
    undoable=True,
    invert=_invert_set_sort_orders,
)
def _action_set_sort_orders(
    db: Database, params: WorkflowSetSortOrdersParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Inverse-of-reorder: set explicit per-id sort_order values. Itself
    undoable + redoable via the captured before/after order maps."""
    from fichero_server.models import Workflow

    before_orders = []
    after_orders = []
    for entry in params.orders:
        wf = db.get(Workflow, entry.id)
        if wf is None:
            raise HTTPException(
                status_code=404, detail=f"Workflow not found: {entry.id}"
            )
        before_orders.append({"id": wf.id, "sort_order": wf.sort_order})
        wf.sort_order = entry.sort_order
        db.save(wf)
        after_orders.append({"id": wf.id, "sort_order": entry.sort_order})
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[e.id for e in params.orders],
        before={"orders": before_orders},
        after={"orders": after_orders},
        emit_type="workflow.updated",
    )
    return {"count": len(params.orders)}, spec


@action(
    "workflow.create_node",
    WorkflowCreateNodeParams,
    domains=["workflow"],
    undoable=False,
)
def _action_create_node(
    db: Database, params: WorkflowCreateNodeParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    """Build a node instance from a tool (pure factory — no persisted DB state,
    so NOT undoable). Mirrors the ``POST /tools/{tool}/create-node`` route."""
    node = create_node_from_tool(params.tool_name, params.position_x, params.position_y)
    if not node:
        raise HTTPException(
            status_code=404, detail=f"Tool not found: {params.tool_name}"
        )
    node_dict = {
        "id": node.id,
        "tool": node.tool,
        "label": node.label,
        "description": node.description,
        "position_x": node.position_x,
        "position_y": node.position_y,
    }
    spec = ChangeSpec(
        domains=["workflow"],
        target_ids=[node.id],
        before=None,
        after=node_dict,
        emit_type=None,
    )
    return node_dict, spec


# =============================================================================
# Read-only action (EPIC #1848 — READ PARITY for the chat agent)
# =============================================================================
#
# The chat agent could RUN a workflow (workflow.run) but had no way to discover
# which workflows exist. workflow.list registers the list read path as an audited
# read_only action that mirrors ``GET /api/workflows?summary=true`` (labels +
# counts, no graphs), including the #4450 default-workflow merge for non-global
# libraries. read_only=True → no mutation; invoke() writes an audit row.


class WorkflowListActionParams(BaseModel):
    """``workflow.list`` — list saved + default workflows (labels + counts)."""

    folder_path: str | None = Field(
        default=None, description="Filter to a folder; omit for all workflows"
    )


@action(
    "workflow.list",
    WorkflowListActionParams,
    domains=["workflow"],
    undoable=False,
    read_only=True,
)
def _action_list_workflows(
    db: Database, params: WorkflowListActionParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    from fichero_server.db.paths import is_global_library_package
    from fichero_server.workflows.default_workflows import (
        list_global_default_workflows,
    )
    from fichero_server.workflows.subworkflow import sub_workflow_resolver_for_db

    workflows = _workflow_rows_for_list(db, params.folder_path)
    # Non-global libraries additionally offer the shipped DEFAULT workflows
    # (#4450) — app-level defaults must appear in every library.
    if not is_global_library_package(ctx.library_path):
        present = {w.id for w in workflows}
        workflows = workflows + [
            w
            for w in list_global_default_workflows(params.folder_path)
            if w.id not in present
        ]
    resolver = sub_workflow_resolver_for_db(db)
    items = [
        _workflow_to_response(
            workflow, db, workflow_resolver=resolver, summary=True
        ).model_dump(mode="json")
        for workflow in sorted(workflows, key=lambda w: w.sort_order)
    ]
    return {"items": items, "count": len(items)}, ChangeSpec(domains=["workflow"])
