"""GitHub Actions as a source for the `unit` rung (spec github-ci.md: ci.builder-reads-actions, ci.actions-or-local).

`fetch` pushes the batch head to the lane's branch on origin through `ci.Hosted`, waits with `ci.wait` for the thirty-six `engine (N/36)`
check runs of exactly that sha and returns what the `Unit tests` step of every one of those jobs concluded. It runs in the loop, with
the loop's credentials, never in a worker. Anything that is not thirty-six finished jobs of that sha (none in time, no `gh`, a bad reply, a
failed push) is `state = "none"` with the reason, and the caller runs the rung on the Macs.

`fetch_guards` does the same for the `guards` rung (local.speed.guards-may-come-from-actions): it dispatches guards.yml from GUARDS_REF
(the pinned land-branch commit, a ref no other workflow runs on) with the head, the pinned sha and the guard names, and reads the run whose name carries `guards_key`."""
import hashlib
import json
import re
import subprocess
import time

from fichero_builder import ci

POLL_S = 20.0
SHARDS = 36  # the matrix of tests.yml's engine job; fewer finished jobs is no usable run
NAMES = tuple(f"engine ({n}/{SHARDS})" for n in range(1, SHARDS + 1))  # the check-run names tests.yml gives its unit-tier jobs
GUARDS_WORKFLOW = "guards.yml"
GUARDS_REF = "builder/guards"  # guards.yml is dispatched here, never on the land branch: the batch's code runs in that job and could
# write Actions caches in its ref's scope, which tests.yml restores on the land branch; no workflow runs on this ref (a test checks)
HEAD_PREFIX = "builder/"  # #8091: guards.yml and python-check.yml read the head from builder/lane-<lane>, a ref no push trigger names: a push
# to lane-<lane> starts tests.yml's whole Python suite (37 jobs), which a check that only wants its guards must never start
STEP = "Unit tests"  # guards never come from here: the `Spec guards` step runs only check_spec_*.py and the head's own workflow


def lane_branch(root, lane: str, head: str) -> str:
    """`lane-<lane>` when `head` is the tip of `work-<lane>` in `root` (do_fetch's ref of that lane's worktree), else ''. The target comes
    from the lane the loop is checking, never from the HEAD of `root`: one engine repo judges every lane, and its HEAD may sit on another's."""
    branch = f"lane-{lane}"
    if not lane or lane.startswith("-") or subprocess.run(["git", "check-ref-format", "--branch", branch], capture_output=True).returncode:
        return ""
    r = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "-q", f"refs/heads/work-{lane}^{{commit}}"], capture_output=True, text=True)
    return branch if r.stdout.strip() == head else ""


def fetch(root, head: str, branch: str, timeout_s: float) -> dict:
    """{"state": "green"|"red"|"none", "run": id, "ok", "conclusion", "lines": failing lines, "why": reason when none}."""
    h = ci.Hosted(ci.Cfg(wait_min=timeout_s / 60, start_min=timeout_s / 60), str(root))
    try:
        if not branch:
            raise RuntimeError("no lane branch to push: the head is not the tip of the checked lane's work-<lane> ref")
        if err := h.push(head, branch):
            raise RuntimeError(f"push to origin {branch} failed: {err}")
        got, end = ci.wait(h, head, NAMES, h.cfg, clock=time.monotonic, poll_s=POLL_S)
        if end:
            return {"state": "none", "why": f"{len(got)} of {SHARDS} engine jobs of {head[:9]} finished within {timeout_s:g} s ({end})"}
        run_ids = {c["run_id"] for c in got.values()}
        if len(run_ids) != 1 or "" in run_ids:
            raise RuntimeError(f"the engine jobs of {head[:9]} are not one Actions run: {sorted(run_ids)}")
        run = run_ids.pop()
        jobs = {j["name"]: j for j in h.jobs(run) if j["name"] in NAMES}
        if missing := [n for n in NAMES if n not in jobs]:
            raise RuntimeError(f"run {run} lacks the jobs {missing}")
        concl = {}
        for n, j in jobs.items():
            step = [s["conclusion"] for s in j["steps"] if s["name"] == STEP]
            if not step:
                raise RuntimeError(f"run {run}: job {n!r} has no step {STEP!r}")
            concl[n] = step[0]
        red = [jobs[n] for n, c in concl.items() if c != "success"]
        bad = sorted({concl[j["name"]] or "none" for j in red})
        lines = "\n".join("\n".join(h.failed_log(run, j["id"]).splitlines()[-60:]) for j in red)
        return {"state": "red" if red else "green", "run": run, "ok": not red, "conclusion": ", ".join(bad) or "success", "lines": lines}
    except (RuntimeError, ci.Down, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        return {"state": "none", "why": f"Actions not usable: {e}"}


def guards_key(head: str, pinned: str, names) -> str:
    """The run's name tail: the same head, pinned sha and set of guards give the same key, in any order."""
    return hashlib.sha1("\n".join([head, pinned, *sorted(names)]).encode(), usedforsecurity=False).hexdigest()[:16]


def _push_and_dispatch(h, head: str, branch: str, pinned: str, workflow: str, inputs: dict) -> None:
    """Push the head to HEAD_PREFIX + the lane's `branch` (no workflow runs on it) and `pinned` to GUARDS_REF, then dispatch `workflow`
    from GUARDS_REF; RuntimeError when it cannot."""
    if not branch:
        raise RuntimeError("no lane branch to push: the head is not the tip of the checked lane's work-<lane> ref")
    if err := h.push(head, HEAD_PREFIX + branch):
        raise RuntimeError(f"push to origin {HEAD_PREFIX + branch} failed: {err}")
    if err := h.push(pinned, GUARDS_REF):
        raise RuntimeError(f"push to origin {GUARDS_REF} failed: {err}")
    h.dispatch(GUARDS_REF, inputs, workflow=workflow)


def fetch_guards(root, head: str, branch: str, pinned: str, names, timeout_s: float, h=None, judge: str = "") -> dict:
    """{"state": "green"|"red"|"none", "run": id, "why": reason when none} of the guards.yml run of `head` judged by `pinned`. The head
    is pushed to `branch` (the lane's) so the run can check it out; `pinned` (the land branch's commit) is pushed to GUARDS_REF and the
    workflow is dispatched from there, never from the batch's copy or the land branch. A run that does not finish within `timeout_s`, or ends other than success or failure (cancelled, timed out), is none.
    `judge`: the sha whose check paths are laid over the head (`pinned` when empty, as the land gate needs); a try passes its head, so
    the branch's own guard scripts run (local.try.guards-from-branch), while guards.yml itself is still the pinned copy's."""
    h = h or ci.Hosted(ci.Cfg(wait_min=timeout_s / 60, start_min=timeout_s / 60), str(root))
    names = sorted(names)
    judge = judge or pinned
    key = guards_key(head, judge, names)
    try:
        _push_and_dispatch(h, head, branch, pinned, GUARDS_WORKFLOW, {"head": head, "pinned": judge, "guards": " ".join(names), "key": key})
        t0 = time.monotonic()
        while True:
            run = next((r for r in h.runs(GUARDS_WORKFLOW) if r["title"] == f"guards {key}"), None)
            if run and run["status"] == "completed":
                if run["conclusion"] in ("success", "failure"):
                    return {"state": "green" if run["conclusion"] == "success" else "red", "run": run["id"]}
                return {"state": "none", "run": run["id"], "why": f"{GUARDS_WORKFLOW} run {run['id']} ended {run['conclusion'] or 'with no conclusion'}"}
            if time.monotonic() - t0 > timeout_s:
                return {"state": "none", "why": f"no finished {GUARDS_WORKFLOW} run 'guards {key}' within {timeout_s:g} s"}
            time.sleep(POLL_S)
    except (RuntimeError, ci.Down, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        return {"state": "none", "why": f"Actions not usable: {e}"}


PYTHON_WORKFLOW = "python-check.yml"


def fetch_python(root, head: str, branch: str, pinned: str, base: str, paths, owed, start_min: float, wait_min: float, h=None,
                 clock=time.monotonic, sleep=time.sleep, poll_s: float = POLL_S, shards: int = 0) -> dict:
    """local.throughput.python-rungs-on-hosted-linux: the Python test rungs of a check in python-check.yml, dispatched from GUARDS_REF
    (the pinned commit) with the head, its base, the `paths` to run green on the head and the `owed` files that must be red on the base.
    {"state": "green"|"red"|"wait"|"none", "run", "why"}. "none": no run row within `start_min` minutes, or an infrastructure end (cancelled, timed out, a
    set-up step): the caller runs the rung on the Macs. "wait": a run that did not finish within `wait_min`: never a red; the caller runs
    on the Macs too. A hosted red is not taken by the caller: the Mac judges it."""
    h = h or ci.Hosted(ci.Cfg(wait_min=wait_min, start_min=start_min), str(root))
    paths, owed = sorted(paths), sorted(owed)
    key = guards_key(head, pinned, [base, *paths, "owed", *owed])
    try:
        _push_and_dispatch(h, head, branch, pinned, PYTHON_WORKFLOW, {"sha": head, "base": base, "paths": " ".join(paths), "owed": " ".join(owed), **({"shards": str(shards)} if shards else {}), "key": key})
        t0 = clock()
        while True:
            run = next((r for r in h.runs(PYTHON_WORKFLOW) if r["title"] == f"python {key}"), None)
            if run and run["status"] == "completed":
                break
            if not run and clock() - t0 >= start_min * 60:
                return {"state": "none", "why": f"no {PYTHON_WORKFLOW} run 'python {key}' started within {start_min:g} min"}
            if clock() - t0 >= wait_min * 60:
                return {"state": "wait", "run": run["id"] if run else "", "why": f"{PYTHON_WORKFLOW} run 'python {key}' did not finish within {wait_min:g} min"}
            sleep(poll_s)
        if run["conclusion"] == "success":
            if shards:  # ci.python-sharded-on-linux: green only when every planned head shard reports success
                from fichero_builder import hosted_whole
                jobs = h.jobs(run["id"])
                of = max((int(m.group(1)) for j in jobs if (m := re.fullmatch(r"python \(head \d+/(\d+)\)", j["name"]))), default=0)
                if not 1 <= of <= shards or hosted_whole.shard_verdict(of, jobs) != "green":  # no head shard reported, or more than were asked for
                    return {"state": "none", "run": run["id"], "why": f"{PYTHON_WORKFLOW} run {run['id']}: a head shard did not report success"}
            return {"state": "green", "run": run["id"]}
        if run["conclusion"] != "failure":
            return {"state": "none", "run": run["id"], "why": f"{PYTHON_WORKFLOW} run {run['id']} ended {run['conclusion'] or 'with no conclusion'}"}
        return {"state": "red", "run": run["id"], "why": f"{PYTHON_WORKFLOW} run {run['id']} ended failure"}
    except (RuntimeError, ci.Down, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        return {"state": "none", "why": f"Actions not usable: {e}"}


SWIFT_WORKFLOW = "swift.yml"


def failed_before_build(jobs: list[dict]) -> str:
    """#8309: the name of the step that failed before any Build step of a failed job (a cache or setup fault: no compiler ran), else "".
    A failure at or after the first step whose name starts with "Build" is the code's."""
    for j in jobs:
        if j.get("conclusion") != "failure":
            continue
        steps = j.get("steps", [])
        for st in steps:
            if st["name"].startswith("Build"):
                break
            if st.get("conclusion") == "failure":
                return st["name"]
        # #8489: a failed job whose Build step never started and whose steps show no failure (a skipped Build after a cache step that
        # was continue-on-error) compiled nothing: set-up, not the branch's red. An empty step list is a job no runner took: _infra_note's, no rerun
        built = any(st["name"].startswith("Build") and st.get("conclusion") not in ("skipped", None) for st in steps)
        if steps and not built and not any(st.get("conclusion") == "failure" for st in steps):
            return "set-up (Build never started)"
    return ""


INFRA_TEXTS = ("not acquired by runner", "no space left on device", "operation was canceled", "runner has received a shutdown signal")


def infra_text(text: str) -> bool:
    """#8422: GitHub's own words for a run that never compiled: the runner not acquired, its disk full, the job cancelled or the runner shut down."""
    return any(t in text.lower() for t in INFRA_TEXTS)


def _infra_note(h, jobs: list[dict]) -> str:
    """The first failed job's annotation that is GitHub's infra, else ""."""
    try:
        for j in jobs:
            if j.get("conclusion") == "failure":
                for m in h.annotations(j["id"]):
                    if infra_text(m):
                        return m[:120]
    except ci.Down:  # the annotations could not be read: the red stays a red
        pass
    return ""


def fetch_swift(root, head: str, branch: str, land: str, mode: str, only, timeout_s: float, h=None, clock=time.monotonic, sleep=time.sleep) -> dict:
    """#8091 hosted.swift-try: swift.yml's `mode` (compile | tests | ios-sim) of `head` on GitHub's free xcode-27 runner. The head is pushed
    to HEAD_PREFIX + `branch` so the run can check it out; the workflow is dispatched from the land branch `land` (its own swift.yml, and
    the DerivedData cache integration's pushes keep warm: a cache is read only from the run's own ref and the default branch).
    {"state": "green"|"red"|"none", "run", "why"}; none: no finished run within `timeout_s`, or an end other than success or failure."""
    h = h or ci.Hosted(ci.Cfg(wait_min=timeout_s / 60, start_min=timeout_s / 60), str(root))
    only = sorted(only)
    key = guards_key(head, land, [mode, *only])
    rerun = False  # #8309: a failure before Build is infra; the run is rerun once, a second one is not a red either
    try:
        if err := h.push(head, HEAD_PREFIX + branch):
            raise RuntimeError(f"push to origin {HEAD_PREFIX + branch} failed: {err}")
        h.dispatch(land, {"head": head, "mode": mode, "only": " ".join(only), "key": key}, workflow=SWIFT_WORKFLOW)
        t0 = clock()
        while True:
            run = next((r for r in h.runs(SWIFT_WORKFLOW) if r["title"] == f"swift {key}"), None)
            if run and run["status"] == "completed":
                jobs = h.jobs(run["id"]) if run["conclusion"] == "failure" else []
                if jobs and (step := failed_before_build(jobs)):
                    if rerun:
                        return {"state": "none", "run": run["id"], "infra": True, "why": f"infra: {SWIFT_WORKFLOW} run {run['id']} failed again in '{step}' before Build"}
                    rerun = True
                    h.rerun_failed(run["id"])
                    sleep(POLL_S)
                    continue
                if run["conclusion"] == "failure" and (note := _infra_note(h, jobs)):  # #8422: no compiler ran: the builder's runners take it, no rerun
                    return {"state": "none", "run": run["id"], "infra": True, "why": f"infra: {SWIFT_WORKFLOW} run {run['id']}: {note}"}
                if run["conclusion"] == "cancelled":
                    return {"state": "none", "run": run["id"], "infra": True, "why": f"infra: {SWIFT_WORKFLOW} run {run['id']} was cancelled"}
                if run["conclusion"] in ("success", "failure"):
                    return {"state": "green" if run["conclusion"] == "success" else "red", "run": run["id"]}
                return {"state": "none", "why": f"{SWIFT_WORKFLOW} run {run['id']} ended {run['conclusion'] or 'with no conclusion'}"}
            if clock() - t0 > timeout_s:
                return {"state": "none", "why": f"no finished {SWIFT_WORKFLOW} run 'swift {key}' within {timeout_s:g} s"}
            sleep(POLL_S)
    except (RuntimeError, ci.Down, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        return {"state": "none", "why": f"Actions not usable: {e}"}
