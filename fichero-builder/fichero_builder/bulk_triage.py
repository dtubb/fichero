"""The backlog triage in bulk (master plan 2026-11-28, section 11.1, roadmap step 9; owner 2026-11-28: apply directly).

`plan` reads only. It sorts every open issue into a class, each with its evidence:
- fixed: a commit on the land branch says Fixes/Closes/Resolves #N, and no landing left it open. Evidence: the sha.
- duplicate: its title, normalised, is another issue's (an older open one, or a closed one). Evidence: that issue's number.
- spec-ok: every spec behaviour line that cites it is [OK]. Evidence: the spec ids and tags.
- residue: a landing named it and left it open (a residue survived). It is kept, never closed, and listed for a retitle.
- keep: labelled manager-check / owner-test / old needs-your-test (the owner's test lists), or placed by its milestone (roadmap stage 1 moves nothing).
- question: none of the above; never a guess.
`apply` takes the next batch of 50 closes. A tenth of them (at least one) is read by a second model (the jailed worker's `claude -p`,
[models].reviewer_fast). A class it disagrees with in that batch is held back as questions. The rest close, each with a comment
naming its class and evidence, and a `triage-bulk` row each. `undo BATCH` reopens a batch's closes, with a comment and a row."""
from __future__ import annotations

import json
import math
import random
import re
import shlex
import subprocess
import time
import tomllib
from pathlib import Path

from fichero_builder import closure, issue_reconcile, journal

BATCH = 50
SAMPLE = 0.1
CLOSING = ("fixed", "duplicate", "obsolete")  # manager 2026-11-28: spec-ok alone never closes; the judge must show the line covers the whole issue
FIXES = re.compile(r"(?i)\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s*:?\s+#(\d+)")
GH_REASON = {"fixed": "completed", "spec-ok": "completed", "duplicate": "not planned", "obsolete": "not planned"}


def _gh(gh, root, *args) -> str:
    r = subprocess.run([gh, *args], capture_output=True, text=True, timeout=600, cwd=str(root))
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def decision(gh, root, d: dict, cls: str, own: dict, visible: bool = False) -> closure.Decision:
    """#8414: the one closure decision on labels read now; `fixed` is a claim the work is done, so the owning bullets decide
    (`own`: closure.owning, read once per pass); `visible` work is never commented or closed (complete: label-test)."""
    labels = _gh(gh, root, "issue", "view", str(d["issue"]), "--json", "labels", "--jq", ".labels[].name").split()
    return closure.decide(labels=labels, why="done" if cls == "fixed" else cls, behaviours=own.get(d["issue"], []), visible=visible)


def norm(title: str) -> str:
    """A title's match key: lower case, a leading `fix:` or `bug:` dropped, punctuation and runs of spaces collapsed."""
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", re.sub(r"^\s*(?:fix|bug)\s*:", "", title, flags=re.I).lower()).split())


def fixes_by_issue(repo, ref: str) -> dict[int, str]:
    """{issue: the newest sha on `ref` whose message closes it}."""
    out = subprocess.run(["git", "-C", str(repo), "log", ref, "--format=%H%x00%B%x01"], capture_output=True, text=True).stdout
    found: dict[int, str] = {}
    for chunk in out.split("\x01"):
        sha, _, msg = chunk.strip().partition("\x00")
        for n in FIXES.findall(msg):
            found.setdefault(int(n), sha)
    return found


TRIAGE = (b'"event": "triage-bulk"',)  # the whole history of these rows (undo reaches an old batch): no row cap, and few rows


def left_open(rows: list[dict]) -> set[int]:
    """Issues a landing named and left open (a residue the landing saw)."""
    return {int(n) for r in rows if r.get("event") == "landed" for n in r.get("left_open") or ()}


LINE = re.compile(r"^- `([a-z0-9][\w.-]*)` \[([A-Z]+)\](?: \(([^)]*)\))?", re.M)


def classify(issues: list[dict], closed: list[dict], fixes: dict[int, str], residue: set[int], cites: dict[int, list]) -> list[dict]:
    """One decision per open issue: {issue, title, class, evidence, action}."""
    first: dict[str, int] = {}
    for i in sorted(closed, key=lambda x: x["number"]) + sorted(issues, key=lambda x: x["number"]):
        k = norm(i["title"])
        if len(k.split()) >= 4:
            first.setdefault(k, i["number"])
    out = []
    for i in sorted(issues, key=lambda x: x["number"]):
        n, labels = i["number"], set(i.get("labels") or ())
        dup = first.get(norm(i["title"]))
        tags = cites.get(n, [])
        if held := [lbl for lbl in closure.HOLD_LABELS if lbl in labels]:
            d = ("keep", f"labelled {held[0]}: on the manager's or owner's test list")
        elif n in residue:
            d = ("residue", f"a landing named it and left it open ({fixes.get(n, 'no closing commit')[:10]}): retitle to what is left")
        elif n in fixes:
            d = ("fixed", f"{fixes[n][:10]} on the land branch says it fixes #{n}")
        elif dup is not None and dup != n:
            d = ("duplicate", f"the same title as #{dup}")
        elif tags and all(t.strip("[]") == "OK" for _, t in tags):  # closure.owning's tags carry their brackets
            d = ("spec-ok", "a candidate, for the judge to read against the whole issue: spec line(s) " + ", ".join(f"{s} [{t.strip('[]')}]" for s, t in tags))
        elif i.get("milestone"):
            d = ("keep", f"milestone {i['milestone']}: placed in its milestone (the one plan orders milestones; nothing moves)")
        else:
            d = ("question", "no milestone, no closing commit, no duplicate, no [OK] spec line: place it by hand")
        out.append({"issue": n, "title": i["title"], "class": d[0], "evidence": d[1], "action": "close" if d[0] in CLOSING else "keep"})
    return out


JUDGE_PROMPT = """You triage GitHub issues of this repository (the working directory is its checkout; read only: Read, Grep, Glob,
`git log` and `git show`). For EACH issue below, decide one class and give evidence the triage's code will verify. Evidence that
does not verify makes the issue a question, so never guess.

Classes and the evidence each needs (one JSON object per line, nothing else on the line):
- fixed: EVERY ask of the issue is done. List each ask (exact words from the issue) with what shows it done: a sha on
  origin/{branch} or a repo file. An ask is a behaviour the issue requests, never its account of the problem; the sha's change
  must do that behaviour (read it with git show). If any ask is not shown done, answer residue instead:
  {{"issue": N, "class": "fixed", "asks": [{{"ask": "<exact words from the issue>", "sha": "<sha>"}}, {{"ask": "<…>", "file": "<repo path>"}}]}}
- duplicate: another issue says the same: {{"issue": N, "class": "duplicate", "of": M}}
- spec-ok: a spec behaviour line, tagged [OK], covers the WHOLE issue. Quote the issue's ask and the line's words that answer it; if the
  line covers only part, answer residue instead, with what is left as the title:
  {{"issue": N, "class": "spec-ok", "spec_id": "<the line's id>", "ask": "<exact words from the issue>", "line": "<exact words from that line>", "covers": "whole"}}
- obsolete: a dated ruling in a spec retired what it asks: {{"issue": N, "class": "obsolete", "file": "<repo path of the spec>", "quote": "<exact text from that file, with its date YYYY-MM-DD>"}}
- residue: part was done and part remains. Show the done part (a sha on origin/{branch}, or a repo file that does it) and say
  what is done; the new title names EVERYTHING the issue still asks that is not shown done (drop nothing you cannot show done):
  the title is at most 120 characters and names the remaining work in short; "left" lists every remaining behaviour in full:
  {{"issue": N, "class": "residue", "title": "<what is left, short>", "left": "<every remaining behaviour>", "done": "<what is done>", "sha": "<sha>"}} (or "file": "<repo path>" in place of "sha")
- keep: still wanted, nothing to change: {{"issue": N, "class": "keep"}}
- question: you cannot tell: {{"issue": N, "class": "question", "why": "<one line>"}}

The issues:
{issues}
"""


def judge_batch(root, issues: list[dict], branch: str, ask, exists=None) -> tuple[list[dict], float]:
    """One worker over up to 50 issues: its proposals, each verified here; (decisions, the run's cost in USD)."""
    # manager 2026-11-28: the whole body (the judge cannot list asks it never saw); one over BODY_MAX is a question, never judged
    big = {i["number"] for i in issues if len(i.get("body") or "") > BODY_MAX}
    sent = [i for i in issues if i["number"] not in big]
    lines = "\n\n".join(f"#{i['number']} [{i.get('milestone') or 'no milestone'}] {i['title']}\n{i.get('body') or ''}" for i in sent)
    out, usd = ask(JUDGE_PROMPT.format(branch=branch, issues=lines)) if sent else ("", 0.0)
    said = {}
    for ln in out.splitlines():
        ln = ln.strip()
        if ln.startswith("{"):
            try:
                o = json.loads(ln)
            except ValueError:
                continue
            if isinstance(o, dict) and isinstance(o.get("issue"), int):
                said[o["issue"]] = o
    too_big = lambda i: {"issue": i["number"], "title": i["title"], "judged": True, "class": "question", "action": "keep",  # noqa: E731
                         "evidence": f"its body is {len(i['body'])} characters, over {BODY_MAX}: read by hand"}
    return [too_big(i) if i["number"] in big else verify(root, i, said.get(i["number"]), branch, exists) for i in issues], usd


TITLE_MAX = 120
BODY_MAX = 20000  # the issue body the judge and the review read whole; a longer one is a question
JUDGED = ("keep", "question", "residue", "spec-ok")  # the code's classes a worker reads again (needs-your-test keeps are the owner's)


def ask_worker(root, prompt: str, model: str) -> tuple[str, float]:
    """The judging worker: `claude -p` as the jailed worker in the engine repo, read-only tools; (its answer, its cost in USD)."""
    from fichero_builder import jail, start_tool
    j = jail.load(root)
    if j is None or not j.user:
        raise RuntimeError("no [jail]: the judging worker runs as the jailed user")
    repo = tomllib.loads((Path(root) / "harness.toml").read_text())["check"]["engine_repo"]
    f = Path(j.mkdtemp("triage-judge-")) / "prompt.txt"
    f.write_text(prompt)
    f.chmod(0o644)
    claude, token = worker_claude(j.workroot), start_tool.token_file(j.workroot)
    tools = "Read,Grep,Glob,Bash(git log:*),Bash(git show:*)"
    sh = (f'export CLAUDE_CODE_OAUTH_TOKEN="$(cat {shlex.quote(str(token))})"; ' if token else "") + \
         f"exec {shlex.quote(claude)} -p --model {shlex.quote(model)} --output-format json --max-turns 80 --allowedTools {shlex.quote(tools)} < {shlex.quote(str(f))}"
    r = subprocess.run(j.argv(["/bin/sh", "-c", sh], cwd=repo), capture_output=True, text=True, timeout=3600)
    try:
        o = json.loads(r.stdout)
    except ValueError as e:
        raise RuntimeError(f"the judging worker gave no JSON: {(r.stderr or r.stdout).strip()[-200:]}") from e
    return str(o.get("result", "")), float(o.get("total_cost_usd") or 0.0)


def judge(root, gh: str = "gh", batches: int = 1, ask=None, newest: bool = False) -> dict:
    """The next `batches` x BATCH issues the code could not close (keep by milestone, question, residue) read by a worker; its
    verified decisions replace theirs in the plan. Each batch is a `judged` row with its cost; the projection is for every one left."""
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    branch = rules["land"]["branch"]
    model = (rules.get("models", {}).get("reviewer_fast") or {}).get("model") or "sonnet"
    ask = ask or (lambda prompt: ask_worker(root, prompt, model))
    p = json.loads(plan_path().read_text())
    todo = [d for d in p["decisions"] if not d.get("judged") and d["class"] in JUDGED and not d["evidence"].startswith(tuple(f"labelled {lbl}" for lbl in closure.HOLD_LABELS))]
    todo.sort(key=lambda d: d["issue"], reverse=newest)  # manager 2026-11-28: newest first, where fixed and duplicate are likelier
    costs = []
    by = {d["issue"]: k for k, d in enumerate(p["decisions"])}
    for b in range(batches):
        chunk = todo[b * BATCH:(b + 1) * BATCH]
        if not chunk:
            break
        issues = [{**json.loads(_gh(gh, root, "issue", "view", str(d["issue"]), "--json", "number,title,body,milestone")),
                   } for d in chunk]
        for i in issues:
            i["milestone"] = (i.get("milestone") or {}).get("title") or ""
        decided, usd = judge_batch(root, issues, branch, ask, exists=lambda m: bool(_gh(gh, root, "issue", "view", str(m), "--json", "number").strip()))
        when = time.strftime("%Y-%m-%dT%H:%M:%S")  # journal's ts format: a held row older than this is an earlier decision
        for d in decided:
            p["decisions"][by[d["issue"]]] = {**d, "judged": when}
        costs.append(usd)
        counts = {c: sum(1 for d in decided if d["class"] == c) for c in ("fixed", "duplicate", "spec-ok", "obsolete", "residue", "keep", "question")}
        journal.append("triage-bulk", what="judged", issues=[d["issue"] for d in chunk], usd=round(usd, 4), model=model, counts=counts)
        plan_path().write_text(json.dumps(p, indent=1))
    left = max(0, len(todo) - len(costs) * BATCH)
    per = sum(costs) / len(costs) if costs else 0.0
    return {"judged": min(len(todo), len(costs) * BATCH), "usd": round(sum(costs), 2), "per_batch_usd": round(per, 2),
            "left": left, "projected_usd": round(per * math.ceil(left / BATCH), 2), "model": model}


def verify(root, i: dict, o: dict | None, branch: str, exists=None) -> dict:
    """A proposal stands only on evidence the code finds; anything else is a question (with why)."""
    from fichero_builder import triage
    n = i["number"]
    base = {"issue": n, "title": i["title"], "judged": True}

    def q(why):
        return {**base, "class": "question", "evidence": why, "action": "keep"}
    if not o:
        return q("the worker gave no answer for it")
    c = o.get("class")
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    repo = rules["check"]["engine_repo"]
    git = lambda *a: subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)  # noqa: E731

    def shown(x: dict) -> str:
        """A sha on the land branch or a file in the engine repo: its short name, or "" when neither holds."""
        sha, path = str(x.get("sha", "")), str(x.get("file", ""))
        if sha:
            return sha[:10] if len(sha) >= 10 and git("merge-base", "--is-ancestor", sha, f"origin/{branch}").returncode == 0 else ""
        return path if path and ".." not in Path(path).parts and (Path(repo) / path).is_file() else ""
    if c == "fixed":  # review 2026-11-28 (#7105): a commit naming the issue is not every ask done
        asks, said = o.get("asks"), " ".join(f"{i['title']} {i.get('body') or ''}".split())
        if not isinstance(asks, list) or not asks:
            return q("the worker said fixed but listed no asks, each with what shows it done")
        ev = []
        for x in asks:
            ask = " ".join(str((x or {}).get("ask", "")).split()) if isinstance(x, dict) else ""
            if len(ask) < 10 or ask not in said:
                return q(f"the worker's ask {ask!r} is not the issue's own words")
            if not (by := shown(x)):
                return q(f"nothing on the land branch or in the repo shows {ask!r} done")
            ev.append(f"\"{ask}\" ({by})")  # never cut: review 2026-11-28 (#5975) read a cut ask as unshown
        return {**base, "class": "fixed", "evidence": "every ask shown done: " + "; ".join(ev), "action": "close"}
    if c == "duplicate":
        m = o.get("of")
        if not isinstance(m, int) or m == n or m > n:
            return q(f"the worker said a duplicate of {m!r}; only an older issue can be the one kept")
        if exists is not None and not exists(m):
            return q(f"the worker said a duplicate of #{m}, which does not exist")
        return {**base, "class": "duplicate", "evidence": f"the same as #{m}", "action": "close"}
    if c == "spec-ok":
        sid = str(o.get("spec_id", ""))
        found = []
        for sp in triage.spec_files(root):
            text = sp.read_text()
            for mm in LINE.finditer(text):
                if mm.group(1) == sid:
                    found.append((mm.group(2), text[mm.start():].split("\n- ", 1)[0].split("\n\n", 1)[0]))
        if [tag for tag, _ in found] != ["OK"]:
            return q(f"spec line {sid!r} is {'missing' if not found else '/'.join(tag for tag, _ in found)}, not one [OK] line")
        ask, said, flat = " ".join(str(o.get("ask", "")).split()), " ".join(str(o.get("line", "")).split()), lambda s: " ".join(s.split())  # noqa: E731
        if o.get("covers") != "whole":
            return q(f"the worker did not say {sid} covers the whole issue: a residue, or a question")
        if len(ask) < 15 or ask not in flat(f"{i['title']} {i.get('body') or ''}"):
            return q("the worker's quote of the issue's ask is not in the issue")
        if len(said) < 15 or said not in flat(found[0][1]):
            return q(f"the worker's quote of {sid} is not in that line")
        return {**base, "class": "spec-ok", "evidence": f"spec line {sid} [OK] covers the whole issue: the issue asks \"{ask}\"; the line says \"{said}\"",
                "action": "close"}
    if c == "obsolete":
        f, quote = Path(root) / str(o.get("file", "")), str(o.get("quote", "")).strip()
        inside = f.resolve().is_relative_to(Path(root).resolve() / "docs") if o.get("file") else False
        if not (inside and f.is_file() and len(quote) >= 20 and re.search(r"\b20\d\d-\d\d-\d\d\b", quote) and quote in f.read_text()):
            return q("the worker said obsolete, but its quote is not a dated line of a spec under docs/")
        return {**base, "class": "obsolete", "evidence": f"{o['file']}: \"{quote}\"", "action": "close"}
    if c == "residue":
        done = " ".join(str(o.get("done", "")).split())
        by = shown(o)
        if len(done) < 10 or not by:
            return q("the worker said a residue but showed no done part: a sha on the land branch or a repo file, and what it does")
        title, left = " ".join(str(o.get("title", "")).split()), " ".join(str(o.get("left", "")).split())
        if len(title) < 10 or title == i["title"]:
            return q("the worker said a residue but gave no new title")
        if len(title) > TITLE_MAX:  # review 2026-11-28 (#6664): a title is never cut; a cut one reads as broken
            return q(f"the worker's new title is {len(title)} characters, over {TITLE_MAX}")
        return {**base, "class": "residue", "evidence": f"done: {done} ({by}); left: {left or title}", "action": "retitle", "new_title": title}
    if c == "keep":
        return {**base, "class": "keep", "evidence": "the worker read it: still wanted", "action": "keep"}
    return q(str(o.get("why") or f"class {c!r}"))


def plan_path() -> Path:
    return journal.STATE / "triage-plan.json"


def plan(root, gh: str = "gh", only: set[int] | None = None) -> dict:
    """Read everything, decide, write the plan file and one `triage-bulk` plan row; changes nothing on GitHub.
    `only`: the plan keeps just those issue numbers (#8090: the one-time sweep of issues cited only by `Part of` lines)."""
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
    issues = issue_reconcile.issue_rows("open", "number,title,labels,milestone", 20000, gh=gh, cwd=root)
    closed = issue_reconcile.issue_rows("closed", "number,title,labels,milestone", 20000, gh=gh, cwd=root)
    decided = classify(issues, closed, fixes_by_issue(repo, f"origin/{branch}"), left_open(journal.read_cached(markers=(b'"event": "landed"',))), closure.owning(root))
    done = {r["issue"] for r in journal.read_cached(markers=TRIAGE) if r.get("event") == "triage-bulk" and r.get("what") == "closed"}
    p = {"made": time.strftime("%Y-%m-%dT%H:%M:%S"), "decisions": [d for d in decided if d["issue"] not in done and (only is None or d["issue"] in only)]}
    plan_path().write_text(json.dumps(p, indent=1))
    counts = {c: sum(1 for d in p["decisions"] if d["class"] == c) for c in ("fixed", "duplicate", "spec-ok", "residue", "keep", "question")}
    journal.append("triage-bulk", what="plan", counts=counts, open=len(issues))
    return {"counts": counts, "open": len(issues), "closes": sum(1 for d in p["decisions"] if d["action"] == "close")}


def ask_model(root, prompt: str, model: str, max_turns: int | None = None) -> str:
    """The second model: `claude -p` as the jailed worker (its own shell reads its token file; the manager never sees the token).
    `max_turns` (#9266) caps the session's turns when given, and then turns every tool off (`--tools ''`), so a tool call cannot end the
    session on the limit with no answer."""
    from fichero_builder import jail, start_tool
    j = jail.load(root)
    if j is None or not j.user:
        raise RuntimeError("no [jail]: the second-model review runs as the worker")
    f = Path(j.mkdtemp("triage-review-")) / "prompt.txt"
    f.write_text(prompt)
    f.chmod(0o644)
    claude, token = worker_claude(j.workroot), start_tool.token_file(j.workroot)
    limit = f" --max-turns {int(max_turns)} --tools ''" if max_turns else ""
    sh = (f'export CLAUDE_CODE_OAUTH_TOKEN="$(cat {shlex.quote(str(token))})"; ' if token else "") + \
         f"exec {shlex.quote(claude)} -p --model {shlex.quote(model)}{limit} < {shlex.quote(str(f))}"
    r = subprocess.run(j.argv(["/bin/sh", "-c", sh], cwd="/tmp"), capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(f"the review model failed: {(r.stderr or r.stdout).strip()[-200:]}")
    return r.stdout


def worker_claude(workroot) -> str:
    """The worker's own claude, <workroot>/bin/claude (the copy the loop keeps at the manager's version). 2026-11-28: `find_claude`
    took the manager's ~/.local/bin/claude from PATH, which the jailed user cannot run ("Permission denied")."""
    c = Path(workroot) / "bin" / "claude"
    if not c.is_file():
        raise RuntimeError(f"the worker has no claude at {c}")
    return str(c)


def review(root, sample: list[dict], gh: str, ask=None, model: str = "") -> dict[int, tuple[bool, str]]:
    """{issue: (agrees, why)} for each sampled close, from the second model."""
    ask = ask or (lambda p: ask_model(root, p, model))
    out = {}
    for d in sample:
        body = json.loads(_gh(gh, root, "issue", "view", str(d["issue"]), "--json", "body")).get("body", "")
        body = body if len(body) <= BODY_MAX else body[:BODY_MAX] + f"\n(body cut at {BODY_MAX})"  # a code-plan close's body; judged ones fit
        act = f"RETITLE GitHub issue #{d['issue']} to \"{d.get('new_title', '')}\" (a residue: part done)" if d["action"] == "retitle" else f"CLOSE GitHub issue #{d['issue']} as `{d['class']}`"
        ans = ask(f"An issue triage proposes to {act}.\nEvidence: {d['evidence']}\n"
                  f"Title: {d['title']}\nBody:\n{body}\n\nDoes the evidence justify that change? Answer on the first "
                  f"line with exactly AGREE or DISAGREE, then one line saying why.")
        first = (ans.strip().splitlines() or [""])[0].strip().upper()
        out[d["issue"]] = (first.startswith("AGREE"), " ".join(" ".join(ans.strip().splitlines()[1:]).split()))  # the whole reason, every line
    return out


def apply(root, gh: str = "gh", ask=None, seed: int = 0, only_class: str = "") -> dict:
    """The next BATCH closes of the plan: a sample reviewed, a disputed class held back as questions, the rest closed with a comment.
    `only_class` takes that class alone. A `fixed` issue the person sees (landed.visible_issues, no changed files known) is labelled `landed`
    with the evidence instead of closed: a published release closes it (#8090, owner ruling 2026-12-17)."""
    p = json.loads(plan_path().read_text())
    # 2026-11-28: a held issue is taken again only when the judge read it AFTER it was held (a new decision); `judged: True` (an
    # older plan) is never newer. Before, a judged issue was retaken on every apply and its batch reviewed again each time.
    judged = {d["issue"]: d["judged"] for d in p["decisions"] if isinstance(d.get("judged"), str)}
    done = {r["issue"] for r in journal.read_cached(markers=TRIAGE) if r.get("event") == "triage-bulk" and (r.get("what") in ("closed", "retitled", "labelled")
            or (r.get("what") == "held" and not judged.get(r["issue"], "") > str(r.get("ts", ""))))}
    batch = [d for d in p["decisions"] if d["action"] in ("close", "retitle") and d["issue"] not in done and (not only_class or d["class"] == only_class)][:BATCH]
    if not batch:
        return {"batch": "", "closed": 0, "held": 0}
    bid = f"tb-{batch[0]['issue']}-{batch[-1]['issue']}"
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    model = (rules.get("models", {}).get("reviewer_fast") or {}).get("model") or "sonnet"
    sample = random.Random(seed).sample(batch, max(1, math.ceil(len(batch) * SAMPLE)))
    verdicts = review(root, sample, gh, ask, model)
    disputed = {d["class"] for d in sample if not verdicts[d["issue"]][0]}
    for d in sample:
        journal.append("triage-bulk", what="reviewed", batch=bid, issue=d["issue"], cls=d["class"], agrees=verdicts[d["issue"]][0], why=verdicts[d["issue"]][1], model=model)
    closed = held = 0
    own = closure.owning(root)  # once per pass
    from fichero_builder import landed
    seen = landed.visible_issues(gh, [d["issue"] for d in batch if d["class"] == "fixed"], []) if only_class == "fixed" else set()
    for d in batch:
        if d["class"] in disputed:
            journal.append("triage-bulk", what="held", batch=bid, issue=d["issue"], cls=d["class"], evidence=d["evidence"],
                           detail="the second model disputed this class in this batch: a question, redone by hand")
            held += 1
            continue
        undo_line = f"Batch {bid}; undo with `builder triage-bulk undo {bid}`."
        if d["action"] == "retitle":  # a residue: kept, retitled to what is left, never closed
            _gh(gh, root, "issue", "edit", str(d["issue"]), "--title", d["new_title"])
            _gh(gh, root, "issue", "comment", str(d["issue"]), "--body", f"Retitled by the backlog triage (residue): {d['evidence']}.\nIt was: {d['title']}\n\n{undo_line}")
            journal.append("triage-bulk", what="retitled", batch=bid, issue=d["issue"], cls=d["class"], was=d["title"], title=d["new_title"])
        elif (dec := decision(gh, root, d, d["class"], own, visible=d["class"] == "fixed" and d["issue"] in seen)).action == "label-test":
            _gh(gh, root, "issue", "edit", str(d["issue"]), "--add-label", closure.HOLD_LABEL)  # rule (3): no comment; only the owner closes it
            journal.append("triage-bulk", what="labelled", batch=bid, issue=d["issue"], cls=d["class"], evidence=d["evidence"], label=closure.HOLD_LABEL)
        elif dec.action != "close":
            journal.append("triage-bulk", what="held", batch=bid, issue=d["issue"], cls=d["class"], evidence=d["evidence"], detail=dec.comment or f"labelled {closure.HOLD_LABEL}")
            held += 1
            continue
        else:
            _gh(gh, root, *closure.close_argv(d["issue"], dec, reason=GH_REASON[d["class"]],
                                              comment=f"Closed by the backlog triage ({d['class']}): {d['evidence']}.\n\n{undo_line}"))
            journal.append("triage-bulk", what="closed", batch=bid, issue=d["issue"], cls=d["class"], evidence=d["evidence"])
        closed += 1
    return {"batch": bid, "closed": closed, "held": held, "disputed": sorted(disputed), "reviewed": len(sample),
            "agreed": sum(1 for v in verdicts.values() if v[0])}


def recheck(root, gh: str = "gh", ask=None, cls: str = "fixed") -> dict:
    """Manager 2026-11-28: every held close of `cls` (held because a sample of its batch was disputed) read by the second model
    one by one, not 10%; it closes the ones the review agrees with, and the rest stay open as questions (a `rechecked` row each).
    Each issue is read once: a rechecked one is not read again."""
    p = json.loads(plan_path().read_text())
    rows = [r for r in journal.read_cached(markers=TRIAGE) if r.get("event") == "triage-bulk"]
    gone = {r["issue"] for r in rows if r.get("what") in ("closed", "retitled", "rechecked")}
    held = {r["issue"] for r in rows if r.get("what") == "held" and r.get("cls") == cls}
    todo = [d for d in p["decisions"] if d["issue"] in held and d["issue"] not in gone and d["class"] == cls and d["action"] in ("close", "retitle")]
    if not todo:
        return {"batch": "", "closed": 0, "kept": 0}
    bid = f"tb-recheck-{todo[0]['issue']}-{todo[-1]['issue']}"
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    model = (rules.get("models", {}).get("reviewer_fast") or {}).get("model") or "sonnet"
    verdicts = review(root, todo, gh, ask, model)
    closed, own = 0, closure.owning(root)  # once per pass
    for d in todo:
        ok, why = verdicts[d["issue"]]
        journal.append("triage-bulk", what="rechecked", batch=bid, issue=d["issue"], cls=cls, agrees=ok, why=why, model=model)
        undo_line = f"Batch {bid}; undo with `builder triage-bulk undo {bid}`."
        if ok and d["action"] == "retitle":  # a residue: retitled and kept, never closed
            _gh(gh, root, "issue", "edit", str(d["issue"]), "--title", d["new_title"])
            _gh(gh, root, "issue", "comment", str(d["issue"]), "--body", f"Retitled by the backlog triage (residue, every one reviewed): {d['evidence']}.\nIt was: {d['title']}\n\n{undo_line}")
            journal.append("triage-bulk", what="retitled", batch=bid, issue=d["issue"], cls=cls, was=d["title"], title=d["new_title"])
            closed += 1
        elif ok and (dec := decision(gh, root, d, cls, own)).action == "close":
            _gh(gh, root, *closure.close_argv(d["issue"], dec, reason=GH_REASON[cls],
                                              comment=f"Closed by the backlog triage ({cls}, every one reviewed): {d['evidence']}.\n\n{undo_line}"))
            journal.append("triage-bulk", what="closed", batch=bid, issue=d["issue"], cls=cls, evidence=d["evidence"])
            closed += 1
    return {"batch": bid, "closed": closed, "kept": len(todo) - closed}


def undo(root, bid: str, gh: str = "gh") -> int:
    rows = [r for r in journal.read_cached(markers=TRIAGE) if r.get("event") == "triage-bulk" and r.get("what") in ("closed", "retitled", "labelled") and r.get("batch") == bid]
    undone = {r["issue"] for r in journal.read_cached(markers=TRIAGE) if r.get("event") == "triage-bulk" and r.get("what") == "reopened" and r.get("batch") == bid}
    n = 0
    for r in rows:
        if r["issue"] in undone:
            continue
        if r["what"] == "retitled":
            _gh(gh, root, "issue", "edit", str(r["issue"]), "--title", r["was"])
            _gh(gh, root, "issue", "comment", str(r["issue"]), "--body", f"Title restored: batch {bid} of the backlog triage was undone.")
        elif r["what"] == "labelled":
            _gh(gh, root, "issue", "edit", str(r["issue"]), "--remove-label", r.get("label", "landed"))  # older rows labelled `landed`
            if r.get("label", "landed") == "landed":  # a needs-your-test label went on with no comment, and comes off with none
                _gh(gh, root, "issue", "comment", str(r["issue"]), "--body", f"Label `landed` removed: batch {bid} of the backlog triage was undone.")
        else:
            _gh(gh, root, "issue", "reopen", str(r["issue"]), "--comment", f"Reopened: batch {bid} of the backlog triage was undone.")
        journal.append("triage-bulk", what="reopened", batch=bid, issue=r["issue"])
        n += 1
    return n


def main(a) -> int:
    try:
        if a.what == "plan":
            r = plan(a.root, a.gh, only={int(x) for x in a.only.replace("#", "").replace(",", " ").split()} or None)
            print(f"{r['open']} open; would close {r['closes']}: " + ", ".join(f"{k} {v}" for k, v in r["counts"].items()) + f"  (plan: {plan_path()})")
        elif a.what == "judge":
            print(json.dumps(judge(a.root, a.gh, batches=a.batches, newest=a.newest)))
        elif a.what == "apply":
            r = apply(a.root, a.gh, only_class=a.only_class)
            print(json.dumps(r))
        elif a.what == "recheck":
            print(json.dumps(recheck(a.root, a.gh, cls=a.cls)))
        elif a.what == "undo":
            print(f"reopened {undo(a.root, a.batch, a.gh)} issue(s) of {a.batch}")
        return 0
    except (RuntimeError, OSError, ValueError, KeyError) as e:
        journal.append("triage-bulk", what="refused", detail=str(e)[:300])
        print(f"REFUSED: {e}")
        return 1
