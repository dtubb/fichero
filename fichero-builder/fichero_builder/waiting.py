"""#8259: a worker's `WAITING: <kind>: <question>` line. The kind says who can answer: `dependency` (work that has not landed: set aside
like BLOCKED), `tool` (a transient tool or environment failure: one fresh-session retry before anyone is asked), `brief` and `owner`
(a person is asked). A line with no kind is asked as before."""
from __future__ import annotations

import re

from fichero_builder import journal

SESSION_ID = re.compile(r"[0-9A-Za-z-]{8,64}")  # a Claude session id (the session file's name); the row is the worker's: nothing else is kept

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
    s.pop("waiting", None)  # the retry's same line must be asked, not parked as a repeat
    journal.append("auto", rule="waiting-tool-retries", lane=lane_id, step=s["step"], detail=f"a tool or environment failure: one retry in a fresh session, no alert: {ask[:200]}")
    return True


KEEP_H: list = [6.0]  # [loop].keep_waiting_hours: a step waiting on a question or in fix rounds keeps its session this long (#8491)


def keeps_session(s: dict, now: float) -> bool:
    """local.queue.waiting-keeps-session (#8491): a step blocked or parked on a question, or in fix rounds, keeps its live session for
    `[loop].keep_waiting_hours` from when it blocked or parked, so the answer, retry or fix brief is typed into the session that asked."""
    since = s.get("blocked_at") if s["state"] == "blocked" else s.get("entered_at")
    return bool(s.get("waiting") or s.get("fix_rounds")) and now - (since or now) < KEEP_H[0] * 3600


def note_session(s: dict, row: dict | None) -> dict | None:
    """local.queue.waiting-keeps-session (#8491): a turn-end row's `session` (the writer's Claude session id) is kept on the step, so a
    revived step resumes that session (`claude --resume`). Returns the row."""
    if row and SESSION_ID.fullmatch(str(row.get("session") or "")):
        s["claude_session"] = row["session"]
    return row
