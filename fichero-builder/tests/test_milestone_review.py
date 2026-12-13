"""local.review.milestone-review (#7311): a milestone's last landed step queues one Fable review of the milestone; its report's bugs become
issues on the milestone (label filed-by-claude, evidence, behaviour id) and its open issues get a comment. `gh` is a stub."""
from __future__ import annotations

import json
import shlex
import sys
import types

import pytest

from fichero_builder import file_tool, journal, queue, review

FAKE_GH = """import json, sys
from pathlib import Path
state = Path({state!r})
db = json.loads(state.read_text()) if state.exists() else {{"issues": [], "labels": [], "comments": [], "closed": []}}
argv = sys.argv[1:]
def opt(name):
    return argv[argv.index(name) + 1] if name in argv else None
if argv[:2] == ["issue", "create"]:
    db["issues"].append({{"number": 100 + len(db["issues"]), "title": opt("--title"), "body": opt("--body"), "milestone": opt("--milestone"), "label": opt("--label")}})
    print("https://github.com/o/r/issues/%d" % (99 + len(db["issues"])))
elif argv[:2] == ["issue", "comment"]:
    db["comments"].append([argv[2], opt("--body")])
elif argv[:2] == ["issue", "close"]:
    db["closed"].append(argv[2])
elif argv[:2] == ["label", "list"]:
    print(json.dumps([{{"name": x}} for x in db["labels"]]))
elif argv[:2] == ["label", "create"]:
    db["labels"].append(argv[2])
state.write_text(json.dumps(db))
"""

REPORT = """# Milestone review: widgets

## What the milestone changed
Read the diff of steps 1.1 and 1.2.

## Bugs found
- Lookup of an empty key raises KeyError | widgets/store.py:41 | test_store.py::test_empty_key fails (KeyError) | widgets.lookup.indexed
- Age of a future row is negative | widgets/age.py:12 | reproduce: age(row_in_2027) returns -3 | widgets.age.said

## Spec behaviours
- `widgets.lookup.indexed` [OK] proved by test_store.py::test_lookup

## Milestone issues
- #42: lookups are indexed (landed 1.1); left: the empty key (filed above)
- #43: ages are said (landed 1.2); left: nothing
"""


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    state = tmp_path / "gh.json"
    py = tmp_path / "gh.py"
    py.write_text(FAKE_GH.format(state=str(state)))
    gh = tmp_path / "gh"
    gh.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(py))} \"$@\"\n")
    gh.chmod(0o755)
    return str(gh), lambda: json.loads(state.read_text())


def test_the_report_is_read_into_bugs_and_issue_updates():
    bugs, updates = file_tool.milestone_findings(REPORT)
    assert [b["title"] for b in bugs] == ["Lookup of an empty key raises KeyError", "Age of a future row is negative"]
    assert bugs[0]["where"] == "widgets/store.py:41" and bugs[0]["behaviour"] == "widgets.lookup.indexed"
    assert [(u["number"], u["done"]) for u in updates] == [(42, False), (43, True)]


def test_a_bug_with_no_evidence_or_no_behaviour_is_refused():
    with pytest.raises(file_tool.steps.Refused, match="evidence"):
        file_tool.milestone_findings("## Bugs found\n- title | a.py:1 |  | x.y\n")
    with pytest.raises(file_tool.steps.Refused, match="behaviour"):
        file_tool.milestone_findings("## Bugs found\n- title | a.py:1 | test_a fails | \n")


def test_each_bug_is_filed_on_the_milestone_with_its_label_and_evidence_and_each_open_issue_gets_a_comment(env):
    gh, db = env
    filed = file_tool.file_milestone_review(REPORT, milestone="widgets", sha="abc123", gh=gh)
    assert filed == [100, 101]
    d = db()
    assert [i["milestone"] for i in d["issues"]] == ["widgets", "widgets"] and {i["label"] for i in d["issues"]} == {"filed-by-claude"}
    assert "widgets/store.py:41" in d["issues"][0]["body"] and "test_empty_key" in d["issues"][0]["body"] and "widgets.lookup.indexed" in d["issues"][0]["body"]
    assert [c[0] for c in d["comments"]] == ["42", "43"] and "abc123" in d["comments"][0][1]
    assert d["closed"] == ["43"], "an issue closes only when nothing is left of it"


# ---- the review is queued once, when the milestone's last step lands


class StartSpy:
    def __init__(self):
        self.calls, self.fail = [], False

    def __call__(self, repo_dir, area, **kw):
        self.calls.append((area, kw))
        return (1, "no slot") if self.fail else (0, f"review {area} queued")


def _lane(steps_landed=2, steps=2, lid="widgets", milestone="widgets", kind="worker"):
    return {"id": lid, "milestone": milestone, "kind": kind, "cursor": steps_landed, "steps": [{"step": f"1.{i}"} for i in range(steps)]}


@pytest.fixture
def spy(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    s = StartSpy()
    monkeypatch.setattr(review, "start", s)
    monkeypatch.setattr(review, "written_by_of", lambda root, role: "Claude Fable 5.2 using Claude Code using Fichero Builder")
    return s


def test_the_last_step_landing_queues_one_fable_review_and_a_second_landing_queues_none(spy):
    procs = types.SimpleNamespace(root="/repo")
    queue.milestone_review(procs, _lane(), {"step": "1.1"}, {"head": "abc1234def"})
    queue.milestone_review(procs, _lane(), {"step": "1.1"}, {"head": "abc1234def"})  # a fix step of the same lane landing later
    assert len(spy.calls) == 1
    area, kw = spy.calls[0]
    assert area == "widgets" and kw["role"] == "reviewer-fable" and kw["milestone"] == "widgets" and kw["written_by"].startswith("Claude Fable 5.2")


def test_a_failed_start_leaves_no_mark_and_the_next_landing_queues_the_review_again(spy, tmp_path):
    procs = types.SimpleNamespace(root="/repo")
    spy.fail = True
    queue.milestone_review(procs, _lane(), {"step": "1.1"}, {"head": "abc"})
    assert not (tmp_path / "s" / "milestone-review-widgets").exists()
    spy.fail = False
    queue.milestone_review(procs, _lane(), {"step": "1.1"}, {"head": "abc"})
    assert len(spy.calls) == 2 and (tmp_path / "s" / "milestone-review-widgets").exists()


def test_a_step_that_is_not_the_last_or_not_a_milestone_s_queues_nothing(spy):
    procs = types.SimpleNamespace(root="/repo")
    queue.milestone_review(procs, _lane(steps_landed=1), {"step": "1.0"}, {"head": "a"})
    queue.milestone_review(procs, _lane(lid="review-widgets"), {"step": "review"}, {"head": "a"})
    queue.milestone_review(procs, _lane(milestone=""), {"step": "1.1"}, {"head": "a"})
    queue.milestone_review(procs, _lane(kind="external"), {"step": "1.1"}, {"head": "a"})
    assert spy.calls == []


def test_the_landed_review_files_its_bugs_and_queues_them_as_fix_steps_on_the_milestone_s_lane(spy, tmp_path, monkeypatch):
    (tmp_path / "s" / "milestone-review-widgets").write_text("abc")
    report = tmp_path / "report.md"
    report.write_text(REPORT)
    seen = {}
    monkeypatch.setattr(review, "report_of", lambda root, area: report)
    monkeypatch.setattr(file_tool, "file_milestone_review", lambda text, **kw: seen.update(kw, text=text) or [100, 101])
    monkeypatch.setattr(queue, "lane_from_issues", lambda root, lane, issues, gh="gh": seen.update(lane=lane, issues=issues) or (0, "queued"))
    lane = {"id": "review-widgets", "milestone": "widgets", "kind": "review", "cursor": 1, "steps": [{"step": "review"}]}
    queue.milestone_review_landed(types.SimpleNamespace(root="/repo"), lane, {"step": "review"}, {"head": "abc1234def"})
    assert seen["milestone"] == "widgets" and seen["text"] == REPORT and seen["lane"] == "widgets" and seen["issues"] == [100, 101]
    seen.clear()
    queue.milestone_review_landed(types.SimpleNamespace(root="/repo"), {**lane, "id": "other"}, {"step": "review"}, {"head": "a"})
    assert seen == {}, "only a milestone review's landing files"


def test_a_none_list_item_under_bugs_found_is_no_bug_and_the_updates_are_still_read():
    text = REPORT.replace(REPORT.split("## Bugs found\n")[1].split("\n\n")[0], "- none")
    bugs, updates = file_tool.milestone_findings(text)
    assert bugs == [] and [(u["number"], u["done"]) for u in updates] == [(42, False), (43, True)]


def test_with_chains_the_milestone_review_start_runs_in_a_thread_off_the_loop(spy, monkeypatch):
    import threading
    gate, started = threading.Event(), threading.Event()
    queue.BUILDS.clear()

    def slow(*a, **k):
        started.set()
        gate.wait(5)
        return spy(*a, **k)
    monkeypatch.setattr(review, "start", slow)
    queue.milestone_review(types.SimpleNamespace(root="/repo"), _lane(), {"step": "1.1"}, {"head": "abc"}, chains={})
    t = next(t for t in queue.BUILDS if t.name == "milestone-review-widgets")
    assert t.is_alive()  # the call returned while review.start still waits
    queue.milestone_review(types.SimpleNamespace(root="/repo"), _lane(), {"step": "1.1"}, {"head": "abc"}, chains={})  # a second landing meanwhile queues none
    gate.set()
    t.join(5)
    assert len([x for x in queue.BUILDS if x.name == "milestone-review-widgets"]) == 1
