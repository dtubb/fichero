"""#9174: writer slots follow landings. Each tick a lane's writer time and landings are tallied; lanes are ranked for a slot by landings
per writer-hour over the last 12 h (after the build order); a lane with more than [loop].slot_hours_without_landing writer-hours and no landing,
or three silent kills of its step (`silent_kills`, counted where the loop kills a silent run) since its last landing, is set aside through the queue's own stop (paused, session stopped, so
`builder queue resume` brings it back) with one alert; its slot goes to the next lane."""
from __future__ import annotations

import json
import time

from fichero_builder import journal, queue_stop

LIMIT_H: list = [4.0]  # [loop].slot_hours_without_landing
HORIZON_H = 12  # the window the landing rate is read over; writer time is kept in hourly buckets
MAX_DT = 600.0  # a tick gap longer than this (the loop was stopped) adds no writer time beyond it
KILLS = 3  # silent kills of one step, with no landing, that set its lane aside
CLOCK: list = [time.time]


def _path():
    return journal.STATE / "lane-yield.json"


def read() -> dict:
    try:
        return json.loads(_path().read_text())
    except (OSError, ValueError):
        return {}


def _cursor(lane: dict) -> dict | None:
    return lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else None


def tick(lanes: list, handles: dict, q) -> list[str]:
    """Tally one tick for every lane (`q` is the queue module: alert); a lane no longer in `lanes` is forgotten. The ids set aside."""
    now, st, aside = CLOCK[0](), read(), []
    hour = int(now // 3600)
    st = {k: v for k, v in st.items() if k in {x["id"] for x in lanes}}
    for x in lanes:
        s, landed = _cursor(x), sum(1 for v in x["steps"] if v["state"] == "landed")
        r = st.setdefault(x["id"], {"t": now, "wh": 0.0, "seen": landed, "buckets": {}, "lands": [], "aside": False, "kbase": {}})
        dt, r["t"] = max(0.0, min(now - r["t"], MAX_DT)), now
        if x["id"] in handles and s and s["state"] == "sent":
            r["wh"] += dt
            r["buckets"][str(hour)] = r["buckets"].get(str(hour), 0.0) + dt
        if landed > r["seen"]:  # a landing resets the count
            r["lands"] += [now] * (landed - r["seen"])
            r["wh"], r["kbase"] = 0.0, {}
        r["seen"] = landed
        r["buckets"] = {k: v for k, v in r["buckets"].items() if hour - int(k) < HORIZON_H}
        r["lands"] = [t for t in r["lands"] if now - t <= HORIZON_H * 3600]
        if r["aside"] and not x.get("paused"):  # `builder queue resume`: a fresh count
            r.update(aside=False, wh=0.0, kbase={s["step"]: s.get("silent_kills", 0)} if s else {})
        kills = s.get("silent_kills", 0) - r["kbase"].get(s["step"], 0) if s else 0
        why = f"{r['wh'] / 3600:.1f} writer-hours and no landing (limit {LIMIT_H[0]:g})" if r["wh"] > LIMIT_H[0] * 3600 else f"{kills} silent kills of step {s['step']} and no landing" if kills >= KILLS else ""
        if why and not r["aside"] and not x.get("paused"):
            r["aside"] = True
            queue_stop.stop_lane(x["id"], 0, f"set aside: {why}")
            x["paused"], x["stop_at"] = True, now
            q.alert(x["id"], s["step"] if s else "-", f"set aside: {why}; its slot goes to the next lane. `builder queue resume --lane {x['id']}` brings it back", str(_path()), ["dismiss"])
            aside.append(x["id"])
    _path().parent.mkdir(parents=True, exist_ok=True)
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(st))
    tmp.replace(_path())
    return aside


def figures(st: dict, lane_id: str) -> dict:
    """Writer-hours since the last landing, landings and writer-hours over the last 12 h, from a parsed state file."""
    r = st.get(lane_id) or {}
    return {"writer_h": round(r.get("wh", 0.0) / 3600, 1), "landings_12h": len(r.get("lands", [])),
            "writer_h_12h": round(sum(r.get("buckets", {}).values()) / 3600, 1), "set_aside": bool(r.get("aside"))}


def stats(lane_id: str, st: dict | None = None) -> dict:
    return figures(read() if st is None else st, lane_id)


def rate(lane_id: str, st: dict | None = None) -> float:
    """Landings per writer-hour over the last 12 h (under one writer-hour counts as one: a new lane is not ranked last)."""
    s = stats(lane_id, st)
    return s["landings_12h"] / max(s["writer_h_12h"], 1.0)
