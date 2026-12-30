"""#8091: the heavy pytest fallback leaves out overloaded runners, a host counts once for the slots, and every pytest run leaves a row."""
import time

import pytest

from fichero_builder import check_tool, journal

IMACS = ("imac:~/g1", "imac:~/g2", "imac:~/g3")
RING = (*IMACS, "pro:~/g", "m4:~/g")
CFG = check_tool.Config(remotes=RING, parallel=8, slots_per_runner=2, slots_min=1, runner_max_load=8.0)


def _row(name, load):
    return {"runner": name, "host": name.partition(":")[0], "reachable": True, "cores": 10, "load": load, "free_ram_gb": 10.0, "free_gb": 50.0,
            "free_tmp_gb": 50.0, "swap_mb": 0.0, "pressure": "normal"}


def _world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    check_tool._DOWN.clear(), check_tool._DEAD.clear(), check_tool._ALERTED.clear(), check_tool.RED_STOOD.clear()
    for n in RING:
        journal.append("runner", **_row(n, 100.0 if n.startswith("imac") else 1.0))


def test_eight_ladders_of_heavy_pytest_never_reach_the_overloaded_imac_even_after_a_failed_first_choice(tmp_path, monkeypatch):
    _world(tmp_path, monkeypatch)
    monkeypatch.setattr(check_tool, "HELD", set(range(8)))
    ran = []

    def fake(name, argv, root, t, cfg, extra, cwd, remote="", workers=None, slot=None):
        ran.append(remote)
        if len(ran) % 2 and remote.startswith("pro"):  # the first choice fails (red), so the retry walks the fallback order
            return {"ok": False, "exit_code": 1, "remote": "pro", "runner": remote, "stdout_tail": "", "stderr_tail": ""}
        return {"ok": True, "exit_code": 0, "remote": remote.partition(":")[0], "runner": remote}
    monkeypatch.setattr(check_tool, "_remote_run", fake)
    for slot in range(8):
        check_tool.SLOT[0] = slot
        check_tool._run("pytest", ["python", "-m", "pytest", "tests/"], tmp_path, 5, CFG, remote=True)
    assert ran and not [r for r in ran if r.startswith("imac")], ran
    rows = [r for r in journal.read() if r.get("state") == "pytest-run"]
    assert len(rows) == 8 and {r["host"] for r in rows} <= {"pro", "m4"}
    assert all(r["backend"] == "ssh" and r["gate"] == "~/g" and r["ok"] for r in rows)


def test_a_run_here_leaves_a_local_row(tmp_path, monkeypatch):
    _world(tmp_path, monkeypatch)
    monkeypatch.setattr(check_tool, "_local", lambda *a, **k: {"ok": False, "exit_code": 2})
    monkeypatch.setattr(check_tool, "_remote_run", lambda *a, **k: None)
    check_tool._run("pytest", ["python", "-m", "pytest", "tests/"], tmp_path, 5, CFG, remote=True)
    row = [r for r in journal.read() if r.get("state") == "pytest-run"][-1]
    assert (row["host"], row["backend"], row["ok"], row["exit_code"]) == ("here", "local", False, 2)


def test_every_gate_dir_counts_its_slots_9189():
    """#9189 (reverses #8091's one count a host): 8 configured slots were 3-4 because the three iMac gate dirs counted once."""
    import dataclasses
    now = time.time()
    rows = {n: {**_row(n, 1.0), "at": now} for n in RING}
    assert check_tool.runner_slots(rows, CFG, now, 30.0)[0] == 8, "five gate dirs, two slots each is ten: parallel = 8 is the ceiling"
    assert check_tool.runner_slots(rows, dataclasses.replace(CFG, parallel=12), now, 30.0)[0] == 10
    rows.update({n: {**_row(n, 100.0), "at": now} for n in IMACS})
    assert check_tool.runner_slots(rows, CFG, now, 30.0)[0] == 4, "the loaded iMac's three gate dirs give none"


def test_a_not_run_rung_names_no_host(tmp_path, monkeypatch):
    _world(tmp_path, monkeypatch)
    monkeypatch.setattr(check_tool, "_remote_run", lambda *a, **k: None)
    monkeypatch.setattr(check_tool.TRAIN_LIMIT, "no_local", True, raising=False)
    res = check_tool._run("pytest", ["python", "-m", "pytest", "tests/"], tmp_path, 5, CFG, remote=True)
    assert res["not_run"]
    row = [r for r in journal.read() if r.get("state") == "pytest-run"][-1]
    assert (row["host"], row["gate"], row["backend"], row["not_run"]) == ("", "", "none", True)


def test_a_train_rung_every_runner_refuses_waits_for_a_fit_runner_instead_of_ending_not_run(tmp_path, monkeypatch):
    """#8487 (7 of 23 lost app trains, 12-22/12-23): whole-tests ended `NOT RUN: no check runner answered:` 2-34 s in, naming no runner,
    while the only live Mac was loaded by the train's own Swift run. With no runner tried, the rung waits for one to fit."""
    from fichero_builder import machines
    monkeypatch.setattr(journal, "STATE", tmp_path)
    check_tool._DOWN.clear(), check_tool._DEAD.clear(), check_tool._ALERTED.clear(), check_tool.RED_STOOD.clear()
    for n in RING:
        journal.append("runner", **_row(n, 100.0))
    monkeypatch.setattr(check_tool.TRAIN_LIMIT, "no_local", True, raising=False)
    ran, polls = [], []
    monkeypatch.setattr(check_tool, "_remote_run", lambda name, argv, root, t, cfg, extra, cwd, remote="", **k: ran.append(remote) or {"ok": True, "exit_code": 0, "runner": remote})
    monkeypatch.setattr(machines, "_sleep", lambda s: polls.append(s) or journal.append("runner", **_row("pro:~/g", 1.0)))  # the Swift run ends
    res = check_tool._run("pytest", ["python", "-m", "pytest", "tests/"], tmp_path, 5, CFG, remote=True)
    assert res["ok"] and ran == ["pro:~/g"] and polls == [machines.FIT_POLL_S]


def test_when_no_runner_fits_within_the_wait_the_not_run_names_why_each_runner_was_refused(tmp_path, monkeypatch):
    from fichero_builder import machines
    _world(tmp_path, monkeypatch)
    for n in RING:
        journal.append("runner", **_row(n, 100.0))
    monkeypatch.setattr(check_tool.TRAIN_LIMIT, "no_local", True, raising=False)
    monkeypatch.setattr(machines, "FIT_WAIT_S", 0.0)
    monkeypatch.setattr(check_tool, "_remote_run", lambda *a, **k: pytest.fail("no runner fits: none is sent the run"))
    res = check_tool._run("pytest", ["python", "-m", "pytest", "tests/"], tmp_path, 5, CFG, remote=True)
    assert res["not_run"] and res["infra"] and "pro:~/g: load 100 on 10 cores is over 8 a core" in res["stdout_tail"]
