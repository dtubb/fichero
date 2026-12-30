"""local.throughput.hosted-train-track (#7762): a second train whose rungs run on GitHub's hosted runners.

`run` builds a candidate (the waiting steps merged onto the local train's candidate, so the two never conflict on merge order), pushes
it to the builder-owned ref `builder/train-hosted-<id>`, dispatches tests.yml on it (the Python tiers on Linux; train-gate is green
when every tier was green or skipped) and judges the run with `ci.judge`, whose known-red subtraction counts a red only for cases
green on the base. Green is the result the local second train gives, so it lands only after the train ahead of it lands (the queue's
`base` rule). A run that never starts, hits the API cap, cannot be dispatched or times out is `infra`/`timeout`: no verdict about the
steps, they go back to the local queue. `report` runs the same candidate as the local train's and journals, per rung, whether the
two agree, without landing anything."""
from __future__ import annotations

import time
from typing import Callable

from fichero_builder import ci, journal, train

FIRST_THREADS: dict = {}  # first train id -> its thread: a wait on a first train binds to that train, not to whichever runs now


def await_first(tid: str, abandoned: set) -> None:
    """Block until the first train `tid` has ended (or been abandoned); a later first train does not extend the wait."""
    while (th := FIRST_THREADS.get(tid)) is not None and th.is_alive() and tid not in abandoned:
        th.join(5)


def base_landed(tid: str, abandoned: set, done: dict) -> bool:
    """Wait for the first train `tid`, then say whether it has a result and landed every step it held."""
    await_first(tid, abandoned)
    return (u := done.get(tid)) is not None and not u.back and not u.again and u.result == "green"


PREFIX = "builder/train-hosted-"
# the hosted check names that stand for a local rung (a rung with no entry is not run on the hosted side)
HOSTED_OF = {"unit": ("engine (", "Engine contract tier", "Builder's own suite"), "whole-tests": ("engine (", "Engine contract tier", "Builder's own suite"),
             "build": (ci.SWIFT_JOB,), "swift-tests": (ci.SWIFT_JOB,)}


def branch_of(tid: str) -> str:
    return PREFIX + tid


def _push_and_dispatch(h: ci.Hosted, cand: str, tid: str, cfg: ci.Cfg) -> str:
    """"" once the candidate is on its ref and the workflow dispatched there; else why not."""
    if why := ci.at_cap(cfg):
        return why
    if err := h.push(cand, branch_of(tid)):
        return f"{branch_of(tid)} was not pushed: {err}"
    try:
        h.dispatch(branch_of(tid), {"head": cand, "key": tid})
    except ci.Down as e:
        return f"the workflow was not started: {e}"
    return ""


def _drop(h: ci.Hosted, tid: str) -> None:
    for b in (branch_of(tid), branch_of(tid) + "-base"):
        h.delete(b)


def run(spec: list[dict], tid: str, base: str, merge: Callable, h: ci.Hosted, cfg: ci.Cfg, alert: Callable[[str], None],
        search: Callable[[train.Result, list], train.Result] | None = None, clock=time.time, sleep=time.sleep) -> train.Result:
    """The hosted train over `spec` ([{key, head}] in queue order) on `base` (the local train's candidate). `merge(heads) -> (candidate,
    {head: conflict text})`. `search(res, cases)` is the local train's step search for a red; without one every step waits again."""
    res = train.Result(id=tid, steps=[s["key"] for s in spec])
    cand, conflicts = merge([s["head"] for s in spec])
    for s in spec:
        if s["head"] in conflicts:
            res.back[s["key"]] = {"kind": "conflict", "why": f"the step does not merge with the other steps of train {tid}", "findings": conflicts[s["head"]]}
    keep = [s["key"] for s in spec if s["head"] not in conflicts]
    if not keep:
        res.result = "conflict"
        return res
    res.candidate = cand

    def no_verdict(result: str, why: str) -> train.Result:
        res.result, res.why, res.again = result, why, list(keep)
        res.bisect.append(why)
        journal.append("ci", state="hosted-track-" + result, train=tid, sha=cand, detail=why)
        return res
    try:
        if why := _push_and_dispatch(h, cand, tid, cfg):
            return no_verdict("infra", why + ": its steps go back to the local queue")
        v = ci.judge(h, cand, base, cfg, alert, push_base=lambda: h.push(base, branch_of(tid) + "-base"), clock=clock, sleep=sleep)
        res.ci = {"mode": "hosted-track", "checks": v.checks, "minutes": v.minutes, "fallback": v.fallback, "flaky": v.flaky, "cases": v.cases}
        if v.fallback:
            return no_verdict("infra", f"{v.fallback}: its steps go back to the local queue")
        if v.timeout:
            return no_verdict("timeout", f"no required check completed within [ci].wait_min = {cfg.wait_min:g} min: its steps go back to the local queue")
        res.rungs = [{"name": c["name"], "ok": c["conclusion"] == "success", "seconds": round(c["minutes"] * 60), "phase": "train", "on": cand} for c in v.checks]
        if v.ok:
            res.landed, res.result = list(keep), "green" if not conflicts else "conflict"
            return res
        if search is not None:
            res.again, res.result = list(keep), "red"
            return search(res, v.cases)
        res.again, res.result = list(keep), "red"
        res.bisect.append("hosted CI is red on cases green on the base: " + ", ".join(v.cases)[:300])
        return res
    finally:
        _drop(h, tid)


def _hosted_verdict(checks: list[dict], rung: str) -> str:
    names = HOSTED_OF.get(rung)
    mine = [c for c in checks if names and c["name"].startswith(names)]
    if not mine or any(c["status"] != "completed" for c in mine):
        return "not-run"
    return "red" if any(c["conclusion"] == "failure" for c in mine) else "green" if all(c["conclusion"] in ("success", "skipped") for c in mine) else "not-run"


def report(tid: str, cand: str, base: str, h: ci.Hosted, cfg: ci.Cfg, alert: Callable[[str], None], local: Callable[[], train.Result | None],
           clock=time.time, sleep=time.sleep) -> dict:
    """[train].hosted_track = "report": the local train's own candidate on the hosted track; once both have a verdict one `ci` row
    `hosted-track-report` says, rung by rung, whether they agree. Nothing lands from it. Returns the row."""
    row: dict = {"train": tid, "sha": cand}
    checks: list = []
    try:
        if why := _push_and_dispatch(h, cand, tid, cfg):
            row["hosted"] = "not-run"
            row["why"] = why
        else:
            v = ci.judge(h, cand, base, cfg, alert, push_base=lambda: h.push(base, branch_of(tid) + "-base"), clock=clock, sleep=sleep)
            row.update(hosted="not-run" if v.fallback or v.timeout else "green" if v.ok else "red", why=v.fallback or ("timeout" if v.timeout else ""), minutes=v.minutes)
            if row["hosted"] != "not-run":
                try:
                    checks = h.checks(cand)
                except ci.Down:
                    pass
    finally:
        _drop(h, tid)
    res = local()
    row["local"] = res.result if res else "none"
    row["agree"] = None if row["hosted"] == "not-run" or res is None or res.result not in ("green", "red", "conflict") else (row["hosted"] == "green") == (res.result in ("green", "conflict"))
    rungs = []
    for r in (res.rungs if res else []):
        got = _hosted_verdict(checks, r["name"])
        loc = "green" if r.get("ok") else "red" if r.get("ok") is False else "not-run"
        rungs.append({"name": r["name"], "local": loc, "hosted": got, "agree": None if "not-run" in (got, loc) else got == loc})
    journal.append("ci", state="hosted-track-report", **{**row, "rungs": rungs})
    return {**row, "rungs": rungs}
