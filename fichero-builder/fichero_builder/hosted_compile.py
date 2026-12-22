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


def run_core(root, head: str, cfg, blocker, lane: str, land: str, packages: list[str]) -> dict | None:
    """#8260: with "swift-core" in [check].actions, swift.yml's core mode (`swift test` of each package, cached .build) of `head` on GitHub's xcode-27 runner.
    A green is the rung's row (runner "github"); a red is the rung's red with the run's number. None (one `actions-local` row saying why) on a blocker, a head that is
    not the lane's tip or a run that did not finish: the rung then runs on the Macs, which is where an unanswered run is decided."""
    if "swift-core" not in cfg.actions:
        return None
    if why := blocker():
        journal.append("check", state="actions-local", rung="swift-core", head=head, reason="not pushed: " + why)
        return None
    if not (branch := actions.lane_branch(root, lane, head)):
        journal.append("check", state="actions-local", rung="swift-core", head=head, reason="the head is not the tip of the lane's work ref")
        return None
    names = [p.rpartition("/")[2] for p in packages]
    res = actions.fetch_swift(root, head, branch, land, "core", names, cfg.actions_timeout_s)
    if res["state"] == "none":
        journal.append("check", state="actions-local", rung="swift-core", head=head, reason=res.get("why") or "no GitHub run answered")
        return None
    ok = res["state"] == "green"
    return {"ok": ok, "skipped": False, "runner": "github", "actions_run": res["run"], "results": [], "stderr_tail": "" if ok else f"swift test red in GitHub run {res['run']}",
            "stdout_tail": f"swift test of {', '.join(names)} {'green' if ok else 'RED'} in GitHub run {res['run']}"}


def rung_runner(r: dict) -> str:
    """Where a rung ran, for its row: its own `runner` ("github" for a hosted run), else the first of its results that names one, else this Mac."""
    return r.get("runner") or next((x["runner"] for x in r.get("results") or [] if isinstance(x, dict) and x.get("runner")), "local")
