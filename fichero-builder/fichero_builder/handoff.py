"""#9266: a manager's handoff, written by script, never by a model. `build` is pure: it takes the journal rows already queried for a
window (throughput.rows), and the rulings as (file name, text) pairs, and returns about 1-2k tokens: the open steps (priorities), the
recent rulings (standing rulings, cited by file), the open alerts (open decisions, cited by id). Nothing is loaded whole: the caller
queries a window, and `build` stops at MAX_CHARS."""
from __future__ import annotations

from fichero_builder import answer_session, throughput

MAX_CHARS = 6000  # about 1.5k tokens at four characters a token
RULINGS_KEPT = 12
ALERTS_KEPT = 5
TERMINAL = ("landed",)
CUT = "(cut: the rest is in the journal and the rulings files)\n"


def open_steps(rows: list[dict]) -> list[str]:
    """`lane step: state` for each step whose latest queue row is not terminal, in lane and step order."""
    last: dict = {}
    for r in sorted((r for r in rows if r.get("event") == "queue"), key=lambda r: r["ts"]):
        last[(r.get("lane", ""), r.get("step", ""))] = r.get("state", "")
    return [f"{lane} {step}: {state}" for (lane, step), state in sorted(last.items()) if state not in TERMINAL]


def recent_rulings(rulings: list[tuple[str, str]]) -> list[str]:
    """The last RULINGS_KEPT ruling lines (a line starting `- `), each cited as `file: text`."""
    lines = [f"{name}: {line[2:].strip()}" for name, text in rulings for line in text.splitlines() if line.startswith("- ")]
    return lines[-RULINGS_KEPT:]


def open_alerts(rows: list[dict]) -> list[str]:
    """The last ALERTS_KEPT alert rows, `id: why`."""
    alerts = [f"{r['id']}: {r.get('why', '')}" for r in rows if r.get("event") == "alert"]
    return alerts[-ALERTS_KEPT:]


def build(rows: list[dict], rulings: list[tuple[str, str]]) -> str:
    sections = (("Priorities (open steps)", open_steps(rows)),
                ("Standing rulings", recent_rulings(rulings)),
                ("Open decisions (alerts)", open_alerts(rows)))
    out: list[str] = []
    for title, items in sections:
        block = [f"## {title}"] + [f"- {item}" for item in items] + [""] if items else [f"## {title}", "- none", ""]
        for line in block:
            if sum(map(len, out)) + len(line) + 1 > MAX_CHARS - len(CUT):
                return "".join(out) + CUT
            out.append(line + "\n")
    return "".join(out)


def gather(root, since: str, until: str) -> str:
    """The handoff for a window: the journal rows since..until (queried by throughput.rows) and the rulings files of the checkout
    and the manager's, read by answer_session.rulings."""
    rows = throughput.rows(since, until)
    rulings = [(p.name, p.read_text(errors="replace")) for p in answer_session.rulings(root) if p.is_file()]
    return build(rows, rulings)
