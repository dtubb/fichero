"""The fast reads a manager calls instead of reading the journal (builder-console.machines, builder-console.mcp.fast-reads): which
machines are up and what runs on each, what is happening now, one lane, the trains, landings per day, why steps wait. Each reads the
journal through `rows()`: only the events these views need are parsed, only the new bytes each call, so a 120 MB journal answers in
well under 2 s. The console's Machines panel and the MCP tools call the same functions."""
from __future__ import annotations

import json
import time
from collections import Counter

from fichero_builder import check_tool, journal, queue

EVENTS = ("alert", "alert-answer", "landed", "train", "runner", "activity", "slots", "loop")
MARKERS = tuple(f'"event": "{e}"'.encode() for e in EVENTS) + (b'"state": "drain-',)
KEEP_ACTIVITY_S = 2 * 86400  # a check or train running is under STALE_HOURS old; older activity rows are not kept


def _ts(s) -> float:
    try:
        return time.mktime(time.strptime(str(s)[:19].replace(" ", "T"), "%Y-%m-%dT%H:%M:%S"))
    except ValueError:
        return 0.0


def _keep(r: dict) -> bool:
    ev = r.get("event")
    if ev == "queue":
        return str(r.get("state", "")).startswith("drain-")
    if ev == "activity":
        return time.time() - _ts(r.get("ts")) < KEEP_ACTIVITY_S
    return ev in EVENTS


def rows() -> list[dict]:
    """The owner's journal rows these views read, in file order."""
    return journal.read_cached(keep=_keep, markers=MARKERS)


def _runner_streaks(rs: list[dict]) -> dict:
    """runner -> {row: its latest `runner` row, since: when the current up or down streak began}."""
    out: dict = {}
    for r in rs:
        if r.get("event") != "runner" or not r.get("runner"):
            continue
        o = out.get(r["runner"])
        out[r["runner"]] = {"row": r, "since": o["since"] if o and bool(o["row"].get("reachable")) == bool(r.get("reachable")) else r["ts"]}
    return out


def _slot_index(name: str) -> int:
    return 0 if name == "ladder" else int(name.rpartition("-")[2]) - 1


def _held_slots(rs: list[dict], now: float) -> list[dict]:
    """The ladder slots held now (lock file's pid runs, `.files` stands), each with its index, the check's name, and the running
    check or train activity that carries it: lane, rung now, minutes."""
    from fichero_builder import console
    acts = {a["key"]: a for a in console.activity([r for r in rs if r.get("event") == "activity"])["running"]}
    out = []
    for slot in journal.ladder_slots_known():
        try:
            name = json.loads((journal.STATE / f"{slot}.files").read_text()).get("name", "")
        except (OSError, ValueError):
            continue
        holder = journal.holders([slot])
        if not console._alive(holder.split(" ")[0]):
            continue
        a = acts.get(name) or {}
        out.append({"slot": slot, "index": _slot_index(slot), "check": name, "holder": holder, "lane": a.get("lane", ""), "rung": a.get("now", ""),
                    "minutes": round((now - _ts(a["started"])) / 60, 1) if a.get("started") else None})
    return out


def machines(rs: list[dict], cfg, now: float | None = None) -> dict:
    """Per host: up or down and since when, and per gate dir (a slot) its cores, load per core, free RAM, swap used, free disk, whether
    the loop counts it or why not (check_tool.runner_slots' reason), and what the ladder in it runs now. `cfg`: the pinned [check]."""
    now = now or time.time()
    tick_s = 30.0 if cfg.slots_from_runners else 100.0
    latest = _runner_streaks(rs)
    state = {n: {**v["row"], "at": _ts(v["row"]["ts"])} for n, v in latest.items()}
    n_slots, why = check_tool.runner_slots(state, cfg, now, tick_s)
    names = check_tool._runners(cfg)
    held = _held_slots(rs, now)
    hosts: dict = {}
    for i, name in enumerate(names):
        host, _, base = name.partition(":")
        v = latest.get(name)
        r = v["row"] if v else {}
        run = next((h for h in held if names and h["index"] % len(names) == i), None)  # a ladder starts at its slot's own runner
        h = hosts.setdefault(host, {"host": host, "up": False, "since": None, "slots": []})
        up = bool(r.get("reachable"))
        if v and (not h["since"] or up and not h["up"] or up == h["up"] and v["since"] < h["since"]):
            h["since"] = v["since"]
        h["up"] = h["up"] or up
        cores = r.get("cores")
        h["slots"].append({
            "runner": name, "path": base or ".", "up": up, "row_at": r.get("ts"), "cores": cores,
            "load_per_core": round(r["load"] / max(1, cores), 2) if up else None, "free_ram_gb": r.get("free_ram_gb"),
            "swap_used_gb": r.get("swap_used_gb"), "free_disk_gb": r.get("free_gb"),
            "counted": why.get(name, "").startswith("counts"), "withheld": "" if why.get(name, "").startswith("counts") else why.get(name, ""),
            "running": run})
    for h in hosts.values():
        h["listed"] = len(h["slots"])
        h["in_use"] = sum(1 for s in h["slots"] if s["running"])
    return {"ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now)), "slots_counted": n_slots, "parallel": cfg.parallel,
            "hosts": list(hosts.values()), "local_running": [h for h in held if not names]}


def machines_now(root) -> dict:
    """`machines` for the checkout `root`: its pinned [check] and the journal."""
    cfg = check_tool.load(check_tool.pinned_root(root))
    return machines(rows(), cfg)


def open_alerts(rs: list[dict]) -> list[dict]:
    answered = {r.get("id") for r in rs if r.get("event") == "alert-answer" and r.get("ok")}
    return [{k: r.get(k) for k in ("id", "ts", "lane", "step", "what", "actions")} for r in rs
            if r.get("event") == "alert" and r.get("id") and r.get("id") not in answered]


def alerts(rs: list[dict]) -> dict:
    """The open alerts and their count by kind (the first word of `what`)."""
    o = open_alerts(rs)
    return {"count": len(o), "by_kind": dict(Counter(str(a.get("what") or "").split(" ")[0] or "?" for a in o)), "open": o[-50:]}


def trains(rs: list[dict], n: int = 10) -> list[dict]:
    keys = ("id", "ts", "steps", "candidate", "result", "landed", "again", "extra_runs")
    return [{k: r.get(k) for k in keys} for r in rs if r.get("event") == "train"][-n:]


def landings_per_day(rs: list[dict], days: int = 14) -> dict:
    """Landings (the `landed` rows that end a landing) by day, the last `days` days that have any, and the sum."""
    by = Counter(str(r["ts"])[:10] for r in rs if r.get("event") == "landed" and r.get("step") == "done")
    top = dict(sorted(by.items())[-days:])
    return {"days": top, "total": sum(top.values())}


def _steps_by_state(lanes: list[dict]) -> dict:
    return dict(Counter(queue.state_view(x, s)["state"] for x in lanes for s in x["steps"]))


def now(rs: list[dict], lanes: list[dict], loop_lanes: int, today: str | None = None, t: float | None = None) -> dict:
    """What is happening: landed today, the train last run and its age, steps by state, writers in use against the lanes limit, the drain
    row last written, the open alerts."""
    t = t or time.time()
    today = today or time.strftime("%Y-%m-%d", time.localtime(t))
    landed = [r for r in rs if r.get("event") == "landed" and r.get("step") == "done" and str(r["ts"]).startswith(today)]
    tr = trains(rs, 1)
    drain = next((r for r in reversed(rs) if r.get("event") == "queue"), None)
    writers = [x["id"] for x in lanes if x.get("kind", "worker") != "external" and any(queue.state_view(x, s)["state"] in ("sent", "fixing") for s in x["steps"])]
    return {
        "landed_today": {"count": len(landed), "issues": sorted({n for r in landed for n in r.get("issues", []) if n not in r.get("left_open", [])})},
        "train": {**tr[0], "age_s": int(t - _ts(tr[0]["ts"]))} if tr else None,
        "waiting_for_train": [f"{x['id']}/{s['step']}" for x in lanes for s in queue.live_steps(x) if s["state"] == "train"],
        "steps_by_state": _steps_by_state(lanes),
        "writers": {"in_use": len(writers), "limit": loop_lanes, "lanes": writers},
        "drain": {"state": drain["state"], "ts": drain["ts"], "lane": drain.get("lane"), "detail": drain.get("detail", "")} if drain else None,
        "alerts_open": len(open_alerts(rs)),
    }


def lane(lanes: list[dict], lane_id: str, t: float | None = None) -> dict:
    """One lane: its flags, cursor and each step with its state, why and age. Raises ValueError for a lane that does not exist."""
    x = next((x for x in lanes if x["id"] == lane_id), None)
    if x is None:
        raise ValueError(f"no lane {lane_id!r}: one of {', '.join(y['id'] for y in lanes)}")
    out = []
    for i, s in enumerate(x["steps"]):
        v = queue.state_view(x, s, t)
        out.append({"step": s["step"], "state": v["state"], "why": v["why"], "age_s": int(v["age_s"]), "issues": s.get("issues", []),
                    "rounds": s.get("rounds", 0), "current": i == x["cursor"]})
    return {"lane": x["id"], "kind": x.get("kind", "worker"), "paused": bool(x.get("paused")), "held": bool(x.get("hold")), "cursor": x["cursor"], "steps": out}


def why_waiting(lanes: list[dict], t: float | None = None) -> list[dict]:
    """Each lane's current step when it is not moving: its state, why, and the lane's flags."""
    out = []
    for x in lanes:
        if x["cursor"] >= len(x["steps"]):
            continue
        s = x["steps"][x["cursor"]]
        v = queue.state_view(x, s, t)
        if v["state"] in ("queued", "train", "blocked", "red", "fixing", "done-not-landed") or v["flags"]:
            out.append({"lane": x["id"], "step": s["step"], "state": v["state"], "why": v["why"], "age_s": int(v["age_s"]), "flags": v["flags"]})
    return out
