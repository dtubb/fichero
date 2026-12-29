"""#8639 (local.queue.auto-rule-at-raise; owner 2026-12-27): a routine alert is answered in code, with no model, by the rules of the
table `[auto_rule]` in harness.toml. A rule matches the alert's text (`what`), and the lane, the step's state or a wait's holders when
the table names them. The `never` class always escalates, whatever a rule matches. What no rule covers is escalated by the caller.
The answer is an action queue.answer gives (retry, dismiss, release, approve); the caller writes the `answer` row."""
from __future__ import annotations

import re
import time
import tomllib
from pathlib import Path

from fichero_builder import journal


MAX_ACTS = 20  # rule answers and inbox lines one sweep gives (sweep_parked caps itself the same)
MAX_AGE_S = 6 * 3600  # an alert older than this is not "at raise": a person or sweep_parked has it
INBOX_LINES = 500  # the inbox keeps its newest lines
_CACHE: dict = {}  # harness.toml path -> (mtime, table)


def table(root: Path | str) -> dict:
    """The `[auto_rule]` tables of harness.toml, by rule name (parsed again only when the file changed)."""
    p = Path(root) / "harness.toml"
    mtime = p.stat().st_mtime_ns
    if _CACHE.get(p, (None,))[0] != mtime:
        _CACHE[p] = (mtime, tomllib.loads(p.read_text()).get("auto_rule", {}))
    return _CACHE[p][1]


def recent(a: dict) -> bool:
    """True when the alert was raised within MAX_AGE_S (an alert with no readable time is old)."""
    try:
        return time.time() - time.mktime(time.strptime(a["ts"], "%Y-%m-%dT%H:%M:%S")) <= MAX_AGE_S
    except (KeyError, ValueError, TypeError):
        return False


def _holders_all(what: str, word: str) -> bool:
    """A wait's holders (`... for ln/1.1 (landed), ln/1.3 (landed cleared) (held by ...`) all name `word` in their own brackets."""
    m = re.search(r"for (.*?) \(held by", what)
    states = re.findall(r"\(([^()]*)\)", m.group(1)) if m else []
    return bool(states) and all(word in x for x in states)


def _matches(r: dict, a: dict, s: dict | None, what: str) -> bool:
    if "lane" in r and a.get("lane") != r["lane"]:
        return False
    if "what" in r and not re.search(r["what"], what):
        return False
    if "state" in r:
        key, value = r["state"].split("=", 1)
        if (s or {}).get(key) != value:
            return False
    return not (r.get("holders") and not _holders_all(what, r["holders"]))


def _prior(rule: str, lane: str, step: str) -> list[dict]:
    """The answers a rule already gave on this step (its `answer` rows)."""
    return [r for r in journal.read_cached(markers=(b'"event": "answer"',)) if r.get("event") == "answer" and r.get("rule") == rule
            and r.get("lane") == lane and r.get("step") == step and r.get("ok")]


def decide(tbl: dict, a: dict, s: dict | None) -> tuple[str, str, str] | None:
    """(rule, action, text) for an open alert a rule answers; (`never`, `escalate`, text) for a never-class alert; None when
    nothing covers it. `s` is the step the alert names (None when the loop holds no such step)."""
    what = a.get("what", "")
    if (never := tbl.get("never", {})).get("what") and re.search(never["what"], what):
        return ("never", "escalate", "a never-class alert: a person decides")
    actions = a.get("actions", [])
    for name, r in tbl.items():
        if name == "never" or not _matches(r, a, s, what):
            continue
        lane_id, step = a.get("lane", ""), a.get("step", "")
        head = (s or {}).get("head", "")
        if r.get("once") == "head" and any(x.get("head") == head for x in _prior(name, lane_id, step)):
            continue  # retried once for this head already: the next conflict on it is a person's
        action = r["action"]
        if action != "dismiss" and (s is None or ("only" in r and s["state"] not in r["only"])):
            continue  # a verb that acts on a step needs the step still where the alert left it (queue.answer re-judges it under the lock)
        if r.get("then") and _prior(name, lane_id, step):
            action = r["then"]  # the second alert of this rule on this step
        if action != "dismiss" and action not in actions:
            continue
        return (name, action, f"rule {name}")
    return None


def escalate(a: dict, why: str) -> None:
    """One line to the manager's inbox (`manager/auto/inbox.txt` in the state dir, #8639 item 3), labelled as the builder's, never the owner's voice."""
    f = journal.STATE / "manager" / "auto" / "inbox.txt"
    f.parent.mkdir(parents=True, exist_ok=True)
    line = f"from: builder auto-rule | {a['id']} ({a.get('lane', '')} {a.get('step', '')}): {a.get('what', '')[:300]} [{why[:200]}]\n"
    lines = (f.read_text().splitlines(keepends=True) if f.exists() else [])[-(INBOX_LINES - 1):]
    f.write_text("".join(lines) + line)


def at_raise(what: str) -> tuple[str, str] | None:
    """(rule, detail) of the first `at_raise` rule of this checkout's harness.toml whose pattern matches the alert's text, else None."""
    for name, r in table(Path(__file__).resolve().parents[2]).items():
        if r.get("at_raise") and re.search(r["what"], what.strip()):
            return name, r.get("detail", "")
    return None
