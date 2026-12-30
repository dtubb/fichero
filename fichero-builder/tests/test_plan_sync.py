"""#8649 step 25.2: the spec's steps as issues, sub-issues and Blocked-by links (`plan.waves.*`). One in-memory GitHub stands in for `gh`."""
from __future__ import annotations

import json

import pytest

from fichero_builder import journal, plan_sync, steps

SPEC = """# T

> Milestone: ms

## Build order

### Stage 1 — a

#### Step 1.1 — first
- Files: `a.py`
- Done when: test_a

#### Step 1.2 — second
- Files: `b.py`
- After: 1.1 (the format), #7
- Done when: test_b

## Next
"""


class Hub:
    def __init__(self):
        self.issues, self.subs, self.deps, self.calls = {7: {"number": 7, "title": "old", "body": "", "labels": []}}, [], {}, []

    def gh(self, gh, *a, cwd=None):
        self.calls.append(a)
        opt = lambda k: a[a.index(k) + 1] if k in a else None  # noqa: E731
        if a[:2] == ("label", "list"):
            return "[]"
        if a[:2] in (("label", "create"),):
            return ""
        if a[:2] == ("issue", "list"):
            return json.dumps([{**i, "labels": [{"name": x} for x in i["labels"]]} for i in self.issues.values() if i["number"] != 7])
        if a[:2] == ("issue", "create"):
            n = 100 + len(self.issues)
            self.issues[n] = {"number": n, "title": opt("--title"), "body": opt("--body"), "labels": opt("--label").split(",")}
            return f"https://github.com/o/r/issues/{n}\n"
        if a[:2] == ("issue", "edit"):
            self.issues[int(a[2])].update(title=opt("--title"), body=opt("--body"))
            return ""
        if a[0] == "api":
            path = a[1]
            if path.endswith("/milestones"):
                return "{}"
            tail = path.rsplit("/", 1)[-1]
            if "--jq" in a:
                return str(int(path.rsplit("/", 1)[-1]) + 5000)
            if tail == "sub_issues" and "-F" in a:
                self.subs.append(int(opt("-F").split("=")[1]) - 5000)
                return "{}"
            if tail == "sub_issues":
                return json.dumps([{"number": n} for n in self.subs])
            if tail == "blocked_by" and "-F" in a:
                self.deps.setdefault(int(path.split("/")[-3]), []).append(int(opt("-F").split("=")[1]) - 5000)
                return "{}"
            if tail == "blocked_by":
                return json.dumps([{"number": n} for n in self.deps.get(int(path.split("/")[-3]), [])])
        raise AssertionError(a)


@pytest.fixture
def hub(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    h = Hub()
    monkeypatch.setattr(steps, "_gh", h.gh)
    return h


def test_the_sync_is_idempotent_and_creates_one_issue_per_step(hub, tmp_path):
    p = tmp_path / "spec-x.md"
    p.write_text(SPEC)
    plan_sync.run(p, say=lambda *_: None)
    titles = sorted(i["title"] for i in hub.issues.values() if i["number"] != 7)
    assert titles == ["Spec track: spec-x", "spec-x Step 1.1: first", "spec-x Step 1.2: second"]
    assert "step:1.1" in next(i for i in hub.issues.values() if i["title"].endswith("Step 1.1: first"))["labels"]
    before = len(hub.calls)
    plan_sync.run(p, say=lambda *_: None)
    writes = [c for c in hub.calls[before:] if c[:2] in (("issue", "create"), ("issue", "edit")) or "-F" in c]
    assert writes == [] and len(hub.issues) == 4


def test_step_issues_become_sub_issues_in_order_and_after_becomes_blocked_by(hub, tmp_path):
    p = tmp_path / "spec-x.md"
    p.write_text(SPEC)
    r = plan_sync.run(p, say=lambda *_: None)
    assert hub.subs == [r["issues"]["1.1"], r["issues"]["1.2"]], "step order"
    assert sorted(hub.deps[r["issues"]["1.2"]]) == sorted([r["issues"]["1.1"], 7]) and r["issues"]["1.1"] not in hub.deps


def test_a_removed_step_is_reported_never_closed(hub, tmp_path):
    p = tmp_path / "spec-x.md"
    p.write_text(SPEC)
    r = plan_sync.run(p, say=lambda *_: None)
    p.write_text(SPEC.replace("#### Step 1.2 — second", "#### Step 1.3 — third").replace("- After: 1.1 (the format), #7", ""))
    out = plan_sync.run(p, say=lambda *_: None)
    assert out["removed"] == [r["issues"]["1.2"]]
    assert not [c for c in hub.calls if c[:2] == ("issue", "close")]
    assert [x for x in journal.read() if x.get("action") == "removed-step" and x["issue"] == r["issues"]["1.2"]]
