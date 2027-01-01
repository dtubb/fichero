"""#9265: `builder watch`, the manager's watch as a script. The snapshot and the log line run with no model; `wake` names the reasons a model
session is worth starting, else None: an urgent row (loop down, base red, the loop's disk floor holding lanes), a bounded batch of
unacknowledged escalation cards (#9264), an owner message, or the one daily plan. The model does not tune writer counts (the loop does)."""
from __future__ import annotations

import argparse
import time

from fichero_builder import answer_session, console, escalations, journal, queue

BATCH = 5  # cards one wake carries; the rest follow on the next watch
URGENT_STEPS = ("heartbeat", "builder-suite-base-red")  # loop down, base red; the disk is the loop's marker file (`queue.DISK_FLOOR_MARK`)
EVENT = "manager-watch"  # not `watch`: the worker sessions write their own `watch` rows (run.py)


def _card(i: dict) -> str:
    """The item's card with the step's diff hunks and the lane's spend (the cost rows name the lane, not the step)."""
    a = {"id": i["id"], "lane": i["lane"], "step": i["step"], "what": i["what"], "actions": i.get("actions", [])}
    lane = next((x for x in queue.load() if x["id"] == i["lane"]), {})
    s = next((x for x in lane.get("steps", []) if x["step"] == i["step"]), None)
    spend = sum(float(r.get("usd") or 0) for r in journal.cost_rows() if r.get("task") == i["lane"])
    return escalations.card(a, s, diff=answer_session._diff(lane, s) if s else "", spend=spend)


def run(now: float | None = None, batch: int = BATCH, daily_done: bool | None = None) -> dict:
    """One watch: {"line", "wake", "cards"}. Acknowledges the cards it hands out and logs one `manager-watch` row."""
    now = time.time() if now is None else now
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    rows = journal.read_cached(markers=(f'"event": "{EVENT}"'.encode(), b'"event": "owner-message"'), cap=journal.KEY_CAP)
    last = max((i for i, r in enumerate(rows) if r.get("event") == EVENT), default=-1)
    owner = any(r.get("event") == "owner-message" for r in rows[last + 1:])
    daily = (not any(r.get("daily") == day for r in rows if r.get("event") == EVENT)) if daily_done is None else not daily_done
    held = (journal.STATE / queue.DISK_FLOOR_MARK).exists()  # the loop's own disk check: one path
    urgent = [f"urgent: {a['what'][:120]}" for a in console.open_alerts(journal.alert_rows()) if a.get("step") in URGENT_STEPS or (held and a.get("step") == "disk-floor")]
    waiting = [i for i in escalations.items(open_only=True) if not i["acked"]][:batch]
    wake = urgent[:1] + (["cards"] if waiting else []) + (["owner message"] if owner else []) + (["daily plan"] if daily else [])
    cards = [_card(i) for i in waiting]
    for i in waiting:
        escalations.ack(i["key"])
    reason = " + ".join(wake) or None
    line = f"watch {day}: disk {'HELD' if held else 'ok'}, {len(escalations.items(open_only=True))} open escalation(s), wake: {reason or 'none'}"
    journal.append(EVENT, line=line, wake=reason or "", daily=day if "daily plan" in wake else "")
    return {"line": line, "wake": reason, "cards": cards}


def main(a: argparse.Namespace) -> int:
    r = run(batch=a.batch)
    print(r["line"])
    for c in r["cards"]:
        print(c + "\n")
    return 0 if r["wake"] is None else 10  # 10: start a model session
