"""local.flow.one-router (#6589, manager msg-5/6/7 2026-12-01): the check rungs and the CLI
`builder run -- <cmd>` (msg-6) ask one function where a command runs: a light one in place, a heavy one on the least-loaded runner
that fits (load, memory, disk, swap), one `route` row each."""
from __future__ import annotations

import os
import plistlib
import subprocess
import time
from dataclasses import replace


import pytest

from fichero_builder import budget, check_tool, journal
from fichero_builder.check_tool import Config

THREE = Config(remote="air:~/g", remotes=("air:~/g", "imac:~/g", "m4:~/g"))


def _probe(*a, **k):
    check_tool.GUI_PROOFS.clear()  # these tests probe one host again expecting a new launch; a stood proof is in test_shortcut_runners
    return check_tool.probe_runner(*a, **k)


def _row(name, **kw):
    return {"runner": name, "reachable": True, "cores": 8, "load": 2.0, "free_ram_gb": 10.0, "free_gb": 50.0, "swap_mb": 0.0, "at": 1000.0, **kw}


@pytest.mark.parametrize("argv,heavy", [
    (["swift", "build"], True),
    (["swift", "test", "--filter", "X"], True),
    (["xcodebuild", "-scheme", "Fichero"], True),
    (["python", "-m", "pytest", "-q"], True),
    (["/v/bin/python", "-m", "pytest", "-q", "tests/a.py", "tests/b.py"], True),
    (["env", "PYTHONPATH=.", "pytest", "tests/"], True),
    (["python", "-m", "pytest", "-q", "tests/test_route.py"], False),
    (["pytest", "-q", "-k", "writers", "tests/test_route.py::test_x"], False),
    (["ruff", "check", "a.py"], False),
    (["git", "status"], False),
    (["swift", "--version"], False),
])
def test_heavy_is_swift_build_or_test_xcodebuild_and_a_pytest_over_more_than_one_file(argv, heavy):
    assert check_tool.heavy(argv) is heavy


def test_a_heavy_command_goes_to_the_least_loaded_runner_that_fits_a_light_one_runs_in_place():
    rows = {"air:~/g": _row("air:~/g", load=6.0), "imac:~/g": _row("imac:~/g", load=1.0), "m4:~/g": _row("m4:~/g", load=3.0)}
    assert check_tool.where(["git", "status"], THREE, rows, 1010.0) == ("", "light: runs in place")
    place, why = check_tool.where(["swift", "build"], THREE, rows, 1010.0)
    assert place == "imac:~/g" and "least loaded" in why
    rows["imac:~/g"] = _row("imac:~/g", load=1.0, swap_mb=budget.SWAP_MB_MAX + 1)
    assert check_tool.where(["swift", "build"], THREE, rows, 1010.0)[0] == "m4:~/g", "a swapping runner does not fit"
    assert check_tool.where(["swift", "build"], THREE, rows, 1010.0, busy={"m4:~/g"})[0] == "air:~/g", "a busy runner goes last"
    assert check_tool.where(["swift", "build"], THREE, rows, 1010.0 + check_tool.ROUTE_ROW_S)[0] == "", "stale rows: none fits"
    place, why = check_tool.where(["swift", "build"], THREE, {}, 1010.0)
    assert place == "" and "no runner fits" in why
    assert check_tool.where(["git", "status"], THREE, rows, 1010.0, heavy_=True)[0] == "m4:~/g", "a rung is heavy by its caller"


def test_route_writes_one_row_per_decision_from_the_latest_runner_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    journal.append("runner", **_row("air:~/g", load=6.0))
    journal.append("runner", **_row("imac:~/g", load=7.0))
    journal.append("runner", **_row("air:~/g", load=0.5))
    assert check_tool.route(["swift", "build"], THREE, kind="run") == "air:~/g"
    assert check_tool.route(["git", "status"], THREE, kind="run") == ""
    rows = [r for r in journal.read() if r["event"] == "route"]
    assert [(r["kind"], r["where"], r["heavy"]) for r in rows] == [("run", "air:~/g", True), ("run", "here", False)]
    assert rows[0]["cmd"] == "swift build" and "least loaded" in rows[0]["why"]


def test_a_check_rung_runs_first_on_the_runner_the_router_picks(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    check_tool._DOWN.clear(), check_tool._DEAD.clear(), check_tool._ALERTED.clear()
    monkeypatch.setattr(check_tool, "HELD", {0})
    check_tool.SLOT[0] = 0
    ran = []
    monkeypatch.setattr(check_tool, "_remote_run", lambda name, argv, root, t, cfg, extra, cwd, remote="": ran.append(remote) or
                        {"ok": True, "exit_code": 0, "remote": remote})
    for n, load in (("air:~/g", 6.0), ("imac:~/g", 5.0), ("m4:~/g", 0.5)):
        journal.append("runner", **_row(n, load=load))
    check_tool._run("pytest", ["python", "-m", "pytest", "tests/a.py"], tmp_path, 5, THREE, remote=True)
    assert ran == ["m4:~/g"], "the slot's own runner (air) was the ring's first; the router's pick runs it"
    rows = [r for r in journal.read() if r["event"] == "route"]
    assert len(rows) == 1 and rows[0]["kind"] == "pytest" and rows[0]["where"] == "m4:~/g"


def test_the_runner_probe_reads_the_swap_in_use_and_a_row_without_it_is_unreachable(monkeypatch):
    out = {"text": b"8\n2.5\n10.0\n50\n2\n1.0\n"}  # the probe's six lines: the gate dir and /tmp apart (#7193), swap in GiB
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    row = _probe("imac:~/g")
    assert row["reachable"] and row["swap_mb"] == 1024.0 and row["load"] == 2.5
    out["text"] = b"8\n2.5\n10.0\n50\n"
    assert _probe("imac:~/g")["reachable"] is False


def test_a_runner_with_old_swap_and_normal_memory_pressure_fits_and_one_under_pressure_or_growing_does_not(monkeypatch):
    """#7762: swap over SWAP_MB_MAX refuses a runner only with memory pressure, growth since its row before, or over SWAP_MB_HARD.
    The probe reads the pressure level and the growth against the last row."""
    over = budget.SWAP_MB_MAX + 307
    assert check_tool.runner_unfit(_row("imac:~/g", swap_mb=over, pressure="normal", swap_grew_mb=0.0), THREE) == ""
    assert "memory pressure warn" in check_tool.runner_unfit(_row("imac:~/g", swap_mb=over, pressure="warn", swap_grew_mb=0.0), THREE)
    assert "grew" in check_tool.runner_unfit(_row("imac:~/g", swap_mb=over, pressure="normal", swap_grew_mb=600.0), THREE)
    assert "hard bound" in check_tool.runner_unfit(_row("imac:~/g", swap_mb=budget.SWAP_MB_HARD + 1, pressure="normal", swap_grew_mb=0.0), THREE)
    assert check_tool.runner_unfit(_row("imac:~/g", pressure="critical"), THREE) == "memory pressure critical"
    out = {"text": b"8\n2.5\n10.0\n50\n2\n4.5\nwk wk 0 1\nsysfree 90\npressure 1\n"}
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    row = _probe("imac:~/g", last={"swap_mb": 4096.0, "at": time.time()})
    assert (row["pressure"], row["swap_grew_mb"]) == ("normal", 512.0) and "grew" in check_tool.runner_unfit(row, THREE)
    row = _probe("imac:~/g", last={"swap_mb": 4608.0, "at": time.time()})
    assert row["swap_grew_mb"] == 0.0 and check_tool.runner_unfit(row, THREE) == "", "steady swap, normal pressure: the runner fits"
    assert _probe("imac:~/g")["swap_grew_mb"] is None, "no row before: no growth reading"
    assert "pressure $(sysctl -n kern.memorystatus_vm_pressure_level)" in check_tool.PROBE


def test_a_runner_outside_its_hours_gives_no_slot_takes_no_route_and_no_swift_run(monkeypatch):
    """local.flow.runner-hours (#7762): `[check].runner_hours` names a host's window in local time (it may pass midnight); outside it
    the runner counts no ladder slot, the router and the slot ring leave it out, and it is no build host. A host not named always fits."""
    cfg = replace(THREE, runner_hours={"m4": "21:00-07:00"}, build_remotes=("imac:~/g", "m4:~/g"))
    noon, night, early = (time.mktime((2026, 12, 14, h, 30, 0, 0, 0, -1)) for h in (12, 23, 6))
    assert check_tool.out_of_hours(cfg, "m4:~/g", noon) == "outside its hours 21:00-07:00"
    assert check_tool.out_of_hours(cfg, "m4:~/g", night) == "" and check_tool.out_of_hours(cfg, "m4", early) == ""
    assert check_tool.out_of_hours(cfg, "imac:~/g", noon) == "", "a host with no hours is always in them"
    rows = {n: _row(n, at=noon) for n in ("air:~/g", "imac:~/g", "m4:~/g")}
    n, why = check_tool.runner_slots(rows, replace(cfg, parallel=8), noon + 1, 30.0)
    assert n == 2 and why["m4:~/g"] == "outside its hours 21:00-07:00"
    rows = {n: _row(n, at=night) for n in rows}
    assert check_tool.runner_slots(rows, replace(cfg, parallel=8), night + 1, 30.0)[0] == 3
    loaded = {n: _row(n, at=night, load=99.0) for n in rows}
    assert check_tool.runner_slots(loaded, replace(cfg, parallel=8), night + 1, 30.0)[0] == 1, "every runner over its load: one ladder"
    n, why = check_tool.runner_slots(loaded, replace(cfg, parallel=8, slots_min=3), night + 1, 30.0)
    assert n == 3 and all("load 99" in w for w in why.values()), "#7762: `slots_min` is a floor under the count; the reasons still say why none counts"
    assert check_tool.runner_slots(loaded, replace(cfg, parallel=2, slots_min=3), night + 1, 30.0)[0] == 2, "`parallel` stays the ceiling"
    rows = {n: _row(n, at=noon, load=9.0 if n != "m4:~/g" else 0.1) for n in rows}
    assert check_tool.where(["swift", "build"], cfg, rows, noon + 1)[0] != "m4:~/g", "the idlest runner, outside its hours, is not picked"
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {})
    monkeypatch.setattr(check_tool.time, "time", lambda: noon)
    assert check_tool._build_hosts(cfg) == ("imac:~/g",) and check_tool._ring(cfg) == ("air:~/g", "imac:~/g")
    assert check_tool._build_hosts(replace(cfg, build_remotes=("m4:~/g",))) == ("m4:~/g",), "the only build host stays: never NOT RUN for the clock alone"
    monkeypatch.setattr(check_tool.time, "time", lambda: night)
    assert check_tool._build_hosts(cfg) == ("imac:~/g", "m4:~/g") and len(check_tool._ring(cfg)) == 3


def test_runner_hours_that_do_not_read_refuse_the_rules(tmp_path):
    (tmp_path / "harness.toml").write_text('[check]\nrunner_hours = { m4 = "9pm-7am" }\n')
    with pytest.raises(ValueError, match="runner_hours"):
        check_tool.load(tmp_path)
    (tmp_path / "harness.toml").write_text('[check]\nrunner_hours = { m4 = "21:00-07:00" }\n')
    assert check_tool.load(tmp_path).runner_hours == {"m4": "21:00-07:00"}


def _ran(tmp_path):
    return [r for r in journal.read() if r["event"] == "ran"]


def test_builder_run_runs_a_light_command_in_place_and_passes_its_exit_code(tmp_path, monkeypatch):
    """msg-6: `builder run -- <cmd>`: the builder decides; a light command runs here, its exit code is the CLI's."""
    from fichero_builder import __main__ as cli
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(check_tool, "pinned_root", lambda root: tmp_path)
    monkeypatch.setattr(check_tool, "load", lambda root: THREE)
    assert cli.main(["run", "--", "sh", "-c", "exit 3"]) == 3
    assert [(r["kind"], r["where"]) for r in journal.read() if r["event"] == "route"] == [("run", "here")]
    assert [(r["where"], r["exit_code"]) for r in _ran(tmp_path)] == [("here", 3)]


def test_builder_run_sends_a_heavy_command_to_the_router_pick_with_the_runner_python(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    for n, load in (("air:~/g", 6.0), ("imac:~/g", 0.5)):
        journal.append("runner", **_row(n, load=load, at=__import__("time").time()))
    sent, dropped = [], []
    monkeypatch.setattr(check_tool, "_remote_run", lambda name, argv, root, t, cfg, extra, cwd, remote="": sent.append((remote, argv)) or
                        {"exit_code": 1, "ok": False, "stdout_tail": "1 failed", "stderr_tail": "", "remote": "imac", "runner": remote})
    monkeypatch.setattr(check_tool, "_drop_remote", lambda cfg: dropped.append(1))
    assert check_tool.run_routed(["python", "-m", "pytest", "-q"], tmp_path, THREE) == 1
    assert sent == [("imac:~/g", [check_tool._py(THREE), "-m", "pytest", "-q"])], "the python word becomes the one the runner swaps"
    assert dropped == [1], "the shipped copy is removed after"
    assert [(r["where"], r["exit_code"]) for r in _ran(tmp_path)] == [("imac:~/g", 1)]


def test_builder_run_runs_here_under_the_heavy_lock_when_the_picked_runner_is_down(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    journal.append("runner", **_row("imac:~/g", load=0.5, at=__import__("time").time()))
    monkeypatch.setattr(check_tool, "_remote_run", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "_drop_remote", lambda cfg: None)
    held = []
    real = journal.heavy
    monkeypatch.setattr(journal, "heavy", lambda what, **k: held.append(what) or real(what, **k))
    stub = tmp_path / "pytest"
    stub.write_text("#!/bin/sh\nexit 4\n")
    stub.chmod(0o755)
    assert check_tool.run_routed([str(stub), "tests/"], tmp_path, THREE) == 4
    assert held and [(r["where"], r["exit_code"]) for r in _ran(tmp_path)] == [("here", 4)]


def test_the_build_rung_and_the_trains_swift_tests_go_where_the_router_picks(tmp_path, monkeypatch):
    """msg-7: every Mac runner has Xcode, and a build or Swift rung asks the same router (one `route` row a decision); with no runner
    that fits it keeps [check].build_remote, and the train's one retry goes to another runner than the routed one."""
    import time
    from dataclasses import replace
    monkeypatch.setattr(journal, "STATE", tmp_path)
    for n, load in (("air:~/g", 6.0), ("imac:~/g", 5.0), ("m4:~/g", 0.5)):
        journal.append("runner", **_row(n, load=load, at=time.time()))
    cfg = replace(THREE, build=("xcode" + "build", "build"), build_paths=("Fichero/",), build_remote="air:~/g", swift_tests=("xcode" + "build",),
                  build_remotes=("air:~/g", "imac:~/g", "m4:~/g"))  # 2026-12-07: the router picks only among build_remotes (owner: Swift where they say)
    on = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, c, *a, **k: on.append(c.build_remote) or {"ok": True, "skipped": False, "results": []})
    assert check_tool.build(tmp_path, ["Fichero/a.swift"], cfg)["ok"] and on == ["m4:~/g"]
    routed = check_tool.routed(cfg, cfg.swift_tests, "swift-tests")
    assert routed.build_remote == "m4:~/g" and check_tool.other_runner(routed) != "m4:~/g", "the retry leaves the routed runner"
    rows = [r for r in journal.read() if r["event"] == "route"]
    assert [(r["kind"], r["where"], r["heavy"]) for r in rows] == [("build", "m4:~/g", True), ("swift-tests", "m4:~/g", True)]
    monkeypatch.setattr(check_tool, "ROUTE_ROW_S", 0)
    assert check_tool.routed(cfg, cfg.swift_tests, "swift-tests").build_remote == "air:~/g", "none fits: build_remote, as before"
    assert [r for r in journal.read() if r["event"] == "route"][-1]["where"] == "air:~/g"
    assert check_tool.routed(replace(cfg, build_remote=""), cfg.swift_tests, "swift-tests").build_remote == "", "no build_remote: never routed"
    assert len([r for r in journal.read() if r["event"] == "route"]) == 3


def test_a_swift_test_run_goes_only_to_a_runner_whose_own_user_has_an_unlocked_gui_session(tmp_path, monkeypatch):
    """Manager 2026-12-01 13:05 (train-20261201-121144: 50 min of NOT RUN on the M4 Air, its console another user's locked session):
    the probe reads the console user, the ssh user and the screen lock; a Swift test run routes only to a runner whose own user has
    the console unlocked, its failover list drops a runner whose row says otherwise, and the one retry after a NOT RUN is another Mac."""
    import time
    from dataclasses import replace
    out = {"text": b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 1\ngui-launch 0 1\n"}
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    row = _probe("m4:~/g")
    assert row["reachable"] and row["gui"] is True and "console other" in row["gui_why"], \
        "2026-12-04: the GUI host launched though the console is another user's (the iMac ran 5,240 tests so)"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 0\ngui-launch 5 Bootstrap failed: 5: Input/output error\n"
    assert _probe("m4:~/g")["gui"] is False, "the ssh user has no GUI session at all (the Pro's fichero-worker)"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 1\n"
    assert _probe("m4:~/g")["gui"] is None, "no launch reading: unknown, never True"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\n"
    assert _probe("m4:~/g")["gui"] is None, "no reading"

    rows = {"air:~/g": _row("air:~/g", load=6.0, gui=True), "imac:~/g": _row("imac:~/g", load=5.0, gui=True),
            "m4:~/g": _row("m4:~/g", load=0.5, gui=False, gui_why="console user other, ssh user owner")}
    assert check_tool.where(["xcode" + "build", "test"], THREE, rows, 1010.0)[0] == "m4:~/g", "a build needs no GUI session"
    place, why = check_tool.where(["xcode" + "build", "test"], THREE, rows, 1010.0, gui=True)
    assert place == "imac:~/g", "the least loaded runner whose own user has the console unlocked"
    rows["imac:~/g"] = _row("imac:~/g", load=5.0)
    assert check_tool.where(["xcode" + "build", "test"], THREE, rows, 1010.0, gui=True)[0] == "air:~/g", "no GUI reading: does not fit"

    monkeypatch.setattr(journal, "STATE", tmp_path)
    for n, load, gui in (("air:~/g", 6.0, None), ("imac:~/g", 5.0, True), ("m4:~/g", 0.5, False)):
        journal.append("runner", **_row(n, load=load, gui=gui, at=time.time()))
    cfg = replace(THREE, build_remote="m4:~/g", build_remotes=("m4:~/g", "air:~/g", "imac:~/g", "local"), swift_tests=("xcode" + "build",))
    routed = check_tool.routed(cfg, cfg.swift_tests, "swift-tests", gui=True)
    assert routed.build_remote == "imac:~/g"
    assert check_tool._build_hosts(routed) == ("imac:~/g",), \
        "the pick first; a runner whose row says locked or unknown is dropped; \"local\" never while a runner is named (owner 2026-12-03)"
    assert check_tool.other_runner(replace(cfg, build_remote="air:~/g")) == "m4:~/g", "the next one in the list that is not build_remote"
    assert [r for r in journal.read() if r["event"] == "route"][-1]["gui"] is True


RES = b"8\n2.5\n10.0\n50\n2\n1.0\n"


def _fake_ssh(monkeypatch, out: dict, scripts: list | None = None):
    def ssh(host, script, t, stdin=None, probe=False):
        if scripts is not None:
            scripts.append(script)
        return subprocess.CompletedProcess([], 0, out["text"], b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)


def test_the_gui_probe_is_a_launch_a_host_that_launched_is_true_though_the_console_is_another_users(monkeypatch):
    """local.flow.swift-tests-need-an-unlocked-gui (2026-12-04): the probe starts a tiny GUI host in the ssh user's launchd gui domain,
    the way the test runner is spawned, and reads its answer; the console user is context, never the verdict."""
    out = {"text": RES + b"other owner 1 1\ngui-launch 0 1\n"}
    _fake_ssh(monkeypatch, out)
    row = _probe("imac:~/g")
    assert row["gui"] is True and "launched" in row["gui_why"] and "console other" in row["gui_why"] and row["gui_at"] > 0
    assert "launchctl bootstrap $d" in check_tool.GUI_LAUNCH and "GUILAUNCH" in check_tool.PROBE


def test_a_gui_host_that_did_not_launch_is_false_with_the_reason_in_the_row(monkeypatch):
    out = {"text": RES + b"owner owner 0 1\ngui-launch 5 Bootstrap failed: 5: Input/output error\n"}
    _fake_ssh(monkeypatch, out)
    row = _probe("m4:~/g")
    assert row["gui"] is False and "did not launch" in row["gui_why"] and "Input/output error" in row["gui_why"]
    out["text"] = RES + b"owner owner 0 1\ngui-launch 0\n"
    row = _probe("m4:~/g")
    assert row["gui"] is False and "no answer" in row["gui_why"], "launched but never answered: not a proof"


def test_a_probe_with_no_launch_reading_is_unknown_never_true_and_alerts_once_after_30_min(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    out = {"text": RES + b"other owner 0 1\n"}
    _fake_ssh(monkeypatch, out)
    row = _probe("m4:~/g")
    assert row["gui"] is None and "unknown" in row["gui_why"], "the console line alone is no proof"
    alerts = lambda: [r for r in journal.read() if r.get("event") == "alert" and r.get("step") == "rung-gui-probe"]  # noqa: E731
    last = {**row, "gui_unknown_since": row["gui_unknown_since"] - 1700}
    assert _probe("m4:~/g", last=last)["gui"] is None and alerts() == [], "under 30 min: no alert"
    last = {**row, "gui_unknown_since": row["gui_unknown_since"] - check_tool.GUI_UNKNOWN_ALERT_S}
    again = _probe("m4:~/g", last=last)
    _probe("m4:~/g", last=again)
    assert len(alerts()) == 1 and "m4:~/g" in alerts()[0]["what"]
    out["text"] = RES + b"other owner 0 1\ngui-launch 0 1\n"
    assert "gui_unknown_since" not in _probe("m4:~/g", last=again), "a proof ends the unknown spell"


def test_a_fresh_gui_proof_is_reused_for_10_min_and_a_stale_one_is_launched_again(monkeypatch):
    import time
    out, scripts = {"text": RES + b"other owner 0 1\n"}, []
    _fake_ssh(monkeypatch, out, scripts)
    last = {"runner": "m4:~/g", "gui": True, "gui_why": "launched a GUI host", "gui_at": time.time() - 60}
    row = _probe("m4:~/g", last=last)
    assert row["gui"] is True and row["gui_at"] == last["gui_at"] and "launchctl bootstrap" not in scripts[-1], "cached: no launch"
    out["text"] = RES + b"other owner 0 1\ngui-launch 5 Bootstrap failed\n"
    row = _probe("m4:~/g", last={**last, "gui_at": time.time() - check_tool.GUI_PROOF_S - 1})
    assert row["gui"] is False and "launchctl bootstrap" in scripts[-1], "stale: launched again"


def test_a_stale_gui_row_is_probed_again_before_a_gui_rung_is_placed_and_unknown_routes_like_false(tmp_path, monkeypatch):
    import time
    from dataclasses import replace
    monkeypatch.setattr(journal, "STATE", tmp_path)
    old = time.time() - check_tool.GUI_PROOF_S - 60
    journal.append("runner", **_row("imac:~/g", load=0.5, gui=True, gui_why="launched", gui_at=old))
    journal.append("runner", **_row("m4:~/g", load=1.0, gui=True, gui_why="launched", gui_at=time.time()))
    journal.append("runner", **_row("air:~/g", load=1.0, gui=None, gui_why="unknown", gui_at=time.time()))
    probed = []

    def probe(remote, last=None, max_load=None):
        probed.append(remote)
        return {**_row(remote, load=0.5), "gui": False, "gui_why": "the GUI host did not launch: x", "gui_at": time.time()}
    monkeypatch.setattr(check_tool, "probe_runner", probe)
    cfg = replace(THREE, build_remote="imac:~/g", build_remotes=("imac:~/g", "m4:~/g", "air:~/g"), swift_tests=("xcode" + "build",))
    r = check_tool.routed(cfg, cfg.swift_tests, "swift-tests", gui=True)
    assert probed == ["imac:~/g"], "only the stale row is probed again"
    assert check_tool._build_hosts(r) == ("m4:~/g",), "the re-probed iMac failed; the unknown Air routes like False"
    assert check_tool.runner_rows()["imac:~/g"]["gui"] is False, "the new proof is a runner row"


def test_the_gui_launch_probe_keeps_its_plist_and_proof_in_a_private_mktemp_dir_and_removes_it(tmp_path):
    """The probe's plist and proof files never sit at a guessable shared /tmp path another account could pre-create or forge: they
    live in a fresh `mktemp -d` directory, which is gone when the probe ends. Played with a fake launchctl that records the plist path."""
    bin_dir, seen = tmp_path / "bin", tmp_path / "seen"
    bin_dir.mkdir()
    fake = bin_dir / "launchctl"
    fake.write_text(f'#!/bin/sh\n[ "$1" = bootstrap ] || exit 0\necho "$3" > {seen}\necho 1 > "${{3%.plist}}.out"\n')
    fake.chmod(0o755)
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin"}
    r = subprocess.run(["sh", "-c", check_tool.GUI_LAUNCH], env=env, capture_output=True, text=True, timeout=30)
    assert r.stdout.split() == ["gui-launch", "0", "1"], r.stdout + r.stderr
    plist = seen.read_text().strip()
    private = os.path.dirname(plist)
    assert private.startswith("/tmp/fichero.guiprobe.") and plist.endswith(".plist"), plist
    assert not os.path.exists(private), "the private dir is removed when the probe ends"


@pytest.mark.macos_only("the probe script builds its plist with plutil, a macOS tool")
def test_the_gui_launch_passes_a_source_name_holding_quote_amp_lt_as_one_program_argument_never_into_the_plist_or_script(tmp_path):
    """The tree file name reaches the host only as the last ProgramArguments entry: a name holding `" & <` neither breaks nor forges
    the plist, and the script text is the `js` constant unchanged. Played with a fake launchctl that keeps the plist it was given."""
    tree = tmp_path / "gate" / "build-tree"
    tree.mkdir(parents=True)
    name = 'a"&<b.swift'
    (tree / name).write_text("// x\n")
    bin_dir, kept = tmp_path / "bin", tmp_path / "kept.plist"
    bin_dir.mkdir()
    fake = bin_dir / "launchctl"
    fake.write_text(f'#!/bin/sh\n[ "$1" = bootstrap ] || exit 0\ncp "$3" {kept}\necho 1 > "${{3%.plist}}.out"\n')
    fake.chmod(0o755)
    script = check_tool.GUI_LAUNCH.replace("TREEDIR", str(tmp_path / "gate"))
    r = subprocess.run(["sh", "-c", script], env={"PATH": f"{bin_dir}:/usr/bin:/bin"}, capture_output=True, text=True, timeout=30)
    assert r.stdout.split()[:3] == ["gui-launch", "0", "1"], r.stdout + r.stderr
    got = plistlib.loads(kept.read_bytes())["ProgramArguments"]  # plistlib reads both plist encodings, where plutil exists only on a Mac
    assert got[:4] == ["/usr/bin/osascript", "-l", "JavaScript", "-e"] and len(got) == 6, got
    assert got[4].startswith('ObjC.import("AppKit")') and "tree denied" in got[4]
    assert got[5] == str(tree / name), "the name is the one argument after the script, byte for byte"
    assert r.stdout.rstrip().endswith(str(tree / name)), "the path is echoed last, after the words the proof is read by"


def test_a_source_path_that_says_tree_denied_after_the_real_answer_does_not_flag_the_runner():
    """The answer is read by position (screens, `tree`, ok|denied); the echoed path comes last and cannot forge an earlier word."""
    gui, why = check_tool._gui_proof(["gui-launch 0 1 tree ok /x/tree denied/y.swift"], "u", "u")
    assert gui is True, why
    gui, why = check_tool._gui_proof(["gui-launch 0 1 tree denied /x/y.swift"], "u", "u")
    assert gui is False and "cannot read its build tree" in why


def _fallback_world(monkeypatch, tmp_path, unfit: set):
    """THREE runners with fresh rows (an injected clock); the runners in `unfit` are over the load limit. Records what is dispatched."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    check_tool._DEAD.clear(), check_tool._DOWN.clear()
    now = 5000.0
    monkeypatch.setattr(check_tool.time, "time", lambda: now)
    rows = {n: _row(n, at=now, load=90.0 if n in unfit else 1.0) for n in THREE.remotes}
    monkeypatch.setattr(check_tool, "runner_rows", lambda: rows)
    sent = []
    monkeypatch.setattr(check_tool, "_remote_run", lambda name, argv, root, t, cfg, extra, cwd, rem: sent.append(rem) or {"name": name, "ok": True, "exit_code": 0})
    monkeypatch.setattr(check_tool, "_local", lambda *a, **k: sent.append("here") or {"name": a[0], "ok": True, "exit_code": 0})
    return rows, sent


def test_the_one_predicate_is_the_routers_and_a_fallback_never_takes_a_runner_the_router_refuses(monkeypatch, tmp_path):
    """#8288: where() and every fallback ask check_tool.refusal; a loaded runner is refused by both, an unknown one only by the router."""
    rows, _ = _fallback_world(monkeypatch, tmp_path, {"imac:~/g"})
    assert check_tool.refusal(THREE, "imac:~/g", rows, 5000.0) and check_tool.where(["swift", "build"], THREE, rows, 5000.0)[0] != "imac:~/g"
    assert check_tool.refusal(THREE, "m4:~/g", rows, 5000.0) == ""
    assert check_tool.refusal(THREE, "m4:~/g", {}, 5000.0), "the router wants a fresh row"
    assert check_tool.refusal(THREE, "m4:~/g", {}, 5000.0, need_row=False) == "", "a fallback treats no row as unknown, as before"


def test_a_base_run_skips_a_loaded_runner_and_with_every_runner_refused_it_dispatches_nothing(monkeypatch, tmp_path):
    rows, sent = _fallback_world(monkeypatch, tmp_path, {"air:~/g", "imac:~/g"})
    check_tool.BASE_RUN[0] = True
    try:
        r = check_tool._run("pytest", ["python", "-m", "pytest", "a.py", "b.py"], tmp_path, 60, THREE, remote=True)
        assert sent == ["m4:~/g"] and r["ok"], "only the fit runner is sent the base run"
        sent.clear()
        for n in rows:
            rows[n] = {**rows[n], "load": 90.0}
        check_tool.TRAIN_LIMIT.no_local = True
        try:
            r = check_tool._run("pytest", ["python", "-m", "pytest", "a.py", "b.py"], tmp_path, 60, THREE, remote=True)
        finally:
            check_tool.TRAIN_LIMIT.no_local = False
        assert sent == [] and r.get("infra") and r["not_run"], "all refused: held as infrastructure, nothing dispatched"
    finally:
        check_tool.BASE_RUN[0] = False


def test_the_guard_batch_skips_a_refused_runner_and_ships_nothing_when_all_are_refused(monkeypatch, tmp_path):
    rows, _ = _fallback_world(monkeypatch, tmp_path, set(THREE.remotes))
    shipped = []
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, rem: shipped.append(rem) or (_ for _ in ()).throw(OSError("stop")))
    monkeypatch.setattr(check_tool, "_remote_down", lambda *a, **k: None)
    assert check_tool._remote_guard_batch([tmp_path / "check_x.py"], tmp_path, THREE) is None and shipped == []
    rows["m4:~/g"] = {**rows["m4:~/g"], "load": 1.0}
    check_tool._remote_guard_batch([tmp_path / "check_x.py"], tmp_path, THREE)
    assert shipped == ["m4:~/g"], "only the fit runner is sent the guards"


def test_one_probe_checks_the_interpreter_of_every_gate_dir_of_its_host(monkeypatch):
    """#8288: the host's one ssh tests each listed gate dir's venv; each dir's answer is its own, never the first dir's."""
    sent = []
    text = b"8\n2.5\n10.0\n50\n2\n1.0\nwk wk 0 1\nsysfree 90\npressure 1\npython-ok 0 1\npython-ok 1 0\n"
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: sent.append(script) or subprocess.CompletedProcess([], 0, text, b""))
    row = _probe("m4:~/g1", python="", gates=("m4:~/g1", "m4:~/g2"))
    assert len(sent) == 1 and "[ -x ~/g1/venv/bin/python ]" in sent[0] and "[ -x ~/g2/venv/bin/python ]" in sent[0]
    assert row["python_ok_of"] == {"m4:~/g1": True, "m4:~/g2": False} and row["python_ok"] is True


def test_the_probe_checks_the_gates_interpreter_and_a_gate_without_one_is_refused_not_red(monkeypatch):
    """#8288: m4:~/fichero-gate2 was configured but never provisioned: the probe says python_ok False and runner_unfit refuses it."""
    sent, out = [], {"text": b"8\n2.5\n10.0\n50\n2\n1.0\nwk wk 0 1\nsysfree 90\npressure 1\npython-ok 0 0\n"}
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: sent.append(script) or subprocess.CompletedProcess([], 0, out["text"], b""))
    row = _probe("m4:~/fichero-gate2", python="")
    assert "[ -x ~/fichero-gate2/venv/bin/python ]" in sent[0] and row["python_ok"] is False
    assert "no interpreter" in check_tool.runner_unfit(row, THREE)
    out["text"] = out["text"].replace(b"python-ok 0 0", b"python-ok 0 1")
    assert _probe("m4:~/fichero-gate2", python="")["python_ok"] is True
    assert "python_ok" not in _probe("m4:~/fichero-gate2") and "[ -x" not in sent[-1], "a probe not asked about the interpreter does not check it"
    assert check_tool.runner_unfit(_row("m4:~/g"), THREE) == ""


def test_a_configured_gate_with_no_interpreter_is_not_a_red_the_run_goes_to_the_next_runner(monkeypatch, tmp_path):
    """#8288: ssh exit 127 naming the gate's interpreter is nothing judged: a journal row, the runner marked, the next one tried."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    check_tool._DEAD.clear(), check_tool._DOWN.clear()
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, rem: "/gate/tree")
    py = "/gate/venv/bin/python"
    row = {"name": "pytest", "exit_code": 127, "ok": False, "timed_out": False, "seconds": 0, "stdout_tail": "", "stderr_tail": f"bash: {py}: No such file or directory"}
    monkeypatch.setattr(check_tool, "run_command", lambda *a, **k: dict(row))
    got = check_tool._remote_run("pytest", ["python", "-m", "pytest", "a.py"], tmp_path, 60, THREE, None, None, "m4:~/g")
    assert got is None and check_tool._dead("m4:~/g")
    assert [r["state"] for r in journal.read() if r["event"] == "check"] == ["gate-no-interpreter"]


def test_a_host_over_its_load_keeps_one_train_slot_while_another_host_is_under():
    """#8592 train-slot-reserved (ruled 2026-12-29): a host over `runner_max_load` keeps one slot for a train while another host is
    under its load; it gives no ladder slot otherwise. A fake load row: air at load 99 on 8 cores, imac and m4 idle."""
    cfg = replace(THREE, parallel=8, runner_max_load=8.0, slots_min=1)
    rows = {"air:~/g": _row("air:~/g", load=99.0), "imac:~/g": _row("imac:~/g"), "m4:~/g": _row("m4:~/g")}
    n, why = check_tool.runner_slots(rows, cfg, 1000.0, 30.0, train=True)
    assert n == 3, "the two idle hosts count one each; the over-loaded host keeps its train reserve of one"
    assert why["air:~/g"].startswith("load 99"), "the reason still says why air gives no ladder of its own"
    assert check_tool.runner_slots(rows, cfg, 1000.0, 30.0)[0] == 2, "not a train: a ladder is refused over load, as before"


def test_when_every_host_is_over_its_load_only_the_slots_min_floor_counts():
    """#8592 train-slot-reserved (ruled 2026-12-29): with every host over `runner_max_load` the count is the `slots_min` floor and
    no reserve is added on top: one ladder by default, `slots_min` when set (test_route.py:131 and :133 pin the same)."""
    cfg = replace(THREE, parallel=8, runner_max_load=8.0, slots_min=1)
    loaded = {n_: _row(n_, load=99.0) for n_ in ("air:~/g", "imac:~/g", "m4:~/g")}
    assert check_tool.runner_slots(loaded, cfg, 1000.0, 30.0)[0] == 1, "the floor, not three reserves"
    assert check_tool.runner_slots(loaded, replace(cfg, slots_min=3), 1000.0, 30.0)[0] == 3, "the floor is slots_min"
    assert check_tool.runner_slots(loaded, cfg, 1000.0, 30.0, train=True)[0] == 1, "a train still gets the floor, not three reserves"


def test_a_train_gets_no_reserve_when_every_other_host_is_unfit_for_another_reason():
    """#8592: the reserve holds only while another host is under its load; one over its load beside hosts that are unreachable or short of memory gets the floor."""
    cfg = replace(THREE, parallel=8, runner_max_load=8.0, slots_min=1)
    rows = {"air:~/g": _row("air:~/g", load=99.0), "imac:~/g": _row("imac:~/g", reachable=False), "m4:~/g": _row("m4:~/g", free_ram_gb=0.1)}
    n, why = check_tool.runner_slots(rows, cfg, 1000.0, 30.0, train=True)
    assert n == 1, "no host under its load: the floor alone"


def test_the_train_reserve_slot_goes_only_to_a_train_ladder_not_to_the_next_check(tmp_path, monkeypatch):
    """#8592 (reviewer msg-61): count_slots keeps the ordinary count in work.SLOTS and the reserve in work.TRAIN_RESERVE; ladder_slot
    hands the reserve only to reserve=(base, n). Real locks, tmp state: one ordinary slot taken, a check waits beside a train."""
    from fichero_builder import journal, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "SLOTS", [1])
    monkeypatch.setattr(work, "TRAIN_RESERVE", [1])
    with work.ladder_slot("held", ["a"], 4):
        waited = []

        def sleep(_):
            waited.append(1)
            raise TimeoutError
        try:
            with work.ladder_slot("next-check", ["b"], 4, sleep=sleep):
                raise AssertionError("a check took the train's reserved slot")
        except TimeoutError:
            assert waited, "the check waited for an ordinary slot"
        with work.ladder_slot("train", [], 4, by_file=False, reserve=(1, 1)) as slot:
            assert slot == "ladder-2", "the train takes the reserved slot"


def test_a_train_with_no_reserve_takes_no_ordinary_slot_and_holds_back_no_check(tmp_path, monkeypatch):
    """#8592 (reviewer msg-64): with TRAIN_RESERVE at 0 the train runs at once and holds no ladder slot; with a reserve it takes
    only the reserve slot, never an ordinary one."""
    from fichero_builder import journal, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "SLOTS", [1])
    monkeypatch.setattr(work, "TRAIN_RESERVE", [0])
    with work.ladder_slot("busy-check", ["a"], 1):  # the one ordinary slot is busy: a train still runs at once
        assert work.in_train_slot("t1", 1, lambda: "ran") == "ran"

    def check_during_train():
        with work.ladder_slot("check-during-train", ["b"], 1) as slot:
            return slot

    assert work.in_train_slot("t2", 1, check_during_train) == "ladder"  # no train slot held: the ordinary one is free
    monkeypatch.setattr(work, "TRAIN_RESERVE", [1])
    with work.ladder_slot("busy-check", ["a"], 1):
        assert work.in_train_slot("t3", 1, lambda: work.check_tool.SLOT[0]) == 1  # the reserve slot, ladder-2


def test_a_check_does_not_clash_with_a_train_slot_when_the_ordinary_count_grows_over_it(tmp_path, monkeypatch):
    """#8592 (reviewer msg-67): the train's reserve slot has an empty file list; if SLOTS grows over it mid-train a check still gets
    a free ordinary slot and does not read the train's slot as a clash."""
    from fichero_builder import journal, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "SLOTS", [1])
    monkeypatch.setattr(work, "TRAIN_RESERVE", [1])

    def during_train():
        monkeypatch.setattr(work, "SLOTS", [2])  # the host's load dropped: the train's slot is now inside the ordinary range
        with work.ladder_slot("check", ["b"], 4, sleep=lambda _: (_ for _ in ()).throw(TimeoutError)) as slot:
            return slot

    assert work.in_train_slot("t", 1, during_train) == "ladder"  # the free ordinary slot, not a wait on the train


def test_a_train_keeps_the_reserve_it_entered_with_when_count_slots_zeroes_it_while_it_waits(tmp_path, monkeypatch):
    """#8592 (reviewer msg-67): in_train_slot reads SLOTS and TRAIN_RESERVE once; ladder_slot never rescans the ordinary slots."""
    from fichero_builder import journal, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "SLOTS", [1])
    monkeypatch.setattr(work, "TRAIN_RESERVE", [1])
    real = work.ladder_slot

    def zeroed_first(*a, **k):  # count_slots runs between in_train_slot's read and ladder_slot's
        monkeypatch.setattr(work, "TRAIN_RESERVE", [0])
        monkeypatch.setattr(work, "SLOTS", [0])
        return real(*a, **k)

    monkeypatch.setattr(work, "ladder_slot", zeroed_first)
    with real("busy", ["a"], 1):
        assert work.in_train_slot("t", 1, lambda: work.check_tool.SLOT[0]) == 1  # the reserve slot, not an ordinary one


def test_a_train_whose_reserve_slot_is_busy_runs_holding_none_and_never_registers_as_waiting(tmp_path, monkeypatch):
    """#8592 (reviewer msg-71): SLOTS grew over the train's index, a check holds it: the train does one pass, takes no slot and
    never sets SLOT_WAITING, so no check chain is held back and the train does not wait."""
    from fichero_builder import journal, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "SLOTS", [2])
    monkeypatch.setattr(work, "TRAIN_RESERVE", [1])
    with work.ladder_slot("c1", ["a"], 2), work.ladder_slot("c2", ["b"], 2) as held:  # both ordinary slots busy
        assert held == "ladder-2"
        seen = []
        slept = []
        with work.ladder_slot("train", [], 2, by_file=False, reserve=(1, 1), sleep=slept.append) as slot:  # index 1 is c2's slot
            seen.append((slot, dict(work.SLOT_WAITING)))
        assert seen == [(None, {})] and not slept


def test_with_slots_from_runners_off_a_train_starts_with_zero_free_slots(tmp_path, monkeypatch):
    """#8592 (reviewer): SLOTS at 0 is slots_from_runners off; every ladder slot busy, the train still runs at once, holds no slot and
    is never in SLOT_WAITING while it runs. A sleep that raises makes a train that waits fail instead of hang."""
    from fichero_builder import journal, work

    def no_sleep(_):
        raise AssertionError("the train waited for a ladder slot")
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "ladder_slot", lambda *a, _slot=work.ladder_slot, **k: _slot(*a, **{"sleep": no_sleep, **k}))  # its `sleep` default is bound at definition
    monkeypatch.setattr(work, "SLOTS", [0])
    for reserve in (0, 1):  # a reserve with the count off (the `and base` half of the guard) is ignored too
        monkeypatch.setattr(work, "TRAIN_RESERVE", [reserve])
        with work.ladder_slot("busy-check", ["a"], 1, sleep=no_sleep):
            held = (work.check_tool.SLOT[0], set(work.check_tool.HELD))
            assert work.in_train_slot("t1", 1, lambda: (dict(work.SLOT_WAITING), work.check_tool.SLOT[0], set(work.check_tool.HELD))) == ({}, *held), "the train neither waits nor holds a slot"


def test_a_launch_line_holding_only_the_path_is_no_answer_and_one_miss_after_a_proof_keeps_the_runner(monkeypatch):
    """local.reliable.one-gui-miss-keeps-the-runner (#8723): an empty answer, then the echoed path; one miss after a proof keeps the runner."""
    import time
    monkeypatch.setattr(check_tool, "GUI_PROOFS", {})
    gui, why = check_tool._gui_proof(["gui-launch 0 /x/y.swift"], "u", "u")
    assert gui is False and "no answer in 10 s" in why and "/x/y.swift" not in why, "the path is not the reason"
    out = {"text": RES + b"other owner 0 1\ngui-launch 0 /x/y.swift\n"}
    _fake_ssh(monkeypatch, out)
    proof = {"runner": "m4:~/g", "gui": True, "gui_why": "launched a GUI host", "gui_at": time.time() - check_tool.GUI_PROOF_S - 1}
    first = _probe("m4:~/g", last=proof)
    assert first["gui"] is True and first["gui_misses"] == 1 and "no answer in 10 s" in first["gui_why"], "one miss keeps the runner"
    assert check_tool.GUI_PROOFS == {}, "a miss is no proof"
    second = _probe("m4:~/g", last={**first, "gui_at": proof["gui_at"]})
    assert second["gui"] is False and "no answer in 10 s" in second["gui_why"], "a second miss in a row drops it"
