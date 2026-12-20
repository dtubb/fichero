"""velocity-fix/builder-suite-guard (items 2 and 3): the builder's own suite is watched where no train looks.
- The base canary, hourly: the whole fichero-builder suite on origin/<land branch>. A failing case not red at the last run is ONE
  `base-reds-now` step naming every new case (never one per tick: the same red set is silent until it changes) and one alert.
- The live-edit watch, every tick (a hash): a harness.toml of the loop's checkout that differs from the last one seen (the manager
  edits it by hand) is followed within the tick by the suite against that file; a red is one alert naming the failing tests.
The suite's runner is an argument, as in nightly.py: the tests give fakes."""
from __future__ import annotations

import ast
import hashlib
import json
import re
import subprocess
import threading
import time
import tomllib
from pathlib import Path
from typing import Callable

from fichero_builder import ci, journal, queue

EVERY_S = 3600
SUITE_TIMEOUT_S = 7200  # twice the 3080 s the suite took under load on 2026-12-16 (2 workers); a running canary holds off the next
MARKER = "builder-suite-canary.last"
CANARY_STATE = "builder-suite-canary.json"  # {"sha": the base last run, "failing": its failing cases}
LIVE_STATE = "builder-suite-harness.json"  # {"sha256": the harness.toml last seen, "failing": its failing cases}
THREAD: list = [None, None]  # the canary's and the live-edit watch's threads
NO_RESULT = "builder-suite: no result"
LEAKED = "the builder tests wrote into the real state dir"  # tests/conftest.py's session guard: every case passed, the run exits 1


def run_suite(tree) -> tuple[int, str]:
    """The whole builder suite in `tree` (its fichero-builder dir is the cwd, as a train runs it): (exit code, the output). The command
    is a train's whole-tests rung's (`check_tool.pytest_argv`: xdist with [check].pytest_workers); run serially it passed
    SUITE_TIMEOUT_S under load. The env is the ladder's (`check_tool._env`: a scratch HOME, no token), never the loop's own: its
    CLAUDE_CODE_OAUTH_TOKEN reached every test."""
    from fichero_builder import check_tool
    tree = Path(tree).resolve()  # pytest_argv resolves its `-c` from the package dir: a relative tree doubled the package in it
    cfg = check_tool.load(tree)
    env = check_tool._env(tree, cfg, {"PYTHONPATH": "."})
    try:
        r = subprocess.run(check_tool.pytest_argv(tree, [str(tree / "fichero-builder" / "tests")], cfg, package="fichero-builder"),
                           cwd=tree / "fichero-builder", capture_output=True, text=True, timeout=SUITE_TIMEOUT_S, env=env,
                           umask=0o022)  # the loop's 002 made the tests' journals group-writable; a jailed train run gets sudo's 022
    except subprocess.TimeoutExpired:
        return 1, f"the suite passed {SUITE_TIMEOUT_S} s"
    finally:  # the scratch HOME (and base) _env made, as check_tool._local removes a rung's
        for d in (env["HOME"], env.get(cfg.base_path_env or "")):
            if d:
                check_tool._remove_scratch(d)
    return r.returncode, r.stdout + r.stderr


def failing_cases(rc: int, out: str) -> list[str]:
    """The failing case ids of a run, then one case naming the files a state-dir guard line names (its scratch path left out, so
    the same leak is the same case on every base); a red run naming none is one case `builder-suite: no result` (a run that did not collect)."""
    found = ci.failing(out)
    found += sorted({f"builder-suite: {LEAKED}: {', '.join(ast.literal_eval(m))}" for m in re.findall(rf"^{LEAKED} .*: (\[.*\])$", out, re.M)})
    return found or ([NO_RESULT] if rc else [])


def _state(name: str) -> dict:
    try:
        return json.loads((journal.STATE / name).read_text())
    except (OSError, ValueError):
        return {}


def _keep(name: str, d: dict) -> None:
    journal.STATE.mkdir(parents=True, exist_ok=True)
    (journal.STATE / name).write_text(json.dumps(d))


def land_branch(root) -> str:
    return tomllib.loads((Path(root) / "harness.toml").read_text())["land"]["branch"]


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)


def run_on_base(root, sha: str) -> tuple[int, str]:
    """The suite on a scratch tree of `sha` (the ladder's own: no repo hook, locked against a prune, bounded git calls), dropped after."""
    from fichero_builder import check_tool
    tree = check_tool._scratch_tree(root, sha, root, check_tool.load(Path(root)), overlay=False)
    try:
        return run_suite(tree)
    finally:
        check_tool.drop_tree(root, tree)


def canary(root, runner: Callable[[str], tuple[int, str]] | None = None) -> dict:
    """One canary run on origin/<land branch>'s tip, unless that sha was run already. Returns the journal row's fields."""
    branch = land_branch(root)
    sha = _git(root, "rev-parse", f"origin/{branch}").stdout.strip()
    if not sha:
        raise RuntimeError(f"origin/{branch} is not readable in {root}")
    last = _state(CANARY_STATE)
    if last.get("sha") == sha:
        return {"ran": False, "sha": sha, "new": []}
    run = runner or (lambda s: run_on_base(root, s))
    rc, out = run(sha)
    failed = failing_cases(rc, out)
    if failed == [NO_RESULT]:  # #8033: a red run naming no case is often the environment; once more before it counts
        first = (rc, out[-300:])
        rc, out = run(sha)
        failed = failing_cases(rc, out)
        if failed == [NO_RESULT]:
            _keep(CANARY_STATE, {"sha": sha, "failing": last.get("failing", [])})  # this sha is judged once; the known reds stay known
            why = (f"the builder suite gave no result on origin/{branch} at {sha[:9]} twice (exit {first[0]} then {rc}): an environment fault, "
                   f"not a base red. Output tail: {out[-300:]!r}")
            queue.alert("-", "builder-suite-env-fault", why[:600], str(journal.STATE / "journal.jsonl"), [])
            journal.append("builder-suite", part="canary", sha=sha, failed=0, new=[], step="", env_fault=True, exit_codes=[first[0], rc],
                           tails=[first[1], out[-300:]])
            return {"ran": True, "sha": sha, "new": [], "step": "", "env_fault": True}
    new = sorted(set(failed) - set(last.get("failing", [])))
    _keep(CANARY_STATE, {"sha": sha, "failing": failed})
    step = ""
    if new:
        text = (f"Fix the builder tests that fail on origin/{branch} at {sha[:9]} (found by the hourly base canary):\n\n"
                + "\n".join(f"- `{c}`" for c in new) + "\n\nMake each pass, or fix the code it tests; never skip, weaken or delete a test.\n")
        step = queue.front_step("builder-suite", {"lane": queue.REDS_LANE, "step": f"builder-suite-{sha[:9]}"}, text, name=queue.slug(f"base-reds-now-builder-suite-{sha[:9]}"))
        queue.alert("-", "builder-suite-base-red", f"the builder suite is red on origin/{branch} at {sha[:9]}: {', '.join(new)[:200]}" + ("" if step else f" (no {queue.REDS_LANE} lane to fix it)"),
                    str(journal.STATE / "journal.jsonl"), [])
    journal.append("builder-suite", part="canary", sha=sha, failed=len(failed), new=new, step=step, detail=", ".join(failed)[:300])
    return {"ran": True, "sha": sha, "new": new, "step": step}


def live_edit(root, runner: Callable[[str], tuple[int, str]] | None = None) -> dict:
    """The live harness.toml's hash against the last one seen: a change runs the suite on the checkout holding it; a red is one alert
    naming the failing tests. The first sight only records the hash."""
    digest = hashlib.sha256((Path(root) / "harness.toml").read_bytes()).hexdigest()
    last = _state(LIVE_STATE)
    if last.get("sha256") == digest:
        return {"ran": False}
    if not last:
        _keep(LIVE_STATE, {"sha256": digest, "failing": []})
        return {"ran": False}
    rc, out = (runner or run_suite)(str(root))
    failed = failing_cases(rc, out)
    _keep(LIVE_STATE, {"sha256": digest, "failing": failed})
    if failed:
        queue.alert("-", "harness-toml-edit-red", f"the builder suite is red against the edited harness.toml: {', '.join(failed)[:250]}",
                    str(journal.STATE / "journal.jsonl"), [])
    journal.append("builder-suite", part="live-edit", sha256=digest[:12], failed=len(failed), detail=", ".join(failed)[:300])
    return {"ran": True, "failed": failed}


def _start(slot: int, name: str, fn, root) -> bool:
    if THREAD[slot] is not None and THREAD[slot].is_alive():
        return False
    THREAD[slot] = threading.Thread(target=queue._safe, args=(fn, root), name=name, daemon=True)
    THREAD[slot].start()
    return True


def tick(root, every_s: int = EVERY_S) -> None:
    """The loop's call, each tick: the live-edit watch (a hash read; the suite runs on its own thread only on a change) and, when the last
    canary began `every_s` ago and none runs, the canary on its own thread."""
    digest = hashlib.sha256((Path(root) / "harness.toml").read_bytes()).hexdigest()
    if digest != _state(LIVE_STATE).get("sha256"):
        _start(1, "builder-suite-live", live_edit, root)
    marker = journal.STATE / MARKER
    try:
        if time.time() - float(marker.read_text()) < every_s:
            return
    except (OSError, ValueError):
        pass
    if THREAD[0] is not None and THREAD[0].is_alive():
        return
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text(f"{time.time()}\n")
    _start(0, "builder-suite-canary", canary, root)
