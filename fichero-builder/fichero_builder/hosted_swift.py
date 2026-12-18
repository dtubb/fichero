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


def journal_row(res: dict, tid: str, mode: str, local_ok: bool | None = None) -> None:
    """One `hosted-swift` row: the hosted verdict next to the Mac's (`local` True/False/None) and whether they agree."""
    green = {"green": True, "red": False}.get(res["state"])
    journal.append("ci", state="hosted-swift", train=tid, mode=mode, result=res["state"], run=res["run_id"], seconds=res["seconds"], tests=res["tests"],
                   new=res["new"][:20], known=len(res["known"]), local=local_ok, agreed=None if green is None or local_ok is None else green == local_ok,
                   detail=res["detail"][:300])
