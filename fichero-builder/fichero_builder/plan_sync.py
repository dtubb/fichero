"""Spec steps to GitHub issues (#8649 step 25.2): one open issue per `#### Step N.M` of a spec, the spec's `spec-parent` issue holding
them as sub-issues in step order, `After:` as Blocked-by links. Re-running changes nothing. A step gone from its spec is reported, never closed.
Reuses `steps` for gh, labels and the milestone; sub-issue and dependency links go through the REST API."""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from fichero_builder import journal, steps

_STEP = re.compile(r"^####\s+Step\s+(\d+\.\d+)\s+—\s+(.*?)(?:\s+\(#\d+\))?\s*$")
_FIELD = re.compile(r"^-\s+(Files|After|Done when|Behaviours|Tests|Depends on|Size):\s*(.*?)\s*$")
LIMIT = re.compile(r"rate limit|secondary rate|abuse detection|HTTP 429", re.I)
PARENT = "spec-parent"


def parse(text: str) -> list[dict]:
    """The spec's steps in file order: id, title, fields, `after` (step ids and issue numbers) and the step's own text."""
    out: list[dict] = []
    for line in text.splitlines():
        if m := _STEP.match(line):
            out.append({"id": m.group(1), "title": m.group(2), "fields": {}, "text": [line]})
        elif line.startswith(("## ", "### ")):
            out and out[-1].update(closed=True)
        elif out and not out[-1].get("closed"):
            out[-1]["text"].append(line)
            if f := _FIELD.match(line):
                out[-1]["fields"][f.group(1)] = f.group(2)
    for s in out:
        after = s["fields"].get("After", "")
        s["after"] = [("step", x) for x in re.findall(r"(?<![\w#.])(\d+\.\d+)\b", after)] + [("issue", int(x)) for x in re.findall(r"#(\d+)", after)]
        s["body"] = "\n".join(s.pop("text")).strip() + "\n"
    return out


def api(gh: str, *args, cwd=None):
    """A REST call that waits out the GitHub API limit (a few tries, a minute apart); the parsed JSON, or None for an empty answer."""
    for tries in range(5):
        try:
            return json.loads(steps._gh(gh, "api", *args, cwd=cwd) or "null")
        except steps.Refused as e:
            if not LIMIT.search(str(e)) or tries == 4:
                raise
            time.sleep(60)


def _num(gh, n, cwd) -> int:
    return api(gh, f"repos/{{owner}}/{{repo}}/issues/{n}", "--jq", ".id", cwd=cwd)


def _issue_for(have: dict, title: str, label: str) -> dict | None:
    return have.get(title) or next((r for r in have.values() if label in steps._names(r.get("labels"))), None)


def run(spec_path, *, gh: str = "gh", cwd=None, text: str | None = None, say=print) -> dict:
    """Sync one spec; returns {"issues": {step: number}, "parent": n, "removed": [numbers]}."""
    spec = Path(spec_path)
    text = spec.read_text() if text is None else text
    ms = next((m.group(1).strip() for line in text.splitlines()[:20] if (m := re.match(r">\s*Milestone:\s*(.+)", line))), "")
    parsed = parse(text)
    if not parsed:
        raise steps.Refused(f"{spec.name} has no `#### Step N.M — title` headings")
    name = spec.stem
    labels = ["type:feature", f"spec:{name}"]
    steps.ensure_labels(gh, [*labels, PARENT, *(f"step:{s['id']}" for s in parsed)], cwd=cwd)
    if ms:
        steps.ensure_milestone(gh, ms, cwd=cwd)
    rows = json.loads(steps._gh(gh, "issue", "list", "--label", f"spec:{name}", "--state", "all", "--json", "number,title,body,labels", "--limit", "1000", cwd=cwd) or "[]")
    have = {r["title"]: r for r in rows}

    def ensure(title: str, body: str, lab: list[str], key: str) -> int:
        row = _issue_for(have, title, key)
        if row:
            n = row["number"]
            if (row.get("body") or "").strip() != body.strip() or row["title"] != title or not set(lab) <= steps._names(row.get("labels")):
                steps._gh(gh, "issue", "edit", str(n), "--title", title, "--body", body, "--add-label", ",".join(lab), cwd=cwd)
                journal.append("plan-sync", spec=name, action="update", issue=n, title=title)
            return n
        url = steps._gh(gh, "issue", "create", *(("--milestone", ms) if ms else ()), "--title", title, "--body", body, "--label", ",".join(lab), cwd=cwd).strip()
        n = int(url.rstrip("/").rsplit("/", 1)[-1])
        journal.append("plan-sync", spec=name, action="create", issue=n, title=title)
        return n
    parent = ensure(f"Spec track: {name}", f"The steps of {spec.as_posix()}, in order.\n", [PARENT, f"spec:{name}"], PARENT)
    numbers = {s["id"]: ensure(f"{name} Step {s['id']}: {s['title']}", s["body"], [*labels, f"step:{s['id']}"], f"step:{s['id']}") for s in parsed}
    attached = {x["number"] for x in api(gh, f"repos/{{owner}}/{{repo}}/issues/{parent}/sub_issues", "--paginate", cwd=cwd) or []}
    for s in parsed:
        n = numbers[s["id"]]
        if n not in attached:
            api(gh, f"repos/{{owner}}/{{repo}}/issues/{parent}/sub_issues", "-F", f"sub_issue_id={_num(gh, n, cwd)}", cwd=cwd)
            attached.add(n)
        want = {numbers.get(v) if k == "step" else v for k, v in s["after"]} - {None, n}
        blocked = {x["number"] for x in api(gh, f"repos/{{owner}}/{{repo}}/issues/{n}/dependencies/blocked_by", "--paginate", cwd=cwd) or []}
        for b in sorted(want - blocked):
            api(gh, f"repos/{{owner}}/{{repo}}/issues/{n}/dependencies/blocked_by", "-F", f"issue_id={_num(gh, b, cwd)}", cwd=cwd)
    keep = set(numbers.values()) | {parent}
    removed = sorted(r["number"] for r in rows if r["number"] not in keep and any(x.startswith("step:") for x in steps._names(r.get("labels"))))
    for n in removed:
        journal.append("plan-sync", spec=name, action="removed-step", issue=n, why="its step is no longer in the spec; the issue is left open for review")
        say(f"step issue #{n} has no step in {spec.name} any more: left open for review")
    return {"issues": numbers, "parent": parent, "removed": removed}
