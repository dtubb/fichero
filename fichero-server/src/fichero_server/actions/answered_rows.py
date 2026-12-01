"""Every answer names its row (`undo.one-path.every-answer-names-its-row`, #5658).

The action layer notes the id of each audit row it writes while a mutating request is served, and the request's answer
carries them in the `X-Fichero-Audit-Ids` header, comma-separated, in the order written. The app's undo helper reads the
header, so a route whose body is a domain object needs no `audit_id` field to be taken back.

The list lives in a `ContextVar` the middleware sets; `asyncio.to_thread` and the threadpool copy the context into their
threads and share the one list. A row written outside a request (a job, a schedule) is noted nowhere. A row written
after the answer's headers are sent (a streamed answer) is not in the header.
"""
from __future__ import annotations

from contextvars import ContextVar

HEADER = "X-Fichero-Audit-Ids"
MUTATING_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})

_written: ContextVar[list[str] | None] = ContextVar("fichero_request_audit_ids", default=None)


def note(audit_id: str) -> None:
    """Record a row the action layer just wrote for the request being served, if there is one."""
    written = _written.get()
    if written is not None:
        written.append(audit_id)


class NamesItsAuditRows:
    """Pure ASGI middleware: a mutating request's answer names the audit rows written while it was served."""

    def __init__(self, app) -> None:
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http" or scope.get("method") not in MUTATING_METHODS:
            await self.app(scope, receive, send)
            return
        written: list[str] = []
        token = _written.set(written)

        async def naming(message) -> None:
            if message["type"] == "http.response.start" and written:
                message = {
                    **message,
                    "headers": [*message.get("headers", []), (HEADER.lower().encode(), ",".join(written).encode())],
                }
            await send(message)

        try:
            await self.app(scope, receive, naming)
        finally:
            _written.reset(token)
