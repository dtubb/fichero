"""#9266: a manager's handoff, written by script, never by a model. The open steps come from the queue's lanes (the state the builder
keeps, read whole: a step queued long before any window is still a priority); the open alerts come from the alert rows
(journal.alert_rows, read by marker with no window). The rulings are not repeated here: every answer prompt carries the rulings
files whole (answer_session.prompt_of). `build` is pure and returns about 1-2k tokens, and stops at MAX_CHARS."""
from __future__ import annotations

from fichero_builder import console, journal, queue

MAX_CHARS = 6000  # about 1.5k tokens at four characters a token
ALERTS_KEPT = 5
DONE_STATES = ("landed", "closed-out")  # a step in any other state, parked included, is still a priority
CUT = "(cut: the rest is in the journal and the rulings files)\n"


def open_steps(lanes: list[dict]) -> list[str]:
    """`lane step: state` for every step of every lane whose state is not landed or closed-out, in lane and build order."""
    return [f"{lane['id']} {s['step']}: {s['state']}" for lane in lanes for s in lane.get("steps", []) if s.get("state") not in DONE_STATES]


def open_alerts(rows: list[dict]) -> list[str]:
    """The last ALERTS_KEPT alerts that no `alert-answer` has taken (console.open_alerts decides which), as `id: what`."""
    return [f"{a['id']}: {a.get('what') or ''}" for a in console.open_alerts(rows)][-ALERTS_KEPT:]


def build(lanes: list[dict], alert_rows: list[dict]) -> str:
    """The handoff text: two sections, each item on one line, cut with CUT once the next line would pass MAX_CHARS."""
    sections = (("Priorities (open steps)", open_steps(lanes)),
                ("Open decisions (alerts)", open_alerts(alert_rows)))
    out: list[str] = []
    size = 0
    for title, items in sections:
        block = [f"## {title}"] + ([f"- {item}" for item in items] if items else ["- none"]) + [""]
        for line in block:
            if size + len(line) + 1 > MAX_CHARS - len(CUT):
                return "".join(out) + CUT
            out.append(line + "\n")
            size += len(line) + 1
    return "".join(out)


def gather() -> str:
    """The handoff now: the queue's lanes and the alert rows."""
    return build(queue.load(), journal.alert_rows())
