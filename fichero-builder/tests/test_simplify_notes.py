"""A reviewer's `Simplify - <area>` note becomes a filed issue (file_tool.file_simplify), deduped by title, a gh failure an alert."""
from __future__ import annotations

import json
import shlex
import sys

import pytest

from fichero_builder import file_tool, journal

FAKE_GH = """import json, sys
from pathlib import Path
state = Path({state!r})
db = json.loads(state.read_text()) if state.exists() else {{"issues": [], "labels": [], "comments": []}}
argv = sys.argv[1:]
def opt(name):
    return argv[argv.index(name) + 1] if name in argv else None
if argv[:2] == ["issue", "create"] and db.get("fail"):
    sys.stderr.write("boom"); sys.exit(1)
if argv[:2] == ["issue", "list"]:
    print(json.dumps([i for i in db["issues"] if opt("--milestone") in (None, i["milestone"])]))
elif argv[:2] == ["issue", "create"]:
    db["issues"].append({{"number": 7 + len(db["issues"]), "title": opt("--title"), "body": opt("--body"), "milestone": opt("--milestone"), "label": opt("--label")}})
    print("https://github.com/o/r/issues/%d" % (6 + len(db["issues"])))
elif argv[:2] == ["issue", "comment"]:
    db["comments"].append([argv[2], opt("--body")])
elif argv[:2] == ["label", "list"]:
    print(json.dumps([{{"name": x}} for x in db["labels"]]))
elif argv[:2] == ["label", "create"]:
    db["labels"].append(argv[2])
state.write_text(json.dumps(db))
"""

TEXT = """The diff is fine.

Simplify - parser: `a.py:12` wraps `b()` and only forwards.
Inline it.

Simplify - cache: c.py:3 has one user.
We could simplify this by hand, but it is small.
READY"""


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    state = tmp_path / "gh.json"
    py = tmp_path / "gh.py"
    py.write_text(FAKE_GH.format(state=str(state)))
    gh = tmp_path / "gh"
    gh.write_text(f"#!/bin/sh\nexec {shlex.quote(sys.executable)} {shlex.quote(str(py))} \"$@\"\n")
    gh.chmod(0o755)
    return str(gh), lambda: json.loads(state.read_text()), state


def test_parse_zero_one_and_several_notes():
    assert file_tool.simplify_notes("READY") == []
    assert file_tool.simplify_notes("we should simplify this loop\nREADY") == []  # a line that only mentions the word
    assert file_tool.simplify_notes("Simplify - x: one.\nREADY") == [("x", "one.")]
    got = file_tool.simplify_notes(TEXT)
    assert [a for a, _ in got] == ["parser", "cache"]
    assert got[0][1] == "`a.py:12` wraps `b()` and only forwards.\nInline it."


def test_files_one_issue_per_note_and_a_repeat_comments(env):
    gh, db, _ = env
    assert file_tool.file_simplify(TEXT, milestone="M", step="1.2", sha="abc123", gh=gh) == [7, 8]
    d = db()
    assert [i["title"] for i in d["issues"]] == ["Simplify - parser", "Simplify - cache"]
    assert d["issues"][0]["milestone"] == "M" and d["issues"][0]["label"] == "filed-by-claude"
    assert "a.py:12" in d["issues"][0]["body"] and "1.2" in d["issues"][0]["body"] and "abc123" in d["issues"][0]["body"]
    assert file_tool.file_simplify(TEXT, milestone="M", step="1.3", sha="def456", gh=gh) == [7, 8]
    d = db()
    assert len(d["issues"]) == 2 and len(d["comments"]) == 2 and "def456" in d["comments"][0][1]


def test_an_area_repeated_in_one_text_is_one_issue_and_one_comment(env):
    gh, db, _ = env
    assert file_tool.file_simplify("Simplify - parser: first.\nSimplify - parser: second.\nREADY", milestone="M", step="1.2", sha="abc", gh=gh) == [7, 7]
    d = db()
    assert len(d["issues"]) == 1 and len(d["comments"]) == 1


def test_no_milestone_files_without_one_and_logs_a_row(env):
    gh, db, _ = env
    assert file_tool.file_simplify("Simplify - x: y.", milestone="", step="1.2", sha="abc", gh=gh) == [7]
    assert db()["issues"][0]["milestone"] is None
    assert any(r.get("what") == "simplify-no-milestone" for r in journal.read())


def test_a_gh_failure_is_an_alert_not_an_exception(env):
    gh, db, state = env
    state.write_text(json.dumps({"issues": [], "labels": [], "comments": [], "fail": True}))
    seen = []
    assert file_tool.file_simplify(TEXT, milestone="M", step="1.2", sha="abc", gh=gh, alert=seen.append) == []
    assert len(seen) == 1 and "boom" in seen[0]


def test_a_step_landed_through_a_train_files_its_simplify_note(tmp_path, monkeypatch):
    """[train] enabled: the review text saved when the step entered the train reaches the landing that files the note."""
    from fichero_builder import queue
    from test_queue_verb import Fake
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "b1").write_text("brief 1")
    queue.add("l1", "/w/l1", "1", str(tmp_path / "b1"), [1])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head="h1abcdefghi", train_cleared="train-1", review=TEXT)
    queue.save(lanes)
    seen = []
    monkeypatch.setattr(file_tool, "file_simplify", lambda text, **kw: seen.append((text, kw["sha"])) or [])
    queue.tick_lane(queue.load()[0], Fake().procs, {}, workers_n=8, push=False, out=lambda s: None)
    assert seen and "Simplify - parser" in seen[0][0] and seen[0][1] == "h1abcdefg"
