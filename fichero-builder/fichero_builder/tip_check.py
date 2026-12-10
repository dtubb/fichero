"""local.tip.check-the-whole-suite (#7410): every EVERY_S the integration tip gets `verify-all --full` (the WHOLE Python suite and the guards,
not a train's diff-bound selection) on a check runner, one run at a time. Each NEW red (not red at the previous tip check) is bisected over
the first-parent landings since the last green tip and sent as a fix step to the lane whose step introduced it, or alerted when no lane owns
it. The tip's last fully green sha is `tip-green.json`. The decisions live in `cycle`; what runs, bisects or queues is an `Env`, so the
tests give fakes (as nightly.py and tip_watch.py do)."""
from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from fichero_builder import tip_watch

EVERY_S = 3 * 3600
STATE = "tip-check.json"   # {"at": time of the last run, "sha", "reds": [ids red at that run], "last_green"}
GREEN = "tip-green.json"   # {"sha", "time", "counts": {"passed", "failed"}} of the last fully green tip check
WHOLE = "<verify-all>"     # the red of a run that failed without naming a test (a guard, a runner that could not run): alerted, never bisected
LINES = 15


@dataclass
class Env:
    tip: Callable[[], str]
    run: Callable[[str], tuple]                 # sha -> (rc, whole output) of verify-all --full
    fails: Callable[[str, str], bool]           # (sha, test id) -> the test fails at that sha
    landings: Callable[[str, str], list]        # (last green, tip) -> first-parent landings, oldest first
    owner: Callable[[str], tuple]               # landing sha -> (step, lane); ("", "") when no lane owns it
    file_step: Callable[[dict, str, str], str]  # (culprit {lane, step, landing}, kind, text) -> the step's name, "" when the lane is gone
    alert: Callable[[str], None]
    row: Callable[..., None]


def _file(name: str) -> Path:
    from fichero_builder import journal
    return journal.STATE / name


def read(name: str = STATE) -> dict:
    try:
        return json.loads(_file(name).read_text())
    except (OSError, ValueError):
        return {}


def write(name: str, d: dict) -> None:
    f = _file(name)
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    os.replace(tmp, f)


def wake(now: float) -> bool:
    return now - read().get("at", -EVERY_S) >= EVERY_S


def counts(out: str) -> dict:
    """The passed and failed totals of every pytest summary line in a run's output."""
    return {k: sum(int(n) for n in re.findall(rf"\b(\d+) {k}\b", out)) for k in ("passed", "failed")}


def reds_of(rc: int, out: str) -> list[str]:
    from fichero_builder import ci
    ids = ci.failing(out)
    return ids or ([WHOLE] if rc else [])


def _lines(out: str, case: str) -> str:
    name = re.split(r"::", case)[-1]
    return "\n".join([ln for ln in out.splitlines() if name in ln][:LINES]) or "(no failure line read)"


def cycle(env: Env, now: float | None = None) -> str:
    """One tip check; returns "wait" (not due), "green" or "red"."""
    now = time.time() if now is None else now
    st = read()
    if now - st.get("at", -EVERY_S) < EVERY_S:
        return "wait"
    tip = env.tip()
    st["at"] = now  # before the run: a crash inside never makes the check run again at once
    write(STATE, st)
    try:
        rc, out = env.run(tip)
    except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as e:
        rc, out = 1, f"{type(e).__name__}: {e}"
    reds = reds_of(rc, out)
    new = [c for c in reds if c not in st.get("reds", [])]
    env.row("tip", sha=tip, ok=not reds, counts=counts(out), reds=reds, new=new, detail=out[-300:] if reds else "")
    steps = {}
    for case in new:
        if case == WHOLE:
            env.alert(f"the tip {tip[:9]} is red in the verify-all --full run with no test named: {out.strip().splitlines()[-1][:200] if out.strip() else '(no output)'}")
            continue
        found = env.landings(st.get("last_green", ""), tip) if st.get("last_green") else []
        sha = found[tip_watch.first_red(found, lambda x: env.fails(x, case))] if found else tip
        step, lane = env.owner(sha)
        text = (f"The tip is red at `{case}`, first seen at the tip check of {tip[:9]}; the culprit landing is {sha[:12]} ({step or 'no step named'}).\n"
                f"Failure lines:\n{_lines(out, case)}\n\nFix it; the change lands through the train like any step.\n")
        name = env.file_step({"lane": lane, "step": step, "landing": sha}, f"fix-{re.sub(r'[^A-Za-z0-9]+', '-', case)[-40:].strip('-')}", text) if lane else ""
        steps[case] = name
        env.row("tip-red", sha=tip, case=case, culprit=sha, step=step, lane=lane, fix=name)
        if not name:
            env.alert(f"the tip {tip[:9]} is red at {case}; the landing {sha[:12]} has no lane that owns it, so no fix step was queued")
    st.update(sha=tip, reds=reds)
    if not reds:
        st["last_green"] = tip
        write(GREEN, {"sha": tip, "time": now, "counts": counts(out)})
    write(STATE, st)
    return "red" if reds else "green"


def real_env(root, branch: str, check: Callable[[str], tuple], check_runner: str, state, lanes: Callable[[], list], front_step: Callable,
             tell: Callable) -> Env:
    """The env over the nightly's own check runner (`nightly.real_runners(...).check`) and its clean-clone shell; a bisect probe runs one test id in a clean clone."""
    from fichero_builder import journal, land_tool, nightly, train
    origin = subprocess.run(["git", "-C", str(root), "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()

    def fails(sha: str, case: str) -> bool:
        t = nightly._tree(check_runner, state, "tip-probe")
        f = case.partition("::")[0]
        script = (f"{nightly._clean_tree(origin, sha, t)} && cd {nightly._q(t)} && "
                  f"{{ [ -e {shlex.quote(f)} ] || cd fichero-server; }} && python3 -m pytest {shlex.quote(case)} -q -p no:cacheprovider")
        return nightly._on(check_runner, script, 3600)[0] == 1  # 1 = the test failed; any other code (not run, no such test) is not a red here

    def owner(sha: str) -> tuple:
        msg = train._git(root, "log", "-1", "--format=%B", sha).stdout
        step = tip_watch.step_of(msg, [s["step"] for x in lanes() for s in x["steps"]])
        return step, next((x["id"] for x in lanes() for s in x["steps"] if s["step"] == step), "") if step else ""

    return Env(tip=lambda: land_tool.resolve_branch(root, branch), run=check, fails=fails,
               landings=lambda last, tip: train._git(root, "rev-list", "--first-parent", "--reverse", f"{last}..{tip}").stdout.split(),
               owner=owner, file_step=lambda c, kind, text: front_step(kind, c, text), alert=tell,
               row=lambda event, **f: journal.append(event, **f))
