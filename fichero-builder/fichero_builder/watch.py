"""#9265: `builder watch`, the manager's watch as a script. Snapshot, metrics, disk and the log line run with no model; `wake` names the
reason a model session is worth starting, else None: an urgent row (loop down, base red, disk under its floor), a bounded batch of
unacknowledged escalation cards (#9264), an owner message, or the one daily plan. The model does not tune writer counts (the loop does)."""
from __future__ import annotations

import shutil
import time

from fichero_builder import escalations, journal, queue

BATCH = 5  # cards one wake carries; the rest follow on the next watch
URGENT_STEPS = ("heartbeat", "disk-floor", "builder-suite-base-red")  # loop down, disk, base red


def _open_alerts() -> list[dict]:
    rows = journal.alert_rows()
    done = {r.get("id") for r in rows if r.get("event") == "alert-answer" and r.get("ok")}
    return [r for r in rows if r.get("event") == "alert" and r.get("id") not in done]


def _card(i: dict) -> str:
    a = {"id": i["id"], "lane": i["lane"], "step": i["step"], "what": i["what"], "actions": i.get("actions", [])}
    lane = next((x for x in queue.load() if x["id"] == i["lane"]), {})
    s = next((x for x in lane.get("steps", []) if x["step"] == i["step"]), None)
    return escalations.card(a, s)


def run(now: float | None = None, free_gb: float | None = None, floor_gb: float = 10.0, batch: int = BATCH, daily_done: bool | None = None) -> dict:
    """One watch: {"line", "wake", "cards"}. Acknowledges the cards it hands out and logs one `watch` row."""
    now = time.time() if now is None else now
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    free = shutil.disk_usage(journal.STATE if journal.STATE.exists() else "/").free / 2**30 if free_gb is None else free_gb
    rows = journal.read_cached(markers=(b'"event": "watch"', b'"event": "owner-message"'))
    last = max((i for i, r in enumerate(rows) if r.get("event") == "watch"), default=-1)
    owner = any(r.get("event") == "owner-message" for r in rows[last + 1:])
    daily = (not any(r.get("daily") == day for r in rows if r.get("event") == "watch")) if daily_done is None else not daily_done
    urgent = next((f"urgent: {a['what'][:120]}" for a in _open_alerts() if a.get("step") in URGENT_STEPS), "")
    if floor_gb and free < floor_gb:
        urgent = f"urgent: disk {free:.0f} GB free, under the floor of {floor_gb:g} GB"
    waiting = [i for i in escalations.items(open_only=True) if not i["acked"]][:batch]
    wake = urgent or ("cards" if waiting else "") or ("owner message" if owner else "") or ("daily plan" if daily else "") or None
    cards = [_card(i) for i in waiting] if wake == "cards" else []
    for i in waiting if wake == "cards" else []:
        escalations.ack(i["key"])
    line = f"watch {day}: free {free:.0f} GB, {len(escalations.items(open_only=True))} open escalation(s), wake: {wake or 'none'}"
    journal.append("watch", line=line, wake=wake or "", daily=day if wake == "daily plan" else "")
    return {"line": line, "wake": wake, "cards": cards}


def main(a) -> int:
    r = run(batch=a.batch)
    print(r["line"])
    for c in r["cards"]:
        print(c + "\n")
    return 0 if r["wake"] is None else 10  # 10: start a model session
