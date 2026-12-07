"""The builder's half of a spec review's issue work (local.review.issues-fetched-and-applied-by-the-builder).

The worker's jail has no gh token. Before a session starts, `brief_block` fetches the milestone's issues with the builder's gh and
appends them to the brief; the worker writes the issue changes it wants to `_issue-actions/<spec>.txt`; once that commit has
landed, `apply_landed` applies each line with gh, runs `builder steps` for an APPROVED spec, deletes the file in a follow-up commit
and journals one `issue-action` row per line. A line that is not one of the five kinds is refused with a row, never guessed."""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fichero_builder import burn, journal, milestone, steps

SPECS = "docs/contributor_manual/specs/"
DIR = f"{SPECS}_issue-actions/"
MARK = "## Issues of milestone"
LABEL = "filed-by-claude"
BODY_CHARS = 300
ELSEWHERE = 50  # ponytail: one search page of same-titled open issues elsewhere; a constant until a run shows a milestone with more

FORMAT = f"""Issue changes: you have no gh. Write what you want done to the issues to `{DIR}<spec>.txt` (<spec> = the spec file's name without `.md`),
one line each; the builder applies the file after your commit lands and deletes it:
- `map #N Step N.M`
- `close #N done|obsolete|duplicate #M : reason` (`duplicate` names #M; the other two do not)
- `move #N to-milestone <name>`
- `file "<title>" Step N.M : body`
- `milestone-description : <text>`"""

_MILESTONE_ARG = re.compile(r"--milestone[ =](?:\"([^\"]+)\"|'([^']+)'|(\S+))")
_SPEC_ARG = re.compile(r"--spec[ =](\S+)")
_SPEC_LINE = re.compile(r"^\s*Spec:\s*`?([\w./-]+\.md)`?", re.M)
_CLOSE = re.compile(r"close #(\d+) (done|obsolete|duplicate)(?: #(\d+))? : (.+)")
_FILE = re.compile(r'file "([^"]+)" Step (\d+\.\d+) : (.+)')


def _spec_file(root, name: str) -> Path | None:
    for p in (Path(root) / name, Path(root) / SPECS / name):
        if p.is_file():
            return p
    return None


def named(text: str, root) -> tuple[str, str]:
    """(milestone, subject) the brief names: `--milestone M`, else `--spec FILE` or a `Spec:` line whose spec has a `> Milestone:` line
    (the subject is that milestone's name). ('', '') when it names none."""
    if m := _MILESTONE_ARG.search(text):
        name = next(g for g in m.groups() if g)
        return name, name
    for f in [*(m.group(1) for m in _SPEC_ARG.finditer(text)), *(m.group(1) for m in _SPEC_LINE.finditer(text))]:
        if (p := _spec_file(root, f.strip("`\"'"))) and (ms := milestone.MILESTONE_LINE.search(p.read_text())):
            return ms.group(1), ms.group(1)
    return "", ""


def _list(gh: str, cwd, *args: str) -> list[dict]:
    r = subprocess.run([gh, "issue", "list", "--limit", "200", *args], capture_output=True, text=True, timeout=60, cwd=cwd)
    if r.returncode:
        raise RuntimeError(f"gh issue list failed: {r.stderr.strip()[-300:]}")
    return json.loads(r.stdout or "[]")


def fetch_text(name: str, subject: str = "", *, gh: str = "gh", cwd=None) -> str:
    """The milestone's open issues (number, title, labels, first 300 chars of the body), its closed issue titles and the open issues
    elsewhere whose title matches the subject: the text a brief carries because its worker has no gh. `builder milestone` reads the
    open ones with `milestone.list_issues`; this is the one function that adds the rest."""
    subject = subject or name
    opened = milestone.list_issues(name, gh=gh, cwd=cwd)
    closed = _list(gh, cwd, "--milestone", name, "--state", "closed", "--json", "number,title")
    near = [i for i in _list(gh, cwd, "--state", "open", "--search", f"{subject} in:title", "--json", "number,title,milestone")
            if subject.lower() in (i.get("title") or "").lower() and ((i.get("milestone") or {}).get("title") or "") != name][:ELSEWHERE]
    out = [f"{MARK} `{name}` (fetched by the builder)", "", f"Open ({len(opened)}):"]
    for i in opened:
        labels = ",".join(lb.get("name", "") if isinstance(lb, dict) else str(lb) for lb in i.get("labels") or [])
        body = " ".join((i.get("body") or "").split())[:BODY_CHARS]
        out.append(f"- #{i['number']} {i['title']}" + (f" [{labels}]" if labels else "") + (f": {body}" if body else ""))
    out += ["", f"Closed ({len(closed)}):", *(f"- #{i['number']} {i['title']}" for i in closed)]
    out += ["", f"Open elsewhere with `{subject}` in the title ({len(near)}):",
            *(f"- #{i['number']} {i['title']} ({(i.get('milestone') or {}).get('title') or 'no milestone'})" for i in near), "", FORMAT, ""]
    return "\n".join(out)


def brief_block(text: str, root, *, gh: str = "gh") -> str:
    """What to append to a brief before its session starts: '' when it names no milestone or already carries the block."""
    if MARK in text:
        return ""
    name, subject = named(text, root)
    return "\n" + fetch_text(name, subject, gh=gh, cwd=root) if name else ""


def parse(text: str) -> tuple[list[dict], list[str]]:
    """(actions, refused lines). Each action: {line, kind, ...}. Blank lines are skipped; any other line that is not one of the five kinds is refused."""
    acts, bad = [], []
    for ln in (x.strip() for x in text.splitlines()):
        if not ln:
            continue
        if m := re.fullmatch(r"map #(\d+) Step (\d+\.\d+)", ln):
            acts.append({"line": ln, "kind": "map", "issue": int(m[1]), "step": m[2]})
        elif (m := _CLOSE.fullmatch(ln)) and (m[2] == "duplicate") == bool(m[3]) and int(m[3] or 0) != int(m[1]):
            acts.append({"line": ln, "kind": "close", "issue": int(m[1]), "verdict": m[2], "of": int(m[3]) if m[3] else None, "reason": m[4].strip()})
        elif m := re.fullmatch(r"move #(\d+) to-milestone (\S.*)", ln):
            acts.append({"line": ln, "kind": "move", "issue": int(m[1]), "milestone": m[2].strip()})
        elif m := _FILE.fullmatch(ln):
            acts.append({"line": ln, "kind": "file", "title": m[1], "step": m[2], "body": m[3].strip()})
        elif m := re.fullmatch(r"milestone-description : (\S.*)", ln):
            acts.append({"line": ln, "kind": "milestone-description", "text": m[1].strip()})
        else:
            bad.append(ln)
    return acts, bad


def _milestone_number(gh: str, cwd, name: str) -> int:
    rows = json.loads(burn._gh(gh, cwd, "api", "repos/{owner}/{repo}/milestones?state=all&per_page=100") or "[]")
    for r in rows:
        if r.get("title") == name:
            return r["number"]
    raise RuntimeError(f"milestone {name!r} not found on GitHub")


def apply_one(a: dict, ms: str, *, gh: str, cwd, head: str = "") -> tuple[bool, str]:
    """One action made real with gh. (applied, detail); a gh failure raises."""
    k = a["kind"]
    if k == "map":
        burn._ensure_label(gh, cwd, f"step:{a['step']}")
        burn._gh(gh, cwd, "issue", "edit", str(a["issue"]), "--add-label", f"step:{a['step']}")
        return True, f"labelled step:{a['step']}"
    if k == "close":
        return burn.apply_one({"issue": a["issue"], "verdict": a["verdict"], "evidence": a["reason"], "of": a["of"]}, gh=gh, cwd=cwd, head=head)
    if k == "move":
        burn._gh(gh, cwd, "issue", "edit", str(a["issue"]), "--milestone", a["milestone"])
        return True, f"moved to {a['milestone']}"
    if k == "file":
        for lb in (LABEL, f"step:{a['step']}"):
            burn._ensure_label(gh, cwd, lb)
        url = burn._gh(gh, cwd, "issue", "create", "--title", a["title"], "--milestone", ms, "--label", f"{LABEL},step:{a['step']}",
                       "--body", f"Step: {a['step']}\n\n{a['body']}").strip()
        return True, f"filed {url}"
    n = _milestone_number(gh, cwd, ms)
    burn._gh(gh, cwd, "api", "-X", "PATCH", f"repos/{{owner}}/{{repo}}/milestones/{n}", "-f", f"description={a['text']}")
    return True, f"description of {ms} set"


def _show(wt, ref: str, path: str) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(wt), "show", f"{ref}:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def _files(wt, head: str) -> list[str]:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(wt), "ls-tree", "-r", "--name-only", head, "--", DIR], capture_output=True, text=True)
    return [x for x in r.stdout.splitlines() if x.endswith(".txt")]


def _spec_of(wt, head: str, stem: str) -> tuple[str, str]:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", str(wt), "ls-tree", "-r", "--name-only", head, "--", SPECS], capture_output=True, text=True)
    path = next((x for x in r.stdout.splitlines() if x.endswith(f"/{stem}.md") and "/_issue-actions/" not in x), "")
    return path, _show(wt, head, path) if path else ""


def _applied(spec: str, line: str) -> bool:
    return any(r.get("event") == "issue-action" and r.get("spec") == spec and r.get("line") == line and r.get("applied") for r in journal.read())


def apply_landed(lane: dict, head: str, *, gh: str = "gh", root=None) -> list[str]:
    """The landed head's `_issue-actions/*.txt` applied (see the module text). Returns the files deleted. A failed gh call leaves the file
    for the next landing; a line already journaled as applied is not applied twice."""
    wt = lane["worktree"]
    done = []
    for f in _files(wt, head):
        stem = Path(f).stem
        spec_rel, spec_text = _spec_of(wt, head, stem)
        ms = (milestone.MILESTONE_LINE.search(spec_text) or [None, ""])[1]
        acts, bad = parse(_show(wt, head, f))
        for ln in bad:
            journal.append("issue-action", lane=lane["id"], spec=stem, line=ln, kind="refused", applied=False, detail="not one of the five action kinds")
        failed = not ms and any(a["kind"] in ("file", "milestone-description") for a in acts)
        for a in acts:
            if _applied(stem, a["line"]):
                continue
            try:
                if not ms and a["kind"] in ("file", "milestone-description"):
                    raise RuntimeError(f"{spec_rel or stem} has no `> Milestone:` line")
                ok, detail = apply_one(a, ms, gh=gh, cwd=str(root or wt), head=head)
            except (RuntimeError, OSError, ValueError, subprocess.TimeoutExpired) as e:
                ok, detail, failed = False, f"gh failed: {e}"[:300], True
            journal.append("issue-action", lane=lane["id"], spec=stem, line=a["line"], kind=a["kind"], applied=ok, detail=detail)
        if failed:
            continue
        if spec_text:
            try:
                steps.run(spec_rel, gh=gh, cwd=str(root or wt), say=lambda s: None, text=spec_text)
                journal.append("issue-action", lane=lane["id"], spec=stem, line="builder steps", kind="steps", applied=True, detail="issues filed under the milestone")
            except steps.Refused as e:  # a PROPOSED spec is not filed: not a failure
                journal.append("issue-action", lane=lane["id"], spec=stem, line="builder steps", kind="steps", applied=False, detail=str(e)[:300])
        if _delete(wt, f, lane["id"]):
            done.append(f)
    return done


def _delete(wt, path: str, lane_id: str) -> bool:
    g = ["git", "-c", "safe.directory=*", "-C", str(wt)]
    if not (Path(wt) / path).exists():
        return True
    msg = journal.STATE / "issue-actions-commit.txt"
    r = subprocess.run([*g, "rm", "-q", "--", path], capture_output=True, text=True)
    if r.returncode == 0:
        # ponytail: the deletion rides the lane's branch and lands with its next landing; a lane with no step left leaves it for the manager
        msg.parent.mkdir(parents=True, exist_ok=True)
        msg.write_text(f"chore(spec): the applied issue actions of {Path(path).stem} are deleted\n\nThe builder applied every line with gh.\n\nWritten-By: Claude\n")
        r = subprocess.run([*g, "-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "commit", "-q", "-F", str(msg)], capture_output=True, text=True)
        msg.unlink(missing_ok=True)
    if r.returncode:
        journal.append("issue-action", lane=lane_id, spec=Path(path).stem, line="delete", kind="delete", applied=False, detail=r.stderr.strip()[-300:])
    return r.returncode == 0
