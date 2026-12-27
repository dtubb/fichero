"""`builder file`: a milestone and one issue under it, from a brief (dev-workflows.tool.file).

Idempotent: the milestone is created only if absent, the issue is found again by its exact title in that milestone and
edited rather than filed twice. Every write is a `file` journal row; --dry writes nothing. Never pushes. Standard library and `gh` only."""
from __future__ import annotations

import json
import re

from fichero_builder import closure, journal, steps, target_milestones

API = "repos/{owner}/{repo}/milestones"


def run(*, milestone: str, title: str, body: str, labels: list[str], gh: str = "gh", dry_run: bool = False, say=print) -> int | None:
    """The issue number (None on a dry run that would create it). Raises steps.Refused when gh fails or an input is empty."""
    if not (milestone.strip() and title.strip() and body.strip()):
        raise steps.Refused("--milestone, --title and a non-empty body are all required")
    if target_milestones.find(milestone, target_milestones.names()) is None:  # #8513 (one plan): never an ad-hoc milestone; "13 x" is "x" (#8649)
        raise steps.Refused(f"milestone {milestone!r} is not on the target list ({target_milestones.PATH}): file into one that is, or add it there in a reviewed commit")
    rows = json.loads(steps._gh(gh, "api", f"{API}?state=all&per_page=100", "--paginate") or "[]")
    existing = target_milestones.find(milestone, [m.get("title", "") for m in rows])
    have = existing is not None
    milestone = existing or milestone  # the title GitHub has now: never a second milestone under the other form (#8649)
    if not have:
        journal.append("file", what="milestone-create", dry=dry_run, milestone=milestone)
        say(f"{'would create' if dry_run else 'created'} milestone: {milestone}")
        if not dry_run:
            steps._gh(gh, "api", "-X", "POST", API, "-f", f"title={milestone}")
    n = steps.find(gh, milestone, title) if have else None
    action = "update" if n else "create"
    journal.append("file", what=f"issue-{action}", dry=dry_run, milestone=milestone, title=title, labels=labels, issue=n)
    if dry_run:
        say(f"would {action}{' #' + str(n) if n else ''}: {title} [{','.join(labels)}] in {milestone}")
        say(f"--- body ---\n{body}")
        return n
    steps.ensure_labels(gh, labels)
    if n:
        steps._gh(gh, "issue", "edit", str(n), "--body", body, *(["--add-label", ",".join(labels)] if labels else []))
    else:
        url = steps._gh(gh, "issue", "create", "--milestone", milestone, "--title", title, "--body", body,
                        *(["--label", ",".join(labels)] if labels else [])).strip()
        n = int(url.rstrip("/").rsplit("/", 1)[-1])
    say(f"{action}d #{n}: {title}")
    return n


NOTE = re.compile(r"^\s*(?:[-*]\s*)?[`*]*Simplify - ([^:`*\n]+?)[`*]*\s*(?::\s*(.*))?$")
FILED_LABEL = "filed-by-claude"


def simplify_notes(text: str) -> list[tuple[str, str]]:
    """[(area, finding)] of every `Simplify - <area>: <finding>` line in a review text, the finding running to the next blank line or note."""
    out: list[list[str]] = []
    open_note = False
    for line in (text or "").splitlines():
        if m := NOTE.match(line):
            out.append([m.group(1).strip(), (m.group(2) or "").strip()])
            open_note = True
        elif open_note and line.strip() and not line.startswith(("READY", "NOT READY")):
            out[-1][1] = f"{out[-1][1]}\n{line.strip()}".strip()
        else:
            open_note = False
    return [(a, f) for a, f in out]


def file_simplify(text: str, *, milestone: str, step: str, sha: str, gh: str = "gh", alert=lambda why: None) -> list[int]:
    """One issue `Simplify - <area>` per note of a review text, on `milestone` with the label filed-by-claude; an open issue with that title on
    that milestone gets a comment instead. A gh failure is `alert(why)`, never an exception: a landing does not wait on it."""
    done: list[int] = []
    notes = simplify_notes(text)
    if notes and not milestone:
        journal.append("file", what="simplify-no-milestone", step=step, count=len(notes))
    try:
        rows = json.loads(steps._gh(gh, "issue", "list", "--state", "open", *(["--milestone", milestone] if milestone else []),
                                    "--json", "number,title", "--limit", "1000") or "[]") if notes else []
        for area, finding in notes:
            title = f"Simplify - {area}"
            body = f"{finding or '(the reviewer gave no detail)'}\n\nStep: {step}\nLanded: {sha}\n"
            n = next((r["number"] for r in rows if r["title"] == title), None)
            if n:
                steps._gh(gh, "issue", "comment", str(n), "--body", body)
            else:
                steps.ensure_labels(gh, [FILED_LABEL])
                url = steps._gh(gh, "issue", "create", "--title", title, "--body", body, "--label", FILED_LABEL,
                                *(["--milestone", milestone] if milestone else [])).strip()
                n = int(url.rstrip("/").rsplit("/", 1)[-1])
            rows.append({"number": n, "title": title})  # a repeated area in one text comments on the issue just filed
            journal.append("file", what="simplify", step=step, title=title, issue=n, milestone=milestone)
            done.append(n)
    except (steps.Refused, ValueError) as e:
        alert(f"a Simplify note of {step} was not filed: {e}")
    return done


BUGS_HEAD = re.compile(r"^##\s+(?:\d+[.)]?\s+)?bugs found\b", re.I)
UPDATES_HEAD = re.compile(r"^##\s+(?:\d+[.)]?\s+)?milestone issues\b", re.I)
UPDATE_LINE = re.compile(r"^\s*[-*]\s+#(\d+)\s*[:\-–—]?\s*(.*?)\s*$")


def milestone_findings(text: str) -> tuple[list[dict], list[dict]]:
    """A milestone review report's `## Bugs found` items (`title | file:line | evidence | behaviour id`) and `## Milestone issues` items
    (`#N: what landed; left: what is left`, done when what is left is `nothing`). A bug with no location, evidence or behaviour id is
    steps.Refused: an issue without them is not filed."""
    bugs: list[dict] = []
    updates: list[dict] = []
    mode = ""
    for ln in (text or "").splitlines():
        if ln.startswith("## "):
            mode = "bugs" if BUGS_HEAD.match(ln) else "updates" if UPDATES_HEAD.match(ln) else ""
        elif mode == "bugs" and re.match(r"^\s*[-*]\s+\S", ln) and not re.fullmatch(r"\s*[-*]\s+`?none`?\W*", ln, re.I):  # "no bug" written as a list item
            cells = [c.strip() for c in re.sub(r"^\s*[-*]\s+", "", ln).split("|")]
            cells += [""] * (4 - len(cells))
            title, where, evidence, behaviour = cells[:4]
            for name, val in (("a file:line", where), ("evidence (a failing test name or a reproduction)", evidence), ("a spec behaviour id", behaviour)):
                if not val:
                    raise steps.Refused(f"the bug {title!r} names no {name}")
            bugs.append({"title": title, "where": where, "evidence": evidence, "behaviour": behaviour})
        elif mode == "updates" and (m := UPDATE_LINE.match(ln)):
            left = re.search(r"\bleft:\s*(.*)$", m.group(2), re.I)
            updates.append({"number": int(m.group(1)), "text": m.group(2), "done": bool(left and re.fullmatch(r"\W*nothing\W*", left.group(1), re.I))})
    return bugs, updates


def file_milestone_review(text: str, *, milestone: str, sha: str, gh: str = "gh") -> list[int]:
    """The builder files what a milestone review found (the worker has no GitHub login): each bug one issue on `milestone` with the label
    filed-by-claude, its evidence and its spec behaviour id; each open issue the report lists a comment of what landed and what is left,
    closed only when `left: nothing`. Returns the filed numbers. Raises steps.Refused (a malformed bug, a gh failure)."""
    bugs, updates = milestone_findings(text)
    filed = []
    if bugs:
        steps.ensure_labels(gh, [FILED_LABEL])
    for b in bugs:
        body = f"{b['title']}\n\nWhere: {b['where']}\nEvidence: {b['evidence']}\nSpec behaviour: `{b['behaviour']}`\n\nFound by the review of milestone {milestone} at {sha}.\n"
        url = steps._gh(gh, "issue", "create", "--title", b["title"], "--body", body, "--label", FILED_LABEL, "--milestone", milestone).strip()
        n = int(url.rstrip("/").rsplit("/", 1)[-1])
        journal.append("file", what="milestone-bug", milestone=milestone, title=b["title"], issue=n, behaviour=b["behaviour"])
        filed.append(n)
    own = closure.owning() if updates else {}  # the owning bullets, read once per pass
    for u in updates:  # #8414: a review saying done is a claim the work is done: it closes from the spec's status, never on needs-your-test
        have = steps._gh(gh, "issue", "view", str(u["number"]), "--json", "labels", "--jq", ".labels[].name").split()
        d = closure.decide(labels=have, closing=bool(u["done"]), behaviours=own.get(u["number"], []))
        if d.action == "hold":
            journal.append("file", what="milestone-update", milestone=milestone, issue=u["number"], closed=False, held=True)
            continue
        text = f"Milestone review at {sha}: {u['text']}" + (f" | {d.comment}" if d.action == "comment" and d.comment else "")
        steps._gh(gh, "issue", "comment", str(u["number"]), "--body", text)
        if d.action == "close":
            steps._gh(gh, *closure.close_argv(u["number"], d))
        journal.append("file", what="milestone-update", milestone=milestone, issue=u["number"], closed=d.action == "close")
    return filed
