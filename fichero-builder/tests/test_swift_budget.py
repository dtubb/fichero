"""#8596: the Swift tests run with per-test timeouts, the swift-tests rung has its own budget naming the test it was in, and a test that
times out on the candidate and on the base is a known red."""
from __future__ import annotations

import time
import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from fichero_builder import check_tool, journal, train

ROOT = Path(__file__).resolve().parents[2]
FLAGS = ["-test-timeouts-enabled", "YES", "-default-test-execution-time-allowance", "120", "-maximum-test-execution-time-allowance", "300"]
LOG = "Test Case '-[Suite fine]' started.\nTest Case '-[Suite fine]' passed (0.1 seconds).\nTest Case '-[Suite sleepy]' started.\n"
BUILT = {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": "", "stderr_tail": ""}]}
CFG = check_tool.Config(swift_tests=("xb", "test"), swift_tests_budget_s=2, build_remote="imac:~/g", build_remotes=("imac:~/g",), swift_test_target="FicheroTests")


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _slow_runner(state, monkeypatch, seen):
    """A runner whose test run is a real process that prints a started test and sleeps, killed by run_command at the `timeout_s` it is given."""
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        if cmd[-1] == "build-for-testing":
            return BUILT
        seen.append((cmd, timeout_s))
        r = check_tool.run_command("test", ["sh", "-c", f"printf %b {LOG!r}; sleep 30"], state, timeout_s, as_jail=False, log=state / "run.log")
        return {"ok": r["ok"], "skipped": False, "remote": cfg.build_remote, "results": [r]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)


def test_the_swift_tests_argv_carries_the_per_test_timeout_flags():
    argv = tomllib.loads((ROOT / "harness.toml").read_text())["check"]["swift_tests"]
    i = argv.index("-test-timeouts-enabled")
    assert argv[i:i + 6] == FLAGS


def test_the_xctestrun_run_keeps_the_timeout_flags(state, monkeypatch):
    seen = []
    cfg = replace(CFG, swift_tests=("xb", "-project", "p", *FLAGS), swift_tests_budget_s=60)
    monkeypatch.setattr(check_tool, "built_for_testing", lambda host, s: "/g/x.xctestrun")
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, c, cmd=(), name="build", reuse=True, timeout_s=None, **k: seen.append(cmd) or {"ok": True, "skipped": False, "results": [{"ok": True, "stdout_tail": "", "stderr_tail": ""}]})
    check_tool.swift_tests(state, cfg)
    assert seen and "-xctestrun" in seen[-1] and all(f in seen[-1] for f in FLAGS)


def test_a_run_past_the_rung_budget_is_red_over_budget_naming_the_test_inside_the_budget(state, monkeypatch):
    seen = []
    _slow_runner(state, monkeypatch, seen)
    t0 = time.time()
    out = check_tool.swift_tests(state, CFG, timeout_s=3600)
    assert time.time() - t0 < 20, "killed at the rung budget, not the train's time"
    assert seen[0][1] == 2
    assert not out["ok"] and not out.get("not_run") and "swift-tests over budget" in out["stdout_tail"]
    assert out["failing"] == ["-[Suite sleepy]"] and "-[Suite sleepy]" in out["stdout_tail"]
    assert any(r.get("rung") == "swift-tests" and r.get("over_budget") and r.get("hung") == "-[Suite sleepy]" for r in journal.read())


def test_the_trains_own_limit_is_not_called_the_rung_budget(state, monkeypatch):
    log = state / "run.log"
    log.write_text(LOG)
    killed = {"ok": False, "timed_out": True, "log": str(log), "stdout_tail": "", "stderr_tail": ""}
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, c, cmd=(), *a, **k: BUILT if cmd[-1] == "build-for-testing" else {"ok": False, "skipped": False, "results": [killed]})
    out = check_tool.swift_tests(state, replace(CFG, swift_tests_budget_s=3600), timeout_s=100)
    assert "over budget" not in out["stdout_tail"]


def test_a_test_over_budget_on_the_candidate_and_on_the_base_is_a_known_red_not_a_train_loss(state):
    red = {"ok": False, "failing": ["FicheroTests/Suite/sleepy"], "failures": 1, "seconds": 5}
    ran = []
    base = lambda suites: ran.append(suites) or {"ok": False, "failing": ["FicheroTests/Suite/sleepy"]}  # noqa: E731
    ok, said, facts = train.swift_judge(red, "swift-tests over budget", "b1", "FicheroTests", base)
    assert ok is True and "known reds" in said and ran == [["FicheroTests/Suite"]]
