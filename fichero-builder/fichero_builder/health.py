"""local.health.hourly-numbers (#8279): `builder health` prints the hourly numbers the manager reads, each beside its target.
Reads the journal's last `--hours` and the queue; writes nothing. `now` and the rows are arguments, so a test runs it on a fake clock."""
from __future__ import annotations

import collections
import datetime as dt
import json
import time

from fichero_builder import queue, rung_stall, throughput, train_areas

AREAS = ("docs", "app", "other")
TARGETS = {"landed_h": 3.5, "trains_h": 1.0, "steps_per_train": 3.5, "green_pct": 75, "train90": 25.0, "lock90": 30.0,
           "train_wait_max": 30.0, "steps_alert": 2.0, "waste": 0.5}
INFRA = ("infra", "base-red", "swift-held", "timeout")  # a train result that is not the change's own verdict


def _ts(t: float) -> str:
    return dt.datetime.fromtimestamp(t).isoformat(timespec="seconds")


def compute(rs: list[dict], lanes: list[dict], now: float, hours: float = 1.0, max_run_min: float = 30.0) -> dict:
    """The numbers of rows `rs` (already cut to the window of `hours` ending at `now`) and the queue's `lanes`."""
    h = max(hours, 1e-9)
    tp = throughput.compute(rs)  # the one place trains, steps per train, outcomes, durations and cut checks are worked out
    n = tp["_numbers"](tp["_all"], 1)  # the window's totals: one "day"
    area_of: dict = {}
    extra, lock, builds, remote, runners = 0, [], 0, 0, {}
    for r in rs:
        e = r.get("event")
        if e == "train" and "result" in r:
            extra += int(r.get("extra_runs") or 0)
            for k in r.get("landed") or []:
                area_of[k] = train_areas.family(r.get("area") or "app")
        elif e == "check" and r.get("state") == "heavy-lock-got":
            lock.append(float(r.get("waited_s") or 0))
        elif e == "activity" and r.get("kind") == "build" and r.get("state") == "start":
            builds += 1
        elif e == "test" and r.get("remote"):
            remote += 1
        elif e == "runner" and r.get("runner") and "state" not in r:
            runners[r["runner"]] = r.get("reachable") is not False
    by_area = collections.Counter()
    landed = 0
    for r in rs:
        if r.get("event") == "queue" and r.get("state") == "landed":
            landed += 1
            by_area[area_of.get(f"{r.get('lane')}/{r.get('step')}", "app")] += 1
    res, nt = collections.Counter(), n["_trains"]
    for k, v in tp["results"].items():
        res["infra" if k in INFRA else k] += v
    waits = {"train": [], "done": []}
    over = 0
    for lane in lanes:
        for s in lane.get("steps") or []:
            if s.get("state") in waits:
                age = (now - float(s.get("entered_at") or now)) / 60
                waits[s["state"]].append(age)
                over += s["state"] == "train" and age > max_run_min
    run = sum(1 for lane in lanes if any(s.get("state") in ("sent", "fixing") for s in lane.get("steps") or []))
    queued = sum(1 for lane in lanes if any(s.get("state") == "queued" for s in lane.get("steps") or []))
    out = {
        "writers": {"running": run, "queued_lanes": queued}, "hours": hours, "landed_h": round(landed / h, 2), "landed_by_area": {a: round(by_area[a] / h, 2) for a in AREAS},
        "trains_h": round(nt / h, 2), "steps_per_train": n["steps_per_train"] if nt else None,
        "mix": {k: round(100 * v / nt) for k, v in sorted(res.items())} if nt else {},
        "green_pct": round(100 * res["green"] / nt) if nt else None, "infra_pct": round(100 * res["infra"] / nt) if nt else None,
        "timeouts": tp["results"].get("timeout", 0),
        "train50": n["train50"], "train90": n["train90"], "lock90": throughput._q(lock, .9),
        "backlog": {k: len(v) for k, v in waits.items()}, "oldest_wait": {k: round(max(v), 1) if v else 0.0 for k, v in waits.items()},
        "over_max_run": over, "builds_h": round(builds / h, 2), "remote_h": round(remote / h, 2),
        "runners": dict(sorted(runners.items())),
        "waste": round((extra + n["cut_checks"]) / landed, 2) if landed else None,
        "stall_min": rung_stall.stall_minutes(rs),  # #9096: minutes a train's rungs sat with no progress and no child process
    }
    out["flags"] = flags(out)
    return out


def flags(c: dict) -> list[str]:
    """The numbers that miss their target, one short line each ("" targets with no data yet are not flagged)."""
    T, f = TARGETS, []
    if c["landed_h"] < T["landed_h"]:
        f.append(f"landings {c['landed_h']}/h < {T['landed_h']}")
    if c["trains_h"] < T["trains_h"]:
        f.append(f"trains {c['trains_h']}/h < {T['trains_h']}")
    if c["steps_per_train"] is not None and c["steps_per_train"] < T["steps_alert"]:
        f.append(f"steps per train {c['steps_per_train']} < {T['steps_alert']}")
    if c["green_pct"] is not None and c["green_pct"] < T["green_pct"]:
        f.append(f"green {c['green_pct']}% < {T['green_pct']}%")
    if c["timeouts"]:
        f.append(f"{c['timeouts']} train timeout(s)")
    if c["infra_pct"] is not None and c["infra_pct"] >= 5:
        f.append(f"infra/base-red {c['infra_pct']}% >= 5%")
    if c["train90"] is not None and c["train90"] > T["train90"]:
        f.append(f"train p90 {c['train90']} min > {T['train90']}")
    if c["lock90"] is not None and c["lock90"] > T["lock90"]:
        f.append(f"build.lock wait p90 {c['lock90']} s > {T['lock90']}")
    if c["oldest_wait"]["train"] > T["train_wait_max"]:
        f.append(f"oldest train wait {c['oldest_wait']['train']} min > {T['train_wait_max']}")
    if c["over_max_run"]:
        f.append(f"{c['over_max_run']} step(s) in a train older than max_run_min")
    if c["waste"] is not None and c["waste"] >= T["waste"]:
        f.append(f"wasted-work ratio {c['waste']} >= {T['waste']}")
    f += [f"train {k} stalled {v:g} min" for k, v in c["stall_min"].items()]
    return f + [f"runner {k} down" for k, ok in c["runners"].items() if not ok]


def text(c: dict) -> str:
    T, a = TARGETS, c["landed_by_area"]
    v = lambda x, u="": "-" if x is None else f"{x}{u}"  # noqa: E731
    return "\n".join([
        f"builder health, last {c['hours']:g} h",
        f"landings/h   {c['landed_h']}  (docs {a['docs']}, app {a['app']}, other {a['other']})   target >= {T['landed_h']}",
        f"trains/h     {c['trains_h']}   steps/train {v(c['steps_per_train'])}   target >= {T['trains_h']} and >= {T['steps_per_train']} (alert < {T['steps_alert']})",
        "outcomes     " + (", ".join(f"{k} {p}%" for k, p in c["mix"].items()) or "-") + f"   target green >= {T['green_pct']}%, 0 timeouts, infra < 5%",
        f"train min    p50 {v(c['train50'])}  p90 {v(c['train90'])}   target p90 <= {T['train90']};  build.lock wait p90 {v(c['lock90'], ' s')}  target <= {T['lock90']} s",
        f"backlog      train {c['backlog']['train']} (oldest {c['oldest_wait']['train']} min), done {c['backlog']['done']} (oldest {c['oldest_wait']['done']} min);"
        f" {c['over_max_run']} past max_run_min   target oldest train <= {T['train_wait_max']} min, 0 past",
        f"writers      {c['writers']['running']} running, {c['writers']['queued_lanes']} lane(s) with a queued step",
        f"builds/h     {c['builds_h']}  remote tests/h {c['remote_h']}  runners " + (", ".join(f"{k} {'up' if ok else 'DOWN'}" for k, ok in c["runners"].items()) or "-"),
        f"waste        {v(c['waste'])}  (extra runs + cut checks per landing)   target < {T['waste']}",
        "stalled      " + (", ".join(f"{k} {v:g} min" for k, v in c["stall_min"].items()) or "-") + "  (rungs with no progress and no child process, per train)",
        "OFF TARGET: " + "; ".join(c["flags"]) if c["flags"] else "all numbers on target",
    ])


def main(a, now: float | None = None) -> int:
    now = time.time() if now is None else now
    hours = float(getattr(a, "hours", 1.0))
    rs = throughput.rows(_ts(now - hours * 3600), _ts(now + 1))
    c = compute(rs, queue.load(), now, hours)
    print(json.dumps(c, sort_keys=True) if getattr(a, "json", False) else text(c))
    return 1 if c["flags"] and getattr(a, "strict", False) else 0
