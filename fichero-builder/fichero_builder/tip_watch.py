"""local.tip.watch-runs-everything: every [tip].every_min the landed tip (origin/integration) gets every rung in full, so the
scanners and perf can leave the train. The decisions live in `cycle`; what runs a rung, bisects or files a step is an `Env`, so the
logic is tested with fakes and the real env (`real_env`) is the one that uses the runners."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

KEYS = {"every_min"}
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
    state_file().write_text(json.dumps(d, indent=1))


def degraded(st: dict | None = None) -> bool:
    """Two cycles in a row without a full result: the keys that depend on the watch count as off until a full green."""
    return (st if st is not None else read()).get("not_run", 0) >= NOT_RUN_LIMIT


def scans_on_train(security_perf: bool, at_tip: bool, st: dict | None = None) -> bool:
    """The train runs the security and perf rungs: today's key, or the tip key while the watch is not holding up its end."""
    return security_perf or (at_tip and degraded(st))


def held_areas(st: dict | None = None) -> set:
    e = (st if st is not None else read()).get("escape") or {}
    return {e["area"]} if e.get("area") else set()


def _red(rs: list) -> list:
    return [r for r in rs if r.ok is False]


def cycle(cfg: Cfg, env: Env, now: float | None = None, st: dict | None = None) -> str:
    """One watch cycle; returns what it did: "off", "unmoved", "green", "not-run", "flaky", "escape", "waiting" (an escape is open)."""
    now = time.time() if now is None else now
    st = read() if st is None else st
    if cfg.every_min <= 0:
        return "off"
    out = _open_escape(env, st, now)
    if out:
        write(st)
        return out
    tip = env.tip()
    if tip == st.get("watched") and not st.get("not_run"):
        return "unmoved"
    st["watched"], st["watched_at"] = tip, now
    rungs = env.run_all(tip, st.get("last_green", ""))
    for r in rungs:
        if r.runner == "localhost":  # nothing of the watch runs on this Mac
            r.ok, r.why = None, f"{r.name} ran on localhost: not counted"
    env.row("tip-watch", sha=tip, rungs=[{"rung": r.name, "ok": r.ok, "runner": r.runner, "why": r.why} for r in rungs])
    if lost := [r for r in rungs if r.ok is None]:  # NOT RUN: last-green does not move; retried next cycle
        st["not_run"] = st.get("not_run", 0) + 1
        if st["not_run"] == NOT_RUN_LIMIT:
            env.alert(f"the tip watch has had no full result for {NOT_RUN_LIMIT} cycles ({', '.join(r.name for r in lost)} NOT RUN): "
                      "security and perf run on the train again until a full green")
        write(st)
        return "not-run"
    if not (reds := _red(rungs)):
        st.update(last_green=tip, green_at=now, not_run=0, watched=tip)
        write(st)
        return "green"
    again = [(r, env.rerun(tip, r.name)) for r in reds]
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
    rung = still[0]
    found = env.bisect(st.get("last_green", ""), tip, rung.name)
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


def _open_escape(env: Env, st: dict, now: float) -> str:
    """While an escape is open: green on the tip closes it and frees the area; 120 min without green boards the revert, once."""
    esc = st.get("escape")
    if not esc:
        return ""
    tip = env.tip()
    rungs = env.run_all(tip, st.get("last_green", ""))
    if rungs and all(r.ok for r in rungs):
        env.row("escape-closed", sha=tip, step=esc["step"])
        st.update(last_green=tip, green_at=now, not_run=0, watched=tip)
        st.pop("escape")
        return "green"
    if now - esc["at"] >= FIX_MIN * 60 and not esc.get("revert"):
        esc["revert"] = env.revert_step({"step": esc["step"], "lane": esc["lane"], "landing": esc.get("landing", "")}, esc.get("fix", ""))
        env.alert(f"the tip is still red {FIX_MIN:.0f} min after the escape in {esc['step']}: the revert of that landing boards first as {esc['revert']}")
        env.row("escape-revert", step=esc["step"], revert=esc["revert"])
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


def real_env(repo, branch: str, pinned: str, deadline_s: float, lanes_front: Callable, tell: Callable) -> Env:
    """The env over the runners: every rung of train.RUNG_ORDER through `train.real_runners` (never this Mac: `infra` makes check_tool.TRAIN_LIMIT
    forbid the local fallback), each cut at one cycle; a rung that raises or proves nothing is NOT RUN.
    ponytail: the rungs run over last-green...tip as a train's would, not over an empty base; a base that is gone falls to the whole tip."""
    from fichero_builder import journal, land_tool, train

    def run(sha: str, name: str, base: str = "") -> Rung:
        try:
            _m, rung, _f = train.real_runners(repo, branch, pinned, f"tip-{sha[:8]}", time.time() + deadline_s, base=base or sha, scans=True,
                                              infra=True, python_at_once=True)
            ok, out = rung(name, sha)
            facts = getattr(rung.facts, "last", {})
            if facts.get("infra"):
                return Rung(name, None, (), facts.get("runner", ""), str(facts["infra"])[:200])
            return Rung(name, bool(ok), tuple(sorted(train.cases(out))) if not ok else (), facts.get("runner", ""))
        except train.OutOfTime as e:
            return Rung(name, None, (), "", f"{type(e).__name__}: {e}"[:200])

    def tip() -> str:
        return land_tool.resolve_branch(repo, branch)

    def run_all(sha: str, last: str) -> list:
        return [run(sha, n, last) for n in train.RUNG_ORDER]

    def bisect(last: str, tipsha: str, name: str) -> dict:
        r = train._git(repo, "rev-list", "--first-parent", "--reverse", f"{last}..{tipsha}" if last else tipsha)
        landings = r.stdout.split()
        lo, hi = 0, len(landings) - 1
        while lo < hi:  # the first landing red at the rung
            mid = (lo + hi) // 2
            if run(landings[mid], name, last).ok is False:
                hi = mid
            else:
                lo = mid + 1
        sha = landings[lo] if landings else tipsha
        msg = train._git(repo, "log", "-1", "--format=%B", sha).stdout
        step, lane = next(((s["step"], x["id"]) for x in lanes_front("all") for s in x["steps"] if s["step"] and s["step"] in msg), ("", ""))
        files = train._git(repo, "diff", "--name-only", f"{sha}^", sha).stdout.split()
        from fichero_builder import check_tool
        chk = check_tool.load(pinned)
        area = train.area_of(files, tuple(chk.build_paths), chk.guard_inputs) if hasattr(chk, "build_paths") else "app"
        return {"step": step, "lane": lane, "area": area, "landing": sha, "exposed": landings}

    def hold(area: str) -> None:
        pass  # the hold is the `escape` in the state file: queue._choose_area reads held_areas()

    def file_fix(c: dict, name: str, cases: tuple) -> str:
        return lanes_front("fix", c, f"The tip is red at {name} after the landing of {c.get('step') or 'an unknown step'}. Failing cases: {', '.join(cases)}.\n"
                           "Fix them; the change lands through the train like any step.\n")

    def revert_step(c: dict, fix: str) -> str:
        return lanes_front("revert", c, f"The fix {fix or '(none)'} did not make the tip green in {FIX_MIN:.0f} min. Revert the landing {c.get('landing', '')[:12]} "
                           f"({c.get('step', '')}) with `git revert`; the revert lands through the train.\n")

    return Env(tip=tip, run_all=run_all, rerun=lambda sha, name: run(sha, name), bisect=bisect, hold=hold, file_fix=file_fix,
               revert_step=revert_step, alert=tell, row=lambda event, **f: journal.append(event, **f))
