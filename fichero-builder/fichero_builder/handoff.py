"""#9266: a manager's handoff, written by script, never by a model. The open steps come from the queue's lanes (the state the builder
keeps, read whole: a step queued long before any window is still a priority); the open alerts come from the alert rows
(journal.alert_rows, read by marker with no window); the rulings are the checkout's and the manager's rulings files. `build` is
pure and returns about 1-2k tokens, and stops at MAX_CHARS."""
from __future__ import annotations

from pathlib import Path

from fichero_builder import answer_session, console, journal, queue

MAX_CHARS = 6000  # about 1.5k tokens at four characters a token
RULINGS_KEPT = 12
ALERTS_KEPT = 5
DONE_STATES = ("landed", "closed-out")  # a step in any other state, parked included, is still a priority
CUT = "(cut: the rest is in the journal and the rulings files)\n"


def open_steps(lanes: list[dict]) -> list[str]:
    """`lane step: state` for every step of every lane whose state is not landed or closed-out, in lane and build order."""
    return [f"{lane['id']} {s['step']}: {s['state']}" for lane in lanes for s in lane.get("steps", []) if s.get("state") not in DONE_STATES]


def recent_rulings(rulings: list[tuple[str, str]]) -> list[str]:
    """The last RULINGS_KEPT ruling lines (a line starting `- `), each cited as `file: text`."""
    lines = [f"{name}: {line[2:].strip()}" for name, text in rulings for line in text.splitlines() if line.startswith("- ")]
    return lines[-RULINGS_KEPT:]


def open_alerts(rows: list[dict]) -> list[str]:
    """The last ALERTS_KEPT alerts that no `alert-answer` has taken (console.open_alerts decides which), as `id: what`."""
    return [f"{a['id']}: {a.get('what') or ''}" for a in console.open_alerts(rows)][-ALERTS_KEPT:]


def build(lanes: list[dict], alert_rows: list[dict], rulings: list[tuple[str, str]]) -> str:
    """The handoff text: three sections, each item on one line, cut with CUT once the next line would pass MAX_CHARS."""
    sections = (("Priorities (open steps)", open_steps(lanes)),
                ("Standing rulings", recent_rulings(rulings)),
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


def gather(root: Path | str) -> str:
    """The handoff now: the queue's lanes, the alert rows and the rulings files of the checkout and the manager's."""
    rulings = [(p.name, p.read_text(errors="replace")) for p in answer_session.rulings(root) if p.is_file()]
    return build(queue.load(), journal.alert_rows(), rulings)
