"""local.tip.watch-runs-everything: every [tip].every_min the landed tip (origin/integration) gets every rung in full, so the
scanners and perf can leave the train. The decisions live in `cycle`; what runs a rung, bisects or files a step is an `Env`, so the
logic is tested with fakes and the real env (`real_env`) is the one that uses the runners."""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

KEYS = {"every_min"}
WHOLE = "whole-suite"  # the rung that runs `verify-all --full` (the WHOLE Python suite and the guards) on the tip, on the nightly's check runner
GREEN = "tip-green.json"  # {sha, time, counts} of the last tip whose every rung was green
STATE = "tip-watch.json"
FIX_MIN = 120.0   # a fix not green in this long makes the revert step
NOT_RUN_LIMIT = 2  # cycles in a row with no full result: one alert, and the train takes the scanners and perf back


@dataclass(frozen=True)
class Cfg:
    every_min: float = 0.0  # 0 = off


def load(rules: dict) -> Cfg:
    """`[tip]` of the rules; a missing table is off, an unknown key or a negative number refuses."""
    t = rules.get("tip", {})
    if unknown := sorted(set(t) - KEYS):
        raise ValueError(f"harness.toml [tip]: unknown keys {unknown}")
    cfg = Cfg(every_min=float(t.get("every_min", 0)))
    if cfg.every_min < 0:
        raise ValueError("harness.toml [tip]: every_min is 0 (off) or more")
    return cfg


@dataclass
class Rung:
    name: str
    ok: bool | None  # None = NOT RUN (a runner, a hosted job or the build slot was lost)
    cases: tuple = ()  # failing cases of a red
    runner: str = ""
    why: str = ""
    counts: dict = field(default_factory=dict)  # the whole-suite rung's passed and failed totals


@dataclass
class Env:
    """Everything `cycle` does outside its own state; the real one is `real_env`."""
    tip: Callable[[], str]
    run_all: Callable[[str, str], list]  # (sha, last_green) -> [Rung]; every rung in full
    rerun: Callable[[str, str], Rung]  # (sha, rung name) -> Rung, the same rung again on the same sha
    bisect: Callable[[str, str, str], dict]  # (last_green, tip, rung) -> {step, lane, area, landing, exposed: [landing]}
    hold: Callable[[str], None]  # (area): its trains board nothing
    file_fix: Callable[[dict, str, tuple], str]  # (culprit, rung, cases) -> the fix step's name, at the front of the culprit's lane
    revert_step: Callable[[dict, str], str]  # (culprit, fix) -> the revert step's name, boarded first
    alert: Callable[[str], None]
    row: Callable[..., None]  # journal rows: event, **fields


def state_file() -> Path:
    from fichero_builder import journal
    return journal.STATE / STATE


def read() -> dict:
    try:
        return json.loads(state_file().read_text())
    except (OSError, ValueError):
        return {}


def write(d: dict) -> None:
    state_file().parent.mkdir(parents=True, exist_ok=True)
    tmp = state_file().with_suffix(".tmp")  # the main thread reads this file (held_areas): never a half-written one
    tmp.write_text(json.dumps(d, indent=1))
    os.replace(tmp, state_file())


def degraded(st: dict | None = None) -> bool:
    """Two cycles in a row without a full result: the keys that depend on the watch count as off until a full green."""
    return (st if st is not None else read()).get("not_run", 0) >= NOT_RUN_LIMIT


def scans_on_train(security_perf: bool, at_tip: bool, st: dict | None = None) -> bool:
    """The train runs the security and perf rungs: today's key, or the tip key while the watch is not holding up its end."""
    return security_perf or (at_tip and degraded(st))


def held_areas(st: dict | None = None) -> set:
    e = (st if st is not None else read()).get("escape") or {}
    return {e["area"]} if e.get("area") else set()


def first_red(landings: list, is_red: Callable[[str], bool]) -> int:
    """Index of the first landing for which `is_red` holds, taking every later landing as red too (a break stays until fixed); binary search."""
    lo, hi = 0, len(landings) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if is_red(landings[mid]):
            hi = mid
        else:
            lo = mid + 1
    return lo


def step_of(message: str, steps: list) -> str:
    """The queue step (name, longest first) a landing's commit message names; "" when none."""
    return next((n for n in sorted(steps, key=len, reverse=True) if n and n in message), "")


def counted(rungs: list) -> list:
    """A result from this Mac is no result: NOT RUN."""
    for r in rungs:
        if r.runner == "localhost":
            r.ok, r.why = None, f"{r.name} ran on localhost: not counted"
    return rungs


def wake(cfg: Cfg, now: float) -> bool:
    """Whether the loop should start a cycle now: the interval has passed, or an open escape's revert clock has run out. Starts no rung by itself."""
    if cfg.every_min <= 0:
        return False
    st = read()
    if now - st.get("watched_at", 0) >= cfg.every_min * 60:
        return True
    e = st.get("escape")
    return bool(e) and not e.get("revert") and now - e["at"] >= FIX_MIN * 60


def counts_of(out: str) -> dict:
    return {k: sum(int(n) for n in re.findall(rf"\b(\d+) {k}\b", out)) for k in ("passed", "failed")}


def whole_rung(whole: Callable[[str], tuple], runner: str, sha: str) -> Rung:
    """The whole-suite rung of `sha`: `whole(sha)` is verify-all --full's (rc, output); a red names the failing pytest ids, or the run itself."""
    rc, out = whole(sha)
    return Rung(WHOLE, rc == 0, () if rc == 0 else _whole_cases(out), runner, counts=counts_of(out))


def _whole_cases(out: str) -> tuple:
    """The failing pytest ids of a red verify-all output, plus `verify-all --full` itself when some failing part (a guard, the build, a suite dir)
    names no case, or no part is named: an unparsed failure is never a base red."""
    from fichero_builder import ci
    cases = set(ci.failing(out))
    sections = re.split(r"^===== .*: the whole failure output =====$", out, flags=re.M)[1:]
    if not sections or any(not ci.failing(s) for s in sections):
        cases.add("verify-all --full")
    return tuple(sorted(cases))


def whole_is_red(probe: Callable | None, whole: Callable[[str], tuple], cases: tuple) -> Callable[[str], bool]:
    """The bisect's test of one landing: the first failing case that is not a known base red alone in its own clone; with no probe, the whole suite."""
    known = _base_reds()
    cases = tuple(c for c in cases if c not in known)
    return (lambda sha: bool(probe(sha, cases[0]))) if probe and cases and "::" in cases[0] else (lambda sha: _whole_red(*whole(sha), known))


def _whole_red(rc: int, out: str, known: set) -> bool:
    """A whole run is red when it failed on anything but known base reds."""
    return rc != 0 and any(c not in known for c in _whole_cases(out))


def _record(env: Env, st: dict, tip: str, rungs: list, now: float) -> None:
    """The cycle's `tip` journal row (reds, and `new`: those not red at the previous cycle, for display only), and tip-green.json when every rung ran green."""
    reds = sorted({c for r in _red(rungs) for c in r.cases})
    whole = next((r for r in rungs if r.name == WHOLE), None)
    env.row("tip", sha=tip, ok=not reds and all(r.ok for r in rungs), counts=whole.counts if whole else {}, reds=reds, new=[c for c in reds if c not in st.get("reds", [])])
    st["reds"] = reds
    if rungs and all(r.ok for r in rungs):
        _green(tip, now, whole.counts if whole else {})


def _green(tip: str, now: float, counts: dict) -> None:
    f = state_file().with_name(GREEN)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps({"sha": tip, "time": now, "counts": counts}))
    os.replace(tmp, f)


def green() -> dict:
    """tip-green.json: {sha, time, counts} of the last tip whose every rung was green; {} when there is none."""
    try:
        return json.loads(state_file().with_name(GREEN).read_text())
    except (OSError, ValueError):
        return {}


def whole_green() -> str:
    """The sha of the last tip whose every rung, the whole-suite one included, was green; "" when none was: the only lower bound a whole-suite bisect may use."""
    return green().get("sha", "")


def _base_reds() -> set:
    """The failing pytest ids already on the base-reds list (pytest-base-reds.json): the nightly tolerates them, so does the watch."""
    from fichero_builder import check_tool, journal
    with journal.Lock("base-reds"):  # _keep_base_reds rewrites the file under this lock: a torn read would make every base red new
        try:
            return set(json.loads((state_file().parent / check_tool.BASE_REDS_FILE).read_text()))
        except (OSError, ValueError):
            return set()


def _new_whole_cases(rung: Rung) -> tuple:
    """The whole-suite rung's failing cases that are not on the base-reds list: the only ones that may open an escape. Any other rung keeps its cases."""
    if rung.name != WHOLE:
        return rung.cases
    known = _base_reds()
    return tuple(c for c in rung.cases if c not in known)


def tolerated(rungs: list) -> list:
    """A whole-suite rung whose every failing case is a known base red counts as green (the nightly's rule), so it neither keeps the tip red,
    nor freezes last_green, nor costs a second verify-all --full; its cases stay on the rung."""
    for r in rungs:
        if r.name == WHOLE and r.ok is False and r.cases and not _new_whole_cases(r):
            r.ok, r.why = True, "only known base reds"
    return rungs


def _red(rs: list) -> list:
    return [r for r in rs if r.ok is False]


def cycle(cfg: Cfg, env: Env, now: float | None = None, st: dict | None = None) -> str:
    """One watch cycle; returns what it did: "off", "unmoved", "green", "not-run", "flaky", "escape", "waiting" (an escape is open)."""
    now = time.time() if now is None else now
    st = read() if st is None else st
    if cfg.every_min <= 0:
        return "off"
    out = _open_escape(cfg, env, st, now)
    if out:
        write(st)
        return out
    tip = env.tip()
    if tip == st.get("watched") and not st.get("not_run"):
        return "unmoved"
    st["watched"], st["watched_at"] = tip, now
    rungs = tolerated(counted(env.run_all(tip, st.get("last_green", ""))))
    env.row("tip-watch", sha=tip, rungs=[{"rung": r.name, "ok": r.ok, "runner": r.runner, "why": r.why} for r in rungs])
    _record(env, st, tip, rungs, now)
    if lost := [r for r in rungs if r.ok is None]:  # NOT RUN: last-green does not move; retried next cycle
        st["not_run"] = st.get("not_run", 0) + 1
        if st["not_run"] == NOT_RUN_LIMIT:
            env.alert(f"the tip watch has had no full result for {NOT_RUN_LIMIT} cycles ({', '.join(r.name for r in lost)} NOT RUN): "
                      "security and perf run on the train again until a full green")
        write(st)
        return "not-run"
    if not (reds := _red(rungs)):
        st.update(last_green=tip, green_at=now, not_run=0, watched=tip)
        st.pop("whole_alerted", None)
        write(st)
        return "green"
    again = [(r, tolerated([env.rerun(tip, r.name)])[0]) for r in reds]  # a base red that persists on the rerun is not a red
    if all(b.ok for _a, b in again):  # red once, green on the re-run: recorded, not an escape
        env.row("tip-watch-flaky", sha=tip, rungs=[r.name for r in reds], cases=sorted({c for r in reds for c in r.cases}))
        st.update(last_green=tip, green_at=now, not_run=0)
        write(st)
        return "flaky"
    still = [a for a, b in again if b.ok is False]
    if not still:  # the re-run lost its runner: not green, not red; the next cycle tries again
        st["not_run"] = st.get("not_run", 0) + 1
        write(st)
        return "not-run"
    for r in still:
        r.cases = _new_whole_cases(r)
    if not (still := [r for r in still if r.cases]):  # only known base reds: recorded in the tip row, no escape
        write(st)
        return "known-red"
    rung = still[0]
    base = whole_green() if rung.name == WHOLE else st.get("last_green", "")
    if rung.name == WHOLE and not base:  # no tip was ever green at this rung: nobody can be blamed for it
        if not st.get("whole_alerted"):
            st["whole_alerted"] = True
            env.alert(f"the tip {tip[:9]} is red at {WHOLE} ({', '.join(rung.cases)[:160]}) and no tip was ever green there: no landing is blamed, no area held, nothing reverted")
        write(st)
        return "known-red"
    if base:
        found = env.bisect(base, tip, rung.name)
    else:  # no green tip to search from: the whole history is not probed rung by rung; the escape is filed against the tip
        found = {"step": "", "lane": "", "area": "", "landing": tip, "exposed": [tip]}
    esc = {"step": found.get("step", ""), "rung": rung.name, "cases": list(rung.cases), "landings_exposed": list(found.get("exposed", [])),
           "area": found.get("area", ""), "lane": found.get("lane", ""), "sha": tip, "at": now, "landing": found.get("landing", "")}
    env.hold(esc["area"])
    esc["fix"] = env.file_fix(found, rung.name, rung.cases)
    st["escape"] = esc
    env.row("escape", **{k: v for k, v in esc.items() if k != "at"})
    env.alert(f"the tip {tip[:9]} is red at {rung.name} ({', '.join(rung.cases)[:160]}): landed by {esc['step'] or 'an unknown step'}; "
              f"area {esc['area'] or '?'} is held, fix step {esc['fix'] or 'not filed'}")
    write(st)
    return "escape"


def _open_escape(cfg: Cfg, env: Env, st: dict, now: float) -> str:
    """While an escape is open: 120 min without green boards the revert, once (checked on every call); the rungs run again only when the tip moved
    past the escape's sha and the interval has passed, and a full green closes the escape and frees the area."""
    esc = st.get("escape")
    if not esc:
        return ""
    if now - esc["at"] >= FIX_MIN * 60 and not esc.get("revert"):
        esc["revert"] = env.revert_step({"step": esc["step"], "lane": esc["lane"], "landing": esc.get("landing", "")}, esc.get("fix", ""))
        env.alert(f"the tip is still red {FIX_MIN:.0f} min after the escape in {esc['step']}: the revert of that landing boards first as {esc['revert']}")
        env.row("escape-revert", step=esc["step"], revert=esc["revert"])
    tip = env.tip()
    if tip == esc["sha"] or now - st.get("watched_at", 0) < cfg.every_min * 60:  # nothing landed since, or not due: no rung runs
        return "waiting"
    st["watched_at"] = now
    rungs = tolerated(counted(env.run_all(tip, st.get("last_green", ""))))
    _record(env, st, tip, rungs, now)
    if rungs and all(r.ok for r in rungs):
        env.row("escape-closed", sha=tip, step=esc["step"])
        st.update(last_green=tip, green_at=now, not_run=0, watched=tip)
        st.pop("escape")
        return "green"
    return "waiting"


def status_lines(now: float | None = None, rows: list | None = None) -> list[str]:
    """Last green tip and its age, the open escape, escapes in the last 7 days: `builder status` and the console print these."""
    from fichero_builder import journal
    now = time.time() if now is None else now
    st = read()
    if not st:
        return ["tip watch: no run yet"]
    age = f"{(now - st['green_at']) / 60:.0f} min ago" if st.get("green_at") else "never"
    n = sum(1 for r in (journal.read() if rows is None else rows) if r.get("event") == "escape" and _age_s(r, now) <= 7 * 86400)
    out = [f"tip watch: last green {st.get('last_green', '')[:9] or '-'} ({age}); escapes in 7 days: {n}"]
    if e := st.get("escape"):
        out.append(f"tip watch: OPEN escape at {e['rung']}: {e['step'] or '?'} (area {e['area'] or '?'} held), fix {e.get('fix') or '-'}")
    return out


def _age_s(row: dict, now: float) -> float:
    try:
        return now - time.mktime(time.strptime(row["ts"], "%Y-%m-%dT%H:%M:%S"))
    except (KeyError, ValueError):
        return 0.0


def real_env(repo, branch: str, pinned: str, deadline_s: float, lanes: Callable[[], list], front_step: Callable, tell: Callable,
             whole: Callable[[str], tuple] | None = None, probe: Callable | None = None, check_runner: str = "") -> Env:
    """The env over the runners: every rung of train.RUNG_ORDER through `train.real_runners` (never this Mac: `infra` makes check_tool.TRAIN_LIMIT
    forbid the local fallback), each cut at one cycle; a rung that proves nothing, runs out of time or fails to start is NOT RUN. A green rung's runner is known only when the rung names it
    (facts carry one for infra); the localhost rule is exact for fakes and for rungs that name theirs.
    ponytail: the rungs run over last-green...tip as a train's would, not over an empty base; a base that is gone falls to the whole tip."""
    from fichero_builder import journal, land_tool, train

    seen: dict = {}  # tip sha -> the whole-suite rung's failing cases, for the bisect's probe

    def run(sha: str, name: str, base: str = "") -> Rung:
        if name == WHOLE:
            return whole_rung(whole, check_runner, sha)
        try:
            _m, rung, _f = train.real_runners(repo, branch, pinned, f"tip-{sha[:8]}", time.time() + deadline_s, base=base or sha, scans=True,
                                              infra=True, python_at_once=True)
            ok, out = rung(name, sha)
            facts = getattr(rung.facts, "last", {})
            if facts.get("infra"):
                return Rung(name, None, (), facts.get("runner", ""), str(facts["infra"])[:200])
            return Rung(name, bool(ok), tuple(sorted(train.cases(out))) if not ok else (), facts.get("runner", ""))
        except (train.OutOfTime, subprocess.SubprocessError, OSError) as e:
            return Rung(name, None, (), "", f"{type(e).__name__}: {e}"[:200])

    def tip() -> str:
        return land_tool.resolve_branch(repo, branch)

    def run_all(sha: str, last: str) -> list:
        rungs = [run(sha, n, last) for n in train.RUNG_ORDER]
        if whole:  # the whole Python suite and the guards: a train runs only the dirs a step owes, so this is the rung that sees an unseen red
            try:
                rungs.append(whole_rung(whole, check_runner, sha))
            except (OSError, subprocess.SubprocessError, RuntimeError, ValueError) as e:
                rungs.append(Rung(WHOLE, None, (), check_runner, f"{type(e).__name__}: {e}"[:200]))
            seen[sha] = rungs[-1].cases
        return rungs

    def bisect(last: str, tipsha: str, name: str) -> dict:
        r = train._git(repo, "rev-list", "--first-parent", "--reverse", f"{last}..{tipsha}" if last else tipsha)
        landings = r.stdout.split()
        is_red = whole_is_red(probe, whole, seen.get(tipsha, ())) if name == WHOLE else (lambda x: run(x, name, last).ok is False)
        sha = landings[first_red(landings, is_red)] if landings else tipsha
        msg = train._git(repo, "log", "-1", "--format=%B", sha).stdout
        step = step_of(msg, [s["step"] for x in lanes() for s in x["steps"]])
        lane = next((x["id"] for x in lanes() for s in x["steps"] if s["step"] == step), "") if step else ""
        files = train._git(repo, "diff", "--name-only", f"{sha}^", sha).stdout.split()
        from fichero_builder import check_tool
        chk = check_tool.load(pinned)
        area = train.area_of(files, tuple(chk.build_paths), chk.guard_inputs) if hasattr(chk, "build_paths") else "app"
        return {"step": step, "lane": lane, "area": area, "landing": sha, "exposed": landings}

    def hold(area: str) -> None:
        pass  # the hold is the `escape` in the state file: queue._choose_area reads held_areas()

    def file_fix(c: dict, name: str, cases: tuple) -> str:
        return front_step("fix", c, f"The tip is red at {name} after the landing of {c.get('step') or 'an unknown step'}. Failing cases: {', '.join(cases)}.\n"
                           "Fix them; the change lands through the train like any step.\n")

    def revert_step(c: dict, fix: str) -> str:
        return front_step("revert", c, f"The fix {fix or '(none)'} did not make the tip green in {FIX_MIN:.0f} min. Revert the landing {c.get('landing', '')[:12]} "
                           f"({c.get('step', '')}) with `git revert`; the revert lands through the train.\n")

    return Env(tip=tip, run_all=run_all, rerun=lambda sha, name: run(sha, name), bisect=bisect, hold=hold, file_fix=file_fix,
               revert_step=revert_step, alert=tell, row=lambda event, **f: journal.append(event, **f))
