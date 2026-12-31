"""The daily app-tester's pure parts (ui-testing.app-tester): what to try today, the issue a defect becomes, the report.

The run itself (the Dev build in the fichero-ux session, on a scratch project) is not here."""
from __future__ import annotations

from datetime import date

from fichero_builder import bulk_triage, landed

JOURNEYS = ("import", "read", "review", "search", "kg", "recipes")
PER_DAY = 2
FIELDS = ("title", "steps", "expected", "seen", "screenshot", "spec")


def visible_changes(commits: list[dict], visible: set[int]) -> list[dict]:
    """[{sha, subject, issues}] of the commits that cite a visible issue or touch a Swift file; `issues` are the visible ones cited."""
    out = []
    for c in commits:
        cited = sorted({int(m.group(2)) for m in landed.ISSUE_LINES.finditer(c["message"])} & visible)
        if cited or any(f.endswith(".swift") for f in c["files"]):
            out.append({"sha": c["sha"], "subject": c["subject"], "issues": cited})
    return out


def journey_slice(day: date) -> list[str]:
    """Today's PER_DAY core journeys: the list rotates by the day's ordinal, so every journey comes round."""
    start = (day.toordinal() * PER_DAY) % len(JOURNEYS)
    return [JOURNEYS[(start + i) % len(JOURNEYS)] for i in range(PER_DAY)]


def defect_issue(d: dict) -> dict:
    """{title, body} for the owner-bugs route: steps, expected against seen, the screenshot and the spec bullet. A missing field is an error."""
    for k in FIELDS:
        if not d.get(k):
            raise ValueError(f"defect without {k}")
    steps = "\n".join(f"{i}. {s}" for i, s in enumerate(d["steps"], 1))
    body = f"Steps:\n{steps}\n\nExpected: {d['expected']}\n\nSeen: {d['seen']}\n\nScreenshot: {d['screenshot']}\n\nSpec: `{d['spec']}`\n"
    return {"title": d["title"], "body": body}


def duplicate_of(title: str, open_issues: list[dict]) -> int | None:
    """The number of the open issue with the same normalised title, if any."""
    key = bulk_triage.norm(title)
    return next((i["number"] for i in open_issues if bulk_triage.norm(i["title"]) == key), None)


def report(results: list[tuple[str, bool, str]]) -> str:
    """What was tried, passed and failed: (name, ok, note) per item."""
    passed = sum(1 for _, ok, _ in results if ok)
    lines = [f"app-tester: tried {len(results)}, passed {passed}, failed {len(results) - passed}"]
    lines += [f"- {n}: ok" if ok else f"- {n}: FAILED {note}" for n, ok, note in results]
    return "\n".join(lines)
