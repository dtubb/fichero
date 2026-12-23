"""dev-workflows.runner-failover (owner 2026-12-01): the build runners are a list tried in order; the Swift tests never turn red because
a runner is unreachable: the next runner takes them (never this Mac: test_selftest.py), else the train is held (cancelled, every step waits
again) with one alert."""
from __future__ import annotations

from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal, train

GREEN = {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": "Executed 3 tests, with 0 failures", "stderr_tail": ""}]}
CFG = check_tool.Config(swift_tests=("xb", "test"), build_remote="imac:~/g", build_remotes=("m4:~/g", "imac:~/g"))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _remote(monkeypatch, up: dict, tried: list):
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        tried.append(cfg.build_remote)
        return up.get(cfg.build_remote)
    monkeypatch.setattr(check_tool, "_remote_build", rb)


def test_build_remotes_is_a_list_the_single_key_still_reads(tmp_path):
    (tmp_path / "harness.toml").write_text('[check]\nbuild_remotes = ["m4:~/g", "imac:~/g", "local"]\nbuild_remote = "m4:~/g"\nlocal_fallback = true\n')
    c = check_tool.load(tmp_path)
    assert c.build_remotes == ("m4:~/g", "imac:~/g", "local") and c.local_fallback
    assert check_tool._build_hosts(check_tool.Config(build_remote="a:~/g")) == ("a:~/g",)
    assert check_tool._build_hosts(check_tool.Config()) == ()


def test_swift_tests_use_the_next_build_runner_when_the_first_is_unreachable_never_not_run(state, monkeypatch):
    tried = []
    _remote(monkeypatch, {"imac:~/g": GREEN}, tried)
    r = check_tool.swift_tests(state, CFG)
    assert r["ok"] and not r.get("not_run")
    assert tried == ["m4:~/g", "imac:~/g", "imac:~/g"], "build-for-testing falls to the iMac, and the tests run on the same runner"


def test_every_build_runner_down_is_a_held_not_run_with_one_alert_across_ticks(state, monkeypatch):
    tried = []
    _remote(monkeypatch, {}, tried)
    a = check_tool.swift_tests(state, CFG)
    b = check_tool.swift_tests(state, CFG)
    assert a["not_run"] and a["runner_down"] and not a["ok"] and b["runner_down"]
    assert len([x for x in journal.read() if x.get("event") == "alert"]) == 1


def test_local_runs_the_swift_tests_only_when_the_list_names_no_runner_and_local_fallback_is_on(state, monkeypatch):
    """Owner 2026-12-03: the app build and the Swift tests never run on this Mac while [check].build_remotes names a runner."""
    tried, here = [], []
    real_here = check_tool._swift_here
    _remote(monkeypatch, {}, tried)
    monkeypatch.setattr(check_tool, "_swift_here", lambda root, cfg, cmd, t: here.append(cmd[-1]) or GREEN)
    r = check_tool.swift_tests(state, replace(CFG, build_remotes=("m4:~/g", "local"), local_fallback=True))
    assert r["not_run"] and r["runner_down"] and not r["ok"] and tried == ["m4:~/g"] and here == [], "a runner is named: never here"
    cfg = replace(CFG, build_remote="", build_remotes=("local",), local_fallback=True)
    assert check_tool.swift_tests(state, cfg)["ok"] and here == ["build-for-testing", "test-without-building"]
    assert real_here(state, replace(cfg, local_fallback=False), ("x",), None) is None, "never unless [check].local_fallback is on"


def test_a_train_whose_swift_rung_was_held_ends_swift_held_and_every_step_waits_again(state):
    def rung(name, cand, only=()):
        rung.last = {}
        return (None, "no build runner reachable") if name == "swift-tests" else (True, "ok")
    rung.last = {}
    for side in (False, True):  # side_by_side: the other chain resets `rung.last` while the Swift chain runs
        res = train.run_train([{"key": "a", "head": "h1"}, {"key": "b", "head": "h2"}], merge=lambda heads: ("c", {}), rung=rung,
                              rungs_for=lambda h: ["unit", "swift-tests"], tid="t1", side_by_side=side)
        assert res.result == "swift-held" and res.again == ["a", "b"] and not res.back


def test_a_down_smoke_machine_falls_to_the_next_with_a_gui_then_local_and_the_preflight_stays_quiet(tmp_path, monkeypatch):
    from fichero_builder import nightly
    base = nightly.Cfg((23, 30), (1, 0), "local", "local", "imac", "dev", 14336, 90, ("m4",))
    assert nightly.resolve_smoke(base, lambda m: m == "m4").smoke_machine == "m4"
    assert nightly.resolve_smoke(base, lambda m: m == "imac").smoke_machine == "imac"
    assert nightly.resolve_smoke(base, lambda m: False).smoke_machine == "local"
    assert nightly.resolve_smoke(replace(base, smoke_fallbacks=()), lambda m: False).smoke_machine == "imac", "no list, no move"
    assert nightly.resolve_smoke(replace(base, build_machine="imac"), lambda m: False).smoke_machine == "imac", "a remote build machine is not moved"
    assert nightly.load({"nightly": {"no_new_steps_at": "23:30", "freeze_at": "01:00", "check_runner": "local", "build_machine": "local", "smoke_machine": "imac",
                                     "publish": "dev", "check_footprint_mb": 1, "smoke_fallbacks": ["m4"]}}).smoke_fallbacks == ("m4",)
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "find_project_python.sh").write_text("echo /v/bin/python")
    monkeypatch.setenv("FICHERO_NIGHTLY_TEXT_TO", "x")
    assert nightly.preflight(tmp_path, base, {}, which=lambda s: (255, "timed out") if s.startswith("ssh imac") else (0, "3.12")) == []


def test_between_the_night_hours_the_night_runners_come_first():
    cfg = check_tool.Config(build_remotes=("m4:~/g", "local"), night_hours=(22, 7), night_build_remotes=("local", "m4:~/g"))
    assert check_tool._build_hosts(cfg, hour=23) == check_tool._build_hosts(cfg, hour=3) == ("local", "m4:~/g")
    assert check_tool._build_hosts(cfg, hour=12) == ("m4:~/g", "local")
    assert check_tool._build_hosts(replace(cfg, night_hours=()), hour=23) == ("m4:~/g", "local")


def test_the_not_run_retry_uses_the_other_runner_of_build_remotes_and_a_held_search_rung_holds_the_train(state):
    cfg = check_tool.Config(build_remote="imac:~/g", build_remotes=("imac:~/g", "m4:~/g"))
    other = check_tool.other_runner(cfg)
    assert other == "m4:~/g"
    assert check_tool._build_hosts(replace(cfg, build_remote=other, build_remotes=(other,), night_build_remotes=())) == ("m4:~/g",)

    def rung(name, cand, only=()):
        return None, "no build runner reachable"
    rung.last = {}
    res = train.Result(id="t", steps=["a"])
    res.landed = ["a"]
    out = train.search(res, [{"key": "a", "head": "h1"}], ["A.b()"], lambda heads: ("c", {}), rung, lambda *a: True)
    assert out.result == "cancelled" and out.again == ["a"] and not out.back and out.rungs[-1]["held"]


def test_the_swift_run_never_goes_to_a_check_runner_build_remotes_left_out(monkeypatch):
    """2026-12-06 22:54: the least-loaded check runner (the M4, not in [check].build_remotes) took the train's Swift tests."""
    from dataclasses import replace
    from fichero_builder import check_tool
    cfg = replace(check_tool.Config(), build_remote="imac:~/fichero-gate", build_remotes=("imac:~/fichero-gate",),
                  remote=("imac:~/fichero-gate", "m4:~/fichero-gate"))
    monkeypatch.setattr(check_tool, "route", lambda *a, **k: "m4:~/fichero-gate")
    monkeypatch.setattr(check_tool, "_owned", lambda cfg: ())
    out = check_tool.routed(cfg, ("xcodebuild",), "swift-tests")
    assert out.build_remote != "m4:~/fichero-gate"


def test_the_one_retry_stays_on_the_one_listed_build_runner():
    """2026-12-07 00:49: with build_remotes the iMac alone, the train's retry went to the Pro tester (a check runner) and held."""
    from dataclasses import replace
    from fichero_builder import check_tool
    cfg = replace(check_tool.Config(), build_remote="imac:~/fichero-gate", build_remotes=("imac:~/fichero-gate",),
                  remote=("imac:~/fichero-gate", "pro-tester:~/fichero-gate"))
    assert check_tool.other_runner(cfg) == "imac:~/fichero-gate"
    assert check_tool.other_runner(cfg, skip={"imac:~/fichero-gate"}) == ""


CRASHED = {"ok": False, "skipped": False, "results": [{"name": "test", "ok": False, "exit_code": 65, "stdout_tail": "Executed 0 tests\n** TEST EXECUTE FAILED **\nthe test host did not run a case", "stderr_tail": ""}]}
UNFIT = {"fit": False, "why": "the test host crashed before connecting", "at": 1.0, "cases": 0}


def _by_host(monkeypatch, rows: dict, tried: list):
    """`rows`: runner -> the row of its build-for-testing (every command there), or its (build, test) pair; a missing runner is unreachable."""
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None, **kw):
        tried.append((cfg.build_remote, cmd[-1]))
        row = rows.get(cfg.build_remote)
        return row[cmd[-1] == "test-without-building"] if isinstance(row, tuple) else row
    monkeypatch.setattr(check_tool, "_remote_build", rb)


def test_a_canary_unfit_runner_is_left_out_and_the_fit_one_runs_the_tests_in_fact(state, monkeypatch):
    """#8422 (train-20261222-124730): an unfit iMac and a fit Pro: the Pro executes the tests, the result is not NOT RUN."""
    check_tool._state_json_write(check_tool.SWIFT_CANARY, {"imac:~/g": UNFIT})
    tried = []
    _by_host(monkeypatch, {"m4:~/g": GREEN}, tried)
    r = check_tool.swift_tests(state, CFG)
    assert r["ok"] and not r.get("not_run") and {h for h, _ in tried} == {"m4:~/g"}, "the unfit runner is never asked"


def test_a_test_host_that_never_ran_a_case_goes_to_the_other_runner_in_the_same_call_and_never_back(state, monkeypatch):
    tried = []
    _by_host(monkeypatch, {"imac:~/g": (GREEN, CRASHED), "m4:~/g": GREEN}, tried)
    r = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g", "m4:~/g")))
    assert r["ok"] and not r.get("not_run"), "the Pro ran the tests after the iMac's host crashed"
    assert [h for h, c in tried if c == "test-without-building"] == ["imac:~/g", "m4:~/g"], "one try on each, the iMac not asked again"


def test_an_unfit_runner_and_an_unreachable_one_hold_with_both_reasons(state, monkeypatch):
    check_tool._state_json_write(check_tool.SWIFT_CANARY, {"imac:~/g": UNFIT})
    tried = []
    _by_host(monkeypatch, {}, tried)
    r = check_tool.swift_tests(state, CFG)
    assert r["not_run"] and not r["ok"] and r.get("held") and {h for h, _ in tried} == {"m4:~/g"}
    assert "imac:~/g" in r["held"] and "crashed before connecting" in r["held"] and "m4:~/g" in r["held"], r["held"]



def test_a_probe_that_fails_over_to_the_other_runner_credits_no_green(state, monkeypatch):
    """local.check.swift-probe-uses-smoke: credit_green=False survives the hand-off to another runner, so the probe never counts toward SWIFT_UP_GREENS."""
    check_tool._swift_down_write({"down": True, "runner": "imac:~/g", "since": "t", "reason": "x"})
    tried = []
    _by_host(monkeypatch, {"imac:~/g": (GREEN, CRASHED), "m4:~/g": GREEN}, tried)
    r = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g", "m4:~/g")), ("S/t",), bypass_bench=True, credit_green=False)
    assert r["ok"] and [h for h, c in tried if c == "test-without-building"] == ["imac:~/g", "m4:~/g"], "it did fail over"
    assert (check_tool.swift_down() or {}).get("greens", 0) == 0, "the probe's green on the second runner is not credited"
