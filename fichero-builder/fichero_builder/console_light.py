"""#8331: the Builder Console's first /api/status answer, from the cached journal rows and the queue alone (console.status_light wraps it)."""
from __future__ import annotations

import time
from collections.abc import Callable


def lane_why(x: dict, cur: dict | None) -> str:
    """The one line saying why a lane waits (#6467); console.api_status and the light answer both use it."""
    why = ((cur or {}).get("why") or "").strip()
    return ("paused" if x.get("paused") else "held" if x.get("hold") else "finished" if cur is None
            else "done, waiting for the check" if cur["state"] == "done" and not why  # #6504: mid-lane, never the finished-lane label
            else f"{cur['state']}: {why.splitlines()[0][:160]}" if why else cur["state"])


def light(rows: list[dict], lanes: list[dict], now: float | None, MACHINES: list, LOOP_LANES: int, LOOP_STALE_S: float, _secs: Callable[[str], float]) -> dict:
    """#8331: the answer while the full one (api_status: git, gh, tmux per lane) is still computing. One newest-first pass over the rows
    that stops when every lane's last landing, the last landing and the heartbeat are found; no subprocess, no worktree read. Per lane:
    state, step, why, age and last landing. `partial` says the rest is still loading."""
    now = now or time.time()
    want = {x["id"] for x in lanes}
    mine: dict = {}
    land = tick = None
    for r in reversed(rows):
        ev = r.get("event")
        if ev == "queue" and r.get("state") == "landed":
            land = land or r
            if r.get("lane") in want:
                mine.setdefault(r["lane"], r)
        elif ev == "loop" and r.get("state") == "tick":
            tick = tick or r
        if land and tick and len(mine) == len(want):
            break
    out = []
    for x in lanes:
        cur = x["steps"][x["cursor"]] if x["cursor"] < len(x["steps"]) else None
        m = mine.get(x["id"])
        age = int(now - cur["entered_at"]) if cur and cur.get("entered_at") else None
        out.append({"lane": x["id"], "kind": x.get("kind", "worker"), "paused": bool(x.get("paused")), "done": cur is None,
                    "step": cur["step"] if cur else "-", "state": cur["state"] if cur else "done",
                    "why": lane_why(x, cur),
                    "age_s": age, "elapsed_s": age,
                    "last_landed": {"ts": m["ts"], "step": m.get("step", "")} if m else None,
                    "steps": [], "queued": [], "last_action": None, "worktree": x.get("worktree", ""), "title": "", "usd": 0})
    return {"partial": True, "lanes": out, "last_land": {"ts": land["ts"], "lane": land.get("lane"), "step": land.get("step", "")} if land else None,
            "heartbeat": tick["ts"] if tick else None, "console": [], "events": [], "lock_waits": [], "lane_usage": [], "machines": MACHINES,
            "loop_lanes": LOOP_LANES, "alerts": {"count": 0, "owner_count": 0}, "open_alerts": [], "tip": [], "loop_on": bool(tick) and now - _secs(tick["ts"]) <= LOOP_STALE_S,
            "spend_today_usd": 0, "last_check": None, "last_review": None, "last_land_git": None, "closed_today_git": [], "lanes_note": f"{len(lanes)} lane(s), loading the rest"}
