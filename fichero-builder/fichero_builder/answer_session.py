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
    sections = queue.diff_sections(a.get("evidence", ""))
    repo, head = s.get("land_tree") or lane["worktree"], s.get("head", "")
    if not sections or not head:
        return ""
    why = []
    for f, sec in sections.items():
        mine = queue.blob_at(repo, head, f)
        if mine and mine == queue.blob_at(repo, queue.BASE_REF, f):
            why.append(f"{f} is byte-identical to {queue.BASE_REF}'s")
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


def _ask(root, prompt: str, model) -> str:
    """One tool-free prompt on a role's Model, by its provider (local.models.headless-dispatch-by-provider): claude-code runs
    `claude -p`; any other provider is asked over OpenAI-compatible HTTP at the endpoint and key its entry in
    `[models].pi_agent_dir`/models.json gives."""
    from fichero_builder import bulk_triage
    if model.provider == "claude-code":
        return bulk_triage.ask_model(root, prompt, model.model)
    agent_dir = models.load(root).get("pi_agent_dir")
    if not agent_dir:
        raise RuntimeError(f"[models] uses {model.provider!r} and harness.toml [models].pi_agent_dir names no agent dir")
    return _ask_http(Path(agent_dir) / "models.json", model, prompt)


def _ask_http(models_json: Path, model, prompt: str) -> str:
    import json
    import urllib.request
    try:
        prov = json.loads(models_json.read_text())["providers"][model.provider]
        url, key = prov["baseUrl"].rstrip("/") + "/chat/completions", prov.get("apiKey", "")
    except (OSError, ValueError, KeyError) as e:
        raise RuntimeError(f"{models_json} has no usable entry for provider {model.provider!r}: {e!r}") from e
    req = urllib.request.Request(url, json.dumps({"model": model.model, "messages": [{"role": "user", "content": prompt}], "stream": False}).encode(),
                                 {"Content-Type": "application/json"})
    req.add_unredirected_header("Authorization", f"Bearer {key}")  # a redirect (even to another host) never carries the provider key
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)["choices"][0]["message"]["content"] or ""
    except (OSError, ValueError, KeyError, IndexError) as e:  # URLError is an OSError
        raise RuntimeError(f"{model.provider} {model.model} failed: {e!r}"[:300]) from e


def ask_role(ask, root, prompt: str, m) -> str:
    """The role's reply: the default `_ask` gets the whole Model, a caller's own `ask` the model name."""
    return ask(root, prompt, m if ask is _ask else m.model)


def _open(a: dict) -> bool:
    """No person answered this alert meanwhile (the model call takes minutes)."""
    return not any(r.get("id") == a["id"] and r.get("ok") for r in journal.read_cached(markers=ROWS) if r.get("event") == "alert-answer")


ROWS = (b'"event": "alert', b'"event": "answer"')


def sweep(root, ask=None) -> list[str]:
    """Answer every open alert a rule covers; returns the alert ids it answered. An alert is judged once: a row `answer` with ok false
    (not covered, or the session failed) leaves it open for a person and is never tried again."""
    ask = ask or _ask
    rows = journal.read_cached(markers=ROWS)
    done = {r.get("id") for r in rows if r.get("event") == "answer" or (r.get("event") == "alert-answer" and r.get("ok"))}
    todo = [r for r in rows if r.get("event") == "alert" and r.get("id") and r["id"] not in done]
    lanes = queue.load() if todo else []
    out = []
    for a in todo:
        lane = next((x for x in lanes if x["id"] == a.get("lane")), None)
        s = next((x for x in (lane or {}).get("steps", []) if x["step"] == a.get("step")), None)
        if s is None:
            continue
        if s.get("approve_kind") == "guard-data" and "approve" in a.get("actions", []):
            if why := guard_data_reason(a, s, lane):
                code, _ = queue.answer(a["id"], "approve")
                journal.append("answer", id=a["id"], action="approve", text=why, ok=code == 0)
                out.append(a["id"])
            else:
                journal.append("answer", id=a["id"], action="none", text="a person decides: the guard data changes more than a lowered number", ok=False)
        elif a.get("what", "").startswith("WAITING:") and "send-back" in a.get("actions", []):
            if s["state"] != "blocked":
                journal.append("answer", id=a["id"], action="none", text="the step is no longer blocked", ok=False)
                continue
            try:
                m = models.for_role(models.load(root), "manager")
                reply = ask_role(ask, root, prompt_of(root, a, s), m)
            except (RuntimeError, subprocess.SubprocessError, models.Question) as e:
                journal.append("answer", id=a["id"], action="none", text=f"the answer session failed: {e}"[:300], ok=False)
                continue
            action, text = parse(reply)
            if action == "none":
                with journal.Lock("queue"):  # a person may have answered, or the step moved, during the session
                    now = queue.load()
                    ln = next((x for x in now if x["id"] == a["lane"]), None)
                    st = next((x for x in (ln or {}).get("steps", []) if x["step"] == a["step"]), None)
                    if not _open(a):
                        continue
                    if st is None or st["state"] != "blocked":
                        journal.append("answer", id=a["id"], action="none", text="the step is no longer blocked", ok=False)
                        continue
                    _pending(a, text)  # owner 2026-12-23 (#8491): the manager decides; the step stays blocked and keeps its session
                    mid = queue.alert(a["lane"], a["step"], f"for the manager: no ruling covers the question; {a['what'].removeprefix('WAITING:').strip()[:300]}",
                                      a.get("evidence", ""), ["send-back", "retry", "park"])
                    journal.append("alert-answer", id=a["id"], action="to-manager", ok=True, detail=f"passed to the manager as {mid}")
                journal.append("answer", id=a["id"], action="to-manager", text=text[:500], ok=False, provider=m.provider, model=m.model)
                continue
            elif not _open(a):
                continue
            code, _ = queue.answer(a["id"], action, text=text)
            journal.append("answer", id=a["id"], action=action, text=text[:500], ok=code == 0, provider=m.provider, model=m.model)
            out.append(a["id"])
    return out
