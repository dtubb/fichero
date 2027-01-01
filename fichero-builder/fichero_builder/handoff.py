"""#9266: a manager's handoff, written by script, never by a model. `build` is pure: it takes the journal rows already queried for a
window (throughput.rows), and the rulings as (file name, text) pairs, and returns about 1-2k tokens: the open steps (priorities), the
recent rulings (standing rulings, cited by file), the open alerts (open decisions, cited by id). Nothing is loaded whole: the caller
queries a window, and `build` stops at MAX_CHARS."""
from __future__ import annotations

from pathlib import Path

from fichero_builder import answer_session, console, throughput

MAX_CHARS = 6000  # about 1.5k tokens at four characters a token
RULINGS_KEPT = 12
ALERTS_KEPT = 5
TERMINAL = ("landed",)
CUT = "(cut: the rest is in the journal and the rulings files)\n"


def open_steps(rows: list[dict]) -> list[str]:
    """`lane step: state` for each step whose latest queue row is not terminal, in lane and step order. A step is also landed when a
    `landed` row (a train's landing, which names issues and no step) closes every issue the step was queued with and leaves none open."""
    landed = {n for r in rows if r.get("event") == "landed" for n in r.get("issues", []) if n not in r.get("left_open", [])}
    last: dict = {}
    issues: dict = {}
    for r in sorted((r for r in rows if r.get("event") == "queue" and r.get("step") not in (None, "", "-")), key=lambda r: r["ts"]):
        key = (r.get("lane", ""), r["step"])
        last[key] = r.get("state", "")
        if r.get("issues"):
            issues[key] = set(r["issues"])
    return [f"{lane} {step}: {state}" for (lane, step), state in sorted(last.items())
            if state not in TERMINAL and not (issues.get((lane, step)) and issues[(lane, step)] <= landed)]


def recent_rulings(rulings: list[tuple[str, str]]) -> list[str]:
    """The last RULINGS_KEPT ruling lines (a line starting `- `), each cited as `file: text`."""
    lines = [f"{name}: {line[2:].strip()}" for name, text in rulings for line in text.splitlines() if line.startswith("- ")]
    return lines[-RULINGS_KEPT:]


def open_alerts(rows: list[dict]) -> list[str]:
    """The last ALERTS_KEPT alerts that no `alert-answer` has taken (console.open_alerts decides which), as `id: what`."""
    return [f"{a['id']}: {a.get('what') or ''}" for a in console.open_alerts(rows)][-ALERTS_KEPT:]


def build(rows: list[dict], rulings: list[tuple[str, str]]) -> str:
    """The handoff text: three sections, each item on one line, cut with CUT once the next line would pass MAX_CHARS."""
    sections = (("Priorities (open steps)", open_steps(rows)),
                ("Standing rulings", recent_rulings(rulings)),
                ("Open decisions (alerts)", open_alerts(rows)))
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


def gather(root: Path | str, since: str, until: str) -> str:
    """The handoff for a window: the journal rows since..until (queried by throughput.rows) and the rulings files of the checkout
    and the manager's, read by answer_session.rulings."""
    rows = throughput.rows(since, until)
    rulings = [(p.name, p.read_text(errors="replace")) for p in answer_session.rulings(root) if p.is_file()]
    return build(rows, rulings)
