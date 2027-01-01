"""#9264: the manager's escalation queue. An escalation is a row of the builder journal keyed by alert id, step, head and reason; a repeated
check-in raises the same key again (its `seen` count grows, no second inbox line). An item is acknowledged by `ack`, expires after TTL_S, and
is closed only by a successful answer to its alert (`alert-answer` with ok true); a failed answer leaves it open."""
from __future__ import annotations

import time

from fichero_builder import journal

TTL_S = 24 * 3600  # an item not raised again within this is no longer open
INBOX_LINES = 500  # the inbox keeps its newest lines
HUNK_LINES = 40  # lines of diff a card shows


def key_of(a: dict, reason: str, head: str = "") -> str:
    """The item's key: alert id, step, head and reason."""
    return f"{a['id']}|{a.get('step', '')}|{head}|{reason}"


def raise_item(a: dict, reason: str, head: str = "") -> bool:
    """Raise (or raise again) an item; True when it is new (no open row of its key), and then one line goes to the manager's inbox."""
    k = key_of(a, reason, head)
    old = next((i for i in items(open_only=True) if i["key"] == k), None)
    journal.append("escalation", key=k, id=a["id"], lane=a.get("lane", ""), step=a.get("step", ""), head=head, reason=reason[:200],
                   what=a.get("what", "")[:300], actions=a.get("actions", []), seen=(old["seen"] if old else 0) + 1,
                   first=old["first"] if old else time.time(), at=time.time())
    if old:
        return False
    f = journal.STATE / "manager" / "auto" / "inbox.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    line = f"from: builder auto-rule | {a['id']} ({a.get('lane', '')} {a.get('step', '')}): {a.get('what', '')[:300]} [{reason[:200]}]\n"
    lines = (f.read_text().splitlines(keepends=True) if f.exists() else [])[-(INBOX_LINES - 1):]
    f.write_text("".join(lines) + line)
    return True


def ack(key: str) -> None:
    """Mark the item acknowledged (the manager has its card); it stays open until a successful answer closes it."""
    journal.append("escalation-ack", key=key)


def items(open_only: bool = False) -> list[dict]:
    """Every item (latest row of each key, in first-raised order) with `acked`, `closed` and `expired`; `open_only` drops closed and expired ones."""
    rows = journal.read_cached(markers=(b'"event": "escalation', b'"event": "alert-answer"'), cap=journal.KEY_CAP)  # newest rows only: the read is bounded
    done = journal.answered_ids(rows)
    acked = {r["key"] for r in rows if r.get("event") == "escalation-ack"}
    out: dict[str, dict] = {}
    for r in rows:
        if r.get("event") == "escalation":
            out[r["key"]] = dict(r)
    now = time.time()
    for k, i in out.items():
        i["acked"], i["closed"], i["expired"] = k in acked, i["id"] in done, now - i["at"] > TTL_S
    return [i for i in out.values() if not open_only or not (i["closed"] or i["expired"])]


def card(a: dict, s: dict | None, diff: str = "", spend: float = 0.0) -> str:
    """A short card for the manager: the alert, its offered actions, the diff hunks, the latest review finding, the retry count and the spend."""
    s = s or {}
    hunks = "\n".join(x for x in diff.splitlines() if x.startswith(("@@", "+", "-", "diff --git")))[:3000].splitlines()[:HUNK_LINES]
    findings = (s.get("fix_findings") or ["none"])[-1][:600]
    return "\n".join([f"{a['id']} ({a.get('lane', '')} {a.get('step', '')}): {a.get('what', '')[:300]}",
                      f"actions: {', '.join(a.get('actions', [])) or 'none'}", "hunks:", *(hunks or ["none"]),
                      f"latest findings: {findings}", f"retries: {s.get('attempts', 0)}; spend: ${spend:.2f}"])
