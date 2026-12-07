"""local.review.milestone-review (#7311): a milestone's last landed step queues one Fable review of the milestone; its report's bugs become
issues on the milestone (label filed-by-claude, evidence, behaviour id) and its open issues get a comment. `gh` is a stub."""
from __future__ import annotations

import json
import shlex
import sys

import pytest

from fichero_builder import file_tool, journal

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
