"""local.app-tester: the daily app-tester's plan, its defect issues and its report (pure parts; the GUI run is the fichero-ux session's)."""
from datetime import date

import pytest

from fichero_builder import app_tester


def _c(sha, subject, issues="", files=("a.py",)):
    return {"sha": sha, "subject": subject, "message": subject + "\n\n" + issues, "files": list(files)}


def test_visible_changes_keep_commits_citing_a_visible_issue_or_touching_swift():
    commits = [_c("a1", "fix(ui): x (#5)", "Fixes #5"), _c("b2", "fix(engine): y (#6)", "Part of #6"),
               _c("c3", "feat(app): z", "", ("F.swift",)), _c("d4", "chore: nothing")]
    got = app_tester.visible_changes(commits, {5})
    assert [(c["sha"], c["issues"]) for c in got] == [("a1", [5]), ("c3", [])]


def test_journey_slice_rotates_daily_and_covers_every_journey_in_a_cycle():
    seen = []
    for d in range(1, 4):
        seen += app_tester.journey_slice(date(2026, 12, d))
    assert sorted(seen) == sorted(app_tester.JOURNEYS) and len(seen) == len(set(seen))
    assert app_tester.journey_slice(date(2026, 12, 1)) != app_tester.journey_slice(date(2026, 12, 2))


def test_defect_issue_needs_every_field_and_names_them():
    d = {"title": "Search box ignores Return", "steps": ["open search", "type fox", "press Return"], "expected": "results", "seen": "nothing",
         "screenshot": "shots/3.png", "spec": "reading.search.enter"}
    body = app_tester.defect_issue(d)["body"]
    for part in ("open search", "results", "nothing", "shots/3.png", "reading.search.enter"):
        assert part in body
    with pytest.raises(ValueError, match="screenshot"):
        app_tester.defect_issue({k: v for k, v in d.items() if k != "screenshot"})


def test_duplicate_of_finds_an_open_issue_with_the_same_title():
    open_ = [{"number": 7, "title": "Search box ignores  return!"}, {"number": 8, "title": "Other"}]
    assert app_tester.duplicate_of("search box ignores return", open_) == 7
    assert app_tester.duplicate_of("something else", open_) is None


def test_report_lists_tried_passed_failed():
    r = app_tester.report([("import", True, ""), ("search", False, "#9 filed")])
    assert "tried 2" in r and "passed 1" in r and "failed 1" in r and "search: FAILED #9 filed" in r and "import: ok" in r
