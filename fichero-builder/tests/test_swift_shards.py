"""local.train.swift-shards (#8600, item 2): a selected Swift run is split into shards that run at once on the build runner entries."""
from __future__ import annotations

import threading
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal, swift_shards

SUITES = [f"FicheroTests/S{i}" for i in range(7)]
G1, G2 = "imac:~/g1", "imac:~/g2"
CFG = check_tool.Config(swift_tests=("xb", "test"), swift_test_target="FicheroTests", swift_shards=2, build_remote=G1, build_remotes=(G1, G2))
OK = {"ok": True, "skipped": False, "results": [{"ok": True, "stdout_tail": "", "stderr_tail": ""}], "stdout_tail": "swift-tests: 1 tests, 0 failed"}
DOWN = {"ok": False, "skipped": False, "not_run": True, "stdout_tail": "NOT RUN: down", "results": []}


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _runner(calls, down=()):
    lock = threading.Lock()

    def one(cfg, names):
        with lock:
            calls.append((cfg.build_remote, tuple(names), cfg.swift_shards))
        return DOWN if cfg.build_remote in down else OK
    return one


def test_shards_cover_every_suite_exactly_once_balanced_by_the_last_seconds():
    seconds = {"S0": 100.0, "S1": 30.0, "S2": 30.0, "S3": 30.0, "S4": 5.0, "S5": 5.0, "S6": 5.0}
    groups = swift_shards.split(SUITES, 2, seconds)
    assert sorted(s for g in groups for s in g) == sorted(SUITES)
    assert sorted(sum(seconds[s.split("/")[1]] for s in g) for g in groups) == [100.0, 105.0]


def test_timings_are_read_from_xctest_and_swift_testing_logs_and_kept(state):
    log = "Test Suite 'AlphaTests' passed at 2026-12-30 10:00:00.\n\t Executed 3 tests, with 0 failures (0 unexpected) in 4.5 (4.6) seconds\nSuite BetaTests passed after 2.25 seconds\n"
    assert swift_shards.suite_seconds(log) == {"AlphaTests": 4.5, "BetaTests": 2.25}
    swift_shards.remember(log)
    assert swift_shards.timings() == {"AlphaTests": 4.5, "BetaTests": 2.25}


def test_a_selected_run_goes_to_every_runner_with_every_suite_once(state):
    calls: list = []
    assert swift_shards.run(CFG, (G1, G2), SUITES, _runner(calls))["ok"]
    assert {h for h, _, _ in calls} == {G1, G2} and {s for _, _, s in calls} == {0}
    assert sorted(s for _, n, _ in calls for s in n) == sorted(SUITES)


def test_a_shard_on_a_down_runner_is_run_on_another(state):
    calls: list = []
    assert swift_shards.run(CFG, (G1, G2), SUITES, _runner(calls, down={G2}))["ok"]
    on_g1 = [s for h, n, _ in calls if h == G1 for s in n]
    assert sorted(set(on_g1)) == sorted(SUITES), "every suite, the down runner's share too, ran on the runner that was up"


def test_every_runner_down_is_not_run_and_a_red_shard_is_red(state):
    out = swift_shards.run(CFG, (G1, G2), SUITES, _runner([], down={G1, G2}))
    assert not out["ok"] and out["not_run"]
    red = {"ok": False, "skipped": False, "stdout_tail": "RED", "results": [], "failing": ["a"], "failures": 1, "seconds": 3}
    out = swift_shards.merge([OK, red, DOWN])
    assert not out["ok"] and not out.get("not_run") and out["failing"] == ["a"]


def test_swift_tests_shards_a_selection_over_its_runners_and_leaves_the_other_runs_alone(state, monkeypatch):
    seen: list = []
    monkeypatch.setattr(check_tool, "swift_canary_unfit", lambda: {})
    monkeypatch.setattr(check_tool, "swift_benched", lambda: {})
    monkeypatch.setattr(check_tool, "_build_hosts", lambda cfg, hour=None: cfg.build_remotes)
    monkeypatch.setattr(swift_shards, "run", lambda cfg, hosts, only, run_one: seen.append((hosts, list(only))) or OK)
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: {"ok": False, "skipped": False, "remote_env_red": True, "results": [{"ok": False, "stdout_tail": "", "stderr_tail": ""}]})
    assert check_tool.swift_tests(state, CFG, SUITES) is OK
    assert seen == [((G1, G2), SUITES)]
    for given, cfg in (((), CFG), (SUITES[:1], CFG), (SUITES, replace(CFG, swift_shards=0)), (SUITES, replace(CFG, build_remotes=(G1,)))):
        check_tool.swift_tests(state, cfg, given)
    assert len(seen) == 1, "a whole run, one suite, no shards set and one runner each run as one"


def _through_swift_tests(monkeypatch, state, unreachable=()):
    """The shards through the real `swift_tests`, with the runner's remote build faked: every command is recorded by runner."""
    seen: list = []
    ran = "Test Suite 'All tests' passed at 2026-12-30 10:00:00.\n\t Executed 2 tests, with 0 failures (0 unexpected) in 0.1 (0.1) seconds\n"
    monkeypatch.setattr(check_tool, "swift_canary_unfit", lambda: {})
    monkeypatch.setattr(check_tool, "swift_benched", lambda: {})
    monkeypatch.setattr(check_tool, "_build_hosts", lambda cfg, hour=None: cfg.build_remotes)
    monkeypatch.setattr(check_tool, "built_for_testing", lambda host, sha: "")
    monkeypatch.setattr(check_tool, "swift_down_ran", lambda *a, **k: None)

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None, **k):
        if cfg.build_remote in unreachable:
            return None
        seen.append((cfg.build_remote, cmd[-1], tuple(a for a in cmd if a.startswith("-only-testing:"))))
        return {"ok": True, "skipped": False, "results": [{"ok": True, "stdout_tail": ran, "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    return seen


def test_each_runner_builds_once_and_every_shard_runs_test_without_building_from_that_build(state, monkeypatch):
    seen = _through_swift_tests(monkeypatch, state)
    out = check_tool.swift_tests(state, CFG, SUITES)
    assert out["ok"], out["stdout_tail"]
    assert sorted(h for h, c, _ in seen if c == "build-for-testing") == [G1, G2], "one build per runner, not one per shard"
    tests = [(h, o) for h, c, o in seen if c == "test-without-building"]
    assert sorted(h for h, _ in tests) == [G1, G2]
    assert sorted(o for _, ons in tests for o in ons) == sorted(f"-only-testing:{s}" for s in SUITES)


def test_a_shard_sent_to_a_runner_that_cannot_be_reached_runs_on_the_other_runner_and_is_no_red(state, monkeypatch):
    seen = _through_swift_tests(monkeypatch, state, unreachable={G2})
    out = check_tool.swift_tests(state, CFG, SUITES)
    assert out["ok"] and not out.get("not_run"), out["stdout_tail"]
    assert {h for h, _, _ in seen} == {G1}
    ran = sorted(o for h, c, ons in seen if c == "test-without-building" for o in ons)
    assert sorted(set(ran)) == sorted(f"-only-testing:{s}" for s in SUITES)
