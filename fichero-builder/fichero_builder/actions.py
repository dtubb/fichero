"""GitHub Actions as a source for the `unit` rung (spec github-ci.md: ci.builder-reads-actions, ci.actions-or-local).

`fetch` pushes the batch head to the lane's branch on origin through `ci.Hosted`, waits with `ci.wait` for the eighteen `engine (N/18)`
check runs of exactly that sha and returns what the `Unit tests` step of every one of those jobs concluded. It runs in the loop, with
the loop's credentials, never in a worker. Anything that is not eighteen finished jobs of that sha (none in time, no `gh`, a bad reply, a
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
SHARDS = 18  # the matrix of tests.yml's engine job; fewer finished jobs is no usable run
NAMES = tuple(f"engine ({n}/{SHARDS})" for n in range(1, SHARDS + 1))  # the check-run names tests.yml gives its unit-tier jobs
GUARDS_WORKFLOW = "guards.yml"
GUARDS_REF = "builder/guards"  # guards.yml is dispatched here, never on the land branch: the batch's code runs in that job and could
# write Actions caches in its ref's scope, which tests.yml restores on the land branch; no workflow runs on this ref (a test checks)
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


def fetch_guards(root, head: str, branch: str, pinned: str, names, timeout_s: float, h=None) -> dict:
    """{"state": "green"|"red"|"none", "run": id, "why": reason when none} of the guards.yml run of `head` judged by `pinned`. The head
    is pushed to `branch` (the lane's) so the run can check it out; `pinned` (the land branch's commit) is pushed to GUARDS_REF and the
    workflow is dispatched from there, never from the batch's copy or the land branch. A run that does not finish within `timeout_s`, or ends other than success or failure (cancelled, timed out), is none."""
    h = h or ci.Hosted(ci.Cfg(wait_min=timeout_s / 60, start_min=timeout_s / 60), str(root))
    names = sorted(names)
    key = guards_key(head, pinned, names)
    try:
        if not branch:
            raise RuntimeError("no lane branch to push: the head is not the tip of the checked lane's work-<lane> ref")
        if err := h.push(head, branch):
            raise RuntimeError(f"push to origin {branch} failed: {err}")
        if err := h.push(pinned, GUARDS_REF):
            raise RuntimeError(f"push to origin {GUARDS_REF} failed: {err}")
        h.dispatch(GUARDS_REF, {"head": head, "pinned": pinned, "guards": " ".join(names), "key": key}, workflow=GUARDS_WORKFLOW)
        t0 = time.monotonic()
        while True:
            run = next((r for r in h.runs(GUARDS_WORKFLOW) if r["title"] == f"guards {key}"), None)
            if run and run["status"] == "completed":
                if run["conclusion"] in ("success", "failure"):
                    return {"state": "green" if run["conclusion"] == "success" else "red", "run": run["id"]}
                return {"state": "none", "why": f"{GUARDS_WORKFLOW} run {run['id']} ended {run['conclusion'] or 'with no conclusion'}"}
            if time.monotonic() - t0 > timeout_s:
                return {"state": "none", "why": f"no finished {GUARDS_WORKFLOW} run 'guards {key}' within {timeout_s:g} s"}
            time.sleep(POLL_S)
    except (RuntimeError, ci.Down, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        return {"state": "none", "why": f"Actions not usable: {e}"}


PYTHON_WORKFLOW = "python-check.yml"
PYTHON_JOBS = ("python (base)", "python (head)")  # the job names python-check.yml gives its matrix legs
OWED_GREEN = re.compile(r"^OWED-GREEN (\S+)\s*$", re.M)


def fetch_python(root, head: str, branch: str, pinned: str, base: str, paths, owed, start_min: float, wait_min: float, h=None,
                 clock=time.monotonic, sleep=time.sleep, poll_s: float = POLL_S) -> dict:
    """local.throughput.python-rungs-on-hosted-linux: the Python test rungs of a check in python-check.yml, dispatched from GUARDS_REF
    (the pinned commit) with the head, its base, the `paths` to run green on the head and the `owed` files that must be red on the base.
    {"state": "green"|"red"|"wait"|"none", "run", "cases": failing cases of the head job, "owed_green": owed files that passed on the base,
    "lines": the red's log tail, "why"}. "none": no run row within `start_min` minutes, or an infrastructure end (cancelled, timed out, a
    set-up step): the caller runs the rung on the Macs. "wait": a run that did not finish within `wait_min`: never a red; the caller runs
    on the Macs too. A hosted red needs no re-run here: the caller subtracts known reds (ci.without_known)."""
    h = h or ci.Hosted(ci.Cfg(wait_min=wait_min, start_min=start_min), str(root))
    paths, owed = sorted(paths), sorted(owed)
    key = guards_key(head, pinned, [base, *paths, "owed", *owed])
    try:
        if not branch:
            raise RuntimeError("no lane branch to push: the head is not the tip of the checked lane's work-<lane> ref")
        if err := h.push(head, branch):
            raise RuntimeError(f"push to origin {branch} failed: {err}")
        if err := h.push(pinned, GUARDS_REF):
            raise RuntimeError(f"push to origin {GUARDS_REF} failed: {err}")
        h.dispatch(GUARDS_REF, {"sha": head, "base": base, "paths": " ".join(paths), "owed": " ".join(owed), "key": key}, workflow=PYTHON_WORKFLOW)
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
            return {"state": "green", "run": run["id"], "cases": [], "owed_green": []}
        if run["conclusion"] != "failure":
            return {"state": "none", "run": run["id"], "why": f"{PYTHON_WORKFLOW} run {run['id']} ended {run['conclusion'] or 'with no conclusion'}"}
        jobs = {j["name"]: j for j in h.jobs(run["id"])}
        failed = [j for n, j in jobs.items() if n in PYTHON_JOBS and j["conclusion"] not in ("success", "skipped")]
        if not failed or any(j["conclusion"] in ci.INFRA for j in jobs.values()):
            return {"state": "none", "run": run["id"], "why": f"{PYTHON_WORKFLOW} run {run['id']}: no test job failed, or a runner ended it"}
        for j in failed:  # a step before the first test step that failed is set-up, never the code's
            steps = j.get("steps", [])
            bad = next((i for i, s in enumerate(steps) if s["conclusion"] == "failure"), None)
            test = next((i for i, s in enumerate(steps) if ci.TEST_STEP.search(s["name"])), None)
            if bad is not None and (test is None or bad < test):
                return {"state": "none", "run": run["id"], "why": f"{PYTHON_WORKFLOW} run {run['id']}: job {j['name']!r} failed in set-up ({steps[bad]['name']})"}
        logs = {j["name"]: h.failed_log(run["id"], j["id"]) for j in failed}
        return {"state": "red", "run": run["id"], "cases": ci.failing(logs.get("python (head)", "")),
                "owed_green": sorted(set(OWED_GREEN.findall(logs.get("python (base)", "")))),
                "lines": "\n".join("\n".join(t.splitlines()[-60:]) for t in logs.values())}
    except (RuntimeError, ci.Down, subprocess.SubprocessError, OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        return {"state": "none", "why": f"Actions not usable: {e}"}
