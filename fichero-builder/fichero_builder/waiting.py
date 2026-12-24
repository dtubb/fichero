"""#8259: a worker's `WAITING: <kind>: <question>` line. The kind says who can answer: `dependency` (work that has not landed: set aside
like BLOCKED), `tool` (a transient tool or environment failure: one fresh-session retry before anyone is asked), `brief` and `owner`
(a person is asked). A line with no kind is asked as before."""
from __future__ import annotations

import re
import time
from pathlib import Path

from fichero_builder import journal

RULINGS_HEAD, RULINGS_END = "--- Rulings for this lane (a person's answers to earlier questions; they hold) ---", "--- end of rulings ---"
READABLE = re.compile(r"(question|findings)-[\w.-]+\.txt")  # the builder's own files a send-back may inline (local.answer.worker-reads-its-question)
SESSION_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")  # a Claude session id (a uuid, the session file's name); the row is the worker's: nothing else is kept, never a name that reads as a flag

KINDS = ("dependency", "tool", "brief", "owner")
_KIND = re.compile(rf"^({'|'.join(KINDS)})\s*:\s*(\S.*)$", re.I | re.S)


def split(text: str) -> tuple[str, str]:
    """(kind, question); kind is "" when the line names none."""
    m = _KIND.match((text or "").strip())
    return (m.group(1).lower(), m.group(2)) if m else ("", text or "")


def is_blocked(row: dict) -> bool:
    """True when the row's line sets the step aside: `BLOCKED:` or kind dependency (rewritten to `BLOCKED:` so the park text is one form)."""
    kind, ask = split(row.get("waiting") or "")
    if kind == "dependency":
        row["waiting"] = "BLOCKED: " + ask
    return str(row.get("waiting") or "").startswith("BLOCKED:")


def tool_retry(row: dict, s: dict, lane_id: str) -> bool:
    """True the first time a step ends with kind tool, if its block retry is not already spent: it is blocked with no alert and due one fresh-session retry (the blocked watchdog)."""
    kind, ask = split(row.get("waiting") or "")
    if kind != "tool" or s.get("tool_retried") or s.get("block_retries"):  # a spent block retry leaves nothing to retry with: asked
        return False
    s["tool_retried"] = s["tool_due"] = True
    fresh(s)  # a fresh session, never the one the tool failed in (#8491)
    s.pop("waiting", None)  # the retry's same line must be asked, not parked as a repeat
    journal.append("auto", rule="waiting-tool-retries", lane=lane_id, step=s["step"], detail=f"a tool or environment failure: one retry in a fresh session, no alert: {ask[:200]}")
    return True


KEEP_H: list = [6.0]  # [loop].keep_waiting_hours: a step waiting on a question or in fix rounds keeps its session this long (#8491)


def keeps_session(s: dict, now: float) -> bool:
    """local.queue.waiting-keeps-session (#8491): a step blocked or parked on a question, or in fix rounds, keeps its live session for
    `[loop].keep_waiting_hours` from when it blocked or parked, so the answer, retry or fix brief is typed into the session that asked."""
    since = s.get("blocked_at") if s["state"] == "blocked" else s.get("entered_at")
    return bool(s.get("waiting") or s.get("fix_rounds")) and now - (since or now) < KEEP_H[0] * 3600


def fresh(s: dict) -> dict:
    """The step's next start is a fresh session: its recorded Claude session is dropped, so nothing resumes it (#8491)."""
    s.pop("claude_session", None)
    return s


def keep_or_fresh(s: dict, now: float) -> bool:
    """`keeps_session`, and when it does not, `fresh`: past the window a retry starts a new session, never a resumed one (#8491)."""
    kept = keeps_session(s, now)
    if not kept:
        fresh(s)
    return kept


def note_session(s: dict, row: dict | None) -> dict | None:
    """local.queue.waiting-keeps-session (#8491): a turn-end row's `session` (the writer's Claude session id) is kept on the step, so a
    revived step resumes that session (`claude --resume`). Returns the row."""
    if row and SESSION_ID.fullmatch(str(row.get("session") or "")):
        s["claude_session"] = row["session"]
    return row


QUESTION_HEADS = ("WAITING:", "for the manager: no ruling covers the question;", "for the manager:")  # alerts whose answer is a ruling
RULINGS_MAX, RULINGS_BYTES = 20, 4096  # ponytail: what one brief carries; a [brief] setting if a lane needs more


def _ruling_file(lane_id: str, builder: bool) -> Path:
    return journal.STATE / "manager" / ("rulings-builder.md" if builder else f"rulings-lane-{lane_id}.md")


def save_ruling(alert_id: str, text: str, builder: bool = False) -> str:
    """local.answer.rulings-carry-to-the-lane (#8491): a person's send-back answer to a `WAITING:` alert is one line in the lane's (or the
    builder's) rulings file, which every later brief of that lane carries; so is the answer to the `for the manager:` alert that replaces
    an uncovered question. Returns the file, or '' for an alert that is not a question."""
    a = next((r for r in reversed(journal.alert_rows()) if r.get("event") == "alert" and r.get("id") == alert_id), None)
    what = str((a or {}).get("what", ""))
    question = next((what.removeprefix(p).strip() for p in QUESTION_HEADS if what.startswith(p)), "")
    if a is None or not question or not text.strip():
        return ""
    f = _ruling_file(a["lane"], builder)
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a") as fh:
        fh.write(f"- {time.strftime('%Y-%m-%d')} {a['lane']} {a['step']}: {question[:300]} -> {' '.join(text.split())[:600]}\n")
    return str(f)


def rulings_for(lane_id: str, step: str = "") -> str:
    """The builder's and the lane's rulings, newest first, at most RULINGS_MAX of them and RULINGS_BYTES; the rest are counted in one
    last line ('' with none). An owner path a quoted question names is cut (#8563: the brief check refused every brief on the quote).
    With `step`, only that step's own rulings (#8563, manager ruling 2026-12-24: a revive note never carries another step's)."""
    from fichero_builder.brief_tool import OWNER_PATH
    rows = [OWNER_PATH.sub("<a path outside the jail>", ln) for f in (_ruling_file(lane_id, True), _ruling_file(lane_id, False)) if f.is_file() for ln in f.read_text().splitlines() if ln.strip() and (not step or f" {lane_id} {step}: " in ln)]
    rows = [ln for _k, ln in sorted(enumerate(rows), key=lambda x: (x[1][2:12], x[0]), reverse=True)]  # by the line's date, then saved order
    kept, size = [], 0
    for ln in rows[:RULINGS_MAX]:
        if kept and size + len(ln.encode()) + 1 > RULINGS_BYTES:
            break
        kept.append(ln[:RULINGS_BYTES])
        size += len(kept[-1].encode()) + 1
    more = f"({len(rows) - len(kept)} older rulings in manager/rulings-builder.md and manager/rulings-lane-{lane_id}.md, not shown)\n" if len(rows) > len(kept) else ""
    return "".join(f"{ln}\n" for ln in kept) + more


def rulings_mtime(lane_id: str) -> float:
    """When the builder's or the lane's rulings last changed (0.0 with none): the parked sweep revives a step set aside before it."""
    return max((f.stat().st_mtime for f in (_ruling_file(lane_id, True), _ruling_file(lane_id, False)) if f.is_file()), default=0.0)


def with_rulings(text: str, rulings: str) -> str:
    """The brief with one rulings block at its end, the old block replaced; unchanged with no rulings."""
    if not rulings.strip():
        return text
    base = re.sub(rf"\n*{re.escape(RULINGS_HEAD)}.*?{re.escape(RULINGS_END)}\n?", "\n", text, flags=re.S).rstrip("\n")
    return f"{base}\n\n{RULINGS_HEAD}\n{rulings.rstrip()}\n{RULINGS_END}\n"


def readable(evidence: str, cap: int = 4000) -> str:
    """local.answer.worker-reads-its-question (#8491): the text of an alert's evidence when it is the builder's own question or findings
    file in the state dir (the worker cannot read that dir), else the evidence as given."""
    p = Path(evidence or "")
    try:
        if READABLE.fullmatch(p.name) and p.resolve().parent == journal.STATE.resolve() and p.is_file() and not p.is_symlink():
            return "\n" + p.read_text(errors="replace")[:cap].rstrip()
    except OSError:
        pass
    return evidence
