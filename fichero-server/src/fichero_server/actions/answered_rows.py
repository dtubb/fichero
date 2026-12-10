"""Every answer names its row (`undo.one-path.every-answer-names-its-row`, #5658).

The action layer notes the id of each audit row it writes while a mutating request is served, and the request's answer
carries them in the `X-Fichero-Audit-Ids` header, comma-separated, in the order written. The app's undo helper reads the
header, so a route whose body is a domain object needs no `audit_id` field to be taken back.

A request that wrote more than `MAX_NAMED_ROWS` rows (an import or a bulk loop invokes one action per item) names none:
its answer carries the count in `X-Fichero-Audit-Ids-Omitted` instead, so the header stays under what HTTP clients and
proxies accept. The app reads either header only on a 2xx answer: a row noted inside a transaction that then rolled
back does not exist.

The list lives in a `ContextVar` the middleware sets; `asyncio.to_thread` and the threadpool copy the context into their
threads and share the one list. A row written outside a request (a job, a schedule) is noted nowhere. A row written
after the answer's headers are sent (a streamed answer) is not in the header.
"""
from __future__ import annotations

from contextvars import ContextVar

from starlette.types import ASGIApp, Message, Receive, Scope, Send

HEADER = "X-Fichero-Audit-Ids"
OMITTED_HEADER = "X-Fichero-Audit-Ids-Omitted"
# 500 ids of about 37 bytes are under 19 KB of header.
# ponytail: past the limit the app cannot register an undo for the request; the upgrade is one marker it can resolve
# to the rows (a request-scoped group id on ActionAudit), which is a spec decision.
MAX_NAMED_ROWS = 500
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_written: ContextVar[list[str] | None] = ContextVar("fichero_request_audit_ids", default=None)


def note(audit_id: str) -> None:
    """Record a row the action layer just wrote for the request being served, if there is one."""
    written = _written.get()
    if written is not None:
        written.append(audit_id)


_HEADER_SCHEMAS = {
    HEADER: {
        "description": "Ids of the audit rows this request wrote, comma-separated, in the order written. Absent when it wrote none.",
        "schema": {"type": "string"},
    },
    OMITTED_HEADER: {
        "description": f"How many rows this request wrote when that is more than {MAX_NAMED_ROWS}; the ids are then not named.",
        "schema": {"type": "string"},
    },
}


def declare_headers(schema: dict) -> dict:
    """Declare both headers on every 2xx answer of every POST, PUT, PATCH and DELETE in an OpenAPI document."""
    for item in schema.get("paths", {}).values():
        for method, operation in item.items():
            if method.upper() not in MUTATING_METHODS:
                continue
            for status, response in operation.get("responses", {}).items():
                if str(status).startswith("2"):
                    response.setdefault("headers", {}).update(_HEADER_SCHEMAS)
    return schema


class NamesItsAuditRows:
    """Pure ASGI middleware: a mutating request's answer names the audit rows written while it was served."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http" or scope.get("method") not in MUTATING_METHODS:
            await self.app(scope, receive, send)
            return
        written: list[str] = []
        token = _written.set(written)

        async def naming(message: Message) -> None:
            if message["type"] == "http.response.start" and written:
                if len(written) > MAX_NAMED_ROWS:
                    named = (OMITTED_HEADER.lower().encode(), str(len(written)).encode())
                else:
                    named = (HEADER.lower().encode(), ",".join(written).encode())
                message = {**message, "headers": [*message.get("headers", []), named]}
            await send(message)

        try:
            await self.app(scope, receive, naming)
        finally:
            _written.reset(token)
