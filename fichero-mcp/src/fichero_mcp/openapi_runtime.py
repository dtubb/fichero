"""What every generated MCP tool calls: one ``FicheroClient.request``, and its error, typed (#5453).

``openapi_tools_generated.py`` holds one function per operation in the engine's OpenAPI contract.
Each makes exactly one :func:`call`; none holds logic of its own. This module is that call:

* reads use the default client, mutations (POST/PUT/PATCH/DELETE) the agent account's when one
  exists (``server._mutating_client``), so the audit log names the agent;
* a refused or failed call raises :class:`EngineError`, whose message is the engine's status and
  detail as JSON. FastMCP returns it as an error tool result, never an empty one.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, NamedTuple

from fichero_cli import FicheroClient, FicheroError
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError, UnexpectedToolError

ClientFactory = Callable[[], FicheroClient]

_CLIENTS: dict[str, ClientFactory | None] = {"read": None, "write": None}


class GeneratedTool(NamedTuple):
    """One generated tool: its MCP name, OpenAPI tag (its toolset), route and function."""

    name: str
    tag: str
    method: str
    path: str
    fn: Callable[..., Any]


class EngineError(Exception):
    """The engine refused or failed a call. ``str()`` is ``{"status", "detail", "route"}`` as JSON."""

    def __init__(self, status: int | None, detail: Any, route: str) -> None:
        self.status = status
        self.detail = detail
        self.route = route
        super().__init__(json.dumps({"status": status, "detail": detail, "route": route}, default=str))


class AgentServer(MCPServer):
    """An MCPServer whose tool failures reach the agent with their own text, as they did under mcp 1.x.

    mcp 2.1 hands a client only "Error executing tool <name>" for an exception that is not a ToolError, so an
    engine refusal (`EngineError`'s status, detail and route), a missing session or a bad UI argument would read
    as the same blank failure. The text is `Error executing tool <name>: <the exception>`, the 1.x form (#6941)."""

    async def call_tool(self, name, arguments, context=None):
        try:
            return await super().call_tool(name, arguments, context)
        except UnexpectedToolError as exc:
            raise ToolError(f"Error executing tool {name}: {exc.__cause__}") from exc.__cause__


def configure(read: ClientFactory, write: ClientFactory) -> None:
    """Set the client factories the generated tools call through (done once by ``server``)."""
    _CLIENTS["read"] = read
    _CLIENTS["write"] = write


def _detail(exc: FicheroError) -> Any:
    """The engine's ``detail`` from a FicheroError's ``"<METHOD> <path> -> <status>: <body>"``."""
    if getattr(exc, "refusal", None) is not None and isinstance(getattr(exc, "detail", None), dict):
        return _with_ways_through(exc.detail)  # a cloud refusal (`fichero_cli.client.CloudRefusedError`): the typed refusal, intact
    text = str(exc)
    marker = f"-> {exc.status_code}: "
    if exc.status_code is None or marker not in text:
        return text
    body = text.split(marker, 1)[1]
    try:
        parsed = json.loads(body)
    except ValueError:
        return body
    return _with_ways_through(parsed.get("detail", parsed)) if isinstance(parsed, dict) else parsed


def _with_ways_through(detail: Any) -> Any:
    """A cloud refusal's `detail` (`{message, refusal}`) keeps `refusal` intact and its message names the tool's own arguments that
    go through (`ai.cloud.mcp-refuses-in-words`, #6350): `allow_cloud_once`, `over_cap_once`, and the tools that set the caps and the yes."""
    if isinstance(detail, dict) and isinstance(detail.get("failure"), dict):
        return _with_failure_ways(detail)
    refusal = detail.get("refusal") if isinstance(detail, dict) else None
    if not isinstance(refusal, dict):
        return detail
    kinds = {f.get("kind") for f in refusal.get("fixes") or []}
    ways = []
    if "allow-once" in kinds:
        ways.append("call fichero_workflow_run again with allow_cloud_once=true (this run only, nothing is saved)")
    if "over-cap-once" in kinds:
        ways.append("call fichero_workflow_run again with over_cap_once=true (this run only; the spend is still booked)")
    if "raise-to" in kinds:
        ways.append("raise the cap with fichero_ai_put_cloud_cap (the app's) or fichero_recipes_change_cloud_cap (the project's)")
    if "allow-project" in kinds:
        ways.append("allow cloud for the project with fichero_recipes_allow_cloud")
    if "allow-everywhere" in kinds:
        ways.append("allow cloud for every project with fichero_recipes_put_places")
    message = str(detail.get("message") or refusal.get("words") or "A cloud rule refused this call.")
    return {**detail, "message": message + (" Ways through: " + "; ".join(ways) + "." if ways else "")}


_FAILURE_TOOLS = {
    "retry": "call fichero_activity_retry_job with this run's id",
    "resume": "continue it: call fichero_activity_set_job_paused with this run's id and paused=false",
    "choose-model": "call fichero_workflow_run again with provider_override and model_override naming another model",
    "open-settings": "give the provider a new key with fichero_providers_set_api_key, or change it in the app (Settings > AI)",
    "report-bug": "call fichero_activity_post_job_bug_report with this run's id for a report that leaves out what is private",
    "reconnect": "reconnect the folder in the app, then run it again",
}


def _with_failure_ways(detail: dict) -> dict:
    """A failed run's `detail` (`{message, failure}`) keeps `failure` intact and its message names the tool that does each action
    (`run.fail.mcp-says-the-fix`, #6354); the bug report first for a bug in Fichero."""
    failure = detail["failure"]
    actions = list(failure.get("actions") or [])
    if failure.get("kind") == "unexpected":
        actions.sort(key=lambda a: a.get("kind") != "report-bug")
    ways = list(dict.fromkeys(_FAILURE_TOOLS[a["kind"]] for a in actions if a.get("kind") in _FAILURE_TOOLS))
    message = str(detail.get("message") or failure.get("words") or "The run stopped.")
    fix = f" Fix: {failure['fix']}" if failure.get("fix") else ""
    return {**detail, "message": message + fix + (" Ways on: " + "; ".join(ways) + "." if ways else "")}


def call(method: str, path: str, *, params: dict | None = None, json: Any = None, files: Any = None) -> Any:
    """Make ONE engine request and return its parsed answer, or raise :class:`EngineError`."""
    factory = _CLIENTS["read" if method == "GET" else "write"]
    if factory is None:
        raise RuntimeError("fichero_mcp.openapi_runtime.configure() was never called")
    try:
        with factory() as client:
            return client.request(method, path, params=params, json=json, files=files)
    except FicheroError as exc:
        raise EngineError(exc.status_code, _detail(exc), f"{method} {path}") from exc


def session_library(value: str | None, route: str) -> str:
    """The library a generated tool works on: its own ``library_path`` when given, else the session's (the read
    client's ``library_path``). Neither is refused in words before any request (#8442)."""
    if value:
        return value
    factory = _CLIENTS["read"]
    if factory is None:
        raise RuntimeError("fichero_mcp.openapi_runtime.configure() was never called")
    with factory() as client:
        library = client.library_path
    if library:
        return str(library)
    raise EngineError(
        None,
        "This tool needs a library: pass library_path, or set the session's library with fichero_use_library.",
        route,
    )


def as_tool(fn: Callable[..., Any]) -> Callable[..., Any]:
    """A generated tool as the MCP server lists it: its answer reaches the agent as ONE block, never none
    (`openapi.mcp.answers-are-never-empty`). FastMCP turns a list into one block per item and None into no
    block at all, so an empty list or a null answer read as nothing said (2026-10-11: `GET /api/machines` and
    `GET /api/documents/in-icloud`). A JSON answer is handed on as compact JSON text (`openapi.mcp.onboarding-journey`):
    FastMCP's own rendering indents two spaces a level, a third of a nested answer's bytes for nothing an agent reads
    (an accept's answer, 15 KB, was 8 KB of it lean). Anything else (an image) as it was. The function itself, called
    from Python, still returns the parsed answer."""
    import functools

    @functools.wraps(fn)
    def tool(*args: Any, **kwargs: Any) -> Any:
        answer = fn(*args, **kwargs)
        if answer is None or isinstance(answer, (list, dict)):
            return json.dumps(answer, ensure_ascii=False, separators=(",", ":"), default=str)
        return answer

    return tool


_IMAGE_SIGNATURES = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"GIF8", "gif"),
)


def image(method: str, path: str, *, params: dict | None = None) -> Any:
    """GET a picture and return it as MCP image content, so the agent sees it (#5568).

    The generator emits this for a GET whose answer is ``image/*`` (a folder's canvas, a segment,
    a thumbnail). An answer that is not a picture (some of these routes answer JSON instead) is
    returned parsed; a refusal raises :class:`EngineError` as :func:`call` does.
    """
    from mcp.server.mcpserver import Image

    factory = _CLIENTS["read"]
    if factory is None:
        raise RuntimeError("fichero_mcp.openapi_runtime.configure() was never called")
    try:
        with factory() as client:
            data = client.get_bytes(path, params=params)
    except FicheroError as exc:
        raise EngineError(exc.status_code, _detail(exc), f"{method} {path}") from exc
    for signature, kind in _IMAGE_SIGNATURES:
        if data.startswith(signature):
            return Image(data=data, format=kind)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return Image(data=data, format="webp")
    try:
        return json.loads(data)
    except ValueError:
        return {"content_type": "application/octet-stream", "bytes": len(data)}


def body(values: dict[str, Any]) -> dict[str, Any] | None:
    """A JSON body from a tool's arguments: the fields the caller set, or no body at all."""
    payload = {key: value for key, value in values.items() if value is not None}
    return payload or None


def multipart(fields: dict[str, str] | None, uploads: dict[str, str] | None) -> list[tuple[str, Any]] | None:
    """Multipart parts: text ``fields``, and ``uploads`` (form field to a file on the MCP host)."""
    parts: list[tuple[str, Any]] = [(key, (None, value)) for key, value in (fields or {}).items()]
    for key, value in (uploads or {}).items():
        file_path = Path(value).expanduser()
        parts.append((key, (file_path.name, file_path.read_bytes())))
    return parts or None
