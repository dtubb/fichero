"""A guard that could not check prints `not run: ...` and exits 0 (#8707): the rung that ran it is NOT RUN, never a plain green."""
import re
from pathlib import Path

_LINE = re.compile(r"^not run:", re.M)


def fields(results: list[dict]) -> dict:
    """`{"not_run": True, "reason": ...}` naming the guards whose output has a `not run:` line, or {} when none printed one."""
    gone = [Path(r["argv"][0]).stem for r in results if _LINE.search(r.get("stdout_tail") or "")]
    return {"not_run": True, "reason": f"NOT RUN: {', '.join(gone)} printed 'not run:'"} if gone else {}
