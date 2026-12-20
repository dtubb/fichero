"""#8257 compile-on-github: the per-step compile rung's hosted path, and the runner a rung row names."""
from __future__ import annotations

from fichero_builder import actions, journal


def run(root, head: str, cfg, blocker, lane: str, land: str) -> dict | None:
    """With "compile" in [check].actions, swift.yml's compile mode of `head` on GitHub's free xcode-27 runners. `blocker()` is push_blocker's
    answer: the head is pushed only when it is empty. {"ok": True, "runner": "github", ...} on a hosted green; None (one `actions-local` row
    saying why) on a blocker, a head that is not the lane's tip, a red or no run in actions_timeout_s: the rung then builds on the Macs, where a red counts."""
    if "compile" not in cfg.actions:
        return None
    if why := blocker():
        journal.append("check", state="actions-local", rung="compile", head=head, reason="not pushed: " + why)
        return None
    if not (branch := actions.lane_branch(root, lane, head)):
        journal.append("check", state="actions-local", rung="compile", head=head, reason="the head is not the tip of the lane's work ref")
        return None
    res = actions.fetch_swift(root, head, branch, land, "compile", [], cfg.actions_timeout_s)
    if res["state"] != "green":
        journal.append("check", state="actions-local", rung="compile", head=head, reason=res.get("why") or f"GitHub run {res.get('run')} red: the compile runs on the Mac, where a red counts")
        return None
    return {"ok": True, "skipped": False, "runner": "github", "actions_run": res["run"], "results": [], "stdout_tail": f"compiled in GitHub run {res['run']}"}


def rung_runner(r: dict) -> str:
    """Where a rung ran, for its row: its own `runner` ("github" for a hosted run), else the first of its results that names one, else this Mac."""
    return r.get("runner") or next((x["runner"] for x in r.get("results") or [] if isinstance(x, dict) and x.get("runner")), "local")
