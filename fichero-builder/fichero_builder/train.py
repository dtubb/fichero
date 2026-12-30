"""The merge train (local.train.*): the expensive checks run once for many steps.

A step green on the cheap rungs waits in state `train`. When `[train].min_steps` wait, or the oldest has waited
`[train].max_wait_min`, `run_train` merges every waiting step's head onto the land branch in queue order (a throwaway
candidate), runs the Swift build, the Swift tests, the UI pass and the full unit tier on it once, and decides which steps
may land. A red candidate is bisected: the first red rung is re-run over prefixes of the train until one step is the culprit,
then once over the rest; never more than ceil(log2(n)) + 1 extra runs. A step that does not merge cleanly is sent back with
the conflict and the rest go on. The functions take their git and rung runners as arguments; `real_runners` builds the ones
the loop uses."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import shutil
import sys
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Callable

from fichero_builder import git_locks, journal, package_only, rung_stall, runner_wait, swift_reach, work
from fichero_builder.train_files import failure_line as _failure_line
from fichero_builder.train_budget import budget, cut, over, settle  # noqa: F401  (`budget` is read as train.budget)
from fichero_builder.train_size import credit_dirs, next_size, size_after, verdict  # noqa: F401  (read as train.next_size and so on)

RUNG_ORDER = ("build", "swift-core", "swift-tests", "ui", "ui-smoke", "guards", "whole-tests", "unit", "security")  # perf is the nightly's, never a train's (#8256)
KEYS = {"enabled", "min_steps", "max_wait_min", "max_run_min", "max_steps", "overlap", "whole_tests", "security_perf", "side_by_side",
        "swift_down_holds_app_only", "swift_probe_min", "size_floor", "size_min", "by_area", "areas_at_once", "infra_is_not_red", "python_at_once",
        "overlap_min_green", "gather_min", "lone_wait_min", "hosted_track", "hosted_min_steps", "reds_list", "reds_never", "reds_fix_after_min", "reds_max", "reds_expire_h"}
REUSED_RUNGS = ("guards", "whole-tests", "unit", "security")  # the rungs with no app build: a green one says the same of the same tree
TRAIN_GREENS = "train-greens.json"  # {key: {train, rung, ts, dirs...}}: the green rungs of the last trains, by tree, base, steps and rules
TRAIN_GREENS_KEPT, GREEN_EVIDENCE = 200, ("dirs", "reach", "known_reds", "base_runs")  # the entries kept; the coverage a green stores with it
SWIFT_CHAIN = ("build", "swift-compile", "swift-tests", "ui", "ui-smoke")  # local.train.rungs-side-by-side: the rungs that need the app build; the rest run beside them
LONGEST_FIRST = ("whole-tests", "unit", "guards", "security")  # local.train.python-rungs-at-once: with fewer slots than rungs the longest rungs start first
CAND: dict = {}  # tid -> its first candidate merge, once made: a second train's base (local.train.second-train-on-the-first)


@dataclass(frozen=True)
class Cfg:
    enabled: bool = True
    min_steps: int = 4
    max_wait_min: float = 45.0
    max_run_min: float = 30.0  # owner 2026-11-26: a train never holds its steps longer; past it, it stops and they wait again
    overlap: int = 1  # local.train.second-train-on-the-first: 2 = a second train may run on the first one's candidate; 1 = one at a time
    overlap_min_green: int = 4  # the second train needs this many of the area's last 5 trains green; 0 = whenever a build runner is free (owner 2026-12-06: use every machine)
    max_steps: int = 6  # local.train.size-follows-the-last-result: the most steps one train takes; its size halves after a red, doubles after a green
    whole_tests: bool = False  # local.check.red-on-base-changed-tests-only: the steps owe their whole-tests dirs to the train, which runs them once
    security_perf: bool = False  # local.train.security-and-perf-once: a step runs the added-line lints only; the train the scanners and perf
    scans_at_tip: bool = False  # [train].security_perf = "tip" (local.tip.watch-runs-everything): steps owe the scanners and perf to the tip watch, not the train
    side_by_side: bool = False  # local.train.rungs-side-by-side: the rungs with no app build run while the build and the Swift tests run
    swift_down_holds_app_only: bool = True  # local.train.swift-down-holds-app-steps: while Swift is down a train takes no app step
    swift_probe_min: float = 20  # local.train.swift-down-probe-train: while Swift is down, the oldest app step boards alone as a probe this often
    size_floor: int = 0  # local.train.size-follows-the-last-result: a train takes at least this many eligible steps whatever the size memory says; 0 = off
    size_min: int = 1  # local.train.size-has-a-floor (#7762): the size memory never falls under min(size_min, max_steps) after a train's result; 1 = no floor
    by_area: bool = False  # local.train.one-area-per-train: a train carries steps of one area (docs, app, other), each with its own size memory
    areas_at_once: bool = False  # local.train.areas-run-at-once: needs by_area (else ignored): one train per area runs at the same time (never two of one area); live, read every tick
    infra_is_not_red: bool = False  # local.train.runner-trouble-is-not-red: a rung that proved nothing makes the train `infra`, never red
    python_at_once: bool = False  # local.train.python-rungs-at-once: each rung with no app build runs on its own runner slot at the same time
    hosted_track: str = "off"  # local.throughput.hosted-train-track: off | report | on: a second train whose rungs run on GitHub's hosted runners
    hosted_min_steps: int = 3  # the hosted track boards when this many other steps wait while the local train runs
    gather_min: float = 0.0  # local.train.gathers-what-is-near (#7762): a due train with room waits this long for the steps now in their checks; 0 = off
    lone_wait_min: float = 0.0  # local.train.lone-step-leaves-early (#8217, lone.left); 0 = off
    reds_list: bool = False  # local.reds.one-list (#7762): base-reds.json is the one list of known reds of any rung, read before any base run; off = today
    reds_never: tuple = ()  # local.reds.listed-cases-still-run: globs of cases never listed as flaky (contract, security, migration cases)
    reds_fix_after_min: float = 120.0  # local.reds.each-entry-has-a-fix-step-a-cap-and-an-end: an entry this old with no fix step gets one
    reds_max: int = 25  # more entries: one alert, and no new flaky entry while over
    reds_expire_h: float = 72.0  # an entry this old: one alert naming it and its fix step
    areas: dict = field(default_factory=dict)  # local.train.settings-per-area: {area: {AREA_KEYS key: value}} from `[train.<area>]`; train_areas.overlay applies it


def load(rules: dict) -> Cfg:
    """`[train]` of the rules; a missing table is the defaults, an unknown key or a bad value refuses."""
    t = rules.get("train", {})
    if unknown := sorted(set(t) - KEYS - {"docs", "app", "other"}):
        raise ValueError(f"harness.toml [train]: unknown keys {unknown}")
    cfg = Cfg(enabled=bool(t.get("enabled", True)), min_steps=int(t.get("min_steps", 4)), max_wait_min=float(t.get("max_wait_min", 45)),
              max_run_min=float(t.get("max_run_min", 30)), max_steps=int(t.get("max_steps", 6)), overlap=int(t.get("overlap", 1)),
              whole_tests=bool(t.get("whole_tests", False)), security_perf=t.get("security_perf", False) in (True, "train"),
              scans_at_tip=t.get("security_perf") == "tip",
              side_by_side=bool(t.get("side_by_side", False)), swift_down_holds_app_only=bool(t.get("swift_down_holds_app_only", True)) and rules.get("ci", {}).get("hosted_swift", "off") == "off",  # #8552: hosted decides a down rung
              size_floor=int(t.get("size_floor", 0)), size_min=int(t.get("size_min", 1)), swift_probe_min=float(t.get("swift_probe_min", 20)),
              by_area=bool(t.get("by_area", False)), areas_at_once=bool(t.get("areas_at_once", False)), infra_is_not_red=bool(t.get("infra_is_not_red", False)),
              python_at_once=bool(t.get("python_at_once", False)), overlap_min_green=int(t.get("overlap_min_green", 4)),
              gather_min=float(t.get("gather_min", 0)), lone_wait_min=float(t.get("lone_wait_min", 0)), hosted_track=str(t.get("hosted_track", "off")), hosted_min_steps=int(t.get("hosted_min_steps", 3)), reds_list=bool(t.get("reds_list", False)), reds_never=tuple(t.get("reds_never", ())), reds_fix_after_min=float(t.get("reds_fix_after_min", 120)), reds_max=int(t.get("reds_max", 25)), reds_expire_h=float(t.get("reds_expire_h", 72)))
    if t.get("security_perf", False) not in (True, False, "train", "tip"):
        raise ValueError('harness.toml [train]: security_perf is true, false, "train" or "tip"')
    if cfg.scans_at_tip and not rules.get("tip", {}).get("every_min", 0) > 0:
        raise ValueError('harness.toml [train]: security_perf = "tip" needs [tip].every_min above 0 (the watch is off)')
    if cfg.hosted_track not in ("off", "report", "on"):
        raise ValueError('harness.toml [train]: hosted_track is "off", "report" or "on"')
    if cfg.hosted_min_steps < 1:
        raise ValueError("harness.toml [train]: hosted_min_steps is 1 or more")
    if cfg.overlap not in (1, 2):
        raise ValueError("harness.toml [train]: overlap is 1 or 2 (never more than two trains)")
    if not 0 <= cfg.overlap_min_green <= 5:
        raise ValueError("harness.toml [train]: overlap_min_green is 0 to 5 (of the last 5 trains)")
    if cfg.size_floor < 0 or cfg.size_min < 1:
        raise ValueError("harness.toml [train]: size_floor is 0 (off) or more, size_min is 1 (no floor) or more")
    if cfg.min_steps < 1 or cfg.max_steps < 1 or cfg.max_wait_min <= 0 or cfg.max_run_min <= 0:
        raise ValueError("harness.toml [train]: min_steps and max_steps must be at least 1, max_wait_min and max_run_min above 0")
    from fichero_builder import train_areas
    return train_areas.apply(cfg, t)


def area_of(files: list[str] | None, build_paths: tuple, guard_inputs: dict) -> str:
    """local.train.one-area-per-train: "docs" when every path is under docs/ or is a top-level `*.md`, and none is a file a guard reads (a
    [check.guard_inputs] entry naming a file, or a path under one); "app" when any path is under `build_paths`; else "other". An `.md`
    anywhere else (server prompts, `fichero/AGENTS.md`) is code the program loads, never docs. A diff that could not be read (None) or
    is empty is "app", the widest ladder. A guard input that is a directory does not make its docs non-docs: the docs train runs the
    guards its diff touches."""
    if not files:
        return "app"
    listed = {e.rstrip("/") for v in guard_inputs.values() for e in v if "." in e.rstrip("/").rsplit("/", 1)[-1]}
    if all((f.startswith("docs/") or ("/" not in f and f.endswith(".md"))) and not any(f == e or f.startswith(e + "/") for e in listed) for f in files):
        return "docs"
    return "app" if work.app_changed(files, build_paths) else "other"


def due(since: list[float], now: float, cfg: Cfg, recent=()) -> bool:
    """`since`: when each waiting step began to wait. A train starts at min_steps, or when the oldest has waited max_wait_min.
    Speed idea 12 (#6589): with `recent` (the last train results), both scale by 2**(1 - 2g), g their green share: all green halves
    them, half green keeps them, all red doubles them; min_steps stays within [min(min_steps, 3), max_steps]: a configured 3 is never adapted below it (an ordinary train costs a build)."""
    steps, wait = cfg.min_steps, cfg.max_wait_min
    if recent:
        f = 2 ** (1 - 2 * sum(1 for r in recent if r in ("green", "conflict")) / len(recent))
        steps, wait = min(cfg.max_steps, max(min(cfg.min_steps, 3), round(cfg.min_steps * f))), cfg.max_wait_min * f
    return bool(since) and (len(since) >= steps or now - min(since) >= wait * 60)


@dataclass
class Result:
    id: str
    candidate: str = ""
    steps: list = field(default_factory=list)    # every step key the train took, in queue order
    landed: list = field(default_factory=list)   # keys cleared to land, in queue order
    back: dict = field(default_factory=dict)     # key -> {kind, why, findings}: sent back to its lane
    again: list = field(default_factory=list)    # keys left unjudged: they wait for the next train
    rungs: list = field(default_factory=list)    # {name, ok, seconds, phase, on}
    bisect: list = field(default_factory=list)   # one line per bisect run, in order
    extra_runs: int = 0                          # rung runs beyond the first pass over the candidate
    result: str = ""                             # green | red | conflict | unresolved
    ci: dict = field(default_factory=dict)       # local.ci.train-lands-on-green-checks: the hosted checks of the candidate
    tooling: bool = False                        # a rerun of the failing cases ran no test: the train judged nothing, no step rides alone for it
    base_red: bool = False; base_not_run: bool = False  # noqa: E702  # the land branch was red on the same selection: the size is unchanged; #9191: the base did not run, no step rides alone for it
    aside: list = field(default_factory=list)    # app steps set aside on a Swift NOT RUN while the rest landed: they wait again
    runner: str = ""                             # infra: the runner whose rung proved nothing
    why: str = ""                                # infra | interrupted: the reason, one line


CAUSES = ("green", "new-red", "base-red", "flaky", "infra", "conflict", "timeout", "restart")


def cause(result: str, detail: str = "", base_red: bool = False) -> str:
    """local.throughput.a-train-row-says-why (#7762): one word for why a train ended as it did, so the report counts causes without
    reading `detail`: green, new-red, base-red (the base could not answer), flaky, infra, conflict, timeout, restart."""
    d = (detail or "").lower()
    if result == "green":
        return "green"
    if result == "conflict":
        return "conflict"
    if result == "red":
        return "flaky" if "flaky" in d else "new-red"
    if result == "unresolved" or base_red:
        return "base-red"
    if result == "timeout":
        return "timeout"
    if result == "interrupted":
        return "restart"
    if result == "cancelled":
        return "base-red" if ("tree path holds" in d or "base rerun" in d or "base run" in d) else "infra"
    return "infra"  # error, rules-error, swift-held, infra


class OutOfTime(Exception):
    pass


class BaseRed(OutOfTime):
    """The candidate's Swift red is red on the base too over the same selection (swift_judge's `base_red`): the train stops unresolved."""


class BaseNotRun(BaseRed):
    """local.reliable.base-not-run-holds-the-train: the base run a red is judged on did not run, could not run or was cut early: it
    judges nothing, so the train stops unresolved with no step sent back and the size as it was, like a base red."""


class SwiftHeld(OutOfTime):
    """The swift-tests rung ran no case (NOT RUN, after its retry): a mixed train sets its app steps aside and lands the rest."""


class Infra(OutOfTime):
    """A rung proved nothing about the steps (not run, ran no case, lost its runner) and its retry on another runner did too: result `infra`."""


class Tooling(OutOfTime):
    """local.train.whole-tests-against-base: a rerun of the failing cases executed no test (ids not rooted where it runs): the
    search proved nothing, so the train ends unresolved with its own row and no step is sent back."""


NO_VERDICT = ("cancelled", "swift-held", "infra", "interrupted")  # results that say nothing about the steps: no size memory, no recent list, no ride
INTERRUPT = threading.Event()  # set when the loop stops: the train ends `interrupted` at its next rung
RERUN_NO_TEST = "the rerun executed no test case"
INFRA_WORDS = re.compile(r"no tests ran|collected 0 items|\b0 tests? (?:ran|executed)\b", re.I)


def infra_of_build(row: dict) -> str:
    """local.train.runner-trouble-is-not-red: a build row is red only on a non-zero exit, or a ratchet row naming a new warning
    (`warnings_grew`); a red row that is neither (exit 0, or a tail saying BUILD SUCCEEDED with no reason of its own) is infra, with
    the reason; "" = judge it as it stands."""
    if row.get("ok") or row.get("timed_out") or row.get("warnings_grew"):
        return ""
    tail = f"{row.get('stdout_tail') or ''}\n{row.get('stderr_tail') or ''}"
    if row.get("exit_code") == 0:
        return "the build exited 0 and no warning ratchet row names a new warning"
    if "BUILD SUCCEEDED" in tail and not row.get("errors"):
        return f"the build says BUILD SUCCEEDED but the row is red (exit {row.get('exit_code')}) with no error line"
    return ""


CANCEL: dict = {}  # tid -> () -> reason ("" = go on): a second train stops at its next run once its base train failed


def _stop(res, t_start, deadline, clock) -> None:
    if deadline is not None and clock() > deadline:
        raise OutOfTime(res, t_start)
    if INTERRUPT.is_set():
        raise OutOfTime(res, t_start, "interrupted")
    if (f := CANCEL.get(res.id)) and (why := f()):
        raise OutOfTime(res, t_start, why)


def run_train(steps: list[dict], *, merge: Callable, rung: Callable, rungs_for: Callable, tid: str, clock: Callable = time.time,
              deadline: float | None = None, touches_swift: Callable[[str], bool] | None = None,
              on_candidate: Callable[[str], None] | None = None, touches: Callable[[str, str, frozenset], bool] | None = None,
              side_by_side: bool = False, resume: dict | None = None, on_progress: Callable[[str, str], None] | None = None,
              touches_app: Callable[[str], bool] | None = None, infra: bool = False, python_at_once: bool = False) -> Result:
    """`python_at_once`: every rung outside SWIFT_CHAIN is its own thread, longest first, beside the Swift chain; a red in one never stops the others,
    and every red is named in the findings of the step sent back. `infra` ([train].infra_is_not_red): a rung row carrying `infra` (a reason) is run once more (`rung(name, on, retry=True)`, which goes to
    another runner) and, if it again proves nothing, ends the train `infra`. `steps`: [{key, head}] in queue order. `merge(heads) -> (candidate sha, {head: conflict text})`; `rung(name, candidate) ->
    (ok, output)`, ok None = held: no runner (`rung(name, candidate, only=cases)` for a targeted Swift run); `rungs_for(heads) -> [rung names]`, in RUNG_ORDER.
    `deadline` (a clock value): no run starts past it, and the train ends `timeout` with every step waiting again. `touches_swift(head)`:
    a swift-tests red that names new cases looks for its step among the Swift steps only, newest first, never by prefixes.
    `on_candidate(sha)` hears the candidate before any rung runs (local.ci.train-candidate-on-a-branch pushes it). `touches(rung, head,
    names)`: a whole-tests or guards red naming cases or guards is searched among the steps whose diff touches them (red-goes-to-its-step).
    `on_progress("candidate", sha)` / `("passed", row)` (the rung's own row, with its facts such as whole-tests `dirs`) hear the train phase as it goes; a restart hands the same candidate back as
    `resume={"candidate", "passed": {rung: row}, "conflicts"}`: no merge, and a rung that passed on it is not run again; its saved row is
    reported again with `resumed`, so the step's owed whole-tests dirs still count. `touches_app(head)`: the step changes a
    [check].build_paths file; on a swift-tests NOT RUN those steps are set aside and the rest lands (dev-workflows.check.swift-tests-command)."""
    t0 = git_locks.TRAIN_SINCE[0] = time.time()  # #8672: the next train clears a build-tree lock older than this
    try:
        res = _run_train(steps, merge, rung, rungs_for, tid, clock, deadline, touches_swift, on_candidate, touches, side_by_side, resume, on_progress,
                         touches_app, infra, python_at_once)
        if any(r.get("name") == "swift-tests" and r.get("phase") == "train" and not r.get("held") for r in res.rungs):  # it ran cases
            flaky_passed(t0)
        return res
    except OutOfTime as e:  # #8672: a stopped train ends its git children and clears the stale lock it left
        git_locks.end_stopped(t0)
        return _stopped(e, steps, clock)


def _stopped(e: OutOfTime, steps: list[dict], clock: Callable) -> Result:
    """The train's end on OutOfTime: `timeout` past the deadline, `cancelled` with a reason; every step not sent back waits again."""
    res = e.args[0]
    if isinstance(e, Infra):
        res.again, res.result, res.runner, res.why = [s["key"] for s in steps if s["key"] not in res.back], "infra", e.args[3], e.args[2]
        res.bisect.append(f"infra: {e.args[2][:200]}: no step is sent back, the size and the recent results are as they were")
        return res
    if len(e.args) >= 3 and e.args[2] == "interrupted":
        res.again, res.result, res.why = [s["key"] for s in steps if s["key"] not in res.back], "interrupted", "the loop stopped"
        res.bisect.append(f"interrupted by a loop stop {'%.0f' % (clock() - e.args[1])} s in: the steps wait for the next train")
        return res
    if isinstance(e, Tooling):
        res.again, res.result, res.why = [s["key"] for s in steps if s["key"] not in res.back], "unresolved", "the rerun of the failing cases ran no test"
        res.tooling = True
        res.bisect.append("unresolved by tooling: the rerun of the failing cases ran no test, so it judges nothing: no step is sent back")
        return res
    if isinstance(e, BaseRed):
        res.again, res.result, res.base_red, res.base_not_run = [s["key"] for s in steps if s["key"] not in res.back], "unresolved", True, isinstance(e, BaseNotRun)
        res.bisect.append("the base did not run: it judges nothing, no step is sent back" if isinstance(e, BaseNotRun)
                          else "the land branch is red on the same selection: no step is sent back")
        return res
    if isinstance(e, SwiftHeld) and len(e.args) >= 3:  # local.reliable.swift-held-is-its-own-result: no runner, not a cancel
        res.again, res.result = [s["key"] for s in steps if s["key"] not in res.back], "swift-held"
        res.why = str(e.args[2]).strip().splitlines()[0][:300] if str(e.args[2]).strip() else "swift-tests or ui-smoke not run"
        res.bisect.append(f"swift-held {'%.0f' % (clock() - e.args[1])} s in: {res.why}: its steps wait for a runner that fits")
        return res
    res.again, res.result, res.why = [s["key"] for s in steps if s["key"] not in res.back], "timeout" if len(e.args) < 3 else "cancelled", "" if len(e.args) < 3 else str(e.args[2])[:300]
    res.bisect.append(f"stopped: past the train's time limit ({'%.0f' % (clock() - e.args[1])} s in)" if len(e.args) < 3
                      else f"cancelled {'%.0f' % (clock() - e.args[1])} s in: {e.args[2]}")
    return res


def _run_train(steps, merge, rung, rungs_for, tid, clock, deadline, touches_swift, on_candidate=None, touches=None, side_by_side=False,
               resume=None, on_progress=None, touches_app=None, infra=False, python_at_once=False) -> Result:
    t_start = clock()
    res = Result(id=tid, steps=[s["key"] for s in steps])
    cand, conflicts = (resume["candidate"], dict(resume.get("conflicts", {}))) if resume else merge([s["head"] for s in steps])
    for s in steps:
        if s["head"] in conflicts:
            res.back[s["key"]] = {"kind": "conflict", "why": f"the step does not merge with the other steps of train {tid}", "findings": conflicts[s["head"]]}
    keep = [s for s in steps if s["head"] not in conflicts]
    if not keep:
        res.result = "conflict"
        return res
    res.candidate = cand
    if on_progress is not None and not resume:
        if conflicts:  # a resumed train keeps them: a step the candidate never held is not landed by it
            on_progress("conflicts", conflicts)
        on_progress("candidate", cand)
    if on_candidate is not None:
        on_candidate(cand)
    passed = dict(resume["passed"]) if resume else {}

    def run(names: list[str], on: str, phase: str) -> tuple[str, str] | None:
        """The first red (name, output) of `names` on `on`, else None; one row each."""
        for name in names:
            _stop(res, t_start, deadline, clock)
            if phase == "train" and on == cand and name in passed:  # green on this candidate before the restart
                res.rungs.append({**passed[name], "resumed": True})
                continue
            t0 = clock()
            ok, out = rung_stall.supervise(rung, name, on, tid=tid)  # #9096: no progress and no child process for its limit: ended, run once more
            row = _row(rung, name, ok, out, round(clock() - t0, 1), phase, on)
            if infra and ok is False and row.get("infra_final"):  # its retry on another runner was spent inside the rung
                res.rungs.append(row)
                raise Infra(res, t_start, f"{name}: {row['infra']}", row.get("runner") or "")
            if infra and (ok is False and row.get("infra") or ok is None and row.get("base_not_run")):  # proved nothing (#8091: or its base did not run): once more
                res.rungs.append({**row, "retried": True})
                _stop(res, t_start, deadline, clock)
                t0 = clock()
                ok, out = rung_stall.supervise(rung, name, on, tid=tid, retry=True)
                row = _row(rung, name, ok, out, round(clock() - t0, 1), phase, on)
                if ok is False and row.get("infra") or ok is None and row.get("base_not_run"):
                    res.rungs.append(row)
                    raise Infra(res, t_start, f"{name}: {row.get('infra') or 'the base did not run: ' + out[:200]}", row.get("runner") or "")
            res.rungs.append(row)
            if ok is None:  # held: every build runner is down; the signal is the rung's own result, never the shared `rung.last`
                raise (BaseNotRun if row.get("base_not_run") else BaseRed if row.get("base_red")
                       else SwiftHeld if name in ("swift-tests", "ui-smoke") else OutOfTime)(res, t_start, out)
            if not ok:
                return name, out
            if phase == "train" and on == cand and on_progress is not None:
                on_progress("passed", row)
        return None

    def reds_of(names: list[str], on: str, phase: str) -> list[tuple]:
        """Every chain's first red (name, output, new cases) of `names` on `on`, in RUNG_ORDER. The Swift chain and the other rungs are
        two chains, each stopping at its own first red, so a guards or whole-tests red never hides behind a Swift red (train-20261202:
        13 of 26 batches landed nothing). local.train.rungs-side-by-side: with `side_by_side` the chains run at once; a chain past the
        deadline ends the train."""
        chains = [[n for n in names if n in SWIFT_CHAIN], [n for n in names if n not in SWIFT_CHAIN]]
        if python_at_once:  # ponytail: LONGEST_FIRST is a fixed order; the upgrade is the journal's median seconds per rung
            chains[1:] = [[n] for n in sorted((n for n in names if n not in SWIFT_CHAIN), key=lambda n: LONGEST_FIRST.index(n) if n in LONGEST_FIRST else len(LONGEST_FIRST))]
        reds, late, crashed = [None] * len(chains), [], []

        def go(i):
            try:
                reds[i] = run(chains[i], on, phase)
            except OutOfTime as e:
                late.append(e)
            except Exception as e:  # noqa: BLE001 - fail closed: a chain that crashed never reads as "no red" (train-20261203-023248)
                crashed.append(e)
        if side_by_side or python_at_once:
            ts = [threading.Thread(target=go, args=(i,), name=f"train-{tid}-{i}", daemon=True) for i, c in enumerate(chains) if c]
            [t.start() for t in ts]
            for t in ts:  # #7730: a rung thread stuck past the deadline ends the train `timeout`, never a silent wait for the loop's kill
                while t.is_alive():
                    t.join(1.0)
                    if late and isinstance(late[0], SwiftHeld) and (touches_app is None or all(touches_app(s["head"]) for s in keep)): raise late[0]  # noqa: E701  #8354: all steps aside, no joining siblings
                    if t.is_alive() and deadline is not None and clock() > deadline: raise OutOfTime(res, t_start)  # noqa: E701
        else:
            for i, c in enumerate(chains):
                if c and not late and not crashed:
                    go(i)
        if crashed:
            raise crashed[0]
        if late:
            raise late[0]
        got = [(r[0], r[1], cases(r[1])) for r in reds if r]
        return sorted(got, key=lambda r: RUNG_ORDER.index(r[0]) if r[0] in RUNG_ORDER else len(RUNG_ORDER))

    names = rungs_for([s["head"] for s in keep])
    try:
        reds = reds_of(names, cand, "train")
    except SwiftHeld:
        aside = [s for s in keep if touches_app(s["head"])] if touches_app is not None else keep
        rest = [s for s in keep if s not in aside]
        if not aside or not rest:
            raise
        c, bad = merge([s["head"] for s in rest])
        if bad:
            raise
        res.aside, res.candidate = [s["key"] for s in aside], c
        res.bisect.append(f"swift-tests or ui-smoke not run: {', '.join(res.aside)} set aside; the rest runs again on its own candidate")
        if on_candidate is not None:
            on_candidate(c)
        rest_reds = reds_of([n for n in rungs_for([s["head"] for s in rest]) if n not in SWIFT_CHAIN], c, "rest")
        if not rest_reds:
            res.landed, res.again, res.result = [s["key"] for s in rest], res.aside, "conflict" if conflicts else "green"
        else:
            res.again, res.result = [s["key"] for s in keep], "unresolved"
            res.bisect.append(f"the rest is red at {rest_reds[0][0]}: every step waits again")
        return res
    if not reds:
        res.landed, res.result = [s["key"] for s in keep], "conflict" if conflicts else "green"
        return res
    res.result = "red"
    res = _judge(res, keep, reds, names, merge, rung, tid, clock, deadline, t_start, touches_swift, touches, reds_of)
    if python_at_once and len(reds) > 1:  # every first-pass red is in the one fix brief of a step sent back
        for b in res.back.values():
            b["findings"] += "".join(f"\n\n{n} was red too on the train candidate:\n{o}" for n, o, _ in reds if f"{n} on the train candidate:" not in b["findings"] and f"red at {n}" not in b["findings"])
    return res


MAX_SEARCHES = 3  # culprit searches one train makes: the first red, then a rest that is still red, then once more


def _held(res, t_start, row, out, late=False):
    """A rerun that gave no verdict (`ok is None`, or runner trouble: `infra`): no test run is unresolved by tooling; any other is held, never a red. #8309: `late` (past the deadline) or a rerun that timed out is the train's `timeout`, never `cancelled` or `infra`."""
    if row.get("infra") and not late: raise Infra(res, t_start, f"{row['name']}: {row['infra']}", row.get("runner") or "")  # noqa: E701 - runner trouble in a search is never the step's red
    if RERUN_NO_TEST in out:
        row["unresolved_by_tooling"] = True
        raise Tooling(res, t_start, out)
    raise (BaseNotRun if row.get("base_not_run") else BaseRed if row.get("base_red") else OutOfTime)(res, t_start, *(() if late or "the rerun timed out" in out else (out,)))


def _judge(res, keep, reds, names, merge, rung, tid, clock, deadline, t_start, touches_swift, touches, reds_of) -> Result:
    """Every red of the candidate (`reds`: (rung, output, new cases), in RUNG_ORDER) is searched for its step, the culprit goes back, and
    the rest runs again; a rest that is still red is searched again (at most MAX_SEARCHES). Nothing lands while any chain's red stands:
    a flaky Swift red clears only itself."""
    remaining, pending, searches = list(keep), list(reds), 0
    cur = [res.candidate, len(keep)]  # the candidate being judged and how many steps it holds: a rest merge replaces it
    rest_names = names[min(names.index(r[0]) for r in reds if r[0] in names):] if any(r[0] in names for r in reds) else list(names)

    def bisect(name, tail, via=None):
        """The red rung (or `via`, a cheaper one that shows the same red) over prefixes of the remaining steps; the step that turns it red is the culprit."""
        tails, lo, hi = {len(remaining): tail}, 1, len(remaining)
        while lo < hi:
            mid = (lo + hi) // 2
            if over(res, name, clock, deadline):
                return cut(remaining[:lo - 1], remaining[hi - 1])
            c, bad = merge([s["head"] for s in remaining[:mid]])
            if bad:
                res.bisect.append(f"prefix {mid}: does not merge again; stopped")
                return "none", {}, None, True
            res.extra_runs += 1
            r = reds_of([via or name], c, "bisect")
            res.bisect.append(f"prefix {mid}: {'red' if r else 'green'} on {via or name}")
            if r:
                hi, tails[mid] = mid, r[0][1]
            else:
                lo = mid + 1
        culprit = remaining[lo - 1]
        back = {"kind": "red", "why": f"the merge train {tid} is red at {name} with this step in it",
                "findings": f"The merge train {tid} is red at {name} with this step in it.\n{name} on the train candidate:\n{tails[lo]}"}
        return "back", {culprit["key"]: back}, cases(tails[lo]), True

    def find(name, tail, new, touching_of):
        """2026-11-26 (owner: an 88-minute merge is crazy): a red on cases that pass on the base is searched for the step that adds them,
        never by running the whole suite over each prefix: each step that touches it, newest first, alone, running only the new cases; the
        first that fails one goes back. local.train.red-goes-to-its-step: a whole-tests or guards red is searched the same way over the
        steps that touch the failing tests or guards; when none fails alone, the newest of them goes back with the others' names."""
        culprit, others = None, []
        touching = [s for s in remaining if touching_of(s["head"])]
        for s in reversed(touching):
            _stop(res, t_start, deadline, clock)
            if over(res, name, clock, deadline):
                return cut([x for x in remaining if x not in touching], s)
            c, bad = merge([s["head"]])
            if bad:
                continue
            res.extra_runs += 1
            t0 = clock()
            ok, out = rung(name, c, only=sorted(new))
            res.rungs.append(row := _row(rung, name, ok, out, round(clock() - t0, 1), "search", c))
            if ok is None or (ok is False and row.get("infra")):
                _held(res, t_start, row, out, deadline is not None and clock() > deadline)
            res.bisect.append(f"{s['key']} alone, {f'the {len(new)} new case(s)' if new else 'the suites its diff affects'}: {'green' if ok else 'red'}")
            if not ok:
                culprit = s
                break
        if culprit is None and name in ("swift-tests", "whole-tests", "guards") and new and cur[0]:
            # local.train.flaky-cases: every step alone is green on the new cases (train-20261127-082731: 25 minutes, nothing landed, the
            # same flake next train; train-20261203-231432: a timing case of whole-tests). Once more on the full candidate: green there
            # means they are flaky
            _stop(res, t_start, deadline, clock)
            if cur[1] != len(remaining):  # a step went back without a re-run (security): the candidate still holds it
                cur[0], bad = merge([s["head"] for s in remaining])
                cur[1] = len(remaining)
                if bad:
                    res.bisect.append("rest: does not merge without the culprit; stopped")
                    return "none", {}, None, True
            res.extra_runs += 1
            t0 = clock()
            ok, out = rung(name, cur[0], only=sorted(new))
            res.rungs.append(row := credit_dirs(_row(rung, name, ok, out, round(clock() - t0, 1), "flaky", cur[0]), res.rungs))
            if ok is None or (ok is False and row.get("infra")):
                _held(res, t_start, row, out, deadline is not None and clock() > deadline)
            res.bisect.append(f"the {len(new)} new case(s) again on the full candidate: {'green: flaky' if ok else 'red'}")
            if ok:
                if name == "swift-tests":
                    flaky_add(sorted(new), tid)  # the list is the Swift base-red memory
                else:
                    journal.append("flaky", train=tid, rung=name, cases=sorted(new), detail=f"{len(new)} case(s) of {name} red on {tid}'s candidate, "
                                   f"green alone and on a rerun: {', '.join(sorted(new))}"[:600])
                return "flaky", {}, None, True
        if culprit is None and len(keep) == 1:  # local.train.whole-tests-against-base: red on the candidate and not flaky: it is that step's, no search
            culprit = keep[0]
            res.bisect.append(f"{name}: a one-step train: the red is {culprit['key']}'s")
        if culprit is None and name not in ("swift-tests", "ui-smoke") and not touching and len(remaining) > 1:
            # no step alone fails it and none touches it: the rest is split like the candidate (halves, then single steps), never left unresolved
            res.bisect.append(f"no step alone fails the new {'cases' if name != 'guards' else 'guard reds'}: the rest is bisected over prefixes")
            return bisect(name, tail)
        if culprit is None and (name in ("swift-tests", "ui-smoke") or not touching):
            res.bisect.append(f"no {'Swift ' if name in ('swift-tests', 'ui-smoke') else ''}step alone fails the new {'cases' if name != 'guards' else 'guard reds'}: "
                              "they come from the steps together; none is sent back")
            return "none", {}, None, True
        if culprit is None:  # only two (or more) together break it: the newest goes back, naming the others
            culprit, others = touching[-1], [s["key"] for s in touching[:-1]]
            res.bisect.append(f"no step alone fails it: {culprit['key']}, the newest that touches it, goes back naming {', '.join(others) or 'no other'}")
        what = "alone on the land branch fails" if not others else "and " + ", ".join(others) + " together fail"
        which = f"{', '.join(sorted(new))}, which pass on the land branch" if new else f"{name} (no case names were read: see the output)"
        return "back", {culprit["key"]: {"kind": "red", "why": f"the merge train {tid} is red at {name} with this step in it",
                                         "findings": f"The merge train {tid} is red at {name}: this step {what} {which}.\n{name} on the train candidate:\n{tail}"}}, None, True

    base_ok: dict = {}  # rung -> it ran green on the base this train

    def on_base(name, tail, new):
        """local.reliable.compile-red-is-tried-on-base: a build or unit red, or a Swift or whole-tests red naming no case (it did not compile
        or collect), runs once on the base before any step is blamed; only a green base lets the bisect go on, else the train holds."""
        if name in base_ok or not (name in ("build", "unit") or (name in ("swift-tests", "whole-tests") and not (new or cases(tail)))):
            return
        # ponytail: one base run per rung per train; the cross-train memory of local.perf.red-on-base-one-base-run is the upgrade
        _stop(res, t_start, deadline, clock)
        b, bad = merge([])
        t0 = clock()
        ok, out = (None, "the base does not merge") if bad else rung(name, b)
        res.rungs.append(row := _row(rung, name, ok, out, round(clock() - t0, 1), "base", b))
        if ok and row.get("selection") == "no suite affected":  # train-20261207-111304: the base's own diff is empty, so no suite ran
            base_ok[name] = False
            res.bisect.append(f"{name} on the base: no suite ran there, it judges nothing: the search goes on")
            return
        if ok and not row.get("infra"):
            base_ok[name] = True
            res.bisect.append(f"{name} on the base: green: the red is the steps'")
            return
        said = "red too" if ok is False and not row.get("infra") else "not run"
        res.bisect.append(f"{name} on the base: {said}: no step is sent back")
        raise (BaseRed if said == "red too" else BaseNotRun)(res, t_start, f"{name} is {said} on the base")

    def blame(name, tail, new):
        on_base(name, tail, new)
        if name == "security" and (heads := _named_heads(tail)):  # local.train.security-and-perf-once: back to the step that added the line
            backs = {s["key"]: {"kind": "red", "why": f"the merge train {tid}'s security scan names a line this step added",
                                "findings": f"The merge train {tid}'s security scan over its candidate names lines this step added:\n{tail}"}
                     for s in remaining if s["head"] in heads}
            if backs:
                res.bisect.append(f"security: sent back {', '.join(backs)}; the rest go on")
                return "back", backs, None, False
        if name in ("swift-tests", "ui-smoke") and touches_swift is not None:  # never a prefix bisect on Swift (the UI smoke set is a UI build and run per prefix) (train-20261126-192626); local.train.compile-red-bisects-builds-only: a red naming no case but a source error did not compile: its prefixes are built
            return bisect(name, tail, via="swift-compile") if name == "swift-tests" and not (new or cases(tail)) and re.search(r"\.swift:\d+:\d+: error: ", tail) else find(name, tail, new, touches_swift)
        if name in ("whole-tests", "guards") and new and touches is not None:
            return find(name, tail, new, lambda h: touches(name, h, new))
        return bisect(name, tail)

    while pending:
        if searches == MAX_SEARCHES:
            res.bisect.append(f"{searches} culprit searches made and the rest is still red: none of it lands unjudged")
            res.again, res.result = [s["key"] for s in remaining], "unresolved"
            return res
        name, tail, new = pending[0]
        searches += 1
        before = list(remaining)
        kind, backs, same, rerun = blame(name, tail, new)
        if kind in ("none", "cut"):  # `cut`: the whole-tests search ran past its budget (train_budget)
            return settle(res, remaining, backs, pending, tid, kind)
        if kind == "flaky":  # clears its own red only; another chain's red still stands
            pending = pending[1:]
            continue
        res.back.update(backs)
        remaining = [s for s in remaining if s["key"] not in backs]
        if not remaining:
            return res
        if not rerun:
            pending = pending[1:]
            continue
        c, bad = merge([s["head"] for s in remaining])
        if bad:
            res.bisect.append("rest: does not merge without the culprit; stopped")
            res.again, res.result = [s["key"] for s in remaining], "unresolved"
            return res
        cur[0], cur[1] = c, len(remaining)
        res.extra_runs += 1
        pending = reds_of(rest_names, c, "bisect")
        res.bisect.append(f"rest without {', '.join(backs)}: {'red on ' + ', '.join(r[0] for r in pending) if pending else 'green'}")
        if same and before[0]["key"] in backs and pending and pending[0][0] == name and (now := pending[0][2]) and now == same:
            # 2026-11-26, train-20261126-120639: every prefix and the rest were red on the same cases, the land branch's own reds, and the
            # first step was sent back for them (a culprit after a green prefix is proven, so only the first step is doubted). Red with and without the "culprit" alike: no step is to blame, none goes back
            for k in backs:
                del res.back[k]
            res.bisect.append(f"the rest is red on the same cases as the prefix: the red is not {', '.join(backs)}'s; no step is sent back")
            res.again, res.result = [s["key"] for s in before], "unresolved"
            return res
    res.landed, res.result = [s["key"] for s in remaining], ("red" if res.back else "green")
    return res


def search(res: Result, steps: list[dict], new: list[str], merge: Callable, rung: Callable, touches: Callable, clock: Callable = time.time,
           deadline: float | None = None) -> Result:
    """local.ci.red-is-retried-once-and-judged-against-base -> local.train.red-goes-to-its-step: hosted CI's red cases (green on the
    base) are searched on the local runners among the train's cleared steps, as a whole-tests red is."""
    keep = [s for s in steps if s["key"] in res.landed]
    res.landed, res.result, t_start = [], "red", clock()

    def reds_of(names, on, phase):
        for name in names:
            t0 = clock()
            ok, out = rung(name, on)
            res.rungs.append(_row(rung, name, ok, out, round(clock() - t0, 1), phase, on))
            if ok is None:
                raise OutOfTime(res, t_start, out)
            if not ok:
                return [(name, out, cases(out))]
        return []
    try:
        return _judge(res, keep, [("whole-tests", "hosted CI: " + ", ".join(new), frozenset(new))], ["whole-tests"], merge, rung, res.id, clock,
                      deadline, t_start, None, touches, reds_of)
    except OutOfTime as e:
        return _stopped(e, steps, clock)


def _named_heads(out: str) -> set:
    """The heads a train rung's `added by: <head>, <head>` line names (the security scan's findings, by the step that added the line)."""
    line = next((ln[len("added by: "):] for ln in out.splitlines() if ln.startswith("added by: ")), "")
    return {x.strip() for x in line.split(",") if x.strip()}


def cases(out: str) -> frozenset:
    """The failing cases a rung's output names (its `failing: a, b` line, else xcodebuild's own lists); empty when it names none."""
    from fichero_builder import check_tool
    line = next((ln[len("failing: "):] for ln in out.splitlines() if ln.startswith("failing: ")), "")
    named = {x.strip() for x in line.split(", ") if x.strip() and not x.startswith("(")}
    return frozenset(named or check_tool.failing_cases(out))


def _row(rung, name: str, ok, out: str, seconds: float, phase: str, on: str) -> dict:
    """One rung row of the train: what the rung said about itself (`rung.last`: the Swift selection, the base run's seconds), and a
    red's last lines, so a slow or red train can be read from the journal alone (2026-11-26: a 1651 s swift-tests row said nothing)."""
    # a rung's facts are per thread: the Swift chain and the other rungs run at once, and a shared `rung.last` let the Swift selection
    # overwrite the whole-tests dirs, so every owed step was held back as not run (train-20261201-214411: 6 green steps)
    holder = getattr(rung, "facts", rung)
    row = {"name": name, "ok": bool(ok), "seconds": seconds, "phase": phase, "on": on, **(getattr(holder, "last", None) or {})}
    if ok is None:
        row["held"] = True
    if hasattr(holder, "last"):
        holder.last = {}
    if not ok:
        row["tail"] = (out or "")[-800:]
        if named := sorted(cases(out or "")):  # every failed case, not only those the 800 characters keep
            row["tail"] = f"failing: {', '.join(named[:20])}{f' (+{len(named) - 20} more)' if len(named) > 20 else ''}\n" + row["tail"]
    return row


def suites_of(failing: list[str], target: str) -> list[str] | None:
    """The `<target>/<suite>` ids of failing cases (`-[Target.Suite test]`, `Target/Suite/test()`, `Suite/test()`), so the base runs
    only those suites; a name that cannot be read is left out, None when none can (the base then runs the candidate's selection)."""
    out = set()
    for f in failing:
        # train-20261126-192626: xcodebuild's `Failing tests:` list says `Suite.case()`, which no pattern read, so the base never ran
        m = (re.match(r"-\[(?:[\w]+\.)?(\w+) \w+\]$", f) or re.match(r"(?:([\w]+)/)?(\w+)/\w+", f)
             or re.match(r"(?:([\w]+)\.)?(\w+)\.\w+\(", f))
        if not m:  # train-20261207-111304: one Swift Testing display name among readable names left the base not run at all
            continue
        out.add(f"{target}/{m.group(1) if f.startswith('-[') else m.group(2)}")
    return sorted(out) or None


BASE_REDS = "base-reds.json"  # {case: {"first_seen": t, "line": last failure line, "base": sha}}; "_alerted": [cases alerted on]
REPO = [""]  # the engine repo, set by real_runners: where a base red's test file is looked up


def _suite_name(case: str) -> str:
    c = case.removesuffix("()")
    if c.startswith("-["):
        return re.sub(r"^-\[(?:\w+\.)?(\w+) .*$", r"\1", c)
    parts = re.split(r"[/.]", c)
    return parts[-2] if len(parts) >= 2 else c


def _test_file(suite: str) -> str:
    if not REPO[0]:
        return ""
    r = subprocess.run(["git", "-C", REPO[0], "grep", "-l", "-w", "-E", rf"(class|struct|extension) +{suite}", "HEAD", "--", "*.swift"],
                       capture_output=True, text=True)
    return r.stdout.splitlines()[0].removeprefix("HEAD:") if r.returncode == 0 and r.stdout else ""


def hosted_swift_setup(pinned: str | Path, repo: str | Path) -> tuple | None:
    """`[ci].hosted_swift` of the pinned rules: (ci cfg, Hosted) when it is "report" or "rung", None when off (local.throughput.hosted-swift-beside-the-macs)."""
    import tomllib

    from fichero_builder import ci
    f = Path(pinned) / "harness.toml"
    cic = ci.load(tomllib.loads(f.read_text())) if f.is_file() else ci.Cfg()
    return None if cic.hosted_swift == "off" else (cic, ci.Hosted(cic, str(repo)))


def swift_base_run(run: Callable[[bool], dict], said: Callable[[], object]) -> dict:
    """The Swift tests on the base. A run that crashed the test host ("Test crashed with signal", no case judged) rebuilds the base clean
    once (`run(True)`: the runner's derived dir emptied) and runs again before the train gives up on it (train 171253)."""
    r = run(False)
    if r.get("crashed") and not r.get("ok") and not r.get("failing"):
        said()
        r = run(True)
    return r


def _base_red_cases(base: str) -> set:
    """The Swift cases on base-reds.json the train's plan runs (an entry written for another test plan is not one of them) whose recorded
    `base` is this base: an entry last confirmed red on an older base may since have been fixed, and nothing but a base run clears it."""
    import json

    try:
        d = json.loads((journal.STATE / BASE_REDS).read_text())
    except (OSError, ValueError):
        return set()
    return {c for c, v in d.items() if not c.startswith("_") and isinstance(v, dict) and v.get("kind", "swift") == "swift" and v.get("plan", "mac-unit") == "mac-unit" and v.get("base") == base}


def base_reds_seen(known: list[str], only, out: str, base: str, now: float | None = None) -> None:
    """Under the "base-reds" lock, the one _keep_base_reds takes: a nightly write between the read and the write below is not lost."""
    with journal.Lock("base-reds"):
        _base_reds_seen(known, only, out, base, now)


def _base_reds_seen(known: list[str], only, out: str, base: str, now: float | None = None) -> None:
    """local.train.base-reds-named: the land branch's own failing Swift cases, kept with their first-seen time in base-reds.json. A case
    passes on a base whose run covered its suite (`only` names it, or ran everything) and was not failing: it leaves the file, unless the tip run
    wrote it for another test plan (its `plan` is not mac-unit): this run never ran that plan. One
    alert, with a ready fix brief (base-reds-brief.md), for the cases red on the base not alerted yet (at once, #8726)."""
    import json

    now = time.time() if now is None else now
    f = journal.STATE / BASE_REDS
    try:
        d = json.loads(f.read_text())
    except (OSError, ValueError):
        d = {}
    alerted = set(d.pop("_alerted", []))
    ran = {s.split("/")[-1] for s in only} if only else None
    swift = lambda c: not c.startswith("_") and isinstance(d.get(c), dict) and d[c].get("kind", "swift") == "swift" and d[c].get("state", "base-red") == "base-red"  # noqa: E731 - the one list (#7762) holds other kinds too
    for c in list(d):
        if swift(c) and c not in known and d[c].get("plan", "mac-unit") == "mac-unit" and (ran is None or _suite_name(c) in ran):
            del d[c]
            alerted.discard(c)
            if "_migrated" in d:  # the one list: a cleared entry is not copied back in from an old file
                d.setdefault("_cleared", {})[c] = now
    for c in known:
        d.setdefault(c, {"first_seen": now, "line": _failure_line(c, out), "base": base, **({"kind": "swift", "state": "base-red"} if "_migrated" in d else {})})
        d[c]["base"] = base  # red on this base as of now: the listed shortcut trusts an entry only on the base it was last confirmed on
        if not d[c].get("line"):
            d[c]["line"] = _failure_line(c, out)
    due = sorted(c for c in d if swift(c) and c not in alerted)  # #8726: at once
    if due and not reds_on():  # the one list files a fix step an entry instead (local.reds.each-entry-has-a-fix-step-a-cap-and-an-end)
        brief = journal.STATE / "base-reds-brief.md"
        rows = [f"- `{c}` in `{_test_file(_suite_name(c)) or '(file not found)'}`: {d[c].get('line') or '(no failure line read)'}" for c in sorted(d) if swift(c)]
        brief.write_text(f"Fix the Swift tests that fail on the land branch itself (base {base[:9]}); every train has had to leave them out.\n"
                         f"Make each pass, or fix the code it tests; never skip or delete a test.\n\n" + "\n".join(rows) + "\n")
        from fichero_builder import queue
        sw = sorted(c for c in d if swift(c))
        queue.alert("-", "base-reds", f"{len(sw)} Swift case(s) red on the land branch: {', '.join(sw)}"[:500],
                    str(brief), ["retry"])
        alerted |= set(due)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps({**d, "_alerted": sorted(alerted & set(d))}, indent=1))


# local.reds.one-list (#7762, Phase 1): with [train].reds_list, base-reds.json holds every known red of the land branch, of any rung.
# An entry: {first_seen, line, base, plan, kind (pytest|swift|guard), state (base-red|flaky), passes, seen_base, fix}. Entries written
# before the key have no kind: they are Swift base reds. The other three files (pytest-base-reds.json, flaky.json, known-reds.json)
# are copied in at the first load and, while their writers still write them, merged in again at each read (a case cleared from the
# list after its old entry was written is not brought back: `_cleared`). One writer: base_reds_seen and reds_update, under the lock.
REDS: list = [None]  # the loop's current [train] Cfg (queue.reload_rules sets it): reds_on() reads it
OLD_LISTS = (("pytest-base-reds.json", "pytest", "base-red"), ("flaky.json", "swift", "flaky"), ("known-reds.json", "pytest", "base-red"))
LIST_KEYS = ("_alerted", "_cleared", "_migrated", "_bases")


def reds_on() -> bool:
    return REDS[0] is not None and bool(getattr(REDS[0], "reds_list", False))


def kind_of(label: str) -> str:
    return {"swift-tests": "swift", "ui-smoke": "swift", "whole-tests": "pytest", "unit": "pytest", "guards": "guard"}.get(label, label)


def _entries(d: dict) -> dict:
    return {c: v for c, v in d.items() if not c.startswith("_") and isinstance(v, dict)}


def _merge_old(d: dict, now: float) -> dict:
    """Copy the entries of the three old lists that the one list lacks; a count of each, by file."""
    import json
    cleared = d.get("_cleared") or {}
    counts = {}
    for name, kind, state in OLD_LISTS:
        try:
            old = json.loads((journal.STATE / name).read_text())
        except (OSError, ValueError):
            continue
        n = 0
        for c, v in (old.items() if isinstance(old, dict) else ()):
            if c.startswith("_") or c in d or not isinstance(v, dict):
                continue
            seen = float(v.get("first_seen") or v.get("failed_at") or 0) if not isinstance(v.get("first_seen"), str) else 0.0
            if c in cleared and seen <= float(cleared[c]):
                continue
            d[c] = {"first_seen": seen or now, "line": v.get("line", ""), "base": v.get("base", ""), "kind": kind, "state": state,
                    "passes": int(v.get("passes", 0)), "seen_base": v.get("base", ""), "fix": "", **({"issue": v["issue"]} if v.get("issue") else {})}
            n += 1
        counts[name] = n
    return counts


def reds_update(change=None, now: float | None = None) -> dict:
    """The one list, read (and with `change(d)`, changed) under the "base-reds" lock; the first load with the key on copies the old
    lists in once, with one `reds` row `migrated`. Returns the whole dict (entries and the `_` keys)."""
    import json
    now = time.time() if now is None else now
    f = journal.STATE / BASE_REDS
    with journal.Lock("base-reds"):
        try:
            d = json.loads(f.read_text())
        except (OSError, ValueError):
            d = {}
        first = "_migrated" not in d
        counts = _merge_old(d, now)
        for v in _entries(d).values():
            v.setdefault("kind", "swift")
            v.setdefault("state", "base-red")
        if first:
            d["_migrated"] = now
            journal.append("reds", state="migrated", counts=counts, entries=len(_entries(d)),
                           detail=f"the one list of known reds: {len(_entries(d))} entries after copying in " + ", ".join(f"{k} {v}" for k, v in counts.items()))
        if change is not None:
            change(d)
        if first or change is not None or any(counts.values()):
            f.parent.mkdir(parents=True, exist_ok=True)
            tmp = f.with_name(f.name + ".tmp")
            tmp.write_text(json.dumps(d, indent=1))
            tmp.replace(f)
    return d


def reds_entries() -> dict:
    """The entries of the one list (case -> entry); {} with the key off."""
    return _entries(reds_update()) if reds_on() else {}


def _never(case: str) -> bool:
    import fnmatch
    globs = getattr(REDS[0], "reds_never", ()) if REDS[0] is not None else ()
    return any(fnmatch.fnmatch(case, g) for g in globs)


def reds_add(cases, kind: str, state: str, base: str, out: str = "", now: float | None = None) -> list[str]:
    """New entries (or a refreshed `seen_base`); a flaky entry is refused for a `reds_never` case and while the list is over reds_max.
    The cases added."""
    now = time.time() if now is None else now
    added: list[str] = []
    cap = int(getattr(REDS[0], "reds_max", 25) or 25)

    def change(d):
        for c in cases:
            if c in d and isinstance(d[c], dict):
                d[c]["seen_base"] = base or d[c].get("seen_base", "")
                if d[c].get("state") == "flaky":
                    d[c]["passes"], d[c]["failed_at"] = 0, now
                continue
            if state == "flaky" and (_never(c) or len(_entries(d)) >= cap):
                continue
            d[c] = {"first_seen": now, "line": _failure_line(c, out) if out else "", "base": base, "kind": kind, "state": state,
                    "passes": 0, "seen_base": base, "fix": ""}
            added.append(c)
        if added:
            d.setdefault("_cleared", {})
            for c in added:
                d["_cleared"].pop(c, None)
    reds_update(change, now)
    if added:
        journal.append("reds", state="added", kind=kind, list_state=state, base=base, cases=added, detail=f"{len(added)} {state} entr(ies) of {kind}: {', '.join(added)}"[:600])
    return added


def reds_clear(cases, why: str, now: float | None = None) -> list[str]:
    """Entries leave the list (a pass on the land branch, a landing train, a flaky entry's 3 passes); the cases cleared."""
    now = time.time() if now is None else now
    gone: list[str] = []

    def change(d):
        for c in cases:
            if c in d and not c.startswith("_"):
                del d[c]
                gone.append(c)
                d.setdefault("_cleared", {})[c] = now
    reds_update(change, now)
    if gone:
        journal.append("reds", state="cleared", cases=gone, detail=f"{len(gone)} entr(ies) left the list ({why}): {', '.join(gone)}"[:600])
    return gone


JUDGE = threading.local()  # the rung's judge says what it subtracted and whether it ran the base: the rung row and the train row carry it


def _judged(known: int = 0, base_runs: int = 0) -> None:
    JUDGE.known_reds = getattr(JUDGE, "known_reds", 0) + known
    JUDGE.base_runs = getattr(JUDGE, "base_runs", 0) + base_runs


FLAKY = "flaky.json"  # {case: {"passes": trains in a row it did not fail, "failed_at": time it last failed}}
FLAKY_CLEAR = 3


def _flaky_file():
    return journal.STATE / FLAKY


def _flaky() -> dict:
    import json
    try:
        return json.loads(_flaky_file().read_text())
    except (OSError, ValueError):
        return {}


def _flaky_save(d: dict) -> None:
    import json
    _flaky_file().parent.mkdir(parents=True, exist_ok=True)
    _flaky_file().write_text(json.dumps(d, indent=1))


def flaky_add(cases: list[str], tid: str) -> None:
    """local.train.flaky-cases: red on the candidate, green alone and green again on it: one `flaky` row, the cases listed."""
    if reds_on():  # local.reds.one-list: a flaky entry (never for a reds_never case, never past reds_max: then the case is the train's red)
        kept = set(reds_add(cases, "swift", "flaky", "")) | (set(cases) & set(reds_entries()))
        cases = [c for c in cases if c in kept]
        if not cases:
            return
    d = _flaky()
    for c in cases:
        d[c] = {"passes": 0, "failed_at": time.time()}
    _flaky_save(d)
    journal.append("flaky", train=tid, cases=cases, detail=f"{len(cases)} case(s) red on {tid}'s candidate, green alone and on a rerun: "
                   f"counted as base reds until they pass {FLAKY_CLEAR} trains in a row: {', '.join(cases)}"[:600])


def flaky_seen(failing) -> set:
    """The listed flaky cases; those failing now start their streak again."""
    if reds_on() and (again := [c for c, v in reds_entries().items() if c in set(failing) and v.get("state") == "flaky"]):
        reds_add(again, "swift", "flaky", "")  # failing again: its streak starts over
    d = _flaky()
    hit = [c for c in failing if c in d]
    for c in hit:
        d[c] = {"passes": 0, "failed_at": time.time()}
    if hit:
        _flaky_save(d)
    return set(d)


def flaky_passed(since: float) -> None:
    """After a train that ran swift-tests: each listed case that did not fail since `since` passed one more train; FLAKY_CLEAR leaves the list."""
    if reds_on():  # the one list's flaky entries pass too, and leave after FLAKY_CLEAR in a row
        done: list[str] = []

        def change(dd):
            for c, v in _entries(dd).items():
                if v.get("state") == "flaky" and float(v.get("failed_at", v.get("first_seen", 0))) < since:
                    v["passes"] = int(v.get("passes", 0)) + 1
                    if v["passes"] >= FLAKY_CLEAR:
                        done.append(c)
        reds_update(change)
        if done:
            reds_clear(done, f"flaky: passed {FLAKY_CLEAR} trains in a row")
    d = _flaky()
    if not d:
        return
    for c in list(d):
        if d[c].get("failed_at", 0) < since:
            d[c]["passes"] = d[c].get("passes", 0) + 1
            if d[c]["passes"] >= FLAKY_CLEAR:
                del d[c]
    _flaky_save(d)


def swift_selection_label(sel: list[str] | None, files: list[str], cfg, contract: bool) -> str:
    """The swift-tests rung row's `selection`: `no suite affected` for [] (0098c4a2's 5.2 s green read as a whole-suite pass),
    `N suite(s)` for a list, `whole: <why>` for None."""
    from fichero_builder import check_tool
    if sel == []:
        return "no suite affected"
    if sel:
        return f"{len(sel)} suite(s)"
    return f"whole: {check_tool.swift_whole_why(files, cfg, contract) or f'more than {check_tool.SWIFT_SELECT_MAX} suites'}"


def swift_judge(r: dict, out: str, base: str, target: str, run_base: Callable[[list[str]], dict], selection: list[str] | None = None,
                time_left: float | None = None) -> tuple[bool | None, str, dict]:
    """A red swift-tests run on the candidate, judged on the base over the failing cases' suites ONLY (train-20261126-161601: no
    suite read from the names, the base re-ran the candidate's 296 suites for 865 s and the train timed out). No name read, a name
    no suite can be read from, or no [check].swift_test_target: the base never runs the failing cases and the red says `see tail`.
    Then, or when the run was cut early (train-20261203-214318), the base runs the candidate's SAME `selection` once when it is a list
    of at most SWIFT_SELECT_MAX suites and `time_left` is more than the candidate's run took, judged by against_base over the cases
    that ran and failed: every one failing there too is a base red (ok None, `base_red`: no step is sent back); a case that passes
    there, or a base that could not run or was itself cut early, leaves the red standing.
    (ok, output, the rung row's facts: failures, base_selection, base_seconds, base_red)."""
    from fichero_builder import check_tool
    failing = list(r["ran_failing"] if "ran_failing" in r else r.get("failing") or [])  # cut early: only the cases that ran and failed
    facts: dict = {"failures": int(r.get("failures") or len(failing))}
    suites = suites_of(failing, target) if failing and target else None
    wide = bool(failing and (not suites or r.get("early")) and selection and len(selection) <= check_tool.SWIFT_SELECT_MAX
                and (time_left is None or time_left > float(r.get("seconds") or 0)))
    if not suites and not wide:
        why = "no case names" if not failing else "no [check].swift_test_target" if not target else "a failing name names no suite"
        return False, f"swift-tests: {why}, see tail: the base is not run\n{out[-2800:]}", facts  # the first line survives: the search reads it
    run = list(selection) if wide else suites

    def timed() -> dict:
        t0 = time.time()
        try:
            b = run_base(run)
            if b.get("early") and not b.get("ran_failing"):  # cut before any case failed: it judges nothing
                return {"ok": False}
            # a base cut early judges by the cases that ran and failed there (train-20261207-111304: a 386 s base run read as not run);
            # against_base never keeps it as covering `run`, which would hide base reds (review of #6589)
            return {**b, "failing": b["ran_failing"]} if "ran_failing" in b else b
        finally:
            facts.update(base_seconds=round(time.time() - t0, 1), base_selection=f"{len(run)} suite(s)")
    ok, said = against_base(failing, out, base, timed, run)
    if ok is None:  # local.reliable.base-not-run-holds-the-train
        facts["base_not_run"] = True
    if not wide:
        return ok, said, facts
    why = "the run ended early" if r.get("early") else "no suite read from the failing names"
    if ok is None:
        return None, f"swift-tests: {why}, see tail: the base could not run the same {len(run)} suite(s): the rung is held\n{out[-2700:]}", facts
    if ok:
        return None, (f"swift-tests: {why}: red on the base {base[:9]} too over the same {len(run)} suite(s), every failing case fails "
                      f"there: the land branch is red, no step is sent back\n{out[-2600:]}"), {**facts, "base_red": True}
    return False, said, facts


def _covered_known(folder, prefix: str, only) -> list[str] | None:
    """The failing cases of the base runs kept under `prefix` when together they ran every suite of `only` (a run of everything
    covers any batch); None when some suite was never run on this base, so the base runs it. A case red on the base is thus judged
    once per base sha, whichever batch met it first."""
    import json
    failing: set = set()
    covered: set = set()
    for g in sorted(folder.glob(f"{prefix}*.json")):
        try:
            d = json.loads(g.read_text())
            suites = d["suites"]
            failing |= set(d["failing"])
        except (OSError, ValueError, KeyError):
            continue
        if not suites and g.name.endswith("-all.json"):
            return sorted(failing)
        covered |= {x.split("/")[-1] for x in suites}
    if only and {x.split("/")[-1] for x in only} <= covered:
        return sorted(failing)
    return None


def against_base(failing: list[str], out: str, base: str, run_base: Callable[[], dict], only: list[str] | tuple = (), label: str = "swift-tests") -> tuple[bool, str]:
    """The train's swift-tests judged like red-on-base: red only for the cases that fail on the candidate and pass on the base. The
    base's failing cases are run once per base sha and kept (`swift-base-<sha>.json` in the state dir); a base that could not be run
    or does not compile judges nothing: ok None, the rung is held (local.reliable.base-not-run-holds-the-train). 2026-11-26: the land branch's own known reds (#7095) made
    every train red for hours."""
    import json

    import hashlib
    sel = hashlib.sha256("\n".join(sorted(only)).encode()).hexdigest()[:12] if only else "all"  # the base runs the same selection
    f = journal.STATE / f"{'swift' if label == 'swift-tests' else label}-base-{base}-{sel}.json"
    flaky = flaky_seen(failing)  # local.train.flaky-cases: counted like the base's own reds
    early = False
    on_list: set = set()
    if reds_on():  # local.reds.only-new-reds-fail-a-train (#7762): (1) a failing case on the one list is not the train's
        on_list = set(failing) & set(reds_entries())
        if on_list and not set(failing) - on_list:
            _judged(known=len(on_list))
            journal.append("train", state="known-reds", base=base, rung=label, cases=sorted(on_list), base_runs=0,
                           detail=f"{label}: every failing case is on the one list of known reds: no base run")
            return True, f"{label}: green against the list: its {len(failing)} failing case(s) are known reds of the land branch (no base run)"
        _judged(known=len(on_list))
    try:
        known = json.loads(f.read_text())["failing"]
    except (OSError, ValueError, KeyError):
        known = _covered_known(f.parent, f"{'swift' if label == 'swift-tests' else label}-base-{base}-", only)  # another batch's run on this base
        listed = _base_red_cases(base) if label == "swift-tests" else set()
        if known is None and failing and set(failing) <= listed:
            known = sorted(set(failing))  # every failing case is already on base-reds.json: base reds without a base run
            journal.append("train", state="base-reds-listed", base=base, cases=known, detail=f"{label}: every failing case is on {BASE_REDS}: no base run")
            base_reds_seen(sorted(listed), (), out, base)  # nothing is cleared (no base ran), the two-hour alert still fires
            early = True  # judged from the list: never kept as this base's own run
        if known is None:
            b = run_base()
            _judged(base_runs=1)
            if not b.get("ok") and not b.get("failing"):  # local.reliable.base-not-run-holds-the-train: held, never the step's red
                why = next(iter((b.get("stdout_tail") or "").strip().splitlines()), "")[:300]  # #7730: the reason, e.g. the build lock
                journal.append("train", state="base-not-run", base=base, detail=f"{label}: the base run did not run: {len(failing)} red case(s) not judged" + (f" ({why})" if why else ""))
                return None, f"{label}: the base {base[:9]} did not run: it judges nothing, the rung is held and no step is sent back" + (f" ({why})" if why else "") + f"\n{out[-2700:]}"
            known = [] if b.get("ok") else b["failing"]
            early = bool(b.get("early"))  # judged this once, never kept: it did not run every suite of `only`
            if not early:
                journal.STATE.mkdir(parents=True, exist_ok=True)
                f.write_text(json.dumps({"failing": known, "suites": sorted(only)}))
    if label == "swift-tests" and not early:
        base_reds_seen(known, only, out, base)
    elif reds_on() and not early and (red_there := sorted(set(failing) & set(known) - on_list)):  # (3) the base's answer joins the list
        reds_add(red_there, kind_of(label), "base-red", base, out)
    on_base = sorted(set(failing) & set(known))
    known = sorted(set(known) | flaky | on_list)
    new = sorted(set(failing) - set(known))
    if not new:
        journal.append("train", state="base-reds", base=base, cases=on_base,
                       detail=f"{len(failing)} failing case(s), every one failing on the base too: {', '.join(on_base)}"[:600])
        return True, f"{label}: green against the base {base[:9]}: its {len(failing)} failing case(s) fail on the base too (known reds)"
    head = (f"RED: {len(new)} case(s) fail on the candidate and pass on the base {base[:9]} ({len(set(failing) & set(known))} known base reds left out)\n"
            f"failing: {', '.join(new)}\n")
    return False, head + out[-max(500, 3000 - len(head)):]  # the head is never cut: the step search reads its `failing:` line (192626)


def guards_against_base(cand: dict, run_base: Callable[[list[str]], dict]) -> tuple[bool, str]:
    """local.train.guards-on-candidate: the guards the train's combined diff touches, judged on its candidate; a guard red there counts
    only when it is green on the train's base (`run_base(names)` runs just those there). Two steps each green alone that break a
    guard together make the train red at `guards`, which the same-file rule used to stop by never checking them at once."""
    reds = [x["name"] for x in cand.get("results") or [] if not x.get("ok")]
    if reds_on() and (passed := [f"guard:{x['name']}" for x in cand.get("results") or [] if x.get("ok") and not x.get("skipped")]):
        if gone := sorted(set(passed) & set(reds_entries())):  # local.reds.listed-cases-still-run: it ran and passed
            reds_clear(gone, "the guard passed on a train's candidate")
    if cand.get("ok") or not reds:
        return True, f"guards: {sum(1 for x in cand.get('results') or [] if not x.get('skipped'))} run on the candidate, green"
    listed = {n for n in reds if f"guard:{n}" in reds_entries()} if reds_on() else set()  # local.reds.only-new-reds-fail-a-train
    _judged(known=len(listed))
    rest = [n for n in reds if n not in listed]
    if not rest:
        return True, f"guards: {', '.join(reds)} red on the candidate and on the one list of known reds (no base run)"
    on_base = {x["name"] for x in run_base(rest).get("results") or [] if not x.get("ok")} | listed
    _judged(base_runs=1)
    if reds_on() and (red_there := sorted(on_base - listed)):
        reds_add([f"guard:{n}" for n in red_there], "guard", "base-red", "")
    new = [n for n in reds if n not in on_base]
    if not new:
        return True, f"guards: {', '.join(reds)} red on the candidate and on the base too (the land branch's own)"
    tails = "\n".join(f"{x['name']}: {((x.get('stdout_tail') or '') + (x.get('stderr_tail') or '')).strip()[-600:]}"
                      for x in cand["results"] if x.get("name") in new)
    return False, f"RED: {len(new)} guard(s) red on the candidate and green on the base\nfailing: {', '.join(new)}\n{tails}"[-3000:]


def whole_dirs(files: list[str], cfg, owed=()) -> tuple:
    """The whole-tests selection of a train: the dirs its diff maps to and every test its steps owe (local.train.whole-tests-against-base)."""
    from fichero_builder import check_tool
    return tuple(sorted({*check_tool._whole_tests(files, cfg), *owed}))


def swift_changed(files: list[str], build_paths: tuple) -> bool:
    return bool(build_paths) and any(f.startswith(tuple(build_paths)) for f in files)


def names_for(files: list[str], build_paths: tuple, ui_required: Callable[[list[str]], bool], whole: tuple = (), scans: bool = False, ui_smoke: bool = False, area: str = "", core: tuple = (), core_run: bool = False, route: package_only.Route | None = None) -> list[str]:
    """The rungs a train over `files` runs: the Swift build and tests when Swift changed (`core`: the local Swift packages; `core_run`, from check_tool.swift_core_required: the diff owes `swift test` there, host-less, and counts as an app change only for the files outside them: local.tests.core-first), the UI pass when the segment editor did, the
    whole-tests dirs its steps owe when there are any, the UI smoke set (`ui_smoke`) beside the Swift build, the unit tier always, and with `scans` the security scanners, last. Perf never runs on a train (#8256)."""
    if area == "docs":  # no build, Swift tests, UI, unit tier or perf: the guards its diff touches, the scanners (a token in a .md) and the whole-tests dirs its paths map to
        return [n for n in RUNG_ORDER if n == "guards" or (n == "whole-tests" and bool(whole)) or (n == "security" and scans)]
    swift = work.app_changed([f for f in files if not f.startswith(tuple(p + "/" for p in core))], build_paths)
    return [n for n in RUNG_ORDER if n in ("guards", "unit") or (n == "build" and (route.build or route.red if route is not None and route.kind != "app" else swift_changed(files, build_paths))) or (n == "swift-core" and core_run) or (n == "swift-tests" and swift) or (n == "ui" and ui_required(files)) or (n == "ui-smoke" and swift and ui_smoke)
            or (n == "whole-tests" and bool(whole)) or (n == "security" and scans)]


def _git(repo, *args, cwd=None) -> subprocess.CompletedProcess:
    from fichero_builder import land_tool
    return subprocess.run([land_tool.GIT, "-C", str(cwd or repo), "-c", "user.name=fichero-builder-imac[bot]", "-c", "user.email=365710536+fichero-builder-imac[bot]@users.noreply.github.com", *args], capture_output=True, text=True)


def git_merge(repo, base: str, heads: list[str], ref: str, generated: tuple = (), rebake: Callable | None = None, tid: str = "") -> tuple[str, dict]:
    """Merge `heads` one by one onto `base` in a throwaway worktree of `repo`; a head that conflicts is aborted and named with its files.
    Returns the candidate sha (kept at `ref`) and {head: conflict text}. A conflict in only `generated` files (the contract identity)
    takes the train side, and `rebake(merge sha) -> {path: text} | None` re-bakes them into the merge commit; one `rebake` row
    (2026-11-26/27: kg-store 3.1, kg-readable 2.3, files-batch were each sent back for the identity files alone)."""
    with journal.Lock("train-worktree", what="the engine repo's train worktrees"):  # #8425: two trains' worktree add/remove and merges never overlap (index.lock)
        wt = tempfile.mkdtemp(prefix="train-")
        conflicts: dict = {}
        try:
            r = _git(repo, "worktree", "add", "--detach", wt, base)
            if r.returncode:
                raise RuntimeError(f"no worktree for the train candidate: {r.stderr.strip()[-300:]}")
            for h in heads:
                m = _git(repo, "merge", "--no-ff", "--no-edit", "-m", f"train: merge {h[:9]}", h, cwd=wt)
                if m.returncode:
                    files = _git(repo, "diff", "--name-only", "--diff-filter=U", cwd=wt).stdout.split()
                    if files and rebake is not None and set(files) <= set(generated) and _rebaked(repo, wt, h, files, rebake, tid):
                        continue
                    if files and set(files) <= set(GUARD_DATA_REGEN) and _regenerated(repo, wt, h, files, tid):
                        continue
                    conflicts[h] = (f"merging {h[:9]} onto the train's earlier steps conflicts in: {', '.join(files) or '(unknown)'}\n"
                                    "Those steps have not landed: never merge, pull or cherry-pick another lane's branch to resolve this. Keep "
                                    "only this step's own commits on origin's land branch; once they land, rebase onto it and resolve there.\n"
                                    f"{(m.stdout + m.stderr).strip()[-600:]}")
                    _git(repo, "merge", "--abort", cwd=wt)
            cand = _git(repo, "rev-parse", "HEAD", cwd=wt).stdout.strip()
            _git(repo, "update-ref", ref, cand)
            return cand, conflicts
        finally:
            _git(repo, "worktree", "remove", "--force", wt)
            shutil.rmtree(wt, ignore_errors=True)
            _git(repo, "worktree", "prune")


GUARD_DATA_REGEN = {  # #9176 (#6891, first slice): guard data rewritten by its own guard on the merged candidate, never merged by hand. ponytail: a table; upgrade: [check] names it
    "scripts/check_python_file_size_ratchet_baseline.json": ("scripts/check_python_file_size_ratchet.py", "--generate"),
    "scripts/check_spec_milestones_known.json": ("scripts/check_spec_milestones.py", "--write"),
}


def _regenerated(repo, wt: str, h: str, files: list[str], tid: str) -> bool:
    """A merge that conflicts only in guard data: the train side taken and committed, then each file regenerated by its guard from the merged
    sources and amended in. False (the merge undone, the conflict stands) when a guard fails or a regenerated file holds anything neither
    side had (an added entry, a raised count: `autofix.within`). One `regen` row."""
    from fichero_builder import autofix
    both = {f: [t for r in (":2", ":3") if (t := _git(repo, "show", f"{r}:{f}", cwd=wt).stdout)] for f in files}  # :2 ours, :3 theirs
    _git(repo, "checkout", "--ours", "--", *files, cwd=wt)
    _git(repo, "add", "--", *files, cwd=wt)
    if _git(repo, "commit", "-q", "--no-edit", "-m", f"train: merge {h[:9]}", cwd=wt).returncode:
        _git(repo, "merge", "--abort", cwd=wt)
        return False
    why = ""
    for f in files:
        script, flag = GUARD_DATA_REGEN[f]
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        r = subprocess.run([sys.executable, script, flag], cwd=wt, capture_output=True, text=True, env=env, timeout=300)
        text = r.stdout if flag == "--generate" else Path(wt, f).read_text()
        try:
            ok = r.returncode == 0 and autofix.within(json.loads(text), [json.loads(t) for t in both[f]])
        except ValueError:
            ok = False
        if not ok:
            why = f"{script} {flag} {'failed' if r.returncode else 'wrote more than either side held'}"
            break
        Path(wt, f).write_text(text if text.endswith("\n") else text + "\n")
    if why:
        _git(repo, "reset", "-q", "--hard", "HEAD^1", cwd=wt)
        journal.append("regen", train=tid, head=h, files=files, ok=False, detail=f"{why}: the conflict stands"[:300])
        return False
    _git(repo, "add", "--", *files, cwd=wt)
    _git(repo, "commit", "-q", "--amend", "--no-edit", cwd=wt)
    journal.append("regen", train=tid, head=h, files=files, ok=True, detail="guard data regenerated on the candidate by its own guard, not merged")
    return True


def _rebaked(repo, wt: str, h: str, files: list[str], rebake: Callable, tid: str) -> bool:
    """The train side of each conflicted generated file, the merge committed, then re-baked from the merged sources and amended in.
    False (the merge undone, the conflict stands) when the re-bake could not run."""
    _git(repo, "checkout", "--ours", "--", *files, cwd=wt)
    _git(repo, "add", "--", *files, cwd=wt)
    if _git(repo, "commit", "-q", "--no-edit", "-m", f"train: merge {h[:9]}", cwd=wt).returncode:
        _git(repo, "merge", "--abort", cwd=wt)
        return False
    merged = _git(repo, "rev-parse", "HEAD", cwd=wt).stdout.strip()
    try:
        baked = rebake(merged)
    except Exception as e:  # noqa: BLE001 - a re-bake that cannot run is the conflict as before, never a lost train
        baked, why = None, f"{type(e).__name__}: {e}"
    else:
        why = getattr(rebake, "why", "") or "the re-bake did not run"
    if not baked:
        _git(repo, "reset", "-q", "--hard", "HEAD^1", cwd=wt)
        journal.append("rebake", train=tid, head=h, files=files, ok=False, detail=f"{why}: the conflict stands"[:300])
        return False
    for f, text in baked.items():
        Path(wt, f).write_text(text)
    _git(repo, "add", "--", *baked, cwd=wt)
    _git(repo, "commit", "-q", "--amend", "--no-edit", cwd=wt)
    journal.append("rebake", train=tid, head=h, files=files, ok=True, detail="the train's generated files taken and re-baked into the merge")
    return True


def drop_refs(repo, tid: str) -> None:
    """Delete the `refs/train/<tid>-*` refs git_merge wrote: a ref pins its commits against gc, and nothing reads one after the train."""
    for ref in _git(repo, "for-each-ref", "--format=%(refname)", f"refs/train/{tid}-*").stdout.split():
        _git(repo, "update-ref", "-d", ref)


def _writable(tree) -> None:
    """Every directory and file of a scratch tree writable by the jailed worker (the `.git` link file is left alone)."""
    for d, dirs, files in os.walk(tree):
        os.chmod(d, os.stat(d).st_mode | 0o777)
        for f in files:
            p = os.path.join(d, f)
            if not os.path.islink(p) and f != ".git":
                os.chmod(p, os.stat(p).st_mode | 0o666)


def real_runners(repo, branch: str, pinned: str, tid: str, deadline: float | None = None, base: str = "", scans: bool = False, area: str = "",
                 infra: bool = False, python_at_once: bool = False, owed: dict | None = None, guard_data: dict | None = None):
    """(merge, rung, rungs_for) over the engine repo, as the ladder runs them: jailed, in a scratch tree of the candidate. `rung` carries
    `touches_swift(head)` for the Swift search; a swift-tests run is cut at `deadline`. `infra` ([train].infra_is_not_red): every command of a
    rung ends at `deadline` (its process group killed), no engine test falls back to this Mac, and a rung that proved nothing returns
    False with `infra` and `runner` in its facts (`rung(.., retry=True)` is the second try, on a runner the first one did not use).
    `guard_data`: head -> the guard DATA files the manager approved for that step (queue.guard_data_for), kept as the candidate's copy
    at `guards` (#7728)."""
    from fichero_builder import check_tool, hosted_swift, hosted_whole, jail, land_tool, machines, xctestplan
    from fichero_builder.train_files import already_present, files_changed
    cfg = check_tool.load(pinned)
    REPO[0] = str(repo)
    hosted = hosted_swift_setup(pinned, repo)
    base = base or land_tool.resolve_branch(repo, branch)  # a second train's base is the first one's candidate
    n = [0]

    def merge(heads):
        n[0] += 1
        cand, bad = git_merge(repo, base, heads, f"refs/train/{tid}-{n[0]}", tuple(cfg.generated), rebake if cfg.rebake else None, tid)
        if cand:
            CAND.setdefault(tid, cand)
        return cand, bad

    def rebake(merged: str) -> dict | None:
        """[check].rebake and [check].regen over the merge, jailed in a scratch tree as the rungs run; the generated files it left."""
        j = jail.load(pinned)
        if j is not None:
            j.require()
        check_tool._jail_enter(j)
        check_tool._KEY[0] = f"train {tid} rebake"
        tree = None
        try:
            tree = check_tool._scratch_tree(repo, merged, pinned, cfg, overlay=False, since=base)
            # 2026-11-27 10:46: the tree is the owner's checkout, read-only to the jailed worker; sync_openapi_schema.sh could not write
            # tests/contracts/openapi.json, so the re-bake "did not run" and the conflict stood. This throwaway tree is the worker's to write
            # ponytail: world-writable for the run's minutes; the files it yields are only generated ones, checked again by the train's rungs
            _writable(tree)
            py = cfg.python or "python3"
            lines = [" ".join(shlex.quote(py if x == "{python}" else x) for x in cfg.rebake),
                     *(x.replace("{python}", shlex.quote(py)) for x in cfg.regen)]
            for i, line in enumerate(lines):
                r = check_tool._run(f"rebake-{i}", ["bash", "-c", line], tree, 600, cfg, {"FICHERO_PYTHON_BIN": py})
                if not r.get("ok"):
                    rebake.why = (f"the re-bake's command {i + 1} failed (exit {r.get('exit_code')}): {line[:160]}: "
                                  f"{(r.get('stderr_tail') or r.get('stdout_tail') or '').strip()[-400:]}")
                    return None
            rebake.why = ""
            return {f: Path(tree, f).read_text() for f in cfg.generated if Path(tree, f).is_file()}
        finally:
            check_tool._jail_exit()
            if tree:
                check_tool.drop_tree(repo, tree)

    def files_over(cand: str) -> list[str]:
        return _git(repo, "diff", "--name-only", f"{base}...{cand}").stdout.split()

    def left() -> float | None:
        return None if deadline is None else max(60.0, deadline - time.time())

    facts = threading.local()

    canary = {}  # local.check.swift-canary: the runners' canary threads, started with the train's first rung, joined before the Swift rung routes

    def mark_infra(why: str, runner: str = "", final: bool = False) -> None:
        """The rung's row says it proved nothing; its runner is skipped (check_tool._DEAD) until the probe finds it back. `final`: its own
        retry on another runner is spent, so the train ends `infra` without a second one."""
        facts.last = {**getattr(facts, "last", {}), "infra": why, "runner": runner, **({"infra_final": True} if final else {})}
        for x in filter(None, runner.split(",")):
            runner_wait.dead(check_tool._DEAD, x, why[:300])  # #8559: the next rung's NOT RUN names it

    def rung(name, cand, only=(), retry=False):
        """rung_once, or its green of an earlier train on the same tree (local.train.green-rungs-are-not-run-twice, #7762)."""
        key = ""
        if cfg.reuse_train_greens and name in REUSED_RUNGS and not only and not retry and not tid.startswith("tip-"):
            tree_sha = _git(repo, "rev-parse", f"{cand}^{{tree}}").stdout.strip()
            if tree_sha:
                key = hashlib.sha256("\n".join((name, base, tree_sha, *sorted(heads_now), repr(cfg), str(scans), area, pinned)).encode()).hexdigest()
        if key and (hit := check_tool._state_json_read(TRAIN_GREENS, {}).get(key)) and (name != "whole-tests" or hit.get("dirs")):  # no coverage evidence stored: run fresh
            facts.last = {"reused": hit["train"], **{k: hit[k] for k in GREEN_EVIDENCE if k in hit}}  # local.train.green-rungs-are-not-run-twice: the reused green owes what the run it reuses covered
            journal.append("train", id=tid, state="rung-reused", rung=name, of=hit["train"], detail=f"{name} was green on the same tree, base, steps and rules in {hit['train']} at {hit['ts']}: not run again")
            return True, f"{name}: reused: green on the same tree, base, steps and rules in {hit['train']} at {hit['ts']}"
        JUDGE.known_reds, JUDGE.base_runs = 0, 0
        ok, said = rung_once(name, cand, only, retry)
        if reds_on() and (JUDGE.known_reds or JUDGE.base_runs):  # local.reds.only-new-reds-fail-a-train: the rung row says what it subtracted
            facts.last = {**getattr(facts, "last", {}), "known_reds": JUDGE.known_reds, "base_runs": JUDGE.base_runs}
        if key and ok is True and not getattr(facts, "last", {}).get("infra"):
            with journal.Lock("train-greens", what="writing train-greens.json"):  # rungs run on threads: read-modify-write as one step
                greens = {**check_tool._state_json_read(TRAIN_GREENS, {}), key: {"train": tid, "rung": name, "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), **{k: v for k, v in getattr(facts, "last", {}).items() if k in GREEN_EVIDENCE}}}
                check_tool._state_json_write(TRAIN_GREENS, dict(list(greens.items())[-TRAIN_GREENS_KEPT:]))
        return ok, said

    def hosted_run(cand: str, sel: list | None) -> dict:
        """The candidate's Swift check on swift-shards.yml (pushed to its own branch, read, deleted); only `sel`'s suites are judged (None: all)."""
        cic, h = hosted
        br = f"hosted-swift/{tid}"  # no workflow listens on this prefix: a push must not start tests.yml again
        if err := h.push(cand, br):
            return hosted_swift.empty("error", f"push of {br} failed: {err}")
        try:
            wait_s = cic.wait_min * 60 if deadline is None else min(cic.wait_min * 60, left() or 0)
            return hosted_swift.check(h, cand, branch, _base_red_cases(base), sel, dispatch_ref=branch, wait_s=wait_s)
        finally:
            h.delete(br)
    hosted_pick = lambda cand, sel: hosted_swift.via_swift_yml(repo, pinned, tid, base, cand, branch, sel, _base_red_cases(base), cfg) if hosted[0].hosted_swift == "report-yml" else hosted_run(cand, sel)  # noqa: E731

    def rung_once(name, cand, only=(), retry=False):
        facts.last = {}
        check_tool.TRAIN_LIMIT.base = base  # the build keeps one derived dir across trains; the base's project file decides when it is cleaned
        if infra or python_at_once:
            check_tool.TRAIN_LIMIT.at, check_tool.TRAIN_LIMIT.no_local = deadline, True
        if name == "swift-tests" and "t" in canary and canary["t"].is_alive():
            # #7273: twice the canary's limit (its lock wait, then its run), never past the train's deadline; a canary still out is
            # a row, and the rung routes on the last canary records
            wait = 2 * cfg.swift_canary_limit_s if deadline is None else max(0.0, min(2 * cfg.swift_canary_limit_s, deadline - time.time()))
            canary["t"].join(wait)
            if canary["t"].is_alive():
                journal.append("check", state="canary-late", rung="swift-tests", id=tid,
                               detail=f"{canary['t'].name} still running after {wait:g} s: swift-tests routes on the last canary records")
        j = jail.load(pinned)
        if j is not None:
            j.require()
        check_tool._jail_enter(j)
        check_tool._KEY[0] = f"train {tid} {name}"
        files, tree, side, r = files_over(cand), None, None, None
        try:
            # a check-path file the candidate only made stricter (allowlist or guard-baseline entries removed) is the candidate's copy,
            # as in the step's own ladder; a grown one stays pinned (2026-11-27 train 192930: seg-finish's shrunk baseline was replaced
            # by the pinned copy and its stale entries failed check_spec_app_evidence)
            stricter = check_tool.stricter_files(repo, base, cand, cfg, pinned) if name == "guards" else ()
            if name == "guards":  # a known-gap row for an endpoint this candidate adds is the candidate's, not the pinned copy (#7196)
                stricter += tuple(f for f in check_tool.new_route_gap_files(repo, base, cand, cfg, pinned) if f not in stricter)
            data = approved_data(cand) if name == "guards" else ()  # #7728: as the step's own ladder judged it
            tree = check_tool._scratch_tree(repo, cand, pinned, cfg, overlay=(name not in ("unit", "whole-tests")), data_from_head=data, stricter_from_head=stricter, lazy=name == "unit" or (name == "whole-tests" and not only), since=base)  # the step search reads its tree here, on this Mac: not lazy
            if name == "whole-tests" and only:  # the step search: the whole file of each named case, on one step alone
                from fichero_builder import ci
                r = check_tool.rerun_files(tree, check_tool._whole_tests(files, cfg), list(only), cfg, 1800, place_anywhere=reds_on())
                said = "\n".join((x.get("stdout_tail") or "") for x in r["runs"])[-3000:]
                named = set(ci.failing(said))
                if r.get("placed"):  # local.reds.case-ids-are-placed: the ids as the placed run names them
                    only = tuple(r["placed"].get(i.split("::")[0], i.split("::")[0]) + i[len(i.split("::")[0]):] for i in only)
                if r["unplaced"]:
                    return None, f"whole-tests: NOT RUN: no whole-tests dir or tree path holds {', '.join(r['unplaced'])}"
                if r["ok"]:
                    return (None, f"whole-tests: NOT RUN: {RERUN_NO_TEST}\n{said[-600:]}") if INFRA_WORDS.search(said) else (True, said)
                if r["timed_out"]:
                    return None, f"whole-tests: NOT RUN: the rerun timed out\n{said[-600:]}"
                if named & set(only):
                    return False, said
                if not named:
                    return (None, f"whole-tests: NOT RUN: {RERUN_NO_TEST}\n{said[-600:]}") if INFRA_WORDS.search(said) else (False, said)
                # only other cases are red: the selected ones count as passing only when the output shows each of them passed
                if all(f"PASSED {i}" in said for i in only):
                    return True, said
                return None, f"whole-tests: NOT RUN: the rerun did not show the selected cases passing\n{said[-600:]}"
            if name == "guards" and only:
                g = guards_on(cand, list(only), data)
                return bool(g.get("ok")), "\n".join(f"{x['name']}: {'ok' if x.get('ok') else 'red'}" for x in g.get("results") or [])
            if name == "whole-tests":
                return hosted_whole.beside(whole_on, tree, cand, files, repo=repo, pinned=pinned, tid=tid, base=base, cfg=cfg, dirs=whole_dirs(files, cfg, owed_now()), facts=facts)
            if name == "security":
                return scans_on(name, tree, cand, files)
            if name == "guards":
                return guards_against_base(check_tool.guards(tree, replace(cfg, guards_by_diff=True), files),
                                           lambda reds: guards_on(base, reds))
            types = check_tool.contract_types(repo, base, cand, files) if name == "swift-tests" else None
            files, opts = (lambda o: ([f for f in files if f not in o], o))(xctestplan.options_only(repo, base, cand, files, cfg) if name == "swift-tests" else [])  # local.train.xctestplan-options-run-smoke: a plan with its targets and skips unchanged is no reason for the whole plan
            sel = list(only) or (check_tool.swift_affected(tree, files, cfg, types) if name == "swift-tests" else None)
            if name == "swift-tests":
                facts.last = {"selection": swift_selection_label(sel, files, cfg, types is not None), **swift_reach.counts(sel, tree, cfg)}
            if name == "swift-tests" and sel == [] and (opts or any(f.endswith(".swift") for f in check_tool._swift_built(files, cfg))):
                # #6589: five trains were green in 6-42 s over generated contract Swift that no test names, with no Swift test run
                if not cfg.swift_smoke:
                    return None, "swift-tests: NOT RUN: the diff compiles Swift, no suite is affected and no [check].swift_smoke is set"
                sel = list(cfg.swift_smoke)
                facts.last = {"selection": f"no suite affected: the smoke set, {len(sel)} suite(s)"}
            if name == "swift-tests" and sel is None and cfg.swift_smoke and not check_tool.swift_whole_why(files, cfg, types is not None):
                sel = list(cfg.swift_smoke)
                facts.last = {"selection": f"more than {check_tool.SWIFT_SELECT_MAX} suites: the smoke set, {len(sel)} suite(s); the whole plan is for the tip watch and the daily build"}
            if sel == []:
                return True, "swift-tests: no Swift test suite the train's Swift diff can affect (the nightly runs the whole suite)"
            scfg = check_tool.routed(cfg, cfg.swift_tests, name, rows_only=True) if name == "swift-tests" else cfg  # local.flow.one-router (msg-7); the unit tests need no GUI proof (#6589), only ui-smoke does
            if name == "swift-tests" and hosted and not only:
                if hosted[0].hosted_swift == "rung" and hosted_swift.busy(scfg.machines, machines.room):
                    res_h = hosted_run(cand, sel)  # every Mac's build slots are taken: the hosted run is the rung
                    hosted_swift.journal_row(res_h, tid, "rung")
                    return hosted_swift.as_rung(res_h)
                if hosted[0].hosted_swift in ("report", "report-yml"):
                    if (pre := hosted_run(cand, sel) if hosted_swift.deciding() else None) and hosted_swift.decided(pre, tid):  # ci.hosted-decides-after-agreement: a hosted green is the rung
                        return hosted_swift.as_rung(pre)
                    mac_done, mac = threading.Event(), {}
                    def hosted_beside() -> None:  # journals its own row once the Mac has a verdict: the rung never waits for it (#8552: a down rung does)
                        res_h = mac["res"] = pre or hosted_pick(cand, sel)
                        if mac_done.wait() and not mac.get("down"):  # a rung still NOT RUN after its retry: the down path journals this run as `down`
                            hosted_swift.journal_row(res_h, tid, "report", mac.get("ok"))
                    (side := threading.Thread(target=hosted_beside, daemon=True, name="hosted-swift")).start()
            r = (check_tool.build(tree, files, cfg) if name == "build" else check_tool.swift_core(tree, files, cfg) if name == "swift-core" else check_tool._build_one(tree, files, cfg, check_tool._build_for_testing_cmd(cfg), "compile", tuple(cfg.build)) if name == "swift-compile" else check_tool.swift_tests(tree, scfg, sel or (), left()) if name == "swift-tests"
                 else check_tool.ui(tree, files, cfg) if name == "ui" else check_tool.ui_smoke(tree, cfg, left(), only) if name == "ui-smoke" else check_tool.unit(tree, files, cfg, **({"tests_run_elsewhere": False, "end_known": True} if cfg.tests_by_reach else {"everything": True})))
            ran_on = scfg.build_remote
            if name == "build" and (b0 := (r.get("results") or [{}])[0]) and "incremental" in b0:  # the row says how long the build took and whether it reused the kept products
                facts.last = {**facts.last, "build_s": b0.get("build_s"), "incremental": b0["incremental"]}
            if name == "swift-tests" and r.get("not_run") and not r.get("ok") and scfg.build_remote \
                    and (other := check_tool.other_runner(scfg, check_tool.swift_faulted_today())):
                # train-20261126-192626: once more elsewhere, never on a runner that faulted today; then the hosted run decides (#8552)
                journal.append("train", id=tid, state="swift-not-run-retry", runner=other, detail=(r.get("stdout_tail") or "")[:200])
                r, ran_on = check_tool.swift_tests(tree, replace(cfg, build_remote=other, build_remotes=(other,), night_build_remotes=()), sel or (), left()), other
        except TimeoutError as e:  # #7730: the build lock stayed held to the train's deadline: held with the reason, never red
            return None, f"{name}: NOT RUN: {e}"
        finally:
            if side:  # report mode: the hosted row is beside the Mac's last word (after its retry) and never changes the rung; a raising rung still frees the thread
                mac.update(ok=r.get("ok") if r else None, down=bool(r and r.get("not_run") and not r.get("ok"))) or mac_done.set()
            check_tool._jail_exit()
            check_tool._drop_remote(cfg, marks=False)  # #8309: the rung's scratch copy on the runner goes with the rung; the shared down marks stay
            check_tool.TRAIN_LIMIT.at, check_tool.TRAIN_LIMIT.no_local, check_tool.TRAIN_LIMIT.base = None, False, ""
            tree and check_tool.drop_tree(repo, tree)
        if infra and name == "build" and (why := infra_of_build(next((x for x in r.get("results") or [] if not x.get("ok")), {}))):
            mark_infra(why, r.get("remote") or "")
            return False, f"{why}\n{(r.get('stdout_tail') or '')[-1500:]}"
        if infra and name not in ("swift-tests", "ui-smoke") and (r.get("runner_down") or (r.get("not_run") and not r.get("ok"))):
            mark_infra((r.get("stdout_tail") or r.get("held") or "the check did not run")[:200], r.get("runner") or r.get("remote") or "")
            return False, (r.get("stdout_tail") or r.get("held") or "the check did not run")[-3000:]
        if name == "swift-tests" and r.get("not_run"):  # local.train.swift-down-holds-app-steps: the next trains take no app step, also when a stuck run ends the train infra (#8422)
            check_tool.swift_down_set(ran_on, r.get("stdout_tail") or "swift-tests not run", tid)
        if name == "swift-tests" and hosted and r.get("not_run") and not r.get("ok"):  # local.train.swift-down-goes-to-github (#8552); runner_down and a stall are not_run too
            return hosted_swift.when_down(lambda: hosted_pick(cand, sel), tid, side.join(left()) or mac.get("res") if side else None)
        if infra and name == "swift-tests" and r.get("stuck"):  # swift_tests retried a stuck run once on another runner: stuck again, or no other runner
            mark_infra((r.get("stdout_tail") or "the Swift run was stuck")[:200], ran_on, final=True)
            return False, (r.get("stdout_tail") or "the Swift run was stuck")[-3000:]
        if r.get("runner_down"):  # every build runner is unreachable: the train is held, never red (`ok` None says so)
            return None, r.get("held") or "no build runner reachable"
        if r.get("not_run") and not r.get("ok"):  # train-20261202: a 16 s row that never ran counted as red and a step was blamed; held, never red
            return None, (r.get("stdout_tail") or "the check did not run")[-3000:]
        row = next((x for x in r.get("results") or [] if not x.get("ok")), (r.get("results") or [{}])[0])  # the row that failed, not the first
        out = (r.get("stdout_tail") or row.get("errors") or row.get("stdout_tail") or "")[-3000:]
        if name == "build" and not r.get("ok") and row.get("errors"):  # the compiler errors first, then the failed row's own tail
            out = f"{row.get('name') or name} red\n{row['errors']}\n--- tail ---\n{row.get('stdout_tail') or ''}"[:3000]
        if name == "swift-tests" and not r.get("ok") and not r.get("not_run"):
            ok, said, said_facts = swift_judge(r, out, base, cfg.swift_test_target, base_swift, selection=sel, time_left=left())
            facts.last = {**getattr(facts, "last", {}), **{k: r[k] for k in ("selected", "ran", "cut_at_s", "never_ran") if k in r}, **said_facts}
            return ok, said
        if name == "ui-smoke" and not r.get("ok") and not r.get("not_run") and (failing := r.get("failing")):
            # #7205: a UI case red on the land branch too is the land branch's: the smoke set runs on the base once per base sha and
            # selection (against_base keeps it, like swift-tests), and a red whose every failing case fails there holds the train
            def ui_base() -> dict:
                return run_on_base(base, "ui-smoke", lambda t: check_tool.ui_smoke(t, cfg, left(), tuple(only)))
            held_red, said = against_base(list(failing), out, base, ui_base, tuple(only), label="ui-smoke")
            if held_red is None:
                facts.last = {**getattr(facts, "last", {}), "base_not_run": True}
                return None, said
            if held_red:
                facts.last = {**getattr(facts, "last", {}), "base_red": True}
                return None, (f"ui-smoke: red on the base {base[:9]} too, every failing case fails there: the land branch is red, "
                              f"no step is sent back\n{out[-2600:]}")
        return bool(r.get("ok")), out

    rung.facts = facts

    def whole_on(tree, cand: str, files: list[str]) -> tuple[bool, str]:
        """local.train.whole-tests-against-base: every [check.whole_tests] dir the combined diff owes, once on the candidate; a red is
        judged on the train's base, kept per base sha and selection: red only for cases that fail here and pass there."""
        from fichero_builder import ci
        dirs = whole_dirs(files, cfg, owed_now())
        if not dirs:  # the steps owe dirs (rungs_for judged them), the candidate's diff names none: nothing ran, so it is not green
            return None, "whole-tests: NOT RUN: the candidate's diff is under no [check.whole_tests] prefix, so no dir ran"
        only, reach = None, ""
        if cfg.tests_by_reach:  # local.check.tests-by-reach: only the tests the combined diff can reach; the row says how many ran and were left out
            plan = check_tool.reach_plan(tree, files, dirs, cfg)
            dirs, only = plan["dirs"], plan["only"]
            reach = (f"tests-by-reach: the whole suite ({plan['whole']})" if plan["whole"]
                     else f"tests-by-reach: {plan['ran']} test file(s) ran, {plan['left_out']} left out")
            if not dirs:
                return True, f"whole-tests: {reach}; the diff reaches no test of the owed dirs"
        facts.last = {"dirs": list(dirs), **({"reach": reach} if reach else {})}
        r = check_tool.green_runs(tree, [], dirs, cfg, 1800, only=only)
        out = "\n".join((x.get("stdout_tail") or "") + (x.get("stderr_tail") or "") for x in r.get("runs") or [r])[-3000:]
        if r.get("ok") and (not r.get("runs") or INFRA_WORDS.search(out)):  # zero cases ran: NOT RUN, never green
            facts.last = {}
            return None, f"whole-tests: NOT RUN: the run executed no test case\n{out[-600:]}"
        if r.get("ok"):
            if reds_on() and only is None:  # local.reds.listed-cases-still-run: a listed case under a dir that ran green passed
                under = lambda c, d: c.startswith(d.rstrip("/") + "/") or (Path(d).parent / c).as_posix().startswith(d.rstrip("/") + "/") or c == d  # noqa: E731
                if gone := sorted(c for c, v in reds_entries().items() if v.get("kind") == "pytest" and any(under(c.split("::")[0], d) for d in dirs)):
                    reds_clear(gone, "it passed in a train's whole-tests run")
            return True, f"whole-tests: {len(dirs)} dir(s) green on the candidate" + (f"; {reach}" if reach else "")
        if infra and (r.get("infra") or (not ci.failing(out) and INFRA_WORDS.search(out))):  # no runner answered, or it ran no case
            mark_infra(("no check runner answered" if r.get("infra") else "the run executed no test") + f": {out[-160:]}", r.get("runner") or r.get("remote") or "")
            return False, out
        failing = ci.failing(out)
        if not failing:
            return False, out  # no case named (a collection error): the red stands

        def on_base() -> dict:
            btree = None
            try:
                btree = check_tool._scratch_tree(repo, base, pinned, cfg, overlay=False, since=base)
                bonly = {d: tuple(x for x in fs if (Path(btree) / Path(d).parent / x).exists()) for d, fs in (only or {}).items()}  # a test the diff adds is not on the base
                held = {c.split("::")[0] for c in failing} | {h for c in failing for h, _f in check_tool.case_homes(btree, [d for d in dirs if not d.endswith(".py")], c.split("::")[0])}
                bdirs = tuple(d for d in dirs if (not only or d.endswith(".py") or bonly.get(d)) and (d in held or not held & set(dirs)))  # #8091: only the reds' packages
                b = check_tool.green_runs(btree, [], bdirs, cfg, 1800, only=bonly or None, keep_ran=True)
                bfail = ci.failing("\n".join((x.get("stdout_tail") or "") for x in b.get("runs") or [b]))
                if not b.get("ok") and b.get("complete") is False:  # a red package stopped the later ones (packages run one at a time; a parallel fan-out keeps every result, #9191): the base did not run them all
                    # ids of a whole dir are package-relative (`tests/test_x.py::t`); a whole FILE runs engine-shaped, root-relative
                    groups, nran = check_tool._by_package(pyfiles := [d for d in bdirs if d.endswith(".py")]), len(b.get("runs") or [])
                    unrun_files = {x for g in groups[nran:] for x in g}  # the file groups after the last one that ran
                    unrun_dirs = [d for d in bdirs if not d.endswith(".py")][max(0, nran - len(groups)):]

                    def unjudged(f: str) -> bool:
                        if f in unrun_files:
                            return True
                        homes = [d for d, _f in check_tool.case_homes(btree, [d for d in bdirs if not d.endswith(".py")], f)]
                        return not homes and f not in pyfiles or any(d in unrun_dirs for d in homes)
                    if any(unjudged(c.split("::")[0]) for c in failing):
                        return {"ok": False, "failing": [], "stdout_tail": f"the base stopped after {nran} package(s): " + ((b.get("stdout_tail") or "").strip().splitlines() or ["no output"])[-1]}
                return {"ok": bool(b.get("ok")), "failing": bfail}
            finally:
                if btree:
                    check_tool.drop_tree(repo, btree)
        ok, said = against_base(failing, out, base, on_base, dirs, label="whole-tests")
        if ok is None:
            facts.last = {**getattr(facts, "last", {}), "base_not_run": True}
        return ok, said

    def scans_on(name: str, tree, cand: str, files: list[str]) -> tuple[bool, str]:
        """local.train.security-and-perf-once: the security scanners, once over base...candidate. A scanner finding names the
        head of each step whose diff added that line (`added by:`). Perf is the nightly's (#8256)."""
        r = check_tool.security(tree, base, cand, files, cfg)
        out = r.get("stdout_tail") or ""
        if r.get("ok"):
            return True, out
        blamed = set()
        for m in re.finditer(r"(\S+?):(\d+)\b", out):  # a finding's `where`: file:line on the candidate
            text = (_git(repo, "show", f"{cand}:{m.group(1)}").stdout.splitlines() or [""])[max(0, int(m.group(2)) - 1):int(m.group(2))]
            for h in heads_now:
                if text and any(f == m.group(1) and t == text[0] for f, _n, t in check_tool._added_lines(repo, base, h, (m.group(1),))):
                    blamed.add(h)
        return False, (f"added by: {', '.join(sorted(blamed))}\n" if blamed else "") + out

    heads_now: list = []

    def owed_now() -> list:  # what the steps in this selection owe, by head (the spec's `owed`)
        return [t for h in heads_now for t in (owed or {}).get(h, ())]

    def approved_data(cand: str) -> tuple:
        """#7728: the approved guard data of the steps the candidate holds, where the candidate holds the approved blob; a file two
        steps approved with different contents, or that the merge changed, stays pinned, one `train` row each."""
        blob = lambda sha, f: _git(repo, "rev-parse", "--verify", "-q", f"{sha}:{f}").stdout.strip()  # noqa: E731
        want: dict = {}
        for h, fs in (guard_data or {}).items():
            if fs and _git(repo, "merge-base", "--is-ancestor", h, cand).returncode == 0:
                for f in fs:
                    want.setdefault(f, set()).add(blob(h, f))
        out = []
        for f, blobs in sorted(want.items()):
            why = "two steps approved different copies" if len(blobs) > 1 else "" if blob(cand, f) in blobs else "the candidate's copy is not the approved one"
            if why:
                journal.append("train", id=tid, state="guard-data-pinned", rung="guards", file=f, detail=f"{f}: {why}: the pinned copy judges")
            else:
                out.append(f)
        return tuple(out)

    def guards_on(sha: str, names: list[str], data: tuple = ()) -> dict:
        """Only `names` of the guards, over a scratch tree of `sha` (the train's base, or the candidate with its approved `data`)."""
        tree = None
        try:
            tree = check_tool._scratch_tree(repo, sha, pinned, cfg, data_from_head=data, since=base)
            every = {p.stem for p in Path(tree).glob(cfg.guard_glob)} if cfg.guard_glob else set()
            return check_tool.guards(tree, replace(cfg, guard_skip=frozenset(every - set(names)), min_guards=0))
        finally:
            if tree:
                check_tool.drop_tree(repo, tree)

    def touches_swift(head: str) -> bool:
        return any(f.endswith(".swift") and (not cfg.build_paths or f.startswith(tuple(cfg.build_paths)))
                   for f in files_changed(repo, base, head))
    rung.touches_swift = touches_swift

    def touches_app(head: str) -> bool:
        """The step changes a [check].build_paths file other than the two generated contract outputs; a diff that cannot be read counts as an app step."""
        return work.app_changed(files_changed(repo, base, head), tuple(cfg.build_paths))
    rung.touches_app, rung.present = touches_app, lambda head: already_present(repo, base, head)

    def touches(name: str, head: str, names) -> bool:
        """local.train.red-goes-to-its-step: the step's diff touches a failing test's directory or a [check.whole_tests] prefix that
        runs it (whole-tests), or a failing guard's inputs or script (guards; a guard with no declared inputs reads everything)."""
        files = files_changed(repo, base, head)
        if name == "guards":
            return any(not cfg.guard_inputs.get(g) or any(f.startswith(tuple(cfg.guard_inputs[g])) or Path(f).stem == g for f in files) for g in names)
        tests = {n.split("::")[0] for n in names}
        dirs = {str(Path(x).parent) + "/" for x in tests}
        prefixes = [p for p, v in cfg.whole_tests.items() if any(x.startswith(d) for d in ([v] if isinstance(v, str) else v) for x in tests)]
        return any(f.startswith(tuple(dirs)) or f.startswith(tuple(prefixes)) or f in tests for f in files)
    rung.touches = touches

    def base_swift(suites: list[str]) -> dict:
        check_tool.TRAIN_LIMIT.at = deadline  # #7730: judged after the rung's own limit is cleared; the base's lock wait ends at the deadline too
        try:
            return base_swift_run(suites, journal)
        except TimeoutError as e:  # train-20261213-071119 waited 36 min for the build lock with no deadline, then the 75-min kill
            return {"ok": False, "failing": [], "stdout_tail": f"NOT RUN: the base Swift run {e}"}
        finally:
            check_tool.TRAIN_LIMIT.at = None

    def base_swift_run(suites: list[str], journal) -> dict:
        return swift_base_run(lambda clean: run_on_base(base, "swift-tests", lambda t: check_tool.swift_tests(t, cfg, suites, left(), clean=clean)),
                              lambda: journal.append("train", id=tid, state="base-crash-clean", base=base, detail="the base's Swift run crashed the test host: rebuilt clean, run once more"))

    def run_on_base(sha: str, label: str, run: Callable) -> dict:
        """`run(tree)` over a scratch tree of `sha` (the train's base), under the jail and the rung's key; the tree is dropped after."""
        j = jail.load(pinned)
        if j is not None:
            j.require()
        check_tool._jail_enter(j)
        check_tool._KEY[0] = f"train {tid} {label} base"
        tree = None
        try:
            tree = check_tool._scratch_tree(repo, sha, pinned, cfg, overlay=True, since=base)
            return run(tree)
        finally:
            check_tool._jail_exit()
            if tree:
                check_tool.drop_tree(repo, tree)

    def rungs_for(heads):
        heads_now[:] = list(heads)
        files = sorted({f for h in heads for f in files_changed(repo, base, h)})
        names = names_for(files, tuple(cfg.build_paths), check_tool.ui_required, whole_dirs(files, cfg, owed_now()), scans, bool(cfg.ui_smoke), area, pk := tuple(check_tool.swift_packages(repo)), core := check_tool.swift_core_required(files, list(pk)), route=package_only.route_for(repo, base, heads, files, pk, core))
        if "swift-tests" in names and cfg.swift_tests and cfg.swift_canary and "t" not in canary:  # beside the guards: a fit runner costs no wall time
            canary["t"] = threading.Thread(target=check_tool.swift_canaries, args=(repo, cfg), name=f"canary-{tid}")
            canary["t"].start()
        return names
    return merge, rung, rungs_for
