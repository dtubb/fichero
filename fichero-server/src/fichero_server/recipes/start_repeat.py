"""A Start that repeats the one already taken answers that run and queues nothing (`source.project.start-is-idempotent`, #8505)."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

WINDOW_SECONDS = 120


def _is_repeat(taken: dict | None, key: str | None, fingerprint: str) -> bool:
    """The same `Idempotency-Key` as the first Start, or, with no key on either, the same arguments within 120 seconds."""
    if not taken or not taken.get("job_id"):
        return False
    if key:
        return taken.get("idempotency_key") == key
    if taken.get("idempotency_key") or taken.get("fingerprint") != fingerprint:
        return False
    at = datetime.fromisoformat(str(taken["started_at"]).replace("Z", "+00:00"))
    at = at if at.tzinfo else at.replace(tzinfo=timezone.utc)
    return (datetime.now(timezone.utc) - at).total_seconds() <= WINDOW_SECONDS


def start_once(library: Path, headers: Any, request: Any, start: Callable[[], None]) -> None:
    """Run `start` unless this request repeats the Start already taken; a Start it runs keeps its key and the
    hash of its arguments in the project's start record."""
    from fichero_server.recipes.project import read_start, write_start  # lazy: project pulls recipes.recipe, jobs and topics (#8119)

    key = (headers.get("Idempotency-Key") or "").strip() or None
    fingerprint = hashlib.sha256((request.model_dump_json() if request else "{}").encode()).hexdigest()
    if _is_repeat(read_start(library), key, fingerprint):
        return
    start()
    if record := read_start(library):
        write_start(library, {**record, "idempotency_key": key, "fingerprint": fingerprint})
