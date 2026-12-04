"""local.flow.one-router (#6589, manager msg-5/6/7 2026-12-01): the check rungs and the CLI
`builder run -- <cmd>` (msg-6) ask one function where a command runs: a light one in place, a heavy one on the least-loaded runner
that fits (load, memory, disk, swap), one `route` row each."""
from __future__ import annotations

import subprocess


import pytest

from fichero_builder import budget, check_tool, journal
from fichero_builder.check_tool import Config

THREE = Config(remote="air:~/g", remotes=("air:~/g", "imac:~/g", "m4:~/g"))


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
    row = check_tool.probe_runner("imac:~/g")
    assert row["reachable"] and row["swap_mb"] == 1024.0 and row["load"] == 2.5
    out["text"] = b"8\n2.5\n10.0\n50\n"
    assert check_tool.probe_runner("imac:~/g")["reachable"] is False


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
    cfg = replace(THREE, build=("xcode" + "build", "build"), build_paths=("Fichero/",), build_remote="air:~/g", swift_tests=("xcode" + "build",))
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
    out = {"text": b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1\n"}
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    row = check_tool.probe_runner("m4:~/g")
    assert row["reachable"] and row["gui"] is True and "console user other" in row["gui_why"], \
        "2026-12-03: a fast-switched background session of the ssh user is usable (the iMac ran 5,240 tests so)"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 0\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is False, "the ssh user has no GUI session at all (the Pro's fichero-worker)"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 1\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is True
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nowner owner 1\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is False, "the console is the ssh user's, but its screen is locked"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nowner owner 0\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is True
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is None, "no reading"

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
    assert check_tool._build_hosts(routed) == ("imac:~/g", "air:~/g"), \
        "the pick first; a runner whose row says locked is dropped; \"local\" never while a runner is named (owner 2026-12-03)"
    assert check_tool.other_runner(routed) == "air:~/g", "the retry after one NOT RUN is the next Mac, never the same one"
    assert check_tool.other_runner(replace(cfg, build_remote="air:~/g")) == "m4:~/g", "the next one in the list that is not build_remote"
    assert [r for r in journal.read() if r["event"] == "route"][-1]["gui"] is True
