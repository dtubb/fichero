"""A page marked checked for names (`kg.teach.page-is-checked-for-names`, #5545).

The mark is per page and per kind of work (`names`, `statements`), kept on the page's metadata with who made it,
when, and the hash of the page text it was made against. A change of that text clears it, and the clearing is kept
in words beside the empty slot until the page is marked again.
"""
from __future__ import annotations

import hashlib
from typing import Any

from fichero_server.core.timeutil import utc_now

CHECKED_FOR = "checked_for"
CLEARED = "checked_for_cleared"
KINDS = ("names", "statements")


def text_sha(text: str | None) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _check_kind(kind: str) -> None:
    if kind not in KINDS:
        raise ValueError(f"unknown kind of work {kind!r}; one of {', '.join(KINDS)}")


def set_mark(metadata: dict, kind: str, *, checked: bool, actor: str, page_text: str | None) -> dict:
    """Mark (or unmark) the page for `kind` in its metadata dict, in place. Returns the page's marks."""
    _check_kind(kind)
    marks = dict(metadata.get(CHECKED_FOR) or {})
    if checked:
        marks[kind] = {"by": actor, "at": utc_now().isoformat(), "text_sha": text_sha(page_text)}
        cleared = dict(metadata.get(CLEARED) or {})
        cleared.pop(kind, None)
        metadata[CLEARED] = cleared
    else:
        marks.pop(kind, None)
    metadata[CHECKED_FOR] = marks
    return marks


def mark_of(metadata: dict, kind: str) -> dict | None:
    _check_kind(kind)
    return (metadata.get(CHECKED_FOR) or {}).get(kind)


def clear_changed(metadata: dict, new_text: str | None) -> list[str]:
    """Clear every mark made against other text than `new_text`, in place, and say so beside it. Returns the kinds
    cleared."""
    marks = dict(metadata.get(CHECKED_FOR) or {})
    sha = text_sha(new_text)
    gone = [k for k, m in marks.items() if m.get("text_sha") != sha]
    if not gone:
        return []
    cleared = dict(metadata.get(CLEARED) or {})
    for kind in gone:
        was = marks.pop(kind)
        cleared[kind] = {"was_by": was.get("by"), "was_at": was.get("at"), "at": utc_now().isoformat(),
                         "why": "the page text changed after it was marked checked"}
    metadata[CHECKED_FOR] = marks
    metadata[CLEARED] = cleared
    return gone
