"""GitHub Actions as a source for the `unit` rung (spec github-ci.md: ci.builder-reads-actions, ci.actions-or-local).

`fetch` pushes the batch head to the lane's branch on origin through `ci.Hosted`, waits with `ci.wait` for the eighteen `engine (N/18)`
check runs of exactly that sha and returns what the `Unit tests` step of every one of those jobs concluded. It runs in the loop, with
the loop's credentials, never in a worker. Anything that is not eighteen finished jobs of that sha (none in time, no `gh`, a bad reply, a
failed push) is `state = "none"` with the reason, and the caller runs the rung on the Macs.

`fetch_guards` does the same for the `guards` rung (local.speed.guards-may-come-from-actions): it dispatches guards.yml from GUARDS_REF
(the pinned land-branch commit, a ref no other workflow runs on) with the head, the pinned sha and the guard names, and reads the run whose name carries `guards_key`."""
import hashlib
import json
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
