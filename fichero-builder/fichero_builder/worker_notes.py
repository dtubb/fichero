"""#9248: a jailed worker has no GitHub login, so what it learns on an issue goes on a line `NOTE #N: <text>` of its output. The run puts
those lines on its step row (`rows`); the queue posts each as a comment on issue #N (`post`) when the step's row is read, and journals one
`worker-note` row per note: posted, dropped or failed, and why. A note is on topic (#N is one of the step's issues), at most MAX_NOTES per
issue per step, at most MAX_CHARS long, public-safe (no secret, no absolute path outside the repo) and says something (not "done", not the brief's own words)."""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Callable

from fichero_builder import journal

NOTE = re.compile(r"^NOTE #(\d+):[ \t]*(\S.*)$", re.M)
MAX_NOTES, MAX_CHARS = 10, 1500
PRIVATE = re.compile(r"(?<![\w.:/-])(?:/(?:Users|Volumes|home|private|tmp|var|root|opt|etc)/|~/)\S*"  # a path outside the repo, home or temp
                     r"|\b(?:ghp|gho|ghs|github_pat|sk|xox[bap])[-_][A-Za-z0-9_-]{16,}|\bAKIA[0-9A-Z]{16}\b|-----BEGIN [A-Z ]*PRIVATE KEY")  # a token or key
EMPTY = re.compile(r"(?:done|finished|complete[d]?|landed|fixed|ok|all|and|is|the|step|issue|it)?(?:\W+(?:done|finished|completed?|landed|fixed|ok|all|and|is|the|step|issue|it))*\W*", re.I)


def rows(text: str) -> dict:
    """The step row's `notes` field from the worker's last text: `[[issue, text], ...]`; {} when it wrote none."""
    found = [[int(n), t.strip()] for n, t in NOTE.findall(text or "")]
    return {"notes": found} if found else {}


def _words(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def _why_not(n: int, text: str, s: dict) -> str:
    if n not in s.get("issues", []):
        return f"#{n} is not one of the step's issues {s.get('issues', [])}"
    if PRIVATE.search(text):
        return "a secret or an absolute path outside the repo"
    if EMPTY.fullmatch(text) or len(text) < 15:
        return "says nothing beyond 'done'"
    try:
        brief = _words(Path(s["brief"]).read_text()) if s.get("brief") else ""
    except OSError:
        brief = ""
    if brief and _words(text) in brief:
        return "restates the brief"
    if s.setdefault("notes_n", {}).get(str(n), 0) >= MAX_NOTES:
        return f"more than {MAX_NOTES} notes on #{n} in this step"
    return ""


def post(lane: dict, s: dict, row: dict | None, comment: Callable[[int, str], str]) -> None:
    """Posts the row's notes through `comment(issue, body)` (returns '' or why it failed), once each: `s['notes_seen']` keeps the ones done."""
    seen = s.setdefault("notes_seen", [])
    for n, text in (row or {}).get("notes") or []:
        key = hashlib.sha1(f"{row.get('sha')}{n}{text}".encode()).hexdigest()[:12]
        if key in seen:
            continue
        seen.append(key)
        say = lambda state, why="": journal.append("worker-note", lane=lane["id"], step=s["step"], issue=n, state=state, detail=(why or text)[:300])  # noqa: E731
        if why := _why_not(n, text, s):
            say("dropped", why)
            continue
        body = f"Builder worker note (step {lane['id']}/{s['step']}, {str(row.get('sha'))[:7]}): {text}"
        if len(text) > MAX_CHARS:
            body = body[:len(body) - len(text) + MAX_CHARS - 1] + "…"
        if err := comment(n, body):
            say("failed", err)
            continue
        s["notes_n"][str(n)] = s["notes_n"].get(str(n), 0) + 1
        say("posted")


def post_row(lane: dict, s: dict, row: dict | None, gh: str = "gh") -> dict | None:
    """`post` through `gh issue comment`; returns the row, so the queue reads it in one expression."""
    from fichero_builder import steps

    def comment(n: int, body: str) -> str:
        try:
            steps._gh(gh, "issue", "comment", str(n), "--body", body)
        except steps.Refused as e:
            return str(e)[-200:]
        return ""
    post(lane, s, row, comment)
    return row
