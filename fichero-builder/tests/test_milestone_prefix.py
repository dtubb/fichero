"""#8649: milestone titles may carry their build order ("13 source-model"). Every title comparison goes through
target_milestones.milestone_name, so the plain and the numbered form match, before, during and after the rename."""
from __future__ import annotations

import json
import stat

import pytest

from fichero_builder import file_tool, issue_reconcile, review, steps, target_milestones as tm, triage, work_tree, roadmap


def test_name_strips_one_leading_number_and_rank_reads_title_then_description():
    assert tm.milestone_name("13 source-model") == "source-model"
    assert tm.milestone_name("source-model") == "source-model"
    assert tm.milestone_name("01  Builder") == "Builder"
    assert tm.milestone_name("2026 plan") == "2026 plan"  # four digits are a name, not a rank
    assert tm.milestone_name("Bugs - 12 x") == "Bugs - 12 x"
    assert tm.milestone_rank("13 source-model", "Build order: 2 of 9") == 13
    assert tm.milestone_rank("source-model", "Build order: 2 of 9") == 2
    assert tm.milestone_rank("source-model", "") is None
    assert tm.same("12 x", "02 x") and tm.same("x", "02 x") and not tm.same("x", "y")


def test_find_prefers_the_exact_title_and_renumbering_still_matches():
    assert tm.find("source-model", ["13 source-model"]) == "13 source-model"
    assert tm.find("12 x", ["02 x"]) == "02 x"
    assert tm.find("x", ["x", "02 x"]) == "x"
    assert tm.find("z", ["02 x"]) is None


def test_position_cursor_and_parse_accept_both_forms(tmp_path):
    d = tmp_path / "docs/contributor_manual/specs"
    d.mkdir(parents=True)
    (d / "milestones.txt").write_text("# cursor: Builder\n01 Builder\n13 source-model\n")
    assert tm.position("source-model", tmp_path) == (2, 2)
    assert tm.position("13 source-model", tmp_path) == (2, 2)
    assert tm.position("nope", tmp_path) is None
    assert tm.cursor(tmp_path) == "Builder"


def test_check_order_matches_numbered_titles_by_name_and_refuses_a_name_twice():
    work_tree.check_order(["source-model"], ["13 source-model"])
    work_tree.check_order(["13 source-model"], ["source-model"])
    with pytest.raises(ValueError, match="twice"):
        work_tree.check_order(["source-model", "02 source-model"], ["source-model"])
    with pytest.raises(ValueError, match="no GitHub milestone"):
        work_tree.check_order(["other"], ["13 source-model"])


def test_add_order_line_leaves_a_name_that_is_there_numbered():
    text = "01 Builder\n13 source-model\n"
    assert review.add_order_line(text, "source-model") == text
    assert review.add_order_line(text, "new", after="source-model") == text + "new\n"


def test_triage_matches_parked_patterns_and_specs_by_name(tmp_path):
    assert triage.matches("05 Bugs - ui", {"Bugs - *"})
    assert triage.matches("Bugs - ui", {"Bugs - *"})


def test_roadmap_breaks_finds_a_numbered_github_milestone_by_name():
    d = {"phases": [{"id": "source-model", "milestones": ["source-model"], "exit": "x"}]}
    br = roadmap.breaks(d, ["source-model"], [], {"13 source-model"})
    assert br["not-on-github"] == [] and br["other"] == []
    assert roadmap.breaks(d, ["source-model"], [], {"other"})["not-on-github"] == [("source-model", "source-model")]


@pytest.fixture
def filed(monkeypatch):
    calls = []
    rows = [{"title": "13 source-model", "number": 5}]

    def fake(gh, *a, **k):
        calls.append(a)
        if a[0] == "api" and "-X" not in a:
            return json.dumps(rows)
        if a[:2] == ("issue", "list"):
            return json.dumps([{"number": 7, "title": "T"}])
        if a[:2] == ("issue", "create"):
            return "https://github.com/x/y/issues/9"
        return ""
    monkeypatch.setattr(steps, "_gh", fake)
    monkeypatch.setattr(steps, "ensure_labels", lambda *a, **k: [])
    monkeypatch.setattr(file_tool.journal, "append", lambda *a, **k: None)
    monkeypatch.setattr(tm, "names", lambda root=None: ["13 source-model"])
    return calls


def test_file_tool_files_into_the_numbered_milestone_by_its_plain_name_and_creates_none(filed):
    n = file_tool.run(milestone="source-model", title="T", body="b", labels=[])
    assert n == 7
    assert not any("-X" in c and "POST" in c for c in filed)  # no milestone created
    assert any(c[:2] == ("issue", "list") and "13 source-model" in c for c in filed)  # the GitHub title is what gh is given


FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
open(os.environ["FAKE_GH_DIR"] + "/calls", "a").write(" ".join(sys.argv[1:]) + "\\n")
a = sys.argv[1:]
if a[0] == "api" and a[1].endswith("milestones?state=all"):
    print(json.dumps({"title": "13 source-model", "number": 3, "state": "open", "open_issues": 1, "closed_issues": 0}))
"""


def test_reconcile_given_a_numbered_milestone_creates_none_for_the_spec_stem(tmp_path, monkeypatch):
    gh = tmp_path / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("FAKE_GH_DIR", str(tmp_path))
    monkeypatch.setattr(issue_reconcile, "GH", str(gh))
    monkeypatch.setattr(issue_reconcile, "link_audit", lambda ref: {
        "4-spec-milestone": [{"spec": "docs/source-model.md", "problem": "no milestone header"}],
        "1-no-spec-link": [], "2-nonok-no-open-issue": [], "3-milestone-mismatch": []})
    monkeypatch.setattr(issue_reconcile, "load_specs", lambda ref: [])
    monkeypatch.setattr(issue_reconcile, "issue_data", lambda: {})
    counts = issue_reconcile.link_apply_ruled("ref", str(tmp_path / "log.json"), dry=False)
    assert counts["milestone-created"] == 0 and counts["errors"] == 0
    assert "-ftitle=" not in (tmp_path / "calls").read_text() and "title=source-model" not in (tmp_path / "calls").read_text()


def test_reconcile_still_creates_a_milestone_when_no_form_exists(tmp_path, monkeypatch):
    gh = tmp_path / "gh"
    gh.write_text(FAKE_GH.replace("13 source-model", "13 other"))
    gh.chmod(gh.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("FAKE_GH_DIR", str(tmp_path))
    monkeypatch.setattr(issue_reconcile, "GH", str(gh))
    monkeypatch.setattr(issue_reconcile, "link_audit", lambda ref: {
        "4-spec-milestone": [{"spec": "docs/source-model.md", "problem": "no milestone header"}],
        "1-no-spec-link": [], "2-nonok-no-open-issue": [], "3-milestone-mismatch": []})
    monkeypatch.setattr(issue_reconcile, "load_specs", lambda ref: [])
    monkeypatch.setattr(issue_reconcile, "issue_data", lambda: {})
    counts = issue_reconcile.link_apply_ruled("ref", str(tmp_path / "log.json"), dry=False)
    assert counts["milestone-created"] == 1
