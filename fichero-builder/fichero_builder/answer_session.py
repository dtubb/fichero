"""local.queue.auto-answer-questions: an alert a rule answers is answered by the builder, not a person. Two kinds:
- a worker's question (`WAITING: ...`): one answer session (the [models].reviewer_fast model, Sonnet, #8954) reads the question, the step's
  brief, the spec the brief cites, the step's diff, the linked issues and the rulings files. It answers KIND: engineering (a test approach,
  a reading the spec settles) at once: send-back, recorded as a lane ruling naming the answerer. KIND: product (what the owner sees or
  risks their data), or no answer, goes to manager/questions-pending.md with the answerer's recommended answer, and the step stays blocked.
- a guard-data alert whose changed files only lower a ratchet number, or are byte-identical to origin/integration's copy: approved.
Each answer is one `answer` row (alert id, action, text)."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from fichero_builder import auto_rule, brief_tool, escalations, journal, models, queue, waiting

CAP = 12000  # characters of one file in the session's prompt
DIFF_CAP = 20000  # characters of the step's diff in the session's prompt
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


def _diff(lane: dict, s: dict) -> str:
    """The step's diff against the land branch (#8954), '' when the step has no head or the repo cannot say."""
    repo, head = s.get("land_tree") or lane.get("worktree", ""), s.get("head", "")
    if not repo or not head:
        return ""
    r = subprocess.run(["git", "-C", repo, "diff", f"{queue.BASE_REF}...{head}"], capture_output=True, text=True)
    return r.stdout[:DIFF_CAP] if r.returncode == 0 else ""


ISSUE_CAP = 3000  # characters of one linked issue's body in the session's prompt


def _issue_text(n: int) -> str:
    try:
        i = brief_tool.fetch_issue(n)
    except (RuntimeError, OSError, subprocess.SubprocessError, ValueError, KeyError) as e:  # said in the prompt, so the answerer knows it lacks this issue
        return f"#{n}: not read ({e})"
    return f"#{n} {i['title']}\n{(i.get('body') or '')[:ISSUE_CAP]}"


def prompt_of(root, a: dict, s: dict, diff: str = "") -> str:
    brief = _read(s.get("brief", ""))
    specs = [p for p in dict.fromkeys(SPEC.findall(brief))]
    parts = [f"A worker on step {a['step']} of lane {a['lane']} asked a question.\n\nQUESTION:\n{_read(a.get('evidence', '')) or a['what']}",
             f"STEP BRIEF:\n{brief}", "ISSUES LINKED TO THE STEP:\n" + ("\n\n".join(_issue_text(n) for n in s.get("issues") or ()) or "none")]
    if diff:
        parts.append(f"DIFF OF THE STEP (against {queue.BASE_REF}):\n{diff}")
    parts += [f"SPEC {p}:\n{_read(Path(root) / p)}" for p in specs]
    parts += [f"RULINGS {p.name}:\n{_read(p)}" for p in rulings(root)]
    parts.append("Answer only from the spec, the rulings, the diff and the issues above; never guess. Reply in exactly this form:\n"
                 "ACTION: send-back | retry | park | none\nKIND: engineering | product\nTEXT: the answer the worker gets (for none: what is missing)\n"
                 "send-back gives the worker your TEXT; retry runs the step again unchanged; park sets the step aside; "
                 "none means nothing above covers the question.\n"
                 "KIND engineering: a test approach or a reading the spec settles; you answer it. KIND product: the answer changes what the owner "
                 "sees or risks their data; TEXT is then your recommended answer for the owner's manager to decide.")
    return "\n\n".join(parts)


def kind_of_reply(reply: str) -> str:
    """#8954: `engineering` only when the answerer says so; a reply with no KIND line is a product question (a person decides)."""
    m = re.search(r"(?m)^KIND:\s*(engineering|product)\s*$", reply)
    return m.group(1) if m else "product"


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
        from fichero_builder import manager_batch  # #9266: a batch is one turn
        return bulk_triage.ask_model(root, prompt, model.model, max_turns=manager_batch.TURN_LIMIT)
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
    """The role's reply: the default `_ask` gets the whole Model, a caller's own `ask` the model name. The batch's prompt opens with
    the script-written handoff (#9266, manager_batch)."""
    from fichero_builder import handoff, manager_batch  # local: handoff imports this module
    return ask(root, manager_batch.with_handoff(handoff.gather(root), prompt), m if ask is _ask else m.model)


def _open(a: dict) -> bool:
    """No person answered this alert meanwhile (the model call takes minutes)."""
    return not any(r.get("id") == a["id"] and r.get("ok") for r in journal.read_cached(markers=ROWS) if r.get("event") == "alert-answer")


ROWS = (b'"event": "alert', b'"event": "answer"')


def _row(a: dict, s: dict | None, action: str, text: str, ok: bool, rule: str) -> None:
    journal.append("answer", id=a["id"], action=action, text=text[:500], ok=ok, rule=rule, lane=a.get("lane", ""), step=a.get("step", ""), head=(s or {}).get("head", ""))


def _by_rule(tbl: dict, a: dict, s: dict | None, hit: tuple[str, str, str]) -> bool:
    """#8639: a rule's action, given as queue.answer gives it, and one `answer` row naming the rule; a person who answered meanwhile is not overruled."""
    rule, action, text = hit
    if not _open(a):
        return False
    only = tuple(tbl.get(rule, {}).get("only", ())) if action != "dismiss" else ()
    code, why = queue.answer(a["id"], action, only=only)  # the step's state is judged again under the queue lock
    _row(a, s, action, text, code == 0, rule)
    if code != 0 and _open(a):  # refused (the step moved on): the alert goes to the manager's inbox, never reset
        escalations.raise_item(a, f"the step moved on: {why}", (s or {}).get("head", ""))
    return code == 0


def _escalate(a: dict, s: dict | None, why: str, rule: str) -> None:
    """#8639: an alert no rule answers goes to the manager's inbox, one line, once (its `answer` row, ok false, keeps it open for a person)."""
    if not _open(a):
        return
    escalations.raise_item(a, why, (s or {}).get("head", ""))
    _row(a, s, "to-manager", why, False, rule)


def sweep(root, ask=None) -> list[str]:
    """Answer every open alert a rule covers; returns the alert ids it answered. An alert is judged once: a row `answer` with ok false
    (not covered, or the session failed) leaves it open for a person and is never tried again."""
    ask = ask or _ask
    rows = journal.read_cached(markers=ROWS)
    done = {r.get("id") for r in rows if r.get("event") == "answer" or (r.get("event") == "alert-answer" and r.get("ok"))}
    todo = [r for r in rows if r.get("event") == "alert" and r.get("id") and r["id"] not in done]
    lanes = queue.load() if todo else []
    tbl = auto_rule.table(root) if todo else {}
    out = []
    acts = 0  # #8639: rule answers and inbox lines this sweep gives, capped (an old backlog is never worked through at once)
    for a in todo:
        fresh = acts < auto_rule.MAX_ACTS and auto_rule.recent(a)
        lane = next((x for x in lanes if x["id"] == a.get("lane")), None)
        s = next((x for x in (lane or {}).get("steps", []) if x["step"] == a.get("step")), None)
        if s is None:  # #8639: a step the loop no longer holds: only a step-less rule (a dismiss) answers it, else the inbox once
            if not fresh:
                continue
            acts += 1
            hit = auto_rule.decide(tbl, a, s)
            if hit and hit[1] != "escalate":
                if _by_rule(tbl, a, s, hit):
                    out.append(a["id"])
            else:
                _escalate(a, s, hit[2] if hit else "no rule covers it", hit[0] if hit else "")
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
                m = models.for_role(models.load(root), "reviewer_fast")  # #8954: the answerer is Sonnet; was the manager role (haiku, #8219)
                reply = ask_role(ask, root, prompt_of(root, a, s, _diff(lane, s)), m)
            except (RuntimeError, subprocess.SubprocessError, models.Question) as e:
                journal.append("answer", id=a["id"], action="none", text=f"the answer session failed: {e}"[:300], ok=False)
                continue
            action, text = parse(reply)
            kind = kind_of_reply(reply)
            rec = text if action != "none" and kind == "product" else ""  # #8954: a product question's answer is a recommendation for the manager
            if kind == "product":
                action = "none"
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
                    recommended = f" Recommended answer: {rec[:300]}" if rec else ""
                    mid = queue.alert(a["lane"], a["step"], f"for the manager: no ruling covers the question; {a['what'].removeprefix('WAITING:').strip()[:300]}{recommended}",
                                      a.get("evidence", ""), ["send-back", "retry", "park"])
                    journal.append("alert-answer", id=a["id"], action="to-manager", ok=True, detail=f"passed to the manager as {mid}")
                journal.append("answer", id=a["id"], action="to-manager", text=text[:500], ok=False, provider=m.provider, model=m.model)
                continue
            elif not _open(a):
                continue
            code, _ = queue.answer(a["id"], action, text=text)
            if code == 0 and action == "send-back" and kind == "engineering":  # #8954: an engineering answer is a lane ruling naming its answerer
                waiting.save_ruling(a["id"], f"{text} (answerer {m.provider} {m.model})")
            journal.append("answer", id=a["id"], action=action, text=text[:500], ok=code == 0, provider=m.provider, model=m.model, kind=kind)
            out.append(a["id"])
        elif not fresh:  # #8639: an old alert, or past the sweep's cap: left as it was
            continue
        elif (hit := auto_rule.decide(tbl, a, s)) is not None and hit[1] != "escalate":  # #8639: a routine rule answers in code, no model
            acts += 1
            if _by_rule(tbl, a, s, hit):
                out.append(a["id"])
        else:  # what no rule covers, and a never-class alert, goes to the manager's inbox once; the alert stays open for a person
            acts += 1
            _escalate(a, s, hit[2] if hit else "no rule covers it", hit[0] if hit else "")
    return out
