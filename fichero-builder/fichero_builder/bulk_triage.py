"""The backlog triage in bulk (master plan 2026-11-28, section 11.1, roadmap step 9; owner 2026-11-28: apply directly).

`plan` reads only. It sorts every open issue into a class, each with its evidence:
- fixed: a commit on the land branch says Fixes/Closes/Resolves #N, and no landing left it open. Evidence: the sha.
- duplicate: its title, normalised, is another issue's (an older open one, or a closed one). Evidence: that issue's number.
- spec-ok: every spec behaviour line that cites it is [OK]. Evidence: the spec ids and tags.
- residue: a landing named it and left it open (a residue survived). It is kept, never closed, and listed for a retitle.
- keep: labelled needs-your-test (the owner's test lists), or placed by its milestone (roadmap stage 1 moves nothing).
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

from fichero_builder import journal

BATCH = 50
SAMPLE = 0.1
CLOSING = ("fixed", "duplicate", "spec-ok")
FIXES = re.compile(r"(?i)\b(?:fix(?:es|ed)?|close[sd]?|resolve[sd]?)\s*:?\s+#(\d+)")
GH_REASON = {"fixed": "completed", "spec-ok": "completed", "duplicate": "not planned"}


def _gh(gh, root, *args) -> str:
    r = subprocess.run([gh, *args], capture_output=True, text=True, timeout=600, cwd=str(root))
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])} failed: {(r.stderr or r.stdout).strip()[-300:]}")
    return r.stdout


def norm(title: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", title.lower()).split())


def fixes_by_issue(repo, ref: str) -> dict[int, str]:
    """{issue: the newest sha on `ref` whose message closes it}."""
    out = subprocess.run(["git", "-C", str(repo), "log", ref, "--format=%H%x00%B%x01"], capture_output=True, text=True).stdout
    found: dict[int, str] = {}
    for chunk in out.split("\x01"):
        sha, _, msg = chunk.strip().partition("\x00")
        for n in FIXES.findall(msg):
            found.setdefault(int(n), sha)
    return found


def left_open(rows: list[dict]) -> set[int]:
    """Issues a landing named and left open (a residue the landing saw)."""
    return {int(n) for r in rows if r.get("event") == "landed" for n in r.get("left_open") or ()}


LINE = re.compile(r"^- `([a-z0-9][\w.-]*)` \[([A-Z]+)\](?: \(([^)]*)\))?", re.M)


def spec_citations(root) -> dict[int, list[tuple[str, str]]]:
    """{issue: [(behaviour id, tag), ...]} from every spec behaviour line whose own leading parenthesis cites #N (`- `id` [OK] (#N; ...)`,
    the spec convention for the issue a line answers); a #N cited further on is an example or a cross-reference, never the line's issue."""
    from fichero_builder import triage
    out: dict[int, list[tuple[str, str]]] = {}
    for p in triage.spec_files(root):
        t = p.read_text()
        for m in LINE.finditer(t):
            for n in set(re.findall(r"#(\d+)\b", m.group(3) or "")):
                out.setdefault(int(n), []).append((m.group(1), m.group(2)))
    return out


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
        if "needs-your-test" in labels:
            d = ("keep", "labelled needs-your-test: on the owner's test list")
        elif n in residue:
            d = ("residue", f"a landing named it and left it open ({fixes.get(n, 'no closing commit')[:10]}): retitle to what is left")
        elif n in fixes:
            d = ("fixed", f"{fixes[n][:10]} on the land branch says it fixes #{n}")
        elif dup is not None and dup != n:
            d = ("duplicate", f"the same title as #{dup}")
        elif tags and all(t == "OK" for _, t in tags):
            d = ("spec-ok", "spec line(s) " + ", ".join(f"{s} [{t}]" for s, t in tags))
        elif i.get("milestone"):
            d = ("keep", f"milestone {i['milestone']}: placed by roadmap.yaml (stage 1 moves nothing)")
        else:
            d = ("question", "no milestone, no closing commit, no duplicate, no [OK] spec line: place it by hand")
        out.append({"issue": n, "title": i["title"], "class": d[0], "evidence": d[1], "action": "close" if d[0] in CLOSING else "keep"})
    return out


def plan_path() -> Path:
    return journal.STATE / "triage-plan.json"


def plan(root, gh: str = "gh") -> dict:
    """Read everything, decide, write the plan file and one `triage-bulk` plan row; changes nothing on GitHub."""
    rules = tomllib.loads((Path(root) / "harness.toml").read_text())
    repo, branch = rules["check"]["engine_repo"], rules["land"]["branch"]
    js = "number,title,labels,milestone"
    norm_rows = lambda rows: [{**r, "labels": [lb["name"] for lb in r.get("labels") or []], "milestone": (r.get("milestone") or {}).get("title") or ""} for r in rows]  # noqa: E731
    issues = norm_rows(json.loads(_gh(gh, root, "issue", "list", "--state", "open", "--limit", "20000", "--json", js) or "[]"))
    closed = norm_rows(json.loads(_gh(gh, root, "issue", "list", "--state", "closed", "--limit", "20000", "--json", js) or "[]"))
    decided = classify(issues, closed, fixes_by_issue(repo, f"origin/{branch}"), left_open(journal.read_cached()), spec_citations(root))
    done = {r["issue"] for r in journal.read_cached() if r.get("event") == "triage-bulk" and r.get("what") == "closed"}
    p = {"made": time.strftime("%Y-%m-%dT%H:%M:%S"), "decisions": [d for d in decided if d["issue"] not in done]}
    plan_path().write_text(json.dumps(p, indent=1))
    counts = {c: sum(1 for d in p["decisions"] if d["class"] == c) for c in ("fixed", "duplicate", "spec-ok", "residue", "keep", "question")}
    journal.append("triage-bulk", what="plan", counts=counts, open=len(issues))
    return {"counts": counts, "open": len(issues), "closes": sum(1 for d in p["decisions"] if d["action"] == "close")}


def ask_model(root, prompt: str, model: str) -> str:
    """The second model: `claude -p` as the jailed worker (its own shell reads its token file; the manager never sees the token)."""
    from fichero_builder import jail, start_tool
    j = jail.load(root)
    if j is None or not j.user:
        raise RuntimeError("no [jail]: the second-model review runs as the worker")
    f = Path(j.mkdtemp("triage-review-")) / "prompt.txt"
    f.write_text(prompt)
    f.chmod(0o644)
    claude, token = worker_claude(j.workroot), start_tool.token_file(j.workroot)
    sh = (f'export CLAUDE_CODE_OAUTH_TOKEN="$(cat {shlex.quote(str(token))})"; ' if token else "") + \
         f"exec {shlex.quote(claude)} -p --model {shlex.quote(model)} < {shlex.quote(str(f))}"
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
        body = json.loads(_gh(gh, root, "issue", "view", str(d["issue"]), "--json", "body")).get("body", "")[:3000]
        ans = ask(f"An issue triage proposes to CLOSE GitHub issue #{d['issue']} as `{d['class']}`.\nEvidence: {d['evidence']}\n"
                  f"Title: {d['title']}\nBody:\n{body}\n\nDoes the evidence justify closing it, with nothing left to do? Answer on the first "
                  f"line with exactly AGREE or DISAGREE, then one line saying why.")
        first = (ans.strip().splitlines() or [""])[0].strip().upper()
        out[d["issue"]] = (first.startswith("AGREE"), " ".join(ans.strip().splitlines()[1:2])[:300])
    return out


def apply(root, gh: str = "gh", ask=None, seed: int = 0) -> dict:
    """The next BATCH closes of the plan: a sample reviewed, a disputed class held back as questions, the rest closed with a comment."""
    p = json.loads(plan_path().read_text())
    done = {r["issue"] for r in journal.read_cached() if r.get("event") == "triage-bulk" and r.get("what") in ("closed", "held")}
    batch = [d for d in p["decisions"] if d["action"] == "close" and d["issue"] not in done][:BATCH]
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
    for d in batch:
        if d["class"] in disputed:
            journal.append("triage-bulk", what="held", batch=bid, issue=d["issue"], cls=d["class"], evidence=d["evidence"],
                           detail="the second model disputed this class in this batch: a question, redone by hand")
            held += 1
            continue
        _gh(gh, root, "issue", "close", str(d["issue"]), "--reason", GH_REASON[d["class"]], "--comment",
            f"Closed by the backlog triage ({d['class']}): {d['evidence']}.\n\nBatch {bid}; undo with `builder triage-bulk undo {bid}`.")
        journal.append("triage-bulk", what="closed", batch=bid, issue=d["issue"], cls=d["class"], evidence=d["evidence"])
        closed += 1
    return {"batch": bid, "closed": closed, "held": held, "disputed": sorted(disputed), "reviewed": len(sample),
            "agreed": sum(1 for v in verdicts.values() if v[0])}


def undo(root, bid: str, gh: str = "gh") -> int:
    rows = [r for r in journal.read_cached() if r.get("event") == "triage-bulk" and r.get("what") == "closed" and r.get("batch") == bid]
    undone = {r["issue"] for r in journal.read_cached() if r.get("event") == "triage-bulk" and r.get("what") == "reopened" and r.get("batch") == bid}
    n = 0
    for r in rows:
        if r["issue"] in undone:
            continue
        _gh(gh, root, "issue", "reopen", str(r["issue"]), "--comment", f"Reopened: batch {bid} of the backlog triage was undone.")
        journal.append("triage-bulk", what="reopened", batch=bid, issue=r["issue"])
        n += 1
    return n


def main(a) -> int:
    try:
        if a.what == "plan":
            r = plan(a.root, a.gh)
            print(f"{r['open']} open; would close {r['closes']}: " + ", ".join(f"{k} {v}" for k, v in r["counts"].items()) + f"  (plan: {plan_path()})")
        elif a.what == "apply":
            r = apply(a.root, a.gh)
            print(json.dumps(r))
        elif a.what == "undo":
            print(f"reopened {undo(a.root, a.batch, a.gh)} issue(s) of {a.batch}")
        return 0
    except (RuntimeError, OSError, ValueError, KeyError) as e:
        journal.append("triage-bulk", what="refused", detail=str(e)[:300])
        print(f"REFUSED: {e}")
        return 1
