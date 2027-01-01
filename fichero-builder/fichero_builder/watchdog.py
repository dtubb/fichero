"""The slow-work watchdog (local.watchdog.slow-work, #6589): each tick the loop looks for work taking too long and acts, once per cause.

Three causes, each keyed by what it is about, so a cause is acted on once and a new step or rung is a new cause:
- a step `sent` past the larger of twice its lane's median land time (`nightly.median_land_s`) and SLOW_FLOOR_S, counted from its LATEST `sent` row (a retry
  restarts it), and never while the lane's try runs or its pane printed within SILENT_S;
- a working session (a step `sent`) whose pane has shown no output for SILENT_S;
- a rung of the lane's CURRENT check (its key ends in the cursor step's head, started since this loop started) running past its
  timeout (never under RUNG_S: a rung's wall time includes its wait for the guards or build lock).
Only a lane the loop runs is judged: in [loop].only, not paused, its cursor step in RUNNING. A rung-start whose check died with an
earlier loop never gets a rung row; it is older than the loop and never a timeout. A nudge that reaches no session is the
`local.run.sent-needs-a-live-session` case: the alert says so and nothing escalates.
The first strike raises ONE alert with the evidence and the action taken (the session is nudged; a hung rung is only named). A cause
still there one more period later is the second strike: the session is stopped and the step retried once (a hung rung's ladder is
cancelled and its step retried), with one `watchdog` row naming the alert. After that the cause is left to the person.
Pure over its inputs: the loop passes the clock, the rows and the actions; the tests pass fakes."""
from __future__ import annotations

import json
import statistics
import subprocess
import time
import zlib
from datetime import datetime
from pathlib import Path
from typing import Callable

from fichero_builder import check_tool, journal, nightly, throughput

SILENT_S = 20 * 60           # a working session with no output this long
SLOW_FACTOR = 2.0            # a step past this many times its lane's median land time
SLOW_FLOOR_S = 45 * 60       # ... and never under this long (#8256: a 5 min median made every long step "slow")
RUNNING = ("sent", "said-done", "done", "checking", "reviewing", "fixing")  # a cursor step in any other state is not watched
RUNG_S = 60 * 60             # a rung's timeout when its figure is unknown, and the least any rung is given
DRAFT_S = 5 * 60             # #8014: an undimmed draft (a collapsed paste) in the input line this long gets an Enter
IDLE_S = 10 * 60             # #8014: a sent step's pane at an idle empty prompt this long is told again; this long after that, an alert
NUDGE = ("The loop's watchdog: {why}. If you are stuck, say what blocks you on its own line as WAITING: <dependency|tool|brief|owner>: <question>; "
         "otherwise carry on and end with the DONE line.")


def _ts(s: str) -> float:
    try:
        return datetime.fromisoformat(str(s)).timestamp()
    except ValueError:
        return 0.0


def sent_at(rows: list[dict], lane: str, step: str) -> float:
    """Epoch seconds of the step's latest `sent` row (a retry or restart starts the clock again); 0 when it has none."""
    return next((_ts(r["ts"]) for r in reversed(rows) if r.get("event") == "queue" and r.get("lane") == lane and r.get("step") == step
                 and r.get("state") == "sent"), 0.0)


def watched(lane: dict, only=()) -> dict | None:
    """The lane's cursor step when the loop is running it (in `only` when set, not paused, the step in RUNNING); else None."""
    steps = lane.get("steps") or []
    if (only and lane["id"] not in only) or lane.get("paused") or lane.get("cursor", 0) >= len(steps):
        return None
    s = steps[lane["cursor"]]
    return s if s.get("state") in RUNNING else None


def open_rungs(rows: list[dict]) -> list[dict]:
    """[{key, rung, lane, started}] of check rungs that started and have not ended (no `rung` row and no `end` row for the key since)."""
    live: dict = {}
    for r in rows:
        if r.get("event") != "activity" or r.get("kind") != "check":
            continue
        key, st = r.get("key", ""), r.get("state")
        if st == "rung-start":
            live[(key, r.get("rung"))] = {"key": key, "rung": r.get("rung", ""), "lane": r.get("lane", "-"), "started": _ts(r["ts"])}
        elif st == "rung":
            live.pop((key, r.get("rung")), None)
        elif st in ("end", "start"):
            for k in [k for k in live if k[0] == key]:
                live.pop(k)
    return list(live.values())


def causes(lanes: list[dict], rows: list[dict], now: float, last_output: Callable[[dict], float | None],
           rung_timeout: Callable[[str], float], median: Callable[[list, str], float | None] = nightly.median_land_s,
           only=(), loop_start: float = 0.0, try_running: Callable[[dict], bool] = lambda lane: False) -> list[dict]:
    """Every slow thing now: [{key, lane, step, kind, why, period}]; `period` is how long one more strike waits."""
    out = []
    running = {}
    by_lane: dict[str, list[dict]] = {}  # one pass: each lane's queue rows, in order (#9332)
    for r in rows:
        if r.get("event") == "queue":
            by_lane.setdefault(r.get("lane"), []).append(r)
    for lane in lanes:
        if (s := watched(lane, only)) is None:
            continue
        running[lane["id"]] = s
        lane_rows = by_lane.get(lane["id"], [])
        since = sent_at(lane_rows, lane["id"], s["step"])
        med = median(lane_rows, lane["id"])
        seen = last_output(lane)
        busy = try_running(lane) or bool(seen and now - seen < SILENT_S)  # #8256: a running try or a pane that printed lately is work
        limit = max(SLOW_FACTOR * (med or 0), SLOW_FLOOR_S)
        if s.get("state") == "sent" and since and med and not busy and now - since > limit:
            out.append({"key": f"slow:{lane['id']}:{s['step']}", "lane": lane["id"], "step": s["step"], "kind": "slow-step", "period": max(med, SLOW_FLOOR_S),
                        "why": f"step {s['step']} has run {(now - since) / 60:.0f} min, past {limit / 60:.0f} min (the larger of {SLOW_FACTOR:g}x the lane's "
                               f"median land time, {med / 60:.0f} min, and {SLOW_FLOOR_S // 60} min)"})
        if s.get("state") == "sent" and seen and now - seen >= SILENT_S and not try_running(lane):
            out.append({"key": f"silent:{lane['id']}:{s['step']}", "lane": lane["id"], "step": s["step"], "kind": "silent-session",
                        "period": SILENT_S, "why": f"the session of step {s['step']} has shown no output for {(now - seen) / 60:.0f} min"})
    for r in open_rungs(rows):
        s = running.get(r["lane"])
        head = str((s or {}).get("head") or "")[:9]
        if not s or not head or not r["key"].endswith(".." + head) or r["started"] < loop_start:
            continue  # not this lane's current check, or a check that died with an earlier loop
        limit = max(rung_timeout(r["rung"]) or 0, RUNG_S)
        if now - r["started"] > limit:
            lane_id, step = r["lane"], s["step"]
            out.append({"key": f"rung:{r['key']}:{r['rung']}", "lane": lane_id, "step": step, "kind": "rung-timeout", "period": limit,
                        "head": r["key"].split("..")[-1], "why": f"the {r['rung']} rung of {r['key']} started {(now - r['started']) / 60:.0f} min "
                                                                   f"ago, past its {limit / 60:.0f} min timeout"})
    return out


def _idle_prompt(capture: str) -> bool:
    """An empty input line (a ❯ line with no text), no spinner (`esc to interrupt`): the session waits for a message."""
    from fichero_builder import tell
    return "❯" in capture and "esc to interrupt" not in capture and not tell.input_unsent(capture)


def pane_rules(lanes, rows, now, panes: dict, *, pane_text, enter, redeliver, alert, only=(), try_running=lambda lane: False) -> list[str]:
    """#8014: two rules read from the lanes' panes; `panes` is their memory (kept in the watchdog state file).
    - unsent-draft: the input line held an undimmed draft (`tell.input_unsent`) for over DRAFT_S and the input line holds a collapsed
      `[Pasted text` marker (`tell.awaiting_enter`) or typed text on an idle pane (`tell.stuck_after_turn`, #8092): Enter is pressed (never during a turn or for a numbered menu) and one `watchdog` row says so (once per draft, #8259); a step `sent` that still shows the text after DRAFT_S more raises one alert carrying the pane text and no second Enter.
    - idle-prompt: a step `sent` whose pane shows an idle empty prompt with no output change for IDLE_S after the send is told again
      once (a `watchdog` row); still idle IDLE_S after that, one alert at once (the 3 h 'sent with no word' alert came too late)."""
    from fichero_builder import tell
    did = []
    for lane in lanes:
        if (s := watched(lane, only)) is None:
            panes.pop(lane["id"], None)
            continue
        cap = pane_text(lane)
        if cap is None:
            panes.pop(lane["id"], None)
            continue
        e = panes.get(lane["id"]) or {}
        if e.get("step") != s["step"]:
            e = {"step": s["step"]}
        panes[lane["id"]] = e
        if tell.input_unsent(cap):
            for k in ("idle_since", "hash"):
                e.pop(k, None)
            e.setdefault("draft_since", now)
            if now - e["draft_since"] > DRAFT_S and (tell.awaiting_enter(cap) or tell.stuck_after_turn(cap)):  # a permission menu's `❯ 1. Yes` is undimmed text too: no Enter
                if e.get("draft_enters", 0) >= 1:  # #8259: Enter once per draft; a second one does not start the turn either: a person sees the pane
                    if s.get("state") == "sent" and not e.get("draft_alerted"):
                        alert(lane["id"], s["step"], f"watchdog unsent-draft: Enter was pressed once and step {s['step']} still shows text in its input line; the pane:\n{tell.ANSI.sub('', cap)[-1500:]}")
                        e["draft_alerted"] = True
                    continue
                enter(lane)
                e["draft_enters"] = e.get("draft_enters", 0) + 1
                journal.append("watchdog", lane=lane["id"], step=s["step"], cause="unsent-draft", detail=f"the input line held an unsent draft for {(now - e['draft_since']) / 60:.0f} min; Enter pressed")
                did.append(f"unsent-draft:{lane['id']}: Enter pressed")
                e["draft_since"] = now
            continue
        for k in ("draft_since", "draft_enters", "draft_alerted"):
            e.pop(k, None)
        if s.get("state") != "sent" or not _idle_prompt(cap):
            for k in ("idle_since", "hash", "redelivered_at", "alerted"):
                e.pop(k, None)
            continue
        if e.get("hash") != (h := zlib.crc32(cap.encode())):  # any output change starts the idle clock again
            e["hash"], e["idle_since"] = h, now
        if try_running(lane):  # #8256: the session waits for its try, not for a message
            e["idle_since"] = now
            continue
        since = max(e["idle_since"], sent_at(rows, lane["id"], s["step"]))
        if "redelivered_at" not in e:
            if now - since >= IDLE_S:
                said = redeliver(lane, s)
                journal.append("watchdog", lane=lane["id"], step=s["step"], cause="idle-prompt", detail=f"the pane sat at an empty prompt for {(now - since) / 60:.0f} min after the send; the message was sent again" + (f" ({said})" if said else ""))
                did.append(f"idle-prompt:{lane['id']}: message sent again")
                e["redelivered_at"] = now
        elif not e.get("alerted") and now - e["redelivered_at"] >= IDLE_S:
            aid = alert(lane["id"], s["step"], f"watchdog idle-prompt: the pane of step {s['step']} is still at an empty prompt {IDLE_S // 60} min after the message was sent again")
            e["alerted"] = True
            did.append(f"idle-prompt:{lane['id']}: alert {aid}")
    return did


def check(lanes: list[dict], rows: list[dict], now: float, *, last_output, rung_timeout, nudge: Callable[[dict, str], str],
          stop_retry: Callable[[str, str, str], str], cancel: Callable[[str], None], alert: Callable[[str, str, str], str],
          state: Path | None = None, median=nightly.median_land_s, only=(), loop_start: float = 0.0, pane_text=None, enter=None, redeliver=None,
          try_running: Callable[[dict], bool] = lambda lane: False) -> list[str]:
    """One watchdog pass; returns what it did, one line each. `state` keeps the strikes (default <state dir>/watchdog.json)."""
    f = state or journal.STATE / "watchdog.json"
    try:
        strikes = json.loads(f.read_text())
    except (OSError, ValueError):
        strikes = {}
    now_causes = causes(lanes, rows, now, last_output, rung_timeout, median, only, loop_start, try_running)
    did = []
    by_id = {x["id"]: x for x in lanes}
    for c in now_causes:
        seen = strikes.get(c["key"])
        if seen is None:  # the first strike: one alert with the evidence and the action
            if c["kind"] == "rung-timeout":
                action = "nothing yet; one more timeout and the ladder is cancelled and the step retried once"
            else:
                said = nudge(by_id.get(c["lane"], {"id": c["lane"]}), NUDGE.format(why=c["why"]))
                action = ("nudged the session" if not said else
                          f"none: no live session to nudge ({said}); the step is sent with no session, a person's call")
            aid = alert(c["lane"], c["step"], f"watchdog {c['kind']}: {c['why']}; action: {action}")
            # with no session there is nothing to stop: the strike never escalates (local.run.sent-needs-a-live-session)
            strikes[c["key"]] = {"strike": 2 if c["kind"] != "rung-timeout" and said else 1, "at": now, "alert": aid}
            did.append(f"{c['key']}: alert {aid}, {action}")
        elif seen["strike"] == 1 and now - seen["at"] >= c["period"]:  # the second strike: stop and retry, once
            if c["kind"] == "rung-timeout":
                cancel(c["head"])
            why = stop_retry(c["lane"], c["step"], seen.get("alert", "")) if c["step"] else "no step to retry"
            action = ("cancelled the ladder, " if c["kind"] == "rung-timeout" else "stopped the session, ") + (f"retry: {why}" if why else "retried once")
            journal.append("watchdog", lane=c["lane"], step=c["step"], cause=c["kind"], alert=seen.get("alert", ""), detail=f"{c['why']}; {action}")
            strikes[c["key"]] = {**seen, "strike": 2, "at": now}
            did.append(f"{c['key']}: {action}")
    live = {c["key"] for c in now_causes}
    panes = strikes.get("_panes", {})
    if pane_text is not None:
        did += pane_rules(lanes, rows, now, panes, pane_text=pane_text, enter=enter, redeliver=redeliver, alert=alert, only=only, try_running=try_running)
    strikes = {k: v for k, v in strikes.items() if k in live}
    strikes["_panes"] = panes  # a cause that ended is forgotten; the same step slow again later is new
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(strikes))
    except OSError:
        pass
    return did


# The velocity check (builder.selftest, owner 2026-12-03): every [VELOCITY_S] the loop measures whether the landing machinery moves,
# code only. Each metric is named with its number and the rule it broke.
VELOCITY_S = 10 * 60
RULES = {
    "swift-on-this-mac": "a Swift build or test ran on this Mac (the Pro) in the last hour",
    "swift-zero-tests": "a Swift test run executed 0 tests in the last hour",
    "train-stalled": "steps wait to land and no train ran for 20 min",
    "train-size-one": "the train size is 1 with 4+ steps waiting",
    "runner-idle": "an iMac or M4 Air runner had under 30% of its cores busy over the hour while 5+ steps wait for checks or trains",
    "landed-rate": "steps landed per hour over the last 6 h fell below half the rate of the 24 h before",
    "load-suspect": "a runner's load per core is over runner_max_load while its CPU is over 15% idle (a spinning-process storm, not work)",
    "idle-sessions": "more than 3 worker sessions are open with no step being written",
}
IDLE_RUNNERS = ("imac", "m4")  # the runner hosts whose idleness is judged (`imac:...`, `m4:...`)


SPEED_RULES = {
    "loop-gap": "the builder loop did not tick for over 10 minutes in the last hour",
    "app-green": "under 50% of the last 10 app trains were green",
    "first-pass": "under 40% of the last 20 landed steps passed their first check",
    "zero-landing-writers": "over 30% of the last 24 h of writer-hours ran on lanes with no landing",
}


def rolling_speed(rows: list[dict], now: float) -> dict:
    """The throughput numbers (daily speed row, #9179) of the 24 h before `now`; `rows` all carry a stamp that parses (velocity_check filters them once)."""
    iso = lambda x: datetime.fromtimestamp(x).strftime("%Y-%m-%dT%H:%M:%S")  # noqa: E731
    return throughput.window(iso(now - 86400), iso(now + 1), rs=rows)["window"]


def speed_rules(rows: list[dict], now: float, speed: dict | None = None) -> list[dict]:
    """The speed rules broken now ([{metric, number, rule}], the shape `velocity` returns): a loop gap over 10 minutes in the last hour,
    app green under 50% of the last 10 app trains, first pass under 40% of the last 20 landings, zero-landing writer-hours over 30%.
    `rows` all carry a stamp that parses; `speed` is the `rolling_speed` of the same rows when the caller has it."""
    hits = []

    def hit(metric: str, number) -> None:
        hits.append({"metric": metric, "number": number, "rule": SPEED_RULES[metric]})
    tick = [_ts(r["ts"]) for r in rows if r.get("event") == "loop" and r.get("state") == "tick"]
    if gaps := [b - a for a, b in zip(tick, tick[1:]) if b - a > throughput.GAP_S and now - 3600 <= b <= now]:
        hit("loop-gap", round(max(gaps) / 60))
    app = [r for r in rows if r.get("event") == "train" and "result" in r and throughput.area(r) == "app"][-10:]
    if len(app) >= 10 and (g := sum(r["result"] == "green" for r in app) / len(app)) < 0.5:
        hit("app-green", round(g, 2))
    checks, first = {}, []
    for r in rows:
        if r.get("event") == "queue" and r.get("state") == "checking":
            checks[(r.get("lane"), r.get("step"))] = checks.get((r.get("lane"), r.get("step")), 0) + 1
        elif r.get("event") == "queue" and r.get("state") == "landed":
            first.append(checks.pop((r.get("lane"), r.get("step")), 0) <= 1)
    if len(first[-20:]) >= 20 and (p := sum(first[-20:]) / 20) < 0.4:
        hit("first-pass", round(p, 2))
    w = rolling_speed(rows, now) if speed is None else speed
    if w["session_h"] and (z := w["zero_landing_session_h"] / w["session_h"]) > 0.3:
        hit("zero-landing-writers", round(z, 2))
    return hits


def velocity(rows: list[dict], lanes: list[dict], train_size: int, now: float, speed: dict | None = None) -> list[dict]:
    """Every velocity rule broken now: [{metric, number, rule}]. Pure over the journal rows, the lanes and the remembered train size."""
    hour = [r for r in rows if now - _ts(r.get("ts", "")) <= 3600]
    hits = []

    def hit(metric: str, number, rule: str) -> None:
        hits.append({"metric": metric, "number": number, "rule": RULES[rule]})

    on_mac = sum(1 for r in hour if (r.get("event") == "check" and r.get("state") in ("swift-tests", "build-remote") and check_tool.on_this_mac(str(r.get("runner", ""))))
                 or (r.get("event") == "route" and r.get("kind") == "swift-tests" and check_tool.on_this_mac(str(r.get("where", "")))))
    if on_mac:
        hit("swift-on-this-mac", on_mac, "swift-on-this-mac")
    zero = sum(1 for r in hour if r.get("event") == "check" and ((r.get("state") == "not-run" and r.get("reason") == check_tool.ZERO_TESTS)
                                                                 or (r.get("state") == "swift-tests" and r.get("tests") == 0)))
    if zero:
        hit("swift-zero-tests", zero, "swift-zero-tests")
    steps = [s for x in lanes for s in x.get("steps", [])]
    waiting = [s for s in steps if s.get("state") == "train" and not s.get("train_id") and "train_back" not in s and s.get("owed_wait_until", 0) <= now]  # a step in its owed-not-run wait is not stalled; a sent-back one (#8607) is its lane's
    if waiting and not any(s.get("train_id") for s in steps if s.get("state") not in ("landed", "parked")):  # a running train holds its steps' train_id; a stale one on a landed or parked step hides nothing
        last = max([_ts(r["ts"]) for r in rows if r.get("event") == "train"] + [min(s.get("train_since", 0.0) for s in waiting)])
        if now - last > 20 * 60:
            hit("train-stalled", round((now - last) / 60), "train-stalled")
    if train_size == 1 and len(waiting) >= 4:
        hit("train-size-one", len(waiting), "train-size-one")
    if sum(1 for s in steps if s.get("state") in ("done", "train")) >= 5:
        per: dict = {}
        for r in hour:
            if r.get("event") == "runner" and r.get("reachable") and str(r.get("runner", "")).partition(":")[0] in IDLE_RUNNERS:
                per.setdefault(r["runner"], []).append(float(r.get("load", 0)) / max(1, int(r.get("cores", 1))))
        for name, busy in sorted(per.items()):
            if (mean := sum(busy) / len(busy)) < 0.3:
                hit(f"runner-idle:{name}", round(mean, 2), "runner-idle")
    latest: dict = {}
    for r in hour:
        if r.get("event") == "runner" and r.get("runner"):
            latest[r["runner"]] = r  # file order: the last one wins
    for name, r in sorted(latest.items()):
        if r.get("load_suspect"):
            hit(f"load-suspect:{name}", round(float(r["load"]) / max(1, int(r["cores"])), 1), "load-suspect")
    landed = [now - _ts(r["ts"]) for r in rows if r.get("event") == "queue" and r.get("state") == "landed"]
    recent, before = sum(1 for a in landed if a <= 6 * 3600) / 6, sum(1 for a in landed if 6 * 3600 < a <= 30 * 3600) / 24
    if before and recent < before / 2:
        hit("landed-rate", round(recent, 2), "landed-rate")
    idle = sum(1 for x in lanes if x.get("feed") and x.get("cursor", 0) < len(x.get("steps", [])) and x["steps"][x["cursor"]].get("state") != "sent")
    if idle > 3:
        hit("idle-sessions", idle, "idle-sessions")
    return hits + speed_rules(rows, now, speed)


def velocity_check(lanes: list[dict], rows: list[dict], train_size: int, now: float, alert: Callable[[str], str]) -> list[dict]:
    """One velocity pass: one `velocity` row (its hits), and ONE alert when there are hits whose metrics differ from the last row's."""
    rows = [r for r in rows if _ts(r.get("ts", ""))]  # the stamp is parsed here once; the rules below read good stamps only
    speed = rolling_speed(rows, now)  # the 24 h compute runs once a pass: the zero-landing rule and the hourly row share it
    hits = velocity(rows, lanes, train_size, now, speed)
    last = next((r for r in reversed(rows) if r.get("event") == "velocity"), {})
    if hits and {h["metric"] for h in hits} != {h["metric"] for h in last.get("hits", [])}:
        alert("velocity: " + "; ".join(f"{h['metric']} {h['number']} (rule: {h['rule']})" for h in hits))
    if now - max([_ts(r.get("ts", "")) for r in rows if r.get("event") == "speed" and r.get("kind") == "rolling"] or [0.0]) >= 3600:
        journal.append("speed", kind="rolling", **speed)  # #9179: the hourly row
    journal.append("velocity", hits=hits, swift_down=check_tool.swift_down())  # local.train.swift-down-holds-app-steps
    return hits


HEARTBEAT_MIN_S, HEARTBEAT_MAX_S, HEARTBEAT_RECENT = 90.0, 600.0, 20  # the alert limit never under 90 s nor over 10 min; the last 20 ticks are "recent"


def heartbeat_limit(rows: list[dict], tick_s: float, ticks: int, now: float) -> tuple[float | None, float, float]:
    """(age of the last tick at `now`, the tick used, the silence limit in s). The tick is the MEASURED one (work + sleep: the median gap between the last
    HEARTBEAT_RECENT tick rows, gaps over HEARTBEAT_MAX_S left out as not healthy); with no gap to measure it is `tick_s`.
    The limit is max(`ticks` x tick, HEARTBEAT_MIN_S), never over HEARTBEAT_MAX_S."""
    at = [time.mktime(time.strptime(r["ts"], "%Y-%m-%dT%H:%M:%S")) for r in [r for r in rows if r.get("event") == "loop" and r.get("state") == "tick"][-HEARTBEAT_RECENT:]]  # slice first, parse the last few only
    gaps = [y - x for x, y in zip(at, at[1:]) if 0 < y - x <= HEARTBEAT_MAX_S]
    tick_s = statistics.median(gaps) if gaps else tick_s
    return (now - at[-1] if at else None), tick_s, min(HEARTBEAT_MAX_S, max(ticks * tick_s, HEARTBEAT_MIN_S))


WATCHDOG_WINDOW_S, WATCHDOG_MAX, STACKS_KEPT = 3600.0, 3, 10  # #9172: this many restarts in the window page instead; no tick for HEARTBEAT_MAX_S restarts
LOOP_RSS_MAX_MB = 2048  # #8550: a loop whose newest tick reports more resident MB restarts between trains. ponytail: a fixed figure; lower it once the tick rows' rss_mb show the flat level


def _dump_loop_stacks(pid: int, to: Path) -> None:
    """The stuck loop's stacks, best effort: a process that is gone has none."""
    try:
        subprocess.run(["/usr/bin/sample", str(pid), "3", "-file", str(to)], capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass


def watchdog_restart(root, tick_s: float = 30.0, now: float | None = None, push=None, dump=_dump_loop_stacks) -> str:
    """#9172, run by `builder heartbeat --restart ROOT` (its launchd job, a process apart from the loop) at load and every few ticks.
    A live loop (`queue.other_loop`: never a pid a reboot left behind) with no `loop tick` row since HEARTBEAT_MAX_S after the later of its last tick and its start (loop.pid's mtime) dumps the loop's stacks, ends it and its tree and starts
    a new one (`queue.restart_loop`: loop.pid names it, so a KeepAlive loop refuses to run beside it), with one `loop restarted-by-watchdog` row and
    one push. WATCHDOG_MAX restarts inside an hour restart nothing more: one push and a `watchdog-gave-up` row, written only once the push went
    out (a push that failed is a `page-failed` row and is tried again). #8550: a loop whose newest tick reports `rss_mb` over LOOP_RSS_MAX_MB is
    restarted the same way, but only between trains. Returns ok, no-loop, restarted, refused, gave-up, gave-up-quiet or page-failed."""
    from fichero_builder import queue  # restart_loop lives in the queue, which imports this module
    t = time.time() if now is None else now
    ts = lambda r: time.mktime(time.strptime(r["ts"], "%Y-%m-%dT%H:%M:%S"))  # noqa: E731
    rows = journal.read_cached(markers=(b'"event": "loop"',), cap=journal.KEY_CAP)
    old = queue.other_loop()  # a live `fichero_builder loop` in loop.pid; a pid a reboot left behind (dead or reused) is no loop and is never touched
    if not old:
        return "no-loop"  # the loop agent (KeepAlive, RunAtLoad) starts it
    try:
        started = (journal.STATE / "loop.pid").stat().st_mtime  # the loop writes loop.pid when it starts: a tick from before that is its predecessor's
    except OSError:
        started = 0.0
    tick_rows = [(ts(r), r) for r in rows if r.get("event") == "loop" and r.get("state") == "tick"]
    ticks = [x for x, _ in tick_rows if x >= started]
    silent = t - max([started, *ticks]) >= HEARTBEAT_MAX_S
    last_rss = next((r.get("rss_mb") for x, r in reversed(tick_rows) if x >= started), None)  # #8550: the newest tick of this loop's RSS, never its predecessor's
    bloated = last_rss is not None and last_rss > LOOP_RSS_MAX_MB and not queue.train_running()  # never during a train
    if not silent and not bloated:
        return "ok"
    if silent:
        why = f"no loop tick for {int(t - ticks[-1])} s" if ticks else f"no loop tick since the loop started {int(t - started)} s ago"
    else:
        why = f"loop RSS {last_rss:g} MB over the {LOOP_RSS_MAX_MB} MB limit, between trains"
    send = push or nightly.text_owner
    recent = [ts(r) for r in rows if r.get("state") == "restarted-by-watchdog" and t - ts(r) < WATCHDOG_WINDOW_S]
    if len(recent) >= WATCHDOG_MAX:
        if any(r.get("state") == "watchdog-gave-up" and ts(r) >= min(recent) for r in rows):
            return "gave-up-quiet"
        msg = f"builder loop: {why}; {len(recent)} watchdog restarts in the last hour, not restarting again"
        try:
            send(msg)
        except (RuntimeError, OSError, subprocess.SubprocessError) as e:
            journal.append("loop", state="page-failed", detail=f"{type(e).__name__}: {e}"[:300])
            return "page-failed"
        journal.append("loop", state="watchdog-gave-up", detail=msg)
        return "gave-up"
    dump(old, journal.STATE / f"loop-stacks-{int(t)}-{old}.txt")
    for f in sorted(journal.STATE.glob("loop-stacks-*.txt"), key=lambda p: p.stat().st_mtime)[:-STACKS_KEPT]:
        f.unlink(missing_ok=True)  # the newest STACKS_KEPT stay
    pid = queue.restart_loop(root, tick_s)
    if not pid:
        return "refused"
    journal.append("loop", state="restarted-by-watchdog", detail=why, pid=pid, was=old)
    try:
        send(f"builder loop restarted by the watchdog: {why}")
    except (RuntimeError, OSError, subprocess.SubprocessError) as e:
        journal.append("loop", state="page-failed", detail=f"{type(e).__name__}: {e}"[:300])
    return "restarted"
