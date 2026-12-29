"""A guard that could not check prints `not run: ...` and exits 0 (#8707): the rung that ran it is NOT RUN, never a plain green."""
import re

_LINE = re.compile(r"^not run:", re.M)


def fields(results: list[dict]) -> dict:
    """Extra keys for a rung result: the guards whose output has a `not run:` line are named in `reason`. `not_run` is set only when
    every guard is ok: a red guard beside them keeps the rung red (the train reads not_run without ok as infra, never as a red)."""
    gone = [r["name"] for r in results if _LINE.search(r.get("stdout_tail") or "")]
    if not gone:
        return {}
    if all(r["ok"] for r in results):
        return {"not_run": True, "reason": f"NOT RUN: {', '.join(gone)} printed 'not run:'"}
    return {"reason": f"{', '.join(gone)} printed 'not run:' (checked nothing); another guard is red"}
