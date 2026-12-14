"""A red daily build keeps its whole log and names the first real failure, never a bare last line (manager 2026-12-08 10:40)."""
from pathlib import Path

from fichero_builder import __main__ as cli, check_tool

XCODE = """Test Suite 'All tests' started
/src/a/T.swift:26:9: error: cannot find 'X' in scope
Test Case '-[FooTests testBar]' failed (0.2 seconds).
Failing tests:
\tFooTests.testBar()
\tFooTests.testBaz()

** TEST FAILED **

ltrainingprocessor[123:456] Training 'Run a workflow in ${+applicationName}' for en
2026-12-08 10:33 simulator: CoreSimulator noise
"""
PYTEST = """collected 3 items
FAILED tests/test_a.py::test_one - assert 1 == 2
FAILED tests/test_a.py::test_two
================= 2 failed, 1 passed in 0.4s =================
models = tmp_path / "models"
"""


def test_an_xcodebuild_red_names_its_errors_and_failing_tests_not_the_simulator_noise_after_them():
    why = check_tool.daily_red_why(XCODE)
    assert "T.swift:26:9: error: cannot find 'X' in scope" in why
    assert "FooTests.testBar()" in why and "FooTests.testBaz()" in why
    assert "ltrainingprocessor" not in why and "CoreSimulator" not in why


def test_a_pytest_red_names_the_failed_cases_and_the_summary_line_not_the_last_line():
    why = check_tool.daily_red_why(PYTEST)
    assert "FAILED tests/test_a.py::test_one" in why and "FAILED tests/test_a.py::test_two" in why
    assert "2 failed, 1 passed" in why and 'tmp_path / "models"' not in why


def test_a_log_with_no_failure_line_says_so_and_never_quotes_a_last_line():
    assert "no failure line" in check_tool.daily_red_why("starting\nsimulator noise\n")


def _run(tmp_path, monkeypatch, capsys, build, tests=None):
    cfg = check_tool.Config(daily_tests=("t.py",) if tests else ())
    monkeypatch.setattr(check_tool, "load", lambda root: cfg)
    monkeypatch.setattr(check_tool, "daily_builds", lambda root, c: [("ios-sim", build)] if build else [])
    if tests:
        monkeypatch.setattr(check_tool, "green_runs", lambda *a: tests)
    rc = cli.main(["daily-builds", "--root", str(tmp_path), "--state", str(tmp_path / "s")])
    return rc, capsys.readouterr().out


def test_a_red_build_line_names_the_log_and_the_failing_tests(tmp_path, monkeypatch, capsys):
    log = tmp_path / "build-logs" / "daily-ios-sim-1-air.log"
    log.parent.mkdir()
    log.write_text(XCODE)
    rc, out = _run(tmp_path, monkeypatch, capsys, {"ok": False, "results": [{"ok": False, "log": str(log), "stdout_tail": "ltrainingprocessor tail"}]})
    assert rc == 1 and "ios-sim: RED" in out and "FooTests.testBar()" in out and f"(log {log})" in out and "ltrainingprocessor" not in out


def test_a_red_scan_test_run_writes_its_log_and_names_the_failed_cases(tmp_path, monkeypatch, capsys):
    rc, out = _run(tmp_path, monkeypatch, capsys, None, {"ok": False, "stdout_tail": PYTEST, "stderr_tail": ""})
    line = next(ln for ln in out.splitlines() if ln.startswith("scan-tests:"))
    assert rc == 1 and "FAILED tests/test_a.py::test_one" in line and "2 failed, 1 passed" in line
    path = Path(line.rsplit("(log ", 1)[1].rstrip(")"))
    assert path.name.startswith("daily-scan-tests-") and path.parent == tmp_path / "s" / "build-logs" and "test_two" in path.read_text()


def test_a_red_with_no_log_kept_is_a_builder_bug_not_a_red(tmp_path, monkeypatch, capsys):
    rc, out = _run(tmp_path, monkeypatch, capsys, {"ok": False, "results": [{"ok": False, "stdout_tail": "x"}]})
    assert "ios-sim: BUILDER BUG no log kept" in out and "RED" not in out and rc == 2
