"""local.nightly.ui-runs (#9257): the nightly runs the UX gate (XCUITests + ux_smoke); each new red test files one issue with its
failure and screenshot folder, and a test red again the next night updates that issue. Fake runners and a fake gh; nothing builds."""
from __future__ import annotations

import json

from fichero_builder import journal, nightly, ui_nightly
from test_nightly import CFG, Night, state  # noqa: F401

RED = """-- leg ui-general --
/x/LibraryUITests.swift:41: error: -[FicheroUITests.LibraryUITests testOpenPDF] : XCTAssertTrue failed - no reader
Test Case '-[FicheroUITests.LibraryUITests testOpenPDF]' failed (12.3 seconds).
Test Case '-[FicheroUITests.LibraryUITests testScroll]' passed (3.0 seconds).
Failing tests:
	LibraryUITests.testOpenPDF()
UX GATE: scripts/ux_smoke.py failed (see ux_smoke.log)
UX GATE RESULTS: ux-gate-results/20261230-0300
RED
"""


class Gh:
    def __init__(self, open_issues=()):
        self.calls, self.open = [], list(open_issues)

    def __call__(self, *args):
        self.calls.append(args)
        if args[:2] == ("issue", "list"):
            return json.dumps(self.open)
        if args[:2] == ("issue", "create"):
            return "https://github.com/o/r/issues/77\n"
        return ""


def test_the_red_output_names_each_failed_test_its_failure_and_the_results_dir():
    reds, results = ui_nightly.parse(RED)
    assert [r["test"] for r in reds] == ["LibraryUITests.testOpenPDF", "ux_smoke"]
    assert "XCTAssertTrue failed - no reader" in reds[0]["failure"]
    assert results == "ux-gate-results/20261230-0300"


def test_a_new_red_files_one_issue_with_test_failure_and_screenshots_and_a_repeat_updates_it():
    gh = Gh()
    reds, results = ui_nightly.parse(RED)
    assert ui_nightly.file_reds(reds, "2026-12-30", "a" * 40, results, gh) == [77, 77]
    creates = [c for c in gh.calls if c[:2] == ("issue", "create")]
    assert len(creates) == 2 and "LibraryUITests.testOpenPDF" in creates[0][creates[0].index("--title") + 1]
    body = creates[0][creates[0].index("--body") + 1]
    assert body.startswith("ui-red:LibraryUITests.testOpenPDF\n") and "no reader" in body and f"{results}/screenshots" in body
    gh2 = Gh([{"number": 5, "body": "ui-red:LibraryUITests.testOpenPDF\n\nold", "state": "OPEN"}])
    assert ui_nightly.file_reds(reds[:1], "2026-12-31", "b" * 40, results, gh2) == [5]
    assert not [c for c in gh2.calls if c[:2] == ("issue", "create")]
    comment = [c for c in gh2.calls if c[:2] == ("issue", "comment")][0]
    assert comment[2] == "5" and "2026-12-31" in comment[comment.index("--body") + 1]


def test_the_ui_part_is_a_row_never_a_red_night_and_files_the_reds(state, monkeypatch):  # noqa: F811
    filed = []
    monkeypatch.setattr(ui_nightly, "file_reds", lambda *a: filed.append(a[0]) or [1])
    n = Night()
    n.runners.ui = lambda sha: (1, RED)
    assert nightly.run_night(CFG, n.runners, "a" * 40, "2026-12-30", n.alerts.append) and not n.alerts
    assert [r["state"] for r in journal.read() if r["state"].startswith("ui-")] == ["ui-red"]
    assert [r["test"] for r in filed[0]] == ["LibraryUITests.testOpenPDF", "ux_smoke"]
    n2 = Night()
    n2.runners.ui = lambda sha: (0, "GREEN\n")
    nightly.run_night(CFG, n2.runners, "a" * 40, "2026-12-31", n2.alerts.append)
    assert journal.read()[-1]["state"] != "ui-red" and "ui-green" in [r["state"] for r in journal.read()]


def test_a_red_gate_with_no_parsable_test_still_files_one_issue_for_the_gate():
    reds, _ = ui_nightly.parse("UX GATE: engine bundle build failed\nRED\n")
    assert [r["test"] for r in reds] == ["ux-gate"] and "engine bundle build failed" in reds[0]["failure"]


def test_a_key_that_is_a_prefix_of_another_tests_key_files_its_own_issue():
    gh = Gh([{"number": 5, "body": "ui-red:LibraryUITests.testOpenPDF\n\nold", "state": "OPEN"}])
    reds = [{"test": "LibraryUITests.testOpen", "failure": "x"}]
    assert ui_nightly.file_reds(reds, "2026-12-31", "c" * 40, "", gh) == [77]
    assert [c for c in gh.calls if c[:2] == ("issue", "create")] and not [c for c in gh.calls if c[:2] == ("issue", "comment")]


def test_a_red_is_filed_in_the_milestone_of_the_spec_that_names_its_test_class_else_the_default(tmp_path):
    spec = tmp_path / ui_nightly.triage.SPECS / "ui"
    spec.mkdir(parents=True)
    (spec / "library.md").write_text("> Milestone: Library\n\n- a bullet. *Test:* `LibraryUITests.testOpenPDF`\n")
    (spec / "other.md").write_text("> Milestone: Other\n\n- ux_smoke and ux-gate are mentioned in prose here\n")
    gh = Gh()
    reds = [{"test": "LibraryUITests.testOpenPDF", "failure": "x"}, {"test": "ux_smoke", "failure": "y"}]
    ui_nightly.file_reds(reds, "2026-12-31", "a" * 40, "", gh, root=tmp_path)
    creates = [c for c in gh.calls if c[:2] == ("issue", "create")]
    assert [c[c.index("--milestone") + 1] for c in creates] == ["Library", ui_nightly.MILESTONE]
