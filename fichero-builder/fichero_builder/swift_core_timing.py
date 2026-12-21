"""The swift-core rung's timing rows (code-org.core.rung): one `swift-core-time` journal row per package run, so the package-only speed claim is measured."""
from __future__ import annotations

from fichero_builder import journal


def kind(prev: dict | None, files: list[str]) -> str:
    """Which timing a swift-core run is: `cold` (no earlier run of this package on this runner in the journal, so no kept build folder),
    `no-change` (the same files as that earlier run), `one-file-edit` (a single changed file under the package), else `warm`."""
    if prev is None:
        return "cold"
    if sorted(files) == prev.get("files"):
        return "no-change"
    return "one-file-edit" if len(files) == 1 else "warm"


def record(pkg: str, runner: str, changed: list[str], row: dict, ok: bool) -> None:
    files = sorted(f for f in changed if f.startswith(pkg + "/"))
    prev = next((r for r in reversed(journal.read_cached(markers=(b'"event": "swift-core-time"',))) if r.get("event") == "swift-core-time" and r.get("package") == pkg and r.get("runner") == runner), None)
    journal.append("swift-core-time", package=pkg, runner=runner, timing=kind(prev, files), files=files, seconds=round(float(row.get("seconds") or 0), 1), ok=bool(ok))
