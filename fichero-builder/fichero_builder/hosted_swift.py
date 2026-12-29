"""local.throughput.hosted-swift-beside-the-macs: a whole Swift check on hosted macOS runners, beside the iMac and the Pro.

`.github/workflows/swift-shards.yml` builds the candidate once and runs the tests as four shards (the last one everything not named
in the others). This module dispatches it on a train candidate, polls the run through `gh` (`ci.Hosted`), reads the `result-*`
artifacts, subtracts the known reds and answers like the swift-tests rung: green, red (new failing cases), or a wait. A run that is
queued, still going at the limit, cancelled or missing a shard's result is a wait (`ok` None): never a red, because the runner's
slot or the network is not the candidate's fault. `[ci].hosted_swift`: "off", "report" (the train journals the result beside the
local one) or "rung" (when no Mac has a Swift slot free, the hosted run is the rung)."""
from __future__ import annotations

import json
import re
import tempfile
import threading
import time
from pathlib import Path
from typing import Callable, Iterable

from fichero_builder import ci, journal

WORKFLOW = "swift-shards.yml"
START_S = 300.0  # the dispatched run must show up within this
POLL_S = 30.0


def run_title(sha: str) -> str:
    return f"swift-shards {sha}"  # the workflow's run-name


def norm(case: str) -> str:
    """A case in one spelling: `Suite/test()`, `Suite.test` and `-[Mod.Suite test]` are all `Suite.test`."""
    c = case.strip().removesuffix("()")
    if m := re.match(r"^-\[(?:\w+\.)?(\w+) (\w+)\]$", c):
        return f"{m.group(1)}.{m.group(2)}"
    parts = [p for p in re.split(r"[/.]", c) if p]
    return ".".join(parts[-2:])


def busy(machines: Iterable, room: Callable[[object, str], bool]) -> bool:
    """Every declared Mac has no free build slot. With no declared machine there is nothing to say busy about: False."""
    return bool(machines) and not any(room(m, "build") for m in machines)


def read_results(dest: str | Path) -> tuple[list[str], int, int]:
    """(failing cases, tests counted, shards with a readable summary) from the downloaded result-N folders."""
    failing, total, shards = [], 0, 0
    for f in sorted(Path(dest).glob("*/summary-*.json")):
        try:
            s = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        if not s.get("result"):
            continue
        shards += 1
        total += int(s.get("totalTestCount") or 0)
        failing += [x.get("testIdentifierString") or x.get("testName") or "" for x in s.get("testFailures", [])]
    return sorted({c for c in failing if c}), total, shards


def judge(failing: list[str], known: Iterable[str], suites: Iterable[str] | None) -> tuple[list[str], list[str], list[str]]:
    """(new, known, outside) failing cases. A case on the known-reds list (any spelling) is not the candidate's. With `suites` (the train's
    `-only-testing` ids, `Target/Suite` or `Target/Suite/test`) a case of a suite outside them is `outside`: the run covers the whole plan but
    the base reds only the suites the base ran, so such a case is not judged. `None` is the whole plan: every case is judged."""
    skip = {norm(k) for k in known}
    picked = None if suites is None else {(i.split("/") + [""])[1] or i for i in suites}
    out = [c for c in failing if picked is not None and norm(c).split(".")[0] not in picked]
    rest = [c for c in failing if c not in out]
    return [c for c in rest if norm(c) not in skip], [c for c in rest if norm(c) in skip], out


def empty(state: str, detail: str) -> dict:
    """A result with no run read: the shape `check` answers."""
    return {"state": state, "run_id": "", "failing": [], "new": [], "known": [], "outside": [], "tests": 0, "seconds": 0.0, "detail": detail}


def check(h: ci.Hosted, sha: str, ref: str, known: Iterable[str] = (), suites: Iterable[str] | None = None, *, dispatch_ref: str, wait_s: float,
          clock: Callable[[], float] = time.time, sleep: Callable[[float], None] = time.sleep) -> dict:
    """Dispatch the workflow on `sha`, wait up to `wait_s`, read the result. {state: green|red|wait|error, run_id, failing, new, known,
    outside, tests, seconds, detail}. `dispatch_ref` is the branch that carries the workflow file; `ref` keys the cache; `suites` is the
    train's selection (see `judge`)."""
    t0 = clock()
    out = empty("wait", "")

    def done(state: str, detail: str) -> dict:
        return {**out, "state": state, "detail": detail, "seconds": round(clock() - t0, 1)}
    try:
        h.dispatch(dispatch_ref, {"sha": sha, "ref": ref}, workflow=WORKFLOW)
        while not out["run_id"]:
            if run := next((r for r in h.runs(WORKFLOW) if r["title"] == run_title(sha)), None):
                out["run_id"] = str(run["id"])
            elif clock() - t0 > min(START_S, wait_s):
                return done("wait", f"the dispatched run of {sha[:9]} did not show up in {min(START_S, wait_s):g} s")
            else:
                sleep(POLL_S)
        while True:
            jobs = h.jobs(out["run_id"])
            if jobs and all(j["status"] == "completed" for j in jobs) and any(j["name"].startswith("shard") for j in jobs):
                break
            if jobs and any(j["status"] == "completed" and j["name"].startswith("build") and j["conclusion"] != "success" for j in jobs):
                return done("error", f"run {out['run_id']}: the build job ended {next(j['conclusion'] for j in jobs if j['name'].startswith('build'))}")
            if clock() - t0 > wait_s:
                return done("wait", f"run {out['run_id']} still {'running' if any(j['status'] == 'in_progress' for j in jobs) else 'queued'} after {wait_s:g} s")
            sleep(POLL_S)
        if any(j["conclusion"] in ci.INFRA for j in jobs):
            return done("error", f"run {out['run_id']}: a job ended {next(j['conclusion'] for j in jobs if j['conclusion'] in ci.INFRA)}")
        with tempfile.TemporaryDirectory(prefix="hosted-swift-") as d:
            if err := h.download(out["run_id"], d):
                return done("error", f"run {out['run_id']}: the result artifacts could not be downloaded: {err}")
            failing, tests, shards = read_results(d)
    except ci.Down as e:
        return done("error", f"GitHub: {e}")
    want = sum(j["name"].startswith("shard") for j in jobs)
    if shards < want:
        return done("error", f"run {out['run_id']}: {shards} of {want} shards left a readable result")
    new, hit, outside = judge(failing, known, suites)
    out.update(failing=failing, new=new, known=hit, outside=outside, tests=tests)
    return done("red" if new else "green", f"run {out['run_id']}: {tests} tests, {len(failing)} failing, {len(hit)} on the known-reds list, "
                f"{len(outside)} outside the selected suites")


def as_rung(res: dict) -> tuple[bool | None, str]:
    """The swift-tests rung's answer: True, False with `Test Case '..' failed` lines, or None (held) for a wait or an error."""
    head = f"swift-tests (hosted): {res['detail']}"
    if res["state"] == "green":
        return True, head
    if res["state"] == "red":
        return False, head + "\n" + "\n".join(f"Test Case '{c}' failed" for c in res["new"])
    return None, f"swift-tests: NOT RUN: {head}"


UNNAMED = "(build or unnamed)"  # via_swift_yml's red that names no case


def unproven(res: dict) -> bool:
    """A hosted run that says nothing of the candidate: a runner-side error, or a red that names no case (a build or runner failure)."""
    return res["state"] == "error" or res["state"] == "red" and (not res["new"] or res["new"] == [UNNAMED])


def when_down(run: Callable[[], dict], tid: str, first: dict | None = None) -> tuple[bool | None, str]:
    """local.train.swift-down-goes-to-github (#8552): every local Swift runner is down, so the hosted run (`run`, or `first`, the one
    already made beside the Mac, which then journals no `report` row) decides the rung. An unproven run is run once more; unproven again,
    or one that only waited, is NOT RUN, never red. One `hosted-swift` row with mode `down` per run it decides on."""
    journal_row(res := first or run(), tid, "down")
    if unproven(res):
        journal_row(res := run(), tid, "down")
    if res["state"] in ("green", "red") and not unproven(res):
        return as_rung(res)
    return None, f"swift-tests: NOT RUN: every local Swift runner is down and the hosted run proved nothing: {res['detail']}"


def deciding() -> bool:
    """ci.hosted-decides-after-agreement: ten `hosted-swift` report rows in a row with both verdicts, all agreeing."""
    return journal.deciding("hosted-swift", "agreed")


def decided(res: dict, tid: str) -> bool:
    """A deciding train's hosted run: green is journaled as the rung's answer (True); anything else is left for the Macs and the report row."""
    if res["state"] != "green":
        return False
    journal_row(res, tid, "decide")
    return True


def journal_row(res: dict, tid: str, mode: str, local_ok: bool | None = None) -> None:
    """One `hosted-swift` row: the hosted verdict next to the Mac's (`local` True/False/None) and whether they agree. A disagreement
    of swift.yml's run (local.train.swift-rung-also-on-github) is also an alert: the two ran the same suites on the same candidate."""
    green = {"green": True, "red": False}.get(res["state"])
    agreed = None if green is None or local_ok is None else green == local_ok
    was = agreed is False and deciding()
    journal.append("ci", state="hosted-swift", train=tid, mode=mode, result=res["state"], run=res["run_id"], seconds=res["seconds"], tests=res["tests"],
                   new=res["new"][:20], known=len(res["known"]), local=local_ok, agreed=agreed, detail=res["detail"][:300],
                   **({"workflow": res["workflow"], "selection": res.get("selection")} if res.get("workflow") else {}))
    if agreed is False and (res.get("workflow") or was):
        from fichero_builder import queue
        queue.alert(tid, "hosted-swift", f"{'the hosted verdict stopped deciding: ' if was else ''}the train's Swift rung was {'green' if local_ok else 'red'} on the Mac and {res['state']} on GitHub "
                    f"({res.get('workflow', 'hosted')} run {res['run_id']}) for the same suites: {res['detail'][:200]}", str(journal.STATE / "journal.jsonl"), ["dismiss"])


YML = "swift.yml"
YML_ID = re.compile(r"^FicheroTests(/[A-Za-z_][A-Za-z0-9_]*){0,2}(\(\))?$")  # what swift.yml accepts as a test id
_IDENT = re.compile(r"[A-Za-z_]\w*")
_YML_BUSY = threading.Lock()  # one train's swift.yml run at a time: the integration push keeps 1 running + 1 pending of the 5 macOS jobs


def place_ids(tree, sel, cfg) -> tuple[list[str], list[str]]:
    """#8638 local.train.swift-ids-mapped-for-github: (swift.yml ids, refused ids) for the selection `sel`, read from the candidate's `tree`.
    An id already spelled `FicheroTests/...` is kept. A bare `Suite.test()`, `Suite/test` or `Suite` goes to the built test target
    (`[check].swift_test_target`) when a suite `check_tool._suites` finds under `[check].swift_test_dir` has that name and, when a test is
    named, a `func` of that name is declared there. Any other target (FicheroCoreTests, a UI target) or an undeclared case is refused."""
    from fichero_builder import check_tool
    suites: set[str] = set()
    funcs: set[str] = set()
    if any(not YML_ID.match(c.strip()) for c in sel):
        for f in Path(tree, cfg.swift_test_dir).rglob("*.swift"):
            text = f.read_text(errors="replace")
            suites.update(check_tool._suites(text))
            funcs.update(re.findall(r"\bfunc\s+(\w+)", text))
    ids, bad = set(), []
    for case in sel:
        c = case.strip()
        parts = [p for p in re.split(r"[/.]", c.removesuffix("()")) if p]
        if YML_ID.match(c):
            ids.add(c)
        elif 1 <= len(parts) <= 2 and all(_IDENT.fullmatch(p) for p in parts) and parts[0] in suites and (len(parts) == 1 or parts[1] in funcs):
            ids.add("/".join([cfg.swift_test_target, *parts]))
        else:
            bad.append(case)
    return sorted(ids), sorted(bad)


def via_swift_yml(repo, pinned, tid: str, base: str, cand: str, land: str, sel, known: Iterable[str], cfg, h=None, wait_s: float = 90 * 60) -> dict:
    """local.train.swift-rung-also-on-github (#8091), report-only: the train's swift-tests selection `sel` (None: the whole plan, as the
    Mac then runs) of `cand` on swift.yml (one xcode-27 job, integration's warm DerivedData), dispatched from `land`. Like with like: the
    same `-only-testing` ids as the Mac, never the whole plan when the Mac ran a selection. The candidate holds commits no one pushed, so
    it goes to GitHub only after the public-boundary check and a clean gitleaks scan of base..cand (fail closed). The same shape as
    `check`, plus `workflow` and `selection`."""
    from fichero_builder import actions, check_tool, push_gate
    t0 = time.time()
    ids = sorted(sel or ())
    base_out = {**empty("wait", ""), "workflow": YML, "selection": ids or "whole"}

    def done(state: str, detail: str, **kw) -> dict:
        return {**base_out, **kw, "state": state, "detail": detail, "seconds": round(time.time() - t0, 1)}
    if not _YML_BUSY.acquire(blocking=False):
        return done("wait", f"not run: another train's {YML} run is in flight (one at a time)")
    try:
        tree = check_tool._scratch_tree(repo, cand, pinned, cfg, overlay=False)
        try:
            ids, bad = place_ids(tree, ids, cfg)  # the candidate's own tree: a suite the batch adds counts (#8638)
            base_out["selection"] = ids or "whole"
            if bad:  # named at once, before the scan and any push
                return done("wait", f"not run: no test target {YML} builds declares {bad[:3]}: {YML} takes FicheroTests ids only")
            scan = push_gate.gitleaks_scan(tree, base, cand, cfg)
            blocked = check_tool.push_blocker(tree, pinned, base, cand, scan)
        finally:
            check_tool.drop_tree(repo, tree)
        if blocked or scan.get("skipped") or scan.get("not_run") or scan.get("gitleaks_clean") is not True:
            return done("wait", "not pushed: " + (blocked or "no clean gitleaks scan of the candidate: " + (scan.get("stdout_tail") or ""))[:200])
        got = actions.fetch_swift(repo, cand, f"train-{tid}", land, "tests", ids, wait_s, h=h)
        if got["state"] not in ("green", "red"):
            return done("wait", got.get("why", "") or "no result")
        run = str(got["run"])
        if got["state"] == "green":
            return done("green", f"{YML} run {run}: green", run_id=run)
        h = h or ci.Hosted(ci.Cfg(), str(repo))
        log = "\n".join(h.failed_log(run, j["id"]) for j in h.jobs(run) if j.get("conclusion") == "failure")
        failing = check_tool.failing_cases(log)
        if not failing:  # a red with no case named: the build broke, or the log was not had; the candidate's own red either way
            return done("red", f"{YML} run {run}: red with no failing case named (a build error?)", run_id=run, new=[UNNAMED])
        new, hit, outside = judge(failing, known, ids or None)
        return done("red" if new else "green", f"{YML} run {run}: {len(failing)} failing, {len(hit)} on the known-reds list", run_id=run,
                    failing=failing, new=new, known=hit, outside=outside)
    finally:
        _YML_BUSY.release()
