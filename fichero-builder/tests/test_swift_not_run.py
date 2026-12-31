"""dev-workflows.check.swift-tests-command, local.flow.one-router, dev-workflows.check.ui-rung (2026-12-03): six Swift runs on the Pro
ran 0 tests as fichero-worker ("Could not launch FicheroTests ... Launchd job spawn failed"), each read RED and sent a step back.
A run that ran no case is NOT RUN, never red; "local" is never chosen while a runner is named; the probe counts a fast-switched
background session of the ssh user as usable."""
from __future__ import annotations

import subprocess
import time
from dataclasses import replace

import pytest

from fichero_builder import check_tool, console, journal, train, watchdog


def _probe(*a, **k):
    check_tool.GUI_PROOFS.clear()  # these tests probe one host again expecting a new launch; a stood proof is in test_shortcut_runners
    return check_tool.probe_runner(*a, **k)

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


def _fake_seq(monkeypatch, tails: list, runs: list):
    """Each test-without-building answers with the next tail (green); `runs` gets its -only-testing selectors, [] for a whole run."""
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        if cmd[-1] == "build-for-testing":
            return BUILT
        runs.append([c for c in cmd if str(c).startswith("-only-testing:")])
        return {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": tails.pop(0), "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "_swift_here", lambda *a: pytest.fail("never on this Mac"))


INVOCATION = "Command line invocation:\n  /usr/bin/x -only-testing:FicheroTests/NoSuch -only-testing:FicheroTests/AlsoGone -only-testing:FicheroTests/KnownTests test\n"
ZERO = INVOCATION + "Executed 0 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **"
SOME = INVOCATION + "Test Suite 'KnownTests' started\nExecuted 3 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **"


def test_a_selection_that_runs_no_test_runs_the_whole_suite_in_the_same_call_naming_the_names_that_matched_nothing(state, monkeypatch):
    runs = []
    _fake_seq(monkeypatch, [ZERO, SOME], runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",), swift_test_target="FicheroTests"), only=["FicheroTests/NoSuch", "FicheroTests/AlsoGone"])
    assert out["ok"] and not out.get("not_run"), "the builder's bad selection never cancels the train"
    assert runs == [["-only-testing:FicheroTests/AlsoGone", "-only-testing:FicheroTests/NoSuch"], []], "the second run is the whole suite"
    assert out["selection_missed"] == ["FicheroTests/AlsoGone", "FicheroTests/NoSuch"]
    row = next(x for x in journal.read() if x.get("state") == "swift-selection-empty")
    assert "FicheroTests/NoSuch" in row["detail"] and "renamed or moved" in row["detail"] and "whole suite" in row["detail"]


def test_a_selection_with_one_unknown_name_and_one_known_one_runs_once_and_names_the_unknown(state, monkeypatch):
    runs = []
    _fake_seq(monkeypatch, [SOME], runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",), swift_test_target="FicheroTests"), only=["FicheroTests/KnownTests", "FicheroTests/NoSuch"])
    assert out["ok"] and len(runs) == 1, "the known suite ran; no second run"
    assert out["selection_missed"] == ["FicheroTests/NoSuch"]
    row = next(x for x in journal.read() if x.get("state") == "swift-selection-empty")
    assert row["detail"].startswith("FicheroTests/NoSuch matched no test")


@pytest.mark.parametrize("tail", ["** TEST SUCCEEDED **\n", "Executed 0 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **"])
def test_a_green_run_with_no_test_executed_is_not_run_naming_the_selection(state, monkeypatch, tail):
    runs = []
    _fake_seq(monkeypatch, [tail, tail], runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",), swift_test_target="FicheroTests"), only=["FicheroTests/NoSuch"])
    assert out["not_run"] and not out["ok"] and check_tool.ZERO_TESTS in out["stdout_tail"] and runs[-1] == []
    assert any("FicheroTests/NoSuch" in x.get("detail", "") and "matched no test" in x["detail"] for x in journal.read()), "the selection is still named"


@pytest.mark.parametrize("tail", ["** TEST SUCCEEDED **\n", "Executed 0 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **"])
def test_a_green_whole_run_with_no_test_executed_is_not_run(state, monkeypatch, tail):
    """#6589: swift-tests is ok only when the log counts at least one executed test; a green run of the whole plan with 0 is NOT RUN."""
    runs = []
    _fake(monkeypatch, tail, True, runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert out["not_run"] and not out["ok"] and check_tool.ZERO_TESTS in out["stdout_tail"]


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
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\nuser owner 0 1\ngui-launch 0 1\n"
    row = _probe("imac:~/g")
    assert row["gui"] is True and "console user" in row["gui_why"], "the iMac: two console sessions, tests ran over ssh"
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\nuser owner 1 1\ngui-launch 0 2\n"
    assert _probe("imac:~/g")["gui"] is True, "another user's locked console does not lock the ssh user's session"
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\nowner owner 1 1\ngui-launch 0\n"
    assert _probe("imac:~/g")["gui"] is False, "the GUI host never answered"
    out["text"] = b"10\n2.5\n10.0\n50\n2\n1.0\nbuilder fichero-worker 0 0\ngui-launch 125 Bootstrap failed: 125: Domain does not support specified action\n"
    row = _probe("localhost:~/g")
    assert row["gui"] is False and "did not launch" in row["gui_why"], "the Pro's worker user"
    assert "launchctl print gui/" in check_tool.PROBE


def _repo(tmp_path):
    """A land branch with the test's rules, and a pinned clone of it: (repo, pinned, base sha)."""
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
    return r, pinned, base


def test_the_train_rung_holds_on_a_swift_not_run_after_one_retry_elsewhere_and_sends_nobody_back(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    seen = []
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False, rows_only=False: cfg)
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
    assert res.result == "swift-held" and res.again == ["a", "b"] and not res.back, "no step goes back; the train's steps wait for a runner"
    assert not any("prefix" in b or "alone" in b for b in res.bisect), "a held rung starts no bisect"


def _train_rung(tmp_path, monkeypatch, seen):
    """The real train rung over a fake swift_tests that is NOT RUN on every runner, as the M4 hang and the iMac's gate were."""
    r, pinned, base = _repo(tmp_path)
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False, rows_only=False: cfg)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a: None)

    def swift(tree, cfg, only=(), timeout_s=None):
        seen.append(cfg.build_remote)
        return {"ok": False, "skipped": False, "not_run": True, "results": [],
                "stdout_tail": "NOT RUN: the runner could not run the tests (not a test failure): The test runner hung before establishing connection"}
    monkeypatch.setattr(check_tool, "swift_tests", swift)
    return train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1], base


def test_the_swift_down_fact_is_set_by_the_train_and_cleared_by_a_run_with_one_case(state, monkeypatch):
    """local.train.swift-down-holds-app-steps (2026-12-04 09:39-12:19: six trains cancelled on a Swift NOT RUN, nothing landed)."""
    real = check_tool.swift_tests
    rung, base = _train_rung(state, monkeypatch, [])
    assert check_tool.swift_down() is None
    assert rung("swift-tests", base, only=["FicheroTests/A"])[0] is None
    down = check_tool.swift_down()
    assert down["down"] is True and down["runner"] == "m4:~/g" and "hung before establishing connection" in down["reason"] and down["train"] == "t-1"
    assert len([x for x in journal.read() if x.get("event") == "swift-down"]) == 1
    assert console.status([], [])["swift_down"]["runner"] == "m4:~/g", "builder status shows it"
    watchdog.velocity_check([], [], 0, 0.0, alert=lambda s: "")
    assert [x for x in journal.read() if x.get("event") == "velocity"][-1]["swift_down"]["reason"] == down["reason"], "so does the velocity row"
    rung("swift-tests", base, only=["FicheroTests/A"])
    assert len([x for x in journal.read() if x.get("event") == "swift-down"]) == 1, "one row while it stays down"
    monkeypatch.setattr(check_tool, "swift_tests", real)
    runs = []
    _fake(monkeypatch, "Executed 1 test, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **", True, runs)
    assert check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))["ok"]
    up = check_tool.swift_down()
    assert up["down"] is False and up["greens"] == 1, "back, recovering: one green so far"
    assert [x["runner"] for x in journal.read() if x.get("event") == "swift-up"] == ["imac:~/g"]
    check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert check_tool.swift_down() is None, "two greens: the fact is gone"


def test_a_red_run_with_cases_clears_the_down_fact_but_counts_no_green(state, monkeypatch):
    check_tool.swift_down_set("m4:~/g", "hung", "t-1")
    runs = []
    _fake(monkeypatch, "Test Case '-[FicheroTests.ATests testB]' failed (0.1 seconds).\nExecuted 4 tests, with 1 failure (0 unexpected)\n** TEST FAILED **",
          False, runs)
    check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    d = check_tool.swift_down()
    assert d["down"] is False and d["greens"] == 0, "a run with cases is back, but only a green counts toward the two"



def test_the_retry_skips_a_runner_whose_last_swift_result_today_was_a_runner_fault(state, monkeypatch):
    """2026-12-04 10:23: the one retry went to the iMac every time, whose owner-account gate could not build."""
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        return {"ok": False, "skipped": False, "remote_env_red": True, "results": [{"name": "test", "ok": False, "stderr_tail": "gate: no owner account"}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    two = replace(CFG, build_remote="m4:~/g", build_remotes=("m4:~/g", "imac:~/g"))
    monkeypatch.setattr(check_tool, "by_idleness", lambda hosts, cfg: hosts)
    assert check_tool.other_runner(two, check_tool.swift_faulted_today()) == "imac:~/g"
    out = check_tool.swift_tests(state, replace(two, build_remote="imac:~/g", build_remotes=("imac:~/g",)))
    assert out["not_run"] and "could not build" in out["stdout_tail"]
    (row,) = [x for x in journal.read() if x.get("state") == "not-run" and x.get("rung") == "swift-tests"]
    assert row["runner"] == "imac:~/g" and row["runner_fault"] is True
    assert check_tool.swift_faulted_today() == {"imac:~/g"}
    assert check_tool.other_runner(two, check_tool.swift_faulted_today()) == "", "no runner left to retry on"
    journal.append("check", state="not-run", rung="swift-tests", runner="imac:~/g", reason="no -only-testing selector could be read")
    assert check_tool.swift_faulted_today() == set(), "the last row of the day counts, and a selection's NOT RUN is no runner fault"
    journal.append("check", state="not-run", rung="swift-tests", runner="m4:~/g", runner_fault=True, reason="hung")
    seen = []
    rung, base = _train_rung(state, monkeypatch, seen)
    assert rung("swift-tests", base, only=["FicheroTests/A"])[0] is None
    assert seen == ["imac:~/g"], "m4 faulted today: no retry on it"


@pytest.mark.parametrize("hosted, verdict, runs", [
    ([("green", [])], True, 1),
    ([("red", ["ATests.testB"])], False, 1),
    ([("red", ["(build or unnamed)"]), ("green", [])], True, 2),
    ([("error", []), ("red", ["ATests.testB"])], False, 2),
    ([("red", ["(build or unnamed)"]), ("error", [])], None, 2),
    ([("wait", [])], None, 1),
])
def test_with_every_local_swift_runner_down_the_hosted_run_decides_and_an_unproven_one_is_run_once_more_never_red(state, monkeypatch, hosted, verdict, runs):
    """#8552 (22 of 37 app trains ended infra on 2026-12-23): with no local runner left, the free hosted run decides the rung."""
    from fichero_builder import hosted_swift
    seen, asked = [], []
    rung, base = _train_rung(state, monkeypatch, seen)
    (state / "pinned" / "harness.toml").write_text((state / "pinned" / "harness.toml").read_text() + '[ci]\nhosted_swift = "report-yml"\n')
    rung, base = train.real_runners(state / "r", "integration", str(state / "pinned"), "t-1", base=base)[1], base
    left = list(hosted)

    def yml(repo, pinned, tid, b, cand, land, sel, known, cfg, h=None, wait_s=0):
        asked.append(sel)
        st, new = left.pop(0)
        return {**hosted_swift.empty(st, f"swift.yml run {len(asked)}: {st}"), "new": new, "workflow": "swift.yml", "selection": sel}
    monkeypatch.setattr(hosted_swift, "via_swift_yml", yml)
    ok, said = rung("swift-tests", base, only=["FicheroTests/ATests"])
    assert seen == ["imac:~/g", "m4:~/g"], "both local runners first"
    assert ok is verdict and len(asked) == runs and asked[0] == ["FicheroTests/ATests"], said
    assert (verdict is not None) or "NOT RUN" in said, "an unproven hosted run holds the rung, never red"
    assert [x["mode"] for x in journal.read() if x.get("state") == "hosted-swift"] == ["down"] * runs
    assert check_tool.swift_down()["down"] is True, "the local runners' down fact is still recorded"


def test_a_stall_on_the_only_swift_runner_goes_to_the_hosted_run_in_an_infra_train(state, monkeypatch):
    """local.train.stall-says-what-it-waits-on (#8552): with hosted Swift on, a stuck run's infra exit gives way to the hosted run."""
    from fichero_builder import hosted_swift
    r, pinned, base = _repo(state)
    (pinned / "harness.toml").write_text((pinned / "harness.toml").read_text() + '[ci]\nhosted_swift = "report-yml"\n')
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False, rows_only=False: cfg)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a: None)
    monkeypatch.setattr(check_tool, "swift_tests", lambda tree, cfg, only=(), timeout_s=None: {"ok": False, "skipped": False, "not_run": True, "stuck": "idle",
                        "results": [], "stdout_tail": "NOT RUN: the Swift tests stopped: idle; waits on: pid 9 U 0.4% ld"})
    monkeypatch.setattr(hosted_swift, "via_swift_yml", lambda *a, **k: {**hosted_swift.empty("green", "swift.yml run 1: green"), "workflow": "swift.yml"})
    rung = train.real_runners(r, "integration", str(pinned), "t-1", base=base, infra=True, deadline=time.time() + 3600)[1]
    ok, said = rung("swift-tests", base, only=["FicheroTests/ATests"])
    assert ok is True and "hosted" in said, said



def test_a_down_rung_journals_the_report_yml_run_it_reuses_as_down_and_raises_no_disagreement(state, monkeypatch):
    """local.train.swift-down-goes-to-github (#8552): with every local runner NOT RUN, the swift.yml run started beside the Mac is the
    down rung's run: one `down` row, no `report` row with the Mac as red, and no Mac/GitHub disagreement alert."""
    from fichero_builder import hosted_swift, queue
    seen, asked, alerts = [], [], []
    rung, base = _train_rung(state, monkeypatch, seen)
    (state / "pinned" / "harness.toml").write_text((state / "pinned" / "harness.toml").read_text() + '[ci]\nhosted_swift = "report-yml"\n')
    monkeypatch.setattr(check_tool, "swift_affected", lambda tree, files, cfg, types=None: ["FicheroTests/ATests"])
    monkeypatch.setattr(queue, "alert", lambda *a, **k: alerts.append(a))
    monkeypatch.setattr(hosted_swift, "via_swift_yml", lambda *a, **k: asked.append(a) or {**hosted_swift.empty("green", "swift.yml run 1: green"), "workflow": "swift.yml"})
    rung = train.real_runners(state / "r", "integration", str(state / "pinned"), "t-1", base=base)[1]
    ok, said = rung("swift-tests", base)
    rows = [x for x in journal.read() if x.get("state") == "hosted-swift"]
    assert seen == ["imac:~/g", "m4:~/g"] and ok is True and len(asked) == 1, said
    assert [(x["mode"], x["local"]) for x in rows] == [("down", None)], rows
    assert alerts == [], "the Mac never ran: no disagreement"

CANARY_CFG = replace(CFG, swift_tests=("xb", "-destination", "d", "test"), swift_test_target="FicheroTests", build_remotes=("m4:~/g", "imac:~/g"),
                     swift_canary_limit_s=180)


def _canary_run(monkeypatch, tail: str, timed_out: bool = False, code: int = 0, during=None):
    """A fake `_remote_build` (the one path every Swift run takes, under the build lock and the runner's heavy lock)."""
    calls = []
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess([], 255, b"", b"no runner in a test"))  # no real ssh

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None, lock_wait_s=None):
        calls.append((cfg.build_remote, name, reuse, timeout_s, " ".join(cmd), lock_wait_s))
        if during:
            during()
        return {"ok": code == 0, "skipped": False, "results": [{"name": "test", "ok": code == 0, "exit_code": code, "timed_out": timed_out,
                                                                 "stdout_tail": tail, "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    return calls


def test_a_runner_whose_test_host_never_connects_is_unfit_and_the_swift_rung_is_held_before_any_build(state, monkeypatch):
    """local.check.swift-canary (2026-12-04, four trains, 116 min on a runner whose test host hung)."""
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    calls = _canary_run(monkeypatch, "The test runner hung before establishing connection.", timed_out=True, code=-9)
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is False and "180 s limit" in out["why"] and "hung before establishing connection" in out["why"]
    assert calls[0][:4] == ("m4:~/g", "test", False, 180), "through _remote_build, hard-limited"
    assert calls[0][5] == 180, "the lock waits have their own limit, apart from the run's (#7274)"
    assert "-xctestrun /d/x.xctestrun" in calls[0][4] and "-only-testing:FicheroTests/AppSourceTests" in calls[0][4] and calls[0][4].endswith("test-without-building")
    runs = []
    _fake(monkeypatch, "", True, runs)
    hold = replace(CANARY_CFG, build_remotes=("m4:~/g",), build_remote="m4:~/g")
    res = check_tool.swift_tests(state, hold)
    assert res["not_run"] and res.get("held") and "canary" in res["stdout_tail"] and runs == [], "no build-for-testing started"
    assert [x for x in journal.read() if x.get("rung") == "swift-canary"][-1]["fit"] is False
    assert check_tool.swift_down() is None, "the canary is no Swift rung: it sets no fact by itself"


def test_a_canary_with_eight_cases_and_one_failed_keeps_the_runner_fit_and_ends_the_down_fact(state, monkeypatch):
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    check_tool.swift_down_set("m4:~/g", "hung", "t-1")
    _canary_run(monkeypatch, "Test Case '-[FicheroTests.AppSourceTests testA]' failed (0.1 seconds).\nExecuted 8 tests, with 1 failure (0 unexpected)\n** TEST FAILED **", code=65)
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is True and out["cases"] == 8 and check_tool.swift_canary_unfit() == {}
    d = check_tool.swift_down()
    assert d["down"] is False and d["greens"] == 1, "back, and the canary pass is one green (#8634); no Swift rung"
    check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert check_tool.swift_down() is None, "#8634: two canary passes with cases lift the down fact with no train's Swift run"


def test_an_unfit_runner_is_checked_again_after_15_minutes_and_a_pass_clears_down(state, monkeypatch):
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    _canary_run(monkeypatch, "Could not launch FicheroTests", code=65)
    check_tool.swift_down_set("m4:~/g", "hung", "t-1")
    assert check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")["fit"] is False
    at = check_tool.swift_canary_read()["m4:~/g"]["at"]
    assert not check_tool.swift_canary_due("m4:~/g", CANARY_CFG, at + 14 * 60)
    assert check_tool.swift_canary_due("m4:~/g", CANARY_CFG, at + 15 * 60)
    _canary_run(monkeypatch, "Executed 8 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **")
    check_tool.swift_canaries(state, CANARY_CFG, force=True)
    assert check_tool.swift_canary_read()["m4:~/g"]["fit"] is True and check_tool.swift_down()["down"] is False


def test_a_build_that_replaced_the_kept_products_meanwhile_leaves_the_runner_unknown_not_unfit(state, monkeypatch):
    """The canary waits for the same locks as a build; a build that went first changed the products it was to run against."""
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    _canary_run(monkeypatch, "The test runner hung before establishing connection.", timed_out=True, code=-9,
                during=lambda: check_tool._built_set("m4:~/g", {"sha": "s2", "xctestrun": "/d/y.xctestrun"}))
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is None and check_tool.swift_canary_unfit() == {}


def test_a_canary_that_only_waited_for_the_runners_heavy_lock_is_unknown_never_unfit(state, monkeypatch):
    """Bug review rank 3 (#7274): 26 'hit its 180 s limit' on m4 in two days, most of it the wait for the heavy lock behind a build."""
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess([], 255, b"", b""))  # no real ssh

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None, lock_wait_s=None):
        return {"ok": False, "skipped": False, "lock_busy": True, "remote": "m4:~/g",
                "results": [{"name": "test", "ok": False, "exit_code": 75, "timed_out": False, "stdout_tail": "", "stderr_tail": "the heavy lock stayed held"}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is None and "heavy lock" in out["why"] and check_tool.swift_canary_unfit() == {}


def test_a_canary_behind_a_held_build_lock_gives_up_at_its_limit_and_is_unknown(state, monkeypatch, tmp_path):
    import fcntl
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    lp = tmp_path / "build.lock"
    monkeypatch.setattr(check_tool, "_ssh", lambda host, cmd, t: subprocess.CompletedProcess([], 0, b"/g\n", b""))
    monkeypatch.setattr(check_tool, "_remote_build_locked", lambda *a, **k: pytest.fail("ran without the build lock"))
    with open(lp, "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        t0 = time.time()
        out = check_tool.swift_canary(state, replace(CANARY_CFG, swift_canary_limit_s=1, build_lock=str(lp)), "m4:~/g")
    assert time.time() - t0 < 10 and out["fit"] is None and "build lock" in out["why"]
    assert check_tool.swift_canary_unfit() == {}


def test_the_remote_lock_wrapper_with_a_wait_limit_exits_75_when_the_lock_stays_held(tmp_path):
    import fcntl
    import sys
    lock = tmp_path / "heavy.lock"
    with open(lock, "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        r = subprocess.run(["sh", "-c", check_tool._remote_heavy(sys.executable, str(lock), "echo ran", wait_s=0.5)], capture_output=True, text=True, timeout=20)
    assert r.returncode == 75 and "ran" not in r.stdout and "heavy lock" in r.stderr
    r = subprocess.run(["sh", "-c", check_tool._remote_heavy(sys.executable, str(lock), "echo ran", wait_s=0.5)], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0 and r.stdout.strip() == "ran", "free: it runs"


def test_no_kept_products_is_unknown_and_the_runner_is_used(state, monkeypatch):
    calls = _canary_run(monkeypatch, "")
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is None and calls == [] and check_tool.swift_canary_unfit() == {}


def test_the_canary_starts_with_the_trains_rungs_and_the_swift_rung_waits_for_it(tmp_path, monkeypatch):
    """A fit runner adds no train time: the check runs beside the guards, the Swift rung only joins it."""
    import threading
    import time
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False, rows_only=False: cfg)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a: None)
    monkeypatch.setattr(train, "names_for", lambda *a, **k: ["guards", "swift-tests"])
    order = []
    release = threading.Event()

    def canaries(root, cfg, force=False):
        order.append("canary-start")
        release.wait(5)
        order.append("canary-done")
    monkeypatch.setattr(check_tool, "swift_canaries", canaries)
    monkeypatch.setattr(check_tool, "swift_tests", lambda tree, cfg, only=(), timeout_s=None: order.append("swift") or {"ok": True, "results": []})
    rung, rungs_for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1:]
    assert rungs_for([base]) == ["guards", "swift-tests"]
    time.sleep(0.2)
    assert order == ["canary-start"], "started with the train, before any rung"
    threading.Timer(0.3, release.set).start()
    rung("swift-tests", base, only=["FicheroTests/A"])
    assert order == ["canary-start", "canary-done", "swift"], "the Swift rung is routed after the canary ended"


def test_the_swift_rung_waits_for_a_stuck_canary_twice_its_limit_then_routes_with_a_row(tmp_path, monkeypatch):
    """Bug review rank 4 (#7273): `canary['t'].join()` had no limit; train-20261206-110449's swift-tests row took 1,610 s behind it."""
    import threading
    import time
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    (pinned / "harness.toml").write_text((pinned / "harness.toml").read_text() + "swift_canary_limit_s = 1\n")
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False, rows_only=False: cfg)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a: None)
    monkeypatch.setattr(train, "names_for", lambda *a, **k: ["guards", "swift-tests"])
    stuck = threading.Event()
    monkeypatch.setattr(check_tool, "swift_canaries", lambda root, cfg, force=False: stuck.wait(30))
    ran = []
    monkeypatch.setattr(check_tool, "swift_tests", lambda tree, cfg, only=(), timeout_s=None: ran.append(1) or {"ok": True, "results": []})
    rung, rungs_for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1:]
    rungs_for([base])
    t0 = time.time()
    rung("swift-tests", base, only=["FicheroTests/A"])
    stuck.set()
    assert ran and time.time() - t0 < 10, "routed on the last canary records, not after the canary"
    (row,) = [x for x in journal.read() if x.get("state") == "canary-late"]
    assert row["id"] == "t-1" and "canary-t-1" in row["detail"] and "2 s" in row["detail"]


# local.check.swift-tree-unreadable-is-not-run (velocity-review-0426-1, test-20261204-032224-imac.log): a runner the OS would not let read its
# own build tree failed every test that reads Swift source with Code=257 / "Operation not permitted"
def _denied(n: int, path="/srv/g/build-tree/fichero/App.swift") -> str:
    return "".join(f'✘ Test t{i}() recorded an issue at A.swift:9:3: Caught error: Error Domain=NSCocoaErrorDomain Code=257 "could not be opened" '
                   f'UserInfo={{NSFilePath={path}, NSUnderlyingError=Error Domain=NSPOSIXErrorDomain Code=1 "Operation not permitted"}}\n' for i in range(n))


def _real(n: int) -> str:
    return "".join(f"✘ Test r{i}() recorded an issue at B.swift:2:1: Expectation failed: (a → 1) == (b → 2)\n" for i in range(n))


def test_a_run_whose_issues_are_all_permission_denied_in_the_gate_tree_is_not_run_naming_runner_and_path(state, monkeypatch):
    runs = []
    log = _denied(11) + "Executed 11 tests, with 11 failures (0 unexpected)\n** TEST FAILED **\n"
    _fake(monkeypatch, log, False, runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert out["not_run"] and not out["ok"] and not out.get("failing")
    assert "the runner cannot read its build tree" in out["stdout_tail"] and "imac:~/g" in out["stdout_tail"] and "App.swift" in out["stdout_tail"]
    row = [r for r in journal.read() if r.get("state") == "not-run"][-1]
    assert row["runner"] == "imac:~/g" and row["runner_fault"] is True
    assert "imac:~/g" in check_tool.swift_faulted_today(), "the train's retry skips it"
    alerts = [r for r in journal.read() if r.get("event") == "alert"]
    assert len(alerts) == 1
    _fake(monkeypatch, log, False, runs)
    check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert len([r for r in journal.read() if r.get("event") == "alert"]) == 1, "one alert per runner per day"


def test_two_permission_errors_among_forty_issues_stay_red(state, monkeypatch):
    runs = []
    log = _denied(2) + _real(38) + "Executed 40 tests, with 40 failures (0 unexpected)\n** TEST FAILED **\n"
    _fake(monkeypatch, log, False, runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert not out.get("not_run") and not out["ok"] and out["stdout_tail"].startswith("RED")


def test_fewer_than_five_permission_issues_stay_red_and_a_path_outside_the_gate_tree_does_not_count(state, monkeypatch):
    runs = []
    _fake(monkeypatch, _denied(4) + "Executed 4 tests, with 4 failures (0 unexpected)\n** TEST FAILED **\n", False, runs)
    assert not check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",))).get("not_run")
    _fake(monkeypatch, _denied(9, "/etc/other/x.swift") + "Executed 9 tests, with 9 failures (0 unexpected)\n** TEST FAILED **\n", False, runs)
    assert not check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",))).get("not_run")


def test_the_probe_refuses_a_runner_whose_host_cannot_open_a_tracked_file_under_the_gate_tree(monkeypatch):
    head = b"10\n2.5\n10.0\n50\n2\n1.0\nuser owner 0 1\n"
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    out = {"text": head + b"gui-launch 0 1 tree denied /g/build-tree/A.swift\n"}
    row = _probe("imac:~/g")
    assert row["gui"] is False and "cannot read" in row["gui_why"] and "/g/build-tree/A.swift" in row["gui_why"]
    out["text"] = head + b"gui-launch 0 1 tree ok\n"
    assert _probe("imac:~/g")["gui"] is True
    out["text"] = head + b"gui-launch 0 1 tree none\n"
    assert _probe("imac:~/g")["gui"] is True, "no tracked file to read yet: the screen proof stands"


def _probe_world(monkeypatch, result):
    """swift_tests is replaced: it records its calls and, like the real one on a run that executed cases, calls swift_down_ran."""
    calls = []

    def fake(root, cfg, only=(), timeout_s=None, **kw):
        calls.append(root)
        if not result.get("not_run"):
            check_tool.swift_down_ran(bool(result["ok"]), "m4:~/g")
        return result
    monkeypatch.setattr(check_tool, "swift_tests", fake)
    monkeypatch.setattr(check_tool, "build_lock_free", lambda cfg: True)
    check_tool._PROBE_TICK[0] = None
    return calls


def _probe_tick(now=None):
    check_tool.swift_probe_tick("/base", CANARY_CFG, now=now)
    if check_tool._PROBE_TICK[0]:
        check_tool._PROBE_TICK[0].join(10)


def test_a_down_fact_starts_a_probe_that_runs_the_swift_tests_on_base_and_a_green_one_turns_it_to_recovering(state, monkeypatch):
    calls = _probe_world(monkeypatch, {"ok": True})
    check_tool.swift_down_set("m4:~/g", "could not build", "t-1")
    _probe_tick()
    assert calls == ["/base"]
    d = check_tool.swift_down()
    assert d["down"] is False and d["greens"] == 1, "recovering: the first app step boards the next train"
    (row,) = [r for r in journal.read() if r.get("event") == "swift-probe"]
    assert row["ran"] is True and row["ok"] is True


def test_the_base_probe_goes_only_to_a_runner_the_router_keeps_and_takes_no_lock_with_none(state, monkeypatch):
    """local.reliable.probe-is-routed (#8724): the only runner is one the router refuses (its row says unreachable): the probe writes its
    NOT RUN row at once, runs nothing there and never takes the build lock; with a fit runner it runs there."""
    journal.append("runner", **_row("imac:~/g", reachable=False))
    cfg = replace(CFG, build_remote="imac:~/g", build_remotes=("imac:~/g",), local_fallback=False, build_lock="/nonexistent/lock", swift_smoke=("S/t",))
    runs = []
    _fake(monkeypatch, "Executed 3 tests", True, runs)
    monkeypatch.setattr(check_tool, "build_lock", lambda *a, **k: pytest.fail("no build lock with no runner the router keeps"))
    rec = check_tool.swift_probe(state, cfg)
    assert runs == [] and rec["ran"] is False and "no build runner fits" in rec["why"]
    assert [r for r in journal.read() if r.get("event") == "swift-probe"][0]["ran"] is False
    assert any(x.get("event") == "check" and x.get("state") == "not-run" for x in journal.read()), "the not-run row is written at once"
    journal.append("runner", **_row("imac:~/g"))
    kept = []
    monkeypatch.setattr(check_tool, "swift_tests", lambda root, c, only=(), **kw: kept.append(c.build_remote) or {"ok": True, "not_run": True, "stdout_tail": ""})
    check_tool.swift_probe(state, cfg)
    assert kept == ["imac:~/g"], "a runner the router keeps is where the probe goes"


def test_a_not_run_probe_keeps_the_down_fact_and_writes_one_row(state, monkeypatch):
    _probe_world(monkeypatch, {"ok": False, "not_run": True, "stdout_tail": "NOT RUN: the runner cannot build"})
    check_tool.swift_down_set("m4:~/g", "could not build", "t-1")
    _probe_tick()
    assert check_tool.swift_down()["down"] is True
    (row,) = [r for r in journal.read() if r.get("event") == "swift-probe"]
    assert row["ran"] is False and "cannot build" in row["why"]


def test_no_second_probe_starts_inside_20_minutes_and_one_does_after(state, monkeypatch):
    import time
    calls = _probe_world(monkeypatch, {"ok": False, "not_run": True, "stdout_tail": "NOT RUN: x"})
    check_tool.swift_down_set("m4:~/g", "could not build", "t-1")
    t0 = time.time()
    _probe_tick(t0)
    _probe_tick(t0 + 19 * 60)
    assert len(calls) == 1
    _probe_tick(t0 + 21 * 60)
    assert len(calls) == 2


def test_a_down_fact_older_than_2_hours_with_no_probe_raises_one_alert(state, monkeypatch):
    import time
    calls = _probe_world(monkeypatch, {"ok": False, "not_run": True, "stdout_tail": "NOT RUN: x"})
    monkeypatch.setattr(check_tool, "build_lock_free", lambda cfg: False)  # no probe can start: the alert is the only sign
    check_tool.swift_down_set("m4:~/g", "could not build", "t-1")
    now = time.time() + 2 * 3600 + 60
    _probe_tick(now)
    _probe_tick(now + 30)
    alerts = [r for r in journal.read() if r.get("event") == "alert" and r.get("step") == "rung-swift-down"]
    assert len(alerts) == 1 and "no probe has run" in alerts[0]["what"] and calls == []

def _commit_file(r, name):
    def g(*a):
        return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
    (r / name).write_text("x\n")
    g("add", ".")
    g("commit", "-qm", name)
    return g("rev-parse", "HEAD")


def test_a_one_step_train_whose_candidate_checks_nothing_is_not_run_never_green(tmp_path, monkeypatch):
    """2026-12-05: six one-step trains were green in 1-3 s with no case run, then owed-not-run, and boarded again 35 s later."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    cand = _commit_file(r, "a.txt")
    tree = tmp_path / "tree"
    tree.mkdir()
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tree))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a, **k: None)
    ran = []
    monkeypatch.setattr(check_tool, "green_runs", lambda *a, **k: ran.append(1) or {"ok": True, "runs": [{"stdout_tail": "no tests ran in 0.01s"}]})
    monkeypatch.setattr(check_tool, "build", lambda *a, **k: ran.append("build") or {"ok": True, "skipped": True, "results": []})
    _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    monkeypatch.setattr(check_tool, "_whole_tests", lambda files, cfg: ())
    ok, said = rung("whole-tests", base)
    assert ok is None and "NOT RUN" in said and "no dir ran" in said, "a candidate equal to its base owes and runs no dir"
    assert ran == [], "no pytest started"
    monkeypatch.setattr(check_tool, "_whole_tests", lambda files, cfg: ("pkg/tests",))
    ok, said = rung("whole-tests", cand)
    assert ok is None and "executed no test case" in said, "a pytest run of zero cases is NOT RUN"
    monkeypatch.setattr(check_tool, "_whole_tests", lambda files, cfg: ())
    ok, said = rung("whole-tests", cand)
    assert ok is None and "no dir ran" in said, "a diff under no whole-tests prefix ran nothing"
    monkeypatch.setattr(check_tool, "_whole_tests", lambda files, cfg: ("pkg/tests",))
    monkeypatch.setattr(check_tool, "green_runs", lambda *a, **k: {"ok": True, "runs": [{"stdout_tail": "3 passed in 0.1s"}]})
    assert rung("whole-tests", cand)[0] is True, "a run with cases is still green"
    res = train.run_train([{"key": "a", "head": "h1"}], merge=lambda heads: ("c", {}), rung=lambda name, cand, only=(): (None, "NOT RUN"),
                          rungs_for=lambda h: ["build", "whole-tests"], tid="t1")
    assert res.result == "cancelled" and not res.landed and res.again == ["a"]


def test_green_runs_says_whether_every_selected_package_ran(tmp_path, monkeypatch):
    """A red first package stops the later ones: that run is not finished, and no pytest summary line makes it so (trains 00:57, 01:37, 01:41)."""
    red = {"ok": False, "exit_code": 1, "stdout_tail": "FAILED a/tests/test_x.py::t\n1 failed in 0.1s", "stderr_tail": "", "argv": [], "seconds": 0}
    green = {**red, "ok": True, "exit_code": 0, "stdout_tail": "1 passed in 0.1s"}
    monkeypatch.setattr(check_tool, "whole_tests_rung", lambda tree, d, cfg, t: red if d == "a/tests" else green)
    assert check_tool.green_runs(tmp_path, [], ("a/tests", "b/tests"), check_tool.Config(), 5)["complete"] is False
    assert check_tool.green_runs(tmp_path, [], ("b/tests", "a/tests"), check_tool.Config(), 5)["complete"] is True
    assert check_tool.green_runs(tmp_path, [], ("b/tests",), check_tool.Config(), 5)["complete"] is True


def _stopped_base_world(tmp_path, monkeypatch, cand_fail: str, whole=("a/tests", "b/tests"), base_fail: str = "FAILED tests/test_x.py::t - assert"):
    """A train whose base stopped at a red a/ package: the candidate (run first) fails `cand_fail`, the base fails a/tests/test_x.py::t.
    Whole-dir ids are package-relative, as whole_tests_rung's pytest names them (cwd is the package folder)."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    cand = _commit_file(r, "a.txt")
    tree = tmp_path / "tree"
    for f in ("a/tests/test_x.py", "b/tests/test_y.py"):
        (tree / f).parent.mkdir(parents=True, exist_ok=True)
        (tree / f).write_text("")
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tree))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "_whole_tests", lambda files, cfg: whole)
    tails, asked = iter([cand_fail, base_fail + "\n1 failed in 0.1s"]), []
    monkeypatch.setattr(check_tool, "green_runs", lambda root, files, dirs, *a, **k: asked.append(tuple(dirs)) or {"ok": False, "complete": False, "runs": [{"stdout_tail": next(tails)}]})
    _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    ok, said = rung("whole-tests", cand)
    _stopped_base_world.asked = asked
    return ok, said


def test_the_base_runs_only_the_packages_holding_the_candidates_reds_so_an_earlier_base_red_never_hides_them(tmp_path, monkeypatch):
    """#8091 (trains 061414, 063216, 065600: one step's 6 builder reds were never judged, the base stopped at a red file group first,
    and the step rode alone three times): the base run is asked for b/tests alone, so its red there is judged."""
    ok, said = _stopped_base_world(tmp_path, monkeypatch, "FAILED tests/test_y.py::u - assert\n1 failed in 0.1s")
    assert _stopped_base_world.asked[1] == ("b/tests",), "the base runs the red's package only, not a/tests before it"
    assert ok is False and "test_y.py::u" in said, "a red the base did not share is the step's"


def test_a_base_that_ran_none_of_the_reds_packages_is_held_and_says_where_it_stopped(tmp_path, monkeypatch):
    """The base-not-run row and the rung's text carry the base run's own stop reason (it was empty)."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    cand = _commit_file(r, "a.txt")
    tree = tmp_path / "tree"
    (tree / "b" / "tests").mkdir(parents=True)
    (tree / "b" / "tests" / "test_y.py").write_text("")
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tree))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "_whole_tests", lambda files, cfg: ("b/tests",))
    rows = iter([{"ok": False, "complete": False, "runs": [{"stdout_tail": "FAILED tests/test_y.py::u - assert\n1 failed"}]},
                 {"ok": False, "complete": False, "runs": [], "stdout_tail": "Timeout: the base run passed 1800 s"}])
    monkeypatch.setattr(check_tool, "green_runs", lambda *a, **k: next(rows))
    _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    ok, said = rung("whole-tests", cand)
    assert ok is None and "did not run" in said and "the base stopped after 0 package(s): Timeout: the base run passed 1800 s" in said
    (row,) = [x for x in journal.read() if x.get("state") == "base-not-run"]
    assert "Timeout: the base run passed 1800 s" in row["detail"]


def test_a_base_red_in_the_same_package_the_candidate_is_red_in_is_a_known_red_though_a_later_package_did_not_run(tmp_path, monkeypatch):
    ok, said = _stopped_base_world(tmp_path, monkeypatch, "FAILED tests/test_x.py::t - assert\n1 failed in 0.1s")
    assert ok is not None and "did not run" not in said, "the same case red on the base in a package it ran is a known base red"


def test_a_base_red_named_bare_in_a_package_it_ran_is_a_known_red_not_held(tmp_path, monkeypatch):
    """#7729: a suite run from its package names `test_x.py::t`; the base's stopped-run check places it as rerun_files does."""
    ok, said = _stopped_base_world(tmp_path, monkeypatch, "FAILED test_x.py::t - assert\n1 failed in 0.1s", base_fail="FAILED test_x.py::t - assert")
    assert ok is not None and "did not run" not in said, said


def test_a_base_red_in_a_whole_file_group_that_ran_is_a_known_red_and_the_base_runs_only_the_reds_groups(tmp_path, monkeypatch):
    """Whole FILES run engine-shaped (root-relative ids), one pytest per top-level package, before the whole dirs."""
    files = ("a/tests/test_g.py", "b/tests/test_h.py")
    ok, said = _stopped_base_world(tmp_path, monkeypatch, "FAILED a/tests/test_g.py::t - assert\n1 failed", files, "FAILED a/tests/test_g.py::t - assert")
    assert ok is not None and "did not run" not in said, "the same file red on the base, in the group that ran, is a known base red"
    (tmp_path / "w2").mkdir()
    ok, said = _stopped_base_world(tmp_path / "w2", monkeypatch, "FAILED b/tests/test_h.py::t - assert\n1 failed", files, "FAILED a/tests/test_g.py::t - assert")
    assert _stopped_base_world.asked[1] == ("b/tests/test_h.py",) and ok is False, "#8091: the base runs the red's own file group, so the red is judged"


def _rerun_world(tmp_path, monkeypatch, row):
    """The real train rung with a tree holding p/tests/test_a.py and test_b.py, whole_tests_rung faked to return `row`."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    cand = _commit_file(r, "a.txt")
    tree = tmp_path / "tree"
    (tree / "p" / "tests").mkdir(parents=True)
    for n in ("test_a.py", "test_b.py"):
        (tree / "p" / "tests" / n).write_text("")
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tree))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "_whole_tests", lambda files, cfg: ("p/tests",))
    asked = []
    monkeypatch.setattr(check_tool, "whole_tests_rung", lambda root, d, cfg, t, files=(): asked.append((d, tuple(files))) or row)
    _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    return lambda only: rung("whole-tests", cand, only=only), asked


def test_a_whole_file_rerun_runs_the_files_in_their_package_and_a_run_of_no_case_is_not_run_never_red(tmp_path, monkeypatch):
    run, asked = _rerun_world(tmp_path, monkeypatch, {"ok": False, "exit_code": 5, "stdout_tail": "no tests ran in 0.01s"})
    ok, said = run(["tests/test_a.py::t1", "tests/test_a.py::t2", "tests/test_b.py::t3"])
    assert asked == [("p/tests", ("tests/test_a.py", "tests/test_b.py"))], "each failing case's whole file once, in the package's own run"
    assert ok is None and "NOT RUN" in said
    ok, said = run(["tests/test_gone.py::t"])
    assert ok is None and "test_gone.py" in said, "a file no dir holds is not run, never read as passing"


def test_a_case_named_bare_by_a_suite_run_from_its_package_is_placed_and_rerun_never_unplaced(tmp_path, monkeypatch):
    """#7729: the builder suite runs from fichero-builder/, so its ids lack the tests/ prefix (`test_a.py::t`); trains
    20261213-021712 and -052427 cancelled on "no whole-tests dir or tree path holds test_security_rung.py"."""
    run, asked = _rerun_world(tmp_path, monkeypatch, {"ok": False, "stdout_tail": "FAILED test_a.py::t - assert\n1 failed in 0.1s"})
    ok, said = run(["test_a.py::t"])
    assert asked == [("p/tests", ("tests/test_a.py",))] and ok is False, said


def test_a_whole_file_rerun_judges_the_selected_cases_only_and_proves_them_passing(tmp_path, monkeypatch):
    """Another case's red is not the selected case's; a selected case missing from cut, timed-out or unreported output is never green."""
    mine = "tests/test_a.py::t2"
    row = {"ok": False, "stdout_tail": f"PASSED {mine}\nFAILED tests/test_a.py::other - assert\n1 failed, 1 passed in 0.1s"}
    run, _ = _rerun_world(tmp_path, monkeypatch, row)
    assert run([mine])[0] is True, "shown passing while another case is red"
    row["stdout_tail"] = "FAILED tests/test_a.py::other - assert\n1 failed in 0.1s"
    assert run([mine])[0] is None, "the selected case never appears: held, not green"
    row["stdout_tail"] = f"FAILED {mine} - assert\n1 failed in 0.1s"
    assert run([mine])[0] is False
    row.update(stdout_tail=f"PASSED {mine}\nFAILED tests/test_a.py::other - assert", timed_out=True)
    assert run([mine])[0] is None, "a timed-out run proves nothing"


def test_concurrent_reruns_share_no_flag(tmp_path):
    """Each run builds its own command: pytest_argv has no process-wide switch for -x."""
    assert not hasattr(check_tool, "KEEP_GOING")
    argv = check_tool.pytest_argv(tmp_path, ["tests/test_a.py"], check_tool.Config(), package="p", report_passed=True)
    assert "-x" not in argv[-1] and "'-rp'" in argv[-1]


def test_a_red_build_rung_names_the_row_that_failed_and_puts_the_compiler_errors_before_any_tail(tmp_path, monkeypatch):
    """train-20261208-042637: build-ios was red on KGGraphFindBar.swift:83 and :90, the findings carried the Mac build's
    "** TEST BUILD SUCCEEDED **" tail, and the worker was told it was red with no error in sight."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)
    cand = _commit_file(r, "a.txt")
    tree = tmp_path / "tree"
    tree.mkdir()
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tree))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a, **k: None)
    err = "fichero/KGGraphFindBar.swift:83:20: error: 'link' is unavailable in iOS\nfichero/KGGraphFindBar.swift:90:20: error: 'link' is unavailable in iOS"
    rows = [{"name": "build", "ok": True, "stdout_tail": "noise\n** TEST BUILD SUCCEEDED **", "stderr_tail": ""},
            {"name": "build-ios", "ok": False, "errors": err, "stdout_tail": "CompileSwift ...\n** BUILD FAILED **", "stderr_tail": ""}]
    monkeypatch.setattr(check_tool, "build", lambda *a, **k: {"ok": False, "stdout_tail": rows[0]["stdout_tail"], "results": rows})
    _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    ok, said = rung("build", cand)
    assert ok is False and said.startswith("build-ios red"), "the rung that failed is named"
    assert said.index("KGGraphFindBar.swift:83") < said.index("BUILD FAILED") and "KGGraphFindBar.swift:90" in said
    assert "TEST BUILD SUCCEEDED" not in said, "the green Mac row's tail is not the findings"


def test_a_runner_fault_benches_every_slot_of_its_machine_for_two_hours_and_a_canary_there_ends_no_down_fact(state, monkeypatch):
    """local.check.swift-runner-benched (2026-12-06 00:10-02:05: the iMac's TCC deny failed gate, gate2, gate3, gate5, gate6 in turn,
    each right after a canary on gate said fit and ended the down fact)."""
    runs = []
    _fake(monkeypatch, _denied(11) + "Executed 11 tests, with 11 failures (0 unexpected)\n** TEST FAILED **\n", False, runs)
    slots = replace(CFG, build_remote="imac:~/g2", build_remotes=("imac:~/g2", "imac:~/g3"))
    assert check_tool.swift_tests(state, replace(slots, build_remotes=("imac:~/g",)))["not_run"]
    assert set(check_tool.swift_benched()) == {"imac"}
    runs.clear()
    out = check_tool.swift_tests(state, slots)
    assert out["not_run"] and out.get("held") and "benched" in out["stdout_tail"] and runs == [], "no other iMac slot builds"
    _fake(monkeypatch, "Executed 3 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **", True, runs)
    assert check_tool.swift_tests(state, replace(slots, build_remotes=("imac:~/g2", "m4:~/g")))["ok"] and runs[-1][0] == "m4:~/g", "the other machine runs"
    check_tool.swift_down_set("imac:~/g", "the runner cannot read its build tree", "t-1")
    check_tool._built_set("imac:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    _canary_run(monkeypatch, "Could not launch FicheroTests", code=65)
    assert check_tool.swift_canary(state, CANARY_CFG, "imac:~/g")["fit"] is False
    assert check_tool.swift_down()["down"] is True, "an unfit canary ends no down fact and lifts no bench (#7325)"
    assert check_tool.swift_benched(time.time() + check_tool.SWIFT_BENCH_S) == {}, "after two hours one real run may go there again"


def test_a_fit_canary_newer_than_the_runner_fault_lifts_the_bench_and_ends_the_down_fact(state, monkeypatch):
    """local.check.swift-runner-benched, local.train.swift-down-holds-app-steps (#7325)."""
    runs = []
    _fake(monkeypatch, _denied(11) + "Executed 11 tests, with 11 failures (0 unexpected)\n** TEST FAILED **\n", False, runs)
    assert check_tool.swift_tests(state, replace(CFG, build_remote="imac:~/g", build_remotes=("imac:~/g",)))["not_run"]
    assert set(check_tool.swift_benched()) == {"imac"}
    check_tool.swift_down_set("imac:~/g", "the runner cannot read its build tree", "t-1")
    check_tool._built_set("imac:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    _canary_run(monkeypatch, "Executed 8 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **")
    assert check_tool.swift_canary(state, CANARY_CFG, "imac:~/g")["fit"] is True
    assert check_tool.swift_benched() == {}, "a fit canary newer than the runner fault lifts the machine's bench"
    assert check_tool.swift_down()["down"] is False, "and ends the down fact: it is a real Swift run there"


def test_a_fit_canary_older_than_the_runner_fault_leaves_the_bench_and_an_unfit_one_keeps_swift_down(state, monkeypatch):
    runs = []
    _fake(monkeypatch, _denied(11) + "Executed 11 tests, with 11 failures (0 unexpected)\n** TEST FAILED **\n", False, runs)
    check_tool._state_json_write(check_tool.SWIFT_CANARY, {"imac:~/g": {"fit": True, "why": "", "at": time.time() - 60, "cases": 8}})
    assert check_tool.swift_tests(state, replace(CFG, build_remote="imac:~/g", build_remotes=("imac:~/g",)))["not_run"]
    assert set(check_tool.swift_benched()) == {"imac"}, "the canary is older than the fault: still benched"
    assert check_tool.swift_benched(time.time() + check_tool.SWIFT_BENCH_S) == {}, "after two hours one real run may go there again"
    check_tool.swift_down_set("imac:~/g", "hung", "t-1")
    check_tool._built_set("imac:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    _canary_run(monkeypatch, "Could not launch FicheroTests", code=65)
    assert check_tool.swift_canary(state, CANARY_CFG, "imac:~/g")["fit"] is False
    assert check_tool.swift_down()["down"] is True and set(check_tool.swift_benched()) == {"imac"}


def test_no_runner_with_a_gui_proof_still_routes_the_swift_unit_tests_to_the_least_loaded_runner(state, monkeypatch):
    """#6589 (2026-12-05 15:34, builder-live 9e04881eb0: every row `gui: false`, train cancelled, swift-down set): the unit tests need no screen."""
    journal.append("runner", **_row("imac:~/g", load=6.0, gui=False, gui_why="the GUI host cannot read its build tree"))
    journal.append("runner", **_row("m4:~/g", load=1.0, gui=False, gui_why="launched but gave no answer of a screen"))
    r = check_tool.routed(CFG, CFG.swift_tests, "swift-tests", rows_only=True)
    assert r.build_remote == "m4:~/g"
    assert check_tool._build_hosts(r) == ("m4:~/g", "imac:~/g"), "the failover list keeps the runners with a row, never 'local'"
    runs = []
    _fake(monkeypatch, "Executed 4 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **", True, runs)
    out = check_tool.swift_tests(state, r)
    assert out["ok"] and not out.get("not_run") and runs and runs[0][0] == "m4:~/g"
    assert check_tool.swift_down() is None


def test_the_unit_tests_keep_the_row_filters_a_host_with_no_row_is_never_kept_and_local_stays_out(state):
    journal.append("runner", **_row("m4:~/g", load=1.0, gui=False, gui_why="no screen"))
    r = check_tool.routed(CFG, CFG.swift_tests, "swift-tests", rows_only=True)
    assert check_tool._build_hosts(r) == ("m4:~/g",), "imac has no row; local is not kept while runners are listed"
    assert r.night_build_remotes == ()
    journal.append("runner", **_row("m4:~/g", reachable=False))
    assert check_tool._build_hosts(check_tool.routed(CFG, CFG.swift_tests, "swift-tests", rows_only=True)) == ()


def test_the_ui_tests_wait_for_a_runner_with_a_gui_proof(state):
    journal.append("runner", **_row("imac:~/g", gui=False, gui_why="denied"))
    journal.append("runner", **_row("m4:~/g", gui=False, gui_why="no screen"))
    assert check_tool._build_hosts(check_tool.routed(CFG, CFG.swift_tests, "ui-smoke", gui=True)) == ()
    journal.append("runner", **_row("imac:~/g", gui=True, gui_why="launched"))
    assert check_tool._build_hosts(check_tool.routed(CFG, CFG.swift_tests, "ui-smoke", gui=True)) == ("imac:~/g",)


def test_a_failed_gui_proof_is_a_runner_alert_and_sets_no_swift_down(state, monkeypatch):
    out = {"text": b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 0\ngui-launch 0 1 tree denied /x/y.swift\n"}
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess([], 0, out["text"], b""))
    row = _probe("imac:~/g")
    assert row["gui"] is False
    alerts = [r for r in journal.read() if r.get("event") == "alert" and r.get("step") == "rung-gui-probe"]
    assert len(alerts) == 1 and "imac:~/g" in alerts[0]["what"]
    assert check_tool.swift_down() is None


def _crash_world(monkeypatch, canary_tails: list, crash_names: list):
    """A fake runner: `_remote_build` answers the canary with the next tail (build-for-testing records fresh products), `_ssh` lists the crash reports."""
    runs, ssh = [], []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None, lock_wait_s=None, clean=False):
        runs.append(" ".join(cmd) + (" CLEAN" if clean else ""))
        if cmd[-1] == "build-for-testing":
            check_tool._built_set(cfg.build_remote, {"sha": "s", "xctestrun": "/d/Build/Products/x.xctestrun"})
            return {"ok": True, "skipped": False, "results": [{"ok": True}]}
        tail = canary_tails.pop(0)
        return {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": tail, "stderr_tail": ""}]}

    def fake_ssh(host, script, timeout_s, stdin=None, probe=False):
        ssh.append(script)
        out = "\n".join(crash_names.pop(0) if crash_names else []) if "DiagnosticReports" in script else ""
        return subprocess.CompletedProcess([], 0, out.encode(), b"")
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "_ssh", fake_ssh)
    return runs, ssh


NO_CASE = "Test runner exited before starting test execution"
GREEN = "Executed 8 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **"


def test_a_crash_of_the_test_host_gets_one_clean_build_and_a_green_canary_means_no_swift_down(state, monkeypatch):
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/Build/Products/x.xctestrun"})
    runs, ssh = _crash_world(monkeypatch, [NO_CASE, GREEN], [[], ["Fichero-2026-12-07.ips"]])
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is True and check_tool.swift_canary_unfit() == {}
    assert not any("rm -rf" in x for x in ssh), "no delete outside the locked script"
    assert runs[1].endswith("build-for-testing CLEAN") and "-derivedDataPath derived" in runs[1]
    (row,) = [x for x in journal.read() if x.get("state") == "swift-canary-clean"]
    assert row["runner"] == "m4:~/g" and row["crash"] == "Fichero-2026-12-07.ips" and row["fit"] is True


def test_a_crash_a_clean_build_and_a_second_crash_leaves_the_runner_unfit(state, monkeypatch):
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/Build/Products/x.xctestrun"})
    _crash_world(monkeypatch, [NO_CASE, NO_CASE], [[], ["Fichero-a.ips"]])
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is False and "did not run a case" in out["why"]
    assert "m4:~/g" in check_tool.swift_canary_unfit()
    (row,) = [x for x in journal.read() if x.get("state") == "swift-canary-clean"]
    assert row["fit"] is False


def test_no_new_crash_report_means_no_clean_build(state, monkeypatch):
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/Build/Products/x.xctestrun"})
    runs, _ = _crash_world(monkeypatch, [NO_CASE], [["Fichero-old.ips"], ["Fichero-old.ips"]])
    assert check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")["fit"] is False
    assert len(runs) == 1 and not [x for x in journal.read() if x.get("state") == "swift-canary-clean"]


def test_a_crash_lookup_that_fails_before_the_run_skips_the_clean_rebuild(state, monkeypatch):
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/Build/Products/x.xctestrun"})
    runs, _ = _crash_world(monkeypatch, [NO_CASE], [])
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess([], 255, b"", b""))
    assert check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")["fit"] is False
    assert len(runs) == 1


def test_remote_build_clean_empties_the_derived_dir_inside_the_locked_script(state, monkeypatch):
    scripts = []
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: scripts.append(argv[-1]) or {"ok": True, "exit_code": 0, "timed_out": False, "stdout_tail": "", "stderr_tail": ""})
    monkeypatch.setattr(check_tool, "_ssh", lambda h, s, t, **k: subprocess.CompletedProcess([], 0, b"/r\n", b""))
    check_tool._remote_build(state, replace(CANARY_CFG, build_remote="m4:~/g"), ("xb", "build-for-testing"), "test", reuse=False, clean=True)
    (script,) = [x for x in scripts if "build-for-testing" in x]
    assert "rm -rf /r/derived/*" in script and script.index("rm -rf /r/derived/*") < script.index("build-for-testing")


def test_a_canary_that_did_not_run_keeps_a_fit_record_newer_than_the_runner_fault(state, monkeypatch):
    """local.check.swift-canary (#7815): fit None says nothing of the runner; it never replaces a newer fit record."""
    rec = {"fit": True, "why": "", "at": time.time() - 60, "cases": 8}
    check_tool._state_json_write(check_tool.SWIFT_CANARY, {"m4:~/g": rec})
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess([], 255, b"", b""))
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: {"ok": False, "skipped": False, "lock_busy": True, "results": [{"stderr_tail": "busy"}]})
    out = check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")
    assert out["fit"] is None
    assert check_tool.swift_canary_read()["m4:~/g"] == rec, "the fit record stands"
    assert [r for r in check_tool.journal.rows() if r.get("state") == "swift-canary"][-1]["fit"] is None, "the attempt is journaled"


def test_a_canary_whose_test_host_ran_no_case_marks_the_runner_stale_for_the_next_test_script(state, monkeypatch):
    """#8028: the next canary or run must not meet the old testmanagerd."""
    check_tool._built_set("m4:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    check_tool.STALE_TEST_HOSTS.clear()
    _canary_run(monkeypatch, "Could not launch FicheroTests", code=65)
    assert check_tool.swift_canary(state, CANARY_CFG, "m4:~/g")["fit"] is False
    assert check_tool.STALE_TEST_HOSTS == {"m4"}


def test_a_runner_fault_bench_starts_a_recovery_canary_at_cooldown_without_a_down_fact(state, monkeypatch):
    """#8259: a runner-fault NOT RUN benches the machine for 2 h unless a fit canary newer than the fault lifts it; the loop tick runs that
    canary (one thread, the due runners only) while the bench holds, not only while a swift-down fact stands."""
    journal.append("check", state="not-run", rung="swift-tests", reason="the test host never connected", runner="imac:~/g", runner_fault=True)
    assert "imac" in check_tool.swift_benched() and check_tool.swift_down() is None
    ran = []
    monkeypatch.setattr(check_tool, "swift_canaries", lambda root, cfg, force=False, cold=False: ran.append((root, cold)) or {})
    monkeypatch.setattr(check_tool, "swift_probe_tick", lambda *a: None)
    check_tool._CANARY_TICK[0] = None
    check_tool.swift_canary_tick(state, CANARY_CFG)
    check_tool._CANARY_TICK[0].join(5)
    assert ran == [(state, True)], "the recovery tick builds cold (#8420)"
    ran.clear()
    journal.append("check", state="swift-tests", rung="swift-tests", ok=True, runner="imac:~/g")  # a real run there lifts the bench
    assert not check_tool.swift_benched()
    check_tool._CANARY_TICK[0] = None
    check_tool.swift_canary_tick(state, CANARY_CFG)
    assert check_tool._CANARY_TICK[0] is None
    assert not ran, "no bench, no down fact: no tick canary"


def test_the_probe_runs_where_a_runner_fault_benched_the_machine_and_a_run_there_lifts_the_bench(state, monkeypatch):
    """#8354: a bench with no kept products had no canary to lift it (fit None forever) and the probe refused to run while benched: a
    healthy iMac stayed out 7200 s. The probe is the one Swift run that goes to a benched machine."""
    runs = []
    _fake(monkeypatch, _denied(11) + "Executed 11 tests, with 11 failures (0 unexpected)\n** TEST FAILED **\n", False, runs)
    assert check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))["not_run"]
    assert set(check_tool.swift_benched()) == {"imac"}
    runs.clear()
    assert check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",))).get("held") and runs == []
    _fake(monkeypatch, "Executed 3 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **", True, runs)
    journal.append("runner", **_row("imac:~/g"))  # #8724: the probe goes only where the router keeps a runner
    rec = check_tool.swift_probe(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert rec["ran"] and runs and runs[0][0] == "imac:~/g"
    assert check_tool.swift_benched() == {}, "the run there is newer than the fault row"


def test_a_bench_without_a_down_fact_still_starts_the_probe(state, monkeypatch):
    calls = _probe_world(monkeypatch, {"ok": True})
    monkeypatch.setattr(check_tool, "swift_benched", lambda now=None: {"imac": "imac:~/g: fault"})
    _probe_tick(now=time.time() + check_tool.SWIFT_PROBE_S)
    assert calls == ["/base"]


def test_cold_recovery_probe_escapes_false_bench(state, monkeypatch):
    """local.check.swift-recovery-needs-no-kept-products (#8420): a failed build dropped the kept products, the canary said "unknown" for
    ever and the bench held the iMac 2 h. A cold canary builds the base for testing first, runs the canary on it, and the executed
    case lifts the bench."""
    journal.append("check", state="not-run", rung="swift-tests", reason="the runner could not build", runner="imac:~/g", runner_fault=True)
    assert "imac" in check_tool.swift_benched() and not check_tool._built_read().get("imac:~/g")
    assert check_tool.swift_canary(state, CANARY_CFG, "imac:~/g")["fit"] is None, "warm canary: no kept products, unknown"
    calls = []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None, lock_wait_s=None):
        calls.append(cmd[-1])
        if cmd[-1] == "build-for-testing":
            check_tool._built_set(cfg.build_remote, {"sha": "s", "xctestrun": "/d/x.xctestrun"})
            return BUILT
        return {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": "Executed 3 tests, with 0 failures (0 unexpected)", "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess([], 255, b"", b"no runner in a test"))
    calls.clear()
    out = check_tool.swift_canary(state, CANARY_CFG, "imac:~/g", cold=True)
    assert out["fit"] is True and calls == ["build-for-testing", "test-without-building"]
    assert check_tool.swift_benched() == {}, "a fit canary newer than the fault lifts the bench"


def test_swift_canary_tick_does_not_launch_base_probe_and_probe_train_in_the_same_tick(state, monkeypatch):
    """local.train.swift-down-probe-train (#8420; 22:39 a 9 min base probe ran beside the canary and a probe train, holding the build lock 552 s):
    the base probe does not start while the canary thread is alive or a train is live; once it starts it has written its record, so
    `swift_probe_train_due` boards no probe train in the same tick."""
    import threading
    from fichero_builder import queue
    check_tool.swift_down_set("imac:~/g", "hung", "train-0")
    d = check_tool.swift_down()
    check_tool._swift_down_write({**d, "since": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 25 * 60))})
    monkeypatch.setattr(check_tool, "build_lock_free", lambda cfg: True)
    gate, probes = threading.Event(), []
    monkeypatch.setattr(check_tool, "swift_canaries", lambda root, cfg, force=False, cold=False: gate.wait(10) and {})
    monkeypatch.setattr(check_tool, "swift_probe", lambda root, cfg: probes.append(1) or gate.wait(10))
    monkeypatch.setattr(queue, "train_running", lambda: False)
    check_tool._CANARY_TICK[0] = check_tool._PROBE_TICK[0] = None
    check_tool.swift_canary_tick(state, CANARY_CFG)
    assert check_tool._CANARY_TICK[0].is_alive() and not probes and check_tool._PROBE_TICK[0] is None, "the canary runs: no base probe beside it"
    gate.set()
    check_tool._CANARY_TICK[0].join(5)
    gate.clear()
    monkeypatch.setattr(queue, "train_running", lambda: True)
    check_tool.swift_canary_tick(state, CANARY_CFG)
    check_tool._CANARY_TICK[0].join(0.1)
    assert check_tool._PROBE_TICK[0] is None, "a train is live: no base probe"
    gate.set()
    check_tool._CANARY_TICK[0].join(5)
    gate.clear()
    monkeypatch.setattr(queue, "train_running", lambda: False)
    assert check_tool.swift_probe_train_due(20, 0, 1) == "nothing else can board", "the control: a probe train is due before the base probe starts"
    monkeypatch.setattr(check_tool, "swift_canaries", lambda root, cfg, force=False, cold=False: {})
    check_tool.swift_canary_tick(state, CANARY_CFG)
    check_tool._CANARY_TICK[0].join(5)
    check_tool.swift_probe_tick(state, CANARY_CFG)
    assert probes and check_tool._PROBE_TICK[0].is_alive()
    assert check_tool.swift_probe_train_due(20, 0, 1) == "", "the base probe wrote its record at its start: no probe train in the same tick"
    gate.set()
    check_tool._PROBE_TICK[0].join(5)


def _hold(reason):
    journal.append("check", state="not-run", rung="swift-tests", runner="", reason=reason)


def test_a_fit_canary_clears_swift_down_after_a_canary_hold(state):
    """local.train.swift-down-probe-train (#8422, #8420): 04:21 a canary hold, 04:25 a fit canary (9 cases), and Swift stayed down 26 minutes."""
    _hold("no Swift runner passed its canary: imac: the test host did not connect")
    assert check_tool.swift_held_lately().startswith("no Swift runner passed its canary")
    check_tool.swift_down_set("", "no Swift runner passed its canary", "t-1")
    check_tool._swift_canary_record("imac:~/g", {"fit": True, "why": "", "cases": 9, "at": time.time()})
    assert check_tool.swift_held_lately() == "", "a fit canary after the hold ends the hold: the probe may run now"
    assert check_tool.swift_down()["down"] is False, "and the down fact ends at once"


def test_a_fit_canary_before_a_canary_hold_and_an_unfit_one_after_it_leave_the_hold(state):
    check_tool._swift_canary_record("imac:~/g", {"fit": True, "why": "", "cases": 9, "at": time.time()})
    _hold("no Swift runner passed its canary: imac: x")
    assert check_tool.swift_held_lately()
    check_tool._swift_canary_record("imac:~/g", {"fit": False, "why": "unfit", "cases": 0, "at": time.time()})
    assert check_tool.swift_held_lately()


def test_a_fit_canary_does_not_end_a_no_build_runner_fits_hold(state):
    _hold("no build runner fits the Swift tests (no runner row with a usable GUI session); never this Mac")
    check_tool.swift_down_set("", "no build runner fits the Swift tests", "t-1")
    check_tool._swift_canary_record("imac:~/g", {"fit": True, "why": "", "cases": 9, "at": time.time()})
    assert check_tool.swift_held_lately().startswith("no build runner fits")
    assert check_tool.swift_down()["down"] is True


def test_swift_probe_passes_swift_smoke_not_empty_whole_plan(state, monkeypatch):
    """local.check.swift-probe-uses-smoke (#8422): the 02:42 recovery probe ran the whole plan (5210 tests, 1398 s). It runs the smoke
    suites, falls back to the canary suite, and a run that executed cases turns down into recovering without a green toward SWIFT_UP_GREENS."""
    check_tool._swift_down_write({"down": True, "since": "2026-12-22T02:00:00", "runner": "m4:~/g", "reason": "x", "train": "t", "greens": 0})
    runs = []
    _fake_seq(monkeypatch, ["Executed 3 tests, with 0 failures (0 unexpected)\n"] * 2, runs)
    cfg = replace(CFG, swift_test_target="FicheroTests", swift_smoke=("FicheroTests/SmokeTests",), swift_canary=("CanaryTests",))
    for h in ("imac:~/g", "m4:~/g"):  # #8724: the probe goes only where the router keeps a runner
        journal.append("runner", **_row(h))
    rec = check_tool.swift_probe(state, cfg)
    assert rec["ran"] and runs == [["-only-testing:FicheroTests/SmokeTests"]]
    assert check_tool.swift_down() == {"down": False, "since": "2026-12-22T02:00:00", "runner": "m4:~/g", "reason": "x", "train": "t", "greens": 0}, \
        "recovering, no green credited"
    runs.clear()
    check_tool.swift_probe(state, replace(cfg, swift_smoke=()))
    assert runs == [["-only-testing:FicheroTests/CanaryTests"]], "no smoke set: the canary suite"

def test_a_newer_row_that_ran_nothing_does_not_erase_a_machines_earlier_runner_fault_but_a_real_run_does(state):
    """Codex 2026-12-19: the latest runner row per machine decided the bench, so a later NOT RUN with no runner fault (another slot,
    a missing result) lifted a genuine fault. Only a real run or a fit canary newer than the fault lifts it."""
    row = dict(rung="swift-tests", runner="imac:~/g", state="not-run")
    journal.append("check", **row, runner_fault=True, reason="TCC deny")
    journal.append("check", **{**row, "runner": "imac:~/g2"}, reason="no result")
    assert set(check_tool.swift_benched()) == {"imac"}, "a newer non-executing row leaves the fault standing"
    journal.append("check", **{**row, "runner": "imac:~/g3", "state": "red"})
    assert check_tool.swift_benched() == {}, "a real run there lifts it"


def test_a_runner_fault_row_with_a_malformed_timestamp_benches_nothing_and_raises_nothing(state):
    journal.append("check", rung="swift-tests", runner="imac:~/g", state="not-run", runner_fault=True, reason="x", ts="not a time")
    assert check_tool.swift_benched() == {}


def test_a_runner_the_train_marks_dead_keeps_the_trains_reason_for_the_next_rungs_not_run(state, monkeypatch):
    """#8559 review: train.mark_infra (here a stuck Swift run in an infra train) marks its runner dead; the reason must survive to the
    next rung, which refuses the runner as "marked down: <reason>" and names it in its NOT RUN, never "no reason was recorded"."""
    from fichero_builder import runner_wait
    r, pinned, base = _repo(state)
    monkeypatch.setattr(runner_wait, "WHY", {})
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False, rows_only=False: cfg)
    monkeypatch.setattr(check_tool, "contract_types", lambda *a: None)
    monkeypatch.setattr(check_tool, "swift_tests", lambda tree, cfg, only=(), timeout_s=None: {"ok": False, "skipped": False, "not_run": True, "stuck": "idle",
                        "results": [], "stdout_tail": "NOT RUN: the Swift tests stopped: idle; waits on: pid 9 U 0.4% ld"})
    rung = train.real_runners(r, "integration", str(pinned), "t-1", base=base, infra=True, deadline=time.time() + 3600)[1]
    assert rung("swift-tests", base, only=["FicheroTests/ATests"])[0] is False
    (dead,) = check_tool._DEAD
    assert "waits on: pid 9" in runner_wait.WHY.get(dead, ""), runner_wait.WHY
    cfg = check_tool.Config(remote=dead, remotes=(dead,))
    assert check_tool.refusal(cfg, dead, {}, time.time(), need_row=False).startswith("marked down: NOT RUN: the Swift tests stopped")
    assert "waits on: pid 9" in runner_wait.why([dead], [])


def test_rung_selection_reads_the_merged_candidates_diff_not_the_union_of_the_heads(tmp_path, monkeypatch):
    """local.train.files-are-the-candidates-diff (#8758): the merge changes a file no head does; selection sees `git diff base..candidate`."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r, pinned, base = _repo(tmp_path)

    def g(*a):
        return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
    g("checkout", "-q", "-b", "h")
    (r / "a.md").write_text("a")
    g("add", ".")
    g("commit", "-qm", "head")
    head = g("rev-parse", "HEAD")
    g("checkout", "-q", "-b", "c", base)
    (r / "gen.txt").write_text("rebaked")
    g("add", ".")
    g("commit", "-qm", "candidate")
    cand = g("rev-parse", "HEAD")
    monkeypatch.setattr(train, "git_merge", lambda *a, **k: (cand, None))
    seen = []
    monkeypatch.setattr(train, "names_for", lambda files, *a, **k: seen.append(files) or ["guards"])
    merge, _rung, rungs_for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    assert merge([head])[0] == cand
    rungs_for([head])
    assert seen == [["gen.txt"]]
