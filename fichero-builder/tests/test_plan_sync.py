"""#8651 step 25.2: the spec's steps as issues, sub-issues and Blocked-by links (`plan.waves.*`). One in-memory GitHub stands in for `gh`."""
from __future__ import annotations

import json

import pytest

from fichero_builder import journal, steps, waves

SPEC = """# T

> Milestone: ms

> **Status: APPROVED by the owner 2026-12-01.**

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
        if a[:2] == ("api", "repos/{owner}/{repo}/milestones"):
            return "{}"
        raise AssertionError(a)

    def get(self, path, paginate=False):
        parts = path.split("/")
        n = int(parts[1])
        if len(parts) == 2:
            return {"id": n + 5000, "number": n}
        if parts[2] == "sub_issues":
            return [{"number": x} for x in self.subs]
        return [{"number": x} for x in self.deps.get(n, [])]

    def post(self, path, **f):
        parts = path.split("/")
        n = int(parts[1])
        self.calls.append(("POST", path))
        (self.subs.append(f["sub_issue_id"] - 5000) if parts[2] == "sub_issues" else self.deps.setdefault(n, []).append(f["issue_id"] - 5000))
        return {}


@pytest.fixture
def hub(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    h = Hub()
    monkeypatch.setattr(steps, "_gh", h.gh)
    return h


def sync(p, hub):
    steps.run(p, say=lambda *_: None)
    return steps.link(p, client=hub, say=lambda *_: None)


def test_the_sync_is_idempotent_and_creates_one_issue_per_step(hub, tmp_path):
    p = tmp_path / "spec-x.md"
    p.write_text(SPEC)
    sync(p, hub)
    titles = sorted(i["title"] for i in hub.issues.values() if i["number"] != 7)
    assert titles == ["Spec track: spec-x", "ms Step 1.1: first", "ms Step 1.2: second"]
    assert "step:1.1" in next(i for i in hub.issues.values() if i["title"].endswith("Step 1.1: first"))["labels"]
    before = len(hub.calls)
    sync(p, hub)
    writes = [c for c in hub.calls[before:] if c[:2] in (("issue", "create"), ("issue", "edit")) or c[0] == "POST"]
    assert writes == [] and len(hub.issues) == 4


def test_step_issues_become_sub_issues_in_order_and_after_becomes_blocked_by(hub, tmp_path):
    p = tmp_path / "spec-x.md"
    p.write_text(SPEC)
    r = sync(p, hub)
    assert hub.subs == [r["issues"]["1.1"], r["issues"]["1.2"]], "step order"
    assert sorted(hub.deps[r["issues"]["1.2"]]) == sorted([r["issues"]["1.1"], 7]) and r["issues"]["1.1"] not in hub.deps


def test_a_removed_step_is_reported_never_closed(hub, tmp_path):
    p = tmp_path / "spec-x.md"
    p.write_text(SPEC)
    r = sync(p, hub)
    p.write_text(SPEC.replace("#### Step 1.2 — second", "#### Step 1.3 — third").replace("- After: 1.1 (the format), #7", ""))
    out = sync(p, hub)
    assert out["removed"] == [r["issues"]["1.2"]]
    assert not [c for c in hub.calls if c[:2] == ("issue", "close")]
    assert [x for x in journal.read() if x.get("action") == "removed-step" and x["issue"] == r["issues"]["1.2"]]


def test_the_client_posts_form_fields_and_waits_out_a_rate_limit(monkeypatch):
    runs, slept = [], []

    class R:
        def __init__(self, code, out="", err=""):
            self.returncode, self.stdout, self.stderr = code, out, err
    answers = iter([R(1, err="HTTP 403: API rate limit exceeded"), R(0, out='{"id": 1}')])
    monkeypatch.setattr(waves.subprocess, "run", lambda cmd, **kw: (runs.append(cmd), next(answers))[1])
    monkeypatch.setattr(waves.time, "sleep", slept.append)
    assert waves.GhClient("gh", "o/r").post("issues/3/sub_issues", sub_issue_id=9) == {"id": 1}
    assert slept == [60] and runs[0] == ["gh", "api", "repos/o/r/issues/3/sub_issues", "-X", "POST", "-F", "sub_issue_id=9"]
