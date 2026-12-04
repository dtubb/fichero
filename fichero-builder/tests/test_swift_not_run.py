"""dev-workflows.check.swift-tests-command, local.flow.one-router, dev-workflows.check.ui-rung (2026-12-03): six Swift runs on the Pro
ran 0 tests as fichero-worker ("Could not launch FicheroTests ... Launchd job spawn failed"), each read RED and sent a step back.
A run that ran no case is NOT RUN, never red; "local" is never chosen while a runner is named; the probe counts a fast-switched
background session of the ssh user as usable."""
from __future__ import annotations

import subprocess
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal, train

CFG = check_tool.Config(swift_tests=("xb", "test"), build_remote="imac:~/g", build_remotes=("imac:~/g", "m4:~/g", "local"),
                        remote="imac:~/g", remotes=("imac:~/g", "m4:~/g"), local_fallback=True)
BUILT = {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": "** TEST BUILD SUCCEEDED **", "stderr_tail": ""}]}
COULD_NOT = ("2026-12-03 17:23:01 xcodebuild[1]: Could not launch FicheroTests: Launchd job spawn failed. Permission denied\n"
             "Testing failed:\n\tTest runner exited before starting test execution.\n** TEST EXECUTE FAILED **\n")


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _row(name, **kw):
    return {"runner": name, "reachable": True, "cores": 10, "load": 1.0, "free_ram_gb": 10.0, "free_gb": 50.0, "swap_mb": 0.0, **kw}


def _fake(monkeypatch, tail: str, ok: bool, runs: list):
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        runs.append((cfg.build_remote, cmd[-1]))
        if cmd[-1] == "build-for-testing":
            return BUILT
        return {"ok": ok, "skipped": False, "results": [{"name": "test", "ok": ok, "exit_code": 0 if ok else 65, "stdout_tail": tail, "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "_swift_here", lambda *a: pytest.fail("never on this Mac"))


def test_every_runner_row_gui_false_with_local_listed_routes_to_no_host_and_the_swift_tests_are_not_run_here(state, monkeypatch):
    for n in ("imac:~/g", "m4:~/g"):
        journal.append("runner", **_row(n, gui=False, gui_why="the screen is locked"))
    journal.append("runner", **_row("localhost:~/g", gui=False, gui_why="ssh user fichero-worker has no GUI session"))
    r = check_tool.routed(CFG, CFG.swift_tests, "swift-tests", gui=True)
    assert r.build_remote == "" and check_tool._build_hosts(r) == (), "no runner fits and \"local\" is never the fallback"
    runs = []
    _fake(monkeypatch, "", True, runs)
    out = check_tool.swift_tests(state, r)
    assert out["not_run"] and not out["ok"] and "no build runner fits" in out["stdout_tail"] and runs == []
    assert any(x.get("event") == "alert" and x.get("step") == "rung-swift-tests" for x in journal.read())


def test_local_is_kept_only_by_this_macs_own_row_with_no_runner_named(state):
    journal.append("runner", **_row("localhost:~/g", gui=True))
    alone = replace(CFG, build_remote="local", build_remotes=("local",))
    assert check_tool._build_hosts(check_tool.routed(alone, CFG.swift_tests, "swift-tests", gui=True)) == ("local",)
    assert check_tool._build_hosts(check_tool.routed(replace(alone, local_fallback=False), CFG.swift_tests, "swift-tests", gui=True)) == ()
    journal.append("runner", **_row("imac:~/g", gui=True))
    assert check_tool._build_hosts(check_tool.routed(CFG, CFG.swift_tests, "swift-tests", gui=True)) == ("imac:~/g",), \
        "a runner is named: never local; m4 has no runner row, so it is not kept"


def test_a_host_that_could_not_launch_and_ran_no_case_is_not_run_never_red(state, monkeypatch):
    runs = []
    _fake(monkeypatch, COULD_NOT, False, runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert out["not_run"] and not out["ok"] and not out.get("failing") and "could not run the tests" in out["stdout_tail"]
    assert "Could not launch" in out["stdout_tail"]


@pytest.mark.parametrize("tail", ["** TEST SUCCEEDED **\n", "Executed 0 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **"])
def test_a_green_run_with_no_test_executed_is_not_run_naming_the_selection(state, monkeypatch, tail):
    runs = []
    _fake(monkeypatch, tail, True, runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",), swift_test_target="FicheroTests"), only=["FicheroTests/NoSuch"])
    assert out["not_run"] and not out["ok"] and "FicheroTests/NoSuch" in out["stdout_tail"] and "matched no test" in out["stdout_tail"]


def test_the_count_adds_swift_testing_to_xctest_and_a_real_red_stays_red(state, monkeypatch):
    both = "Executed 0 tests, with 0 failures (0 unexpected)\n✔ Test run with 12 tests in 3 suites passed after 0.2 seconds.\n** TEST SUCCEEDED **"
    assert check_tool.swift_count(both, []) == (12, 0)
    runs = []
    _fake(monkeypatch, both, True, runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert out["ok"] and "12 tests" in out["stdout_tail"]
    red = "Test Case '-[FicheroTests.ATests testB]' failed (0.1 seconds).\nExecuted 4 tests, with 1 failure (0 unexpected)\n** TEST FAILED **"
    _fake(monkeypatch, red, False, runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert not out["ok"] and not out.get("not_run") and out["stdout_tail"].startswith("RED")


def test_the_probe_counts_a_background_session_of_the_ssh_user_as_usable(monkeypatch):
    out = {"text": b""}
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\nuser dtubb 0 1\ngui-launch 0 1\n"
    row = check_tool.probe_runner("imac:~/g")
    assert row["gui"] is True and "console user" in row["gui_why"], "the iMac: two console sessions, tests ran over ssh"
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\nuser dtubb 1 1\ngui-launch 0 2\n"
    assert check_tool.probe_runner("imac:~/g")["gui"] is True, "another user's locked console does not lock the ssh user's session"
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\ndtubb dtubb 1 1\ngui-launch 0\n"
    assert check_tool.probe_runner("imac:~/g")["gui"] is False, "the GUI host never answered"
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\ndaniel fichero-worker 0 0\ngui-launch 125 Bootstrap failed: 125: Domain does not support specified action\n"
    row = check_tool.probe_runner("localhost:~/g")
    assert row["gui"] is False and "did not launch" in row["gui_why"], "the Pro's worker user"
    assert "launchctl print gui/" in check_tool.PROBE


def test_the_train_rung_holds_on_a_swift_not_run_after_one_retry_elsewhere_and_sends_nobody_back(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    r.mkdir()

    def g(*a):
        return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
    (r / "harness.toml").write_text('[check]\nswift_tests = ["xb", "test"]\nbuild_remote = "imac:~/g"\nbuild_remotes = ["imac:~/g", "m4:~/g"]\n'
                                    'remote = ["imac:~/g", "m4:~/g"]\n')
    g("init", "-q", "-b", "integration")
    g("add", ".")
    g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(r), str(pinned)], check=True)
    seen = []
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False: cfg)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a: None)

    def swift(tree, cfg, only=(), timeout_s=None):
        seen.append(cfg.build_remote)
        return {"ok": False, "skipped": False, "not_run": True, "results": [],
                "stdout_tail": "NOT RUN: the runner could not run the tests (not a test failure): 0 test(s) executed"}
    monkeypatch.setattr(check_tool, "swift_tests", swift)
    _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    ok, said = rung("swift-tests", base, only=["FicheroTests/A"])
    assert ok is None and "NOT RUN" in said, "held, never red"
    assert seen == ["imac:~/g", "m4:~/g"], "one retry on the next runner"
    res = train.run_train([{"key": "a", "head": "h1"}, {"key": "b", "head": "h2"}], merge=lambda heads: ("c", {}),
                          rung=lambda name, cand, only=(): (None, said) if name == "swift-tests" else (True, "ok"),
                          rungs_for=lambda h: ["unit", "swift-tests"], tid="t1")
    assert res.result == "cancelled" and res.again == ["a", "b"] and not res.back, "no step goes back; the train's steps wait again"
    assert not any("prefix" in b or "alone" in b for b in res.bisect), "a held rung starts no bisect"
