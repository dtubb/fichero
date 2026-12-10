"""local.queue.auto-answer-questions: an alert a rule answers is answered by the builder, not a person. Two kinds:
- a worker's question (`WAITING: ...`): one answer session (the [models].reviewer model) reads the question, the step's brief, the spec the
  brief cites, the linked issues and the rulings files, and answers send-back with a text, retry or park. When nothing covers the question it
  goes to manager/questions-pending.md (the owner's batch) and the step parks, so the lane moves on.
- a guard-data alert whose changed files only lower a ratchet number, or are byte-identical to origin/integration's copy: approved.
Each answer is one `answer` row (alert id, action, text)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from fichero_builder import journal, models, queue

BASE_REF = "origin/integration"
ACTIONS = ("send-back", "retry", "park")
CAP = 12000  # characters of one file in the session's prompt
SPEC = re.compile(r"docs/contributor_manual/specs/[\w./-]+\.md")


def ratchet_down(section: str) -> bool:
    """True when a file's diff section only changes numbers and every changed number is smaller or equal, at least one smaller."""
    old = [x[1:] for x in section.splitlines() if x.startswith("-") and not x.startswith("---")]
    new = [x[1:] for x in section.splitlines() if x.startswith("+") and not x.startswith("+++")]
    if not old or len(old) != len(new):
        return False
    lowered = False
    for o, n in zip(old, new):
        so, sn = re.split(r"(\d+)", o), re.split(r"(\d+)", n)
        if len(so) != len(sn) or so[0::2] != sn[0::2]:
            return False
        for x, y in zip(so[1::2], sn[1::2]):
            if int(y) > int(x):
                return False
            lowered = lowered or int(y) < int(x)
    return lowered


def guard_data_reason(a: dict, s: dict, lane: dict) -> str:
    """Why this guard-data alert needs no person ('' when it does): each file in the alert's diff is a ratchet lowered or the integration copy."""
    try:
        text = Path(a.get("evidence", "")).read_text(errors="replace")
    except OSError:
        return ""
    sections = {m.group(1): sec for sec in re.split(r"(?m)^(?=diff --git )", text) if (m := re.match(r"diff --git a/(\S+) b/", sec))}
    repo, head = s.get("land_tree") or lane["worktree"], s.get("head", "")
    if not sections or not head:
        return ""
    why = []
    for f, sec in sections.items():
        mine = queue.blob_at(repo, head, f)
        if mine and mine == queue.blob_at(repo, BASE_REF, f):
            why.append(f"{f} is byte-identical to {BASE_REF}'s")
        elif ratchet_down(sec):
            why.append(f"{f} only lowers a number")
        else:
            return ""
    return "; ".join(why)


def _read(p, cap: int = CAP) -> str:
    try:
        return Path(p).read_text(errors="replace")[:cap]
    except OSError:
        return ""


def rulings(root) -> list[Path]:
    """The rulings files: the specs' own (any file under docs/contributor_manual/specs with `ruling` in its name) and the manager's."""
    out = sorted((Path(root) / "docs" / "contributor_manual" / "specs").rglob("*ruling*.md"))
    return out + sorted((journal.STATE / "manager").glob("rulings*"))


def prompt_of(root, a: dict, s: dict) -> str:
    brief = _read(s.get("brief", ""))
    specs = [p for p in dict.fromkeys(SPEC.findall(brief))]
    parts = [f"A worker on step {a['step']} of lane {a['lane']} asked a question.\n\nQUESTION:\n{_read(a.get('evidence', '')) or a['what']}",
             f"STEP BRIEF:\n{brief}", f"ISSUES LINKED TO THE STEP: {', '.join(f'#{n}' for n in s.get('issues') or ()) or 'none'}"]
    parts += [f"SPEC {p}:\n{_read(Path(root) / p)}" for p in specs]
    parts += [f"RULINGS {p.name}:\n{_read(p)}" for p in rulings(root)]
    parts.append("Answer only from the spec, the rulings and the issues above; never guess. Reply in exactly this form:\n"
                 "ACTION: send-back | retry | park | none\nTEXT: the answer the worker gets (for none: what is missing)\n"
                 "send-back gives the worker your TEXT; retry runs the step again unchanged; park sets the step aside; "
                 "none means nothing above covers the question, and a person decides.")
    return "\n\n".join(parts)


def parse(reply: str) -> tuple[str, str]:
    m = re.search(r"(?m)^ACTION:\s*(send-back|retry|park|none)\s*$", reply)
    action = m.group(1) if m else "none"
    t = re.search(r"(?ms)^TEXT:\s*(.*)\Z", reply)
    text = t.group(1).strip() if t else ""
    return ("none", text) if action == "send-back" and not text else (action, text)


def _pending(a: dict, text: str) -> None:
    f = journal.STATE / "manager" / "questions-pending.md"
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open("a") as fh:
        fh.write(f"- {a['id']} ({a['lane']} {a['step']}): {a['what']} [no ruling covers it: {text[:200]}]\n")


def _ask(root, prompt: str, model: str) -> str:
    from fichero_builder import bulk_triage
    return bulk_triage.ask_model(root, prompt, model)


def sweep(root, ask=None) -> list[str]:
    """Answer every open alert a rule covers; returns the alert ids it answered."""
    ask = ask or _ask
    rows = journal.read()
    done = {r.get("id") for r in rows if r.get("event") in ("alert-answer", "answer") and (r.get("event") == "answer" or r.get("ok"))}
    out = []
    for a in [r for r in rows if r.get("event") == "alert" and r.get("id") and r["id"] not in done]:
        lane = next((x for x in queue.load() if x["id"] == a.get("lane")), None)
        s = next((x for x in (lane or {}).get("steps", []) if x["step"] == a.get("step")), None)
        if s is None:
            continue
        if s.get("approve_kind") == "guard-data" and "approve" in a.get("actions", []):
            if why := guard_data_reason(a, s, lane):
                code, _ = queue.answer(a["id"], "approve")
                journal.append("answer", id=a["id"], action="approve", text=why, ok=code == 0)
                out.append(a["id"])
        elif a.get("what", "").startswith("WAITING:") and "send-back" in a.get("actions", []):
            try:
                reply = ask(root, prompt_of(root, a, s), models.for_role(models.load(root), "reviewer").model)
            except (RuntimeError, subprocess.SubprocessError, models.Question) as e:
                journal.append("answer", id=a["id"], action="none", text=f"the answer session failed: {e}"[:300], ok=False)
                continue
            action, text = parse(reply)
            if action == "none":
                _pending(a, text)
                with journal.Lock("queue"):
                    lanes = queue.load()
                    ln = next(x for x in lanes if x["id"] == a["lane"])
                    queue._park(ln, next(x for x in ln["steps"] if x["step"] == a["step"]), f"no ruling covers the question: {a['what'][:200]}")
                    queue.save(lanes)
                action = "park"
            code, _ = queue.answer(a["id"], action, text=text)
            journal.append("answer", id=a["id"], action=action, text=text[:500], ok=code == 0)
            out.append(a["id"])
    return out
