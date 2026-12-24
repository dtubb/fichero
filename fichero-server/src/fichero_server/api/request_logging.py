"""Request and access logging for the engine's FastAPI app, moved out of `main.py`."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request

from fichero_server.core.perf import perf_span

_request_duration_logger = logging.getLogger("fichero_server.api.request_duration")


def install_request_duration(app: FastAPI) -> None:
    """Register the one-line-per-request duration middleware on `app`."""

    @app.middleware("http")
    async def _log_request_duration(request: Request, call_next):
        """One `PERF http.request` line per request: method, route template (never the ids), status, duration and answer
        bytes (`speed.engine.every-route-logs-its-duration`, #6549). Health polling is left out, as in the activity gate."""
        if request.scope.get("path") == "/api/health":
            return await call_next(request)
        with perf_span("http.request", logger=_request_duration_logger, method=request.method) as details:
            response = await call_next(request)
            template = request.scope["path"]
            for name, value in request.scope.get("path_params", {}).items():  # the path with each id put back as its name
                template = template.replace(f"/{value}", f"/{{{name}}}", 1)
            details["route"] = template if request.scope.get("route") else "unmatched"
            details["status"] = response.status_code
            details["bytes"] = response.headers.get("content-length")
        return response


class _HealthAccessLogFilter(logging.Filter):
    """Drop uvicorn access-log lines for ``/api/health`` polls.

    The SwiftUI app polls ``/api/health`` continuously; logging every
    poll floods the backend log and buries the lines that matter when
    diagnosing a real problem (#1000). The health endpoint still runs —
    only its access-log noise is suppressed.

    uvicorn's ``uvicorn.access`` records carry the request line in
    ``record.args`` as ``(client, method, path, http_version, status)``.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if isinstance(args, tuple) and len(args) >= 3:
            path = str(args[2])
            if path == "/api/health" or path.startswith("/api/health?"):
                return False
        return True


def _install_access_log_filter() -> None:
    """Attach the health-poll filter to uvicorn's access logger.

    Called from the FastAPI lifespan startup so it runs *after* uvicorn
    has configured ``uvicorn.access`` — the filter is added to the logger
    itself, so it survives regardless of which handlers are attached.
    """
    access_logger = logging.getLogger("uvicorn.access")
    if not any(isinstance(f, _HealthAccessLogFilter) for f in access_logger.filters):
        access_logger.addFilter(_HealthAccessLogFilter())
