"""`builder file`: a milestone and one issue under it, from a brief (dev-workflows.tool.file).

Idempotent: the milestone is created only if absent, the issue is found again by its exact title in that milestone and
edited rather than filed twice. Every write is a `file` journal row; --dry writes nothing. Never pushes. Standard library and `gh` only."""
from __future__ import annotations

import json
import re

from fichero_builder import journal, steps

API = "repos/{owner}/{repo}/milestones"


def run(*, milestone: str, title: str, body: str, labels: list[str], gh: str = "gh", dry_run: bool = False, say=print) -> int | None:
    """The issue number (None on a dry run that would create it). Raises steps.Refused when gh fails or an input is empty."""
    if not (milestone.strip() and title.strip() and body.strip()):
        raise steps.Refused("--milestone, --title and a non-empty body are all required")
    rows = json.loads(steps._gh(gh, "api", f"{API}?state=all&per_page=100", "--paginate") or "[]")
    have = any(m.get("title") == milestone for m in rows)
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
SIMPLIFY_LABEL = "filed-by-claude"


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
        for area, finding in notes:
            title = f"Simplify - {area}"
            body = f"{finding or '(the reviewer gave no detail)'}\n\nStep: {step}\nLanded: {sha}\n"
            rows = json.loads(steps._gh(gh, "issue", "list", "--state", "open", *(["--milestone", milestone] if milestone else []),
                                        "--json", "number,title", "--limit", "1000") or "[]")
            n = next((r["number"] for r in rows if r["title"] == title), None)
            if n:
                steps._gh(gh, "issue", "comment", str(n), "--body", body)
            else:
                steps.ensure_labels(gh, [SIMPLIFY_LABEL])
                url = steps._gh(gh, "issue", "create", "--title", title, "--body", body, "--label", SIMPLIFY_LABEL,
                                *(["--milestone", milestone] if milestone else [])).strip()
                n = int(url.rstrip("/").rsplit("/", 1)[-1])
            journal.append("file", what="simplify", step=step, title=title, issue=n, milestone=milestone)
            done.append(n)
    except (steps.Refused, ValueError) as e:
        alert(f"a Simplify note of {step} was not filed: {e}")
    return done
