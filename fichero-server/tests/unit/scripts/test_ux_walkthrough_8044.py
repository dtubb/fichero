"""The UX walkthrough's step runner and index writer (#8044, part 2)."""

import importlib.util
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[4] / "scripts"
sys.path.insert(0, str(SCRIPTS))
_spec = importlib.util.spec_from_file_location("ux_walkthrough", SCRIPTS / "ux_walkthrough.py")
uw = importlib.util.module_from_spec(_spec)
sys.modules["ux_walkthrough"] = uw
_spec.loader.exec_module(uw)

J = uw.Journey("j", (uw.Step("first", "tell", "a", "see A", 0), uw.Step("second step", "tell", "b", "see B | pipe", 0)))


def _runner(tmp_path, act=lambda s: (True, ""), shot_ok=True, reports=None):
    (tmp_path / "engine.log").write_text("\n".join(f"line{i}" for i in range(100)))
    reports = reports or tmp_path / "reports"
    reports.mkdir(exist_ok=True)

    def shot(path):
        if not shot_ok:
            return False, "no window"
        path.write_bytes(b"png")
        return True, ""

    return uw.Runner(tmp_path / "out", act, shot, tmp_path / "engine.log", reports, sleep=lambda s: None)


def test_every_step_gets_a_screenshot_log_tail_and_an_index_row(tmp_path):
    results = _runner(tmp_path).run((J,))
    assert [r.screenshot for r in results] == ["screenshots/j-01-first.png", "screenshots/j-02-second-step.png"]
    assert all((tmp_path / "out" / r.screenshot).is_file() for r in results)
    assert results[0].log_tail.splitlines()[-1] == "line99"
    assert len(results[0].log_tail.splitlines()) == uw.LOG_TAIL_LINES
    index = (tmp_path / "out" / "index.md").read_text()
    assert "| j | second step | ran | screenshots/j-02-second-step.png | see B / pipe |" in index


def test_a_failing_step_and_a_missing_screenshot_are_marked_not_skipped(tmp_path):
    results = _runner(tmp_path, act=lambda s: (s.name != "first", "verb refused"), shot_ok=False).run((J,))
    assert [r.ok for r in results] == [False, False]
    assert "verb refused" in results[0].detail and "screenshot failed: no window" in results[0].detail
    assert "ERROR:" in (tmp_path / "out" / "index.md").read_text()


def test_only_crash_reports_new_since_the_run_started_are_listed_once(tmp_path):
    reports = tmp_path / "reports"
    reports.mkdir()
    (reports / "Fichero-old.ips").write_text("x")
    runner = _runner(tmp_path, reports=reports)

    def act(step):
        if step.name == "first":
            (reports / "Fichero-new.ips").write_text("x")
            (reports / "Other.ips").write_text("x")
        return True, ""

    runner.act = act
    results = runner.run((J,))
    assert results[0].new_crashes == ["Fichero-new.ips"] and results[1].new_crashes == []
    assert "CRASH: Fichero-new.ips" in (tmp_path / "out" / "index.md").read_text()


def test_journeys_cover_the_brief_and_every_placeholder_is_known():
    names = {j.name for j in uw.JOURNEYS}
    assert {"open-library", "open-a-pdf", "open-several", "scroll-thumbnails", "run-workflow", "open-settings",
            "quit-relaunch"} <= names
    keys = {"library": "L", "letter": "a", "photo": "b", "workflow": "w"}
    for j in uw.JOURNEYS:
        for s in j.steps:
            if s.action == "tell":
                s.arg.format(**keys)
