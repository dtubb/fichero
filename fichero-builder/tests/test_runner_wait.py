"""local.train.dead-runners-are-probed-again (#8552: 22 of 37 app trains ended infra on 2026-12-23): in a train run that may not fall
back to this Mac, runners marked dead are probed again and waited for before the rung ends NOT RUN, and the NOT RUN names each
runner's own reason even after the per-ladder down list was cleared."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import check_tool, journal, runner_wait
from fichero_builder.check_tool import Config

TWO = Config(remote="imac:~/g", remotes=("imac:~/g", "m4:~/g"))
NOW = 5000.0


@pytest.fixture
def world(monkeypatch, tmp_path):
    """Both runners marked dead with their reasons; the per-ladder down list cleared (as `_drop_remote` does); a fake clock."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(check_tool.time, "time", lambda: NOW)
    rows = {n: {"runner": n, "reachable": True, "cores": 8, "load": 1.0, "free_ram_gb": 10.0, "free_gb": 50.0, "swap_mb": 0.0, "at": NOW} for n in TWO.remotes}
    monkeypatch.setattr(check_tool, "runner_rows", lambda: rows)
    monkeypatch.setattr(check_tool, "_DEAD", {n: NOW for n in TWO.remotes})
    monkeypatch.setattr(check_tool, "_DOWN", [])
    monkeypatch.setattr(runner_wait, "WHY", {"imac:~/g": "imac: Connection refused", "m4:~/g": "m4: Operation timed out"})
    w = {"sent": [], "probes": [], "slept": [], "answers": set(), "after": 0.0}
    clock = [NOW]
    monkeypatch.setattr(runner_wait, "CLOCK", lambda: clock[0])

    def sleep(s):
        w["slept"].append(s)
        clock[0] += s
        if clock[0] - NOW >= w["after"]:
            w["answers"] |= w.get("later", set())
    monkeypatch.setattr(runner_wait, "SLEEP", sleep)

    def ssh(host, script, timeout_s, stdin=None, probe=False):
        w["probes"].append((host, probe))
        return subprocess.CompletedProcess([], 0 if host in w["answers"] else 255, b"", b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    monkeypatch.setattr(check_tool, "_remote_run", lambda name, argv, root, t, cfg, extra, cwd, rem: w["sent"].append(rem) or {"name": name, "ok": True, "exit_code": 0})
    monkeypatch.setattr(check_tool, "_local", lambda *a, **k: pytest.fail("a train run never falls back to this Mac"))
    check_tool.TRAIN_LIMIT.no_local, check_tool.TRAIN_LIMIT.at = True, NOW + 3600
    yield w
    check_tool.TRAIN_LIMIT.no_local, check_tool.TRAIN_LIMIT.at = False, None


def _run(tmp_path):
    return check_tool._run("pytest", ["python", "-m", "pytest", "a.py", "b.py"], tmp_path, 60, TWO, remote=True)


def test_every_runner_marked_dead_is_probed_again_and_the_first_that_answers_takes_the_run(world, tmp_path):
    world["later"], world["after"] = {"m4"}, 60  # ssh hosts
    r = _run(tmp_path)
    assert r["ok"] and world["sent"] == ["m4:~/g"], "the run waited for m4 to answer, then went there"
    assert world["slept"] == [30.0, 30.0] and all(p for _h, p in world["probes"]), "polled every 30 s, through the down mark"
    assert "m4:~/g" not in check_tool._DEAD
    assert [x["runner"] for x in journal.read() if x.get("event") == "runner-revived"] == ["m4:~/g"]


def test_with_no_runner_back_the_wait_is_bounded_and_the_not_run_names_each_runners_own_reason(world, tmp_path):
    r = _run(tmp_path)
    assert r["not_run"] and r["infra"] and world["sent"] == []
    assert sum(world["slept"]) <= runner_wait.WAIT_S, "at most 5 minutes"
    assert "imac: Connection refused" in r["stdout_tail"] and "m4: Operation timed out" in r["stdout_tail"], r["stdout_tail"]


def test_the_wait_never_passes_the_trains_deadline(world, tmp_path):
    check_tool.TRAIN_LIMIT.at = NOW + 45
    assert _run(tmp_path)["not_run"] and sum(world["slept"]) <= 45


def test_a_runner_down_reason_outlives_the_ladders_down_list(monkeypatch, tmp_path):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(runner_wait, "WHY", {})
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(check_tool, "_JAIL_USERS", [0])
    monkeypatch.setattr(check_tool, "_ALERTED", {"imac:~/g"})
    check_tool._remote_down(TWO, "ssh: connect to host imac port 22: Connection refused", "imac:~/g")
    check_tool._drop_remote(TWO)
    assert check_tool._DOWN == [] and runner_wait.why(["imac:~/g"], []) == "imac:~/g: ssh: connect to host imac port 22: Connection refused"


def test_a_not_run_names_each_runners_reason_a_load_refusal_and_a_trains_dead_mark_never_no_reason(world, tmp_path, monkeypatch):
    """#8559: trains ended "no check runner answered: no reason was recorded" while the gates were reachable: a train's own infra
    mark (`runner_wait.dead`, from train.mark_infra) and a load refusal left no reason. Each runner is now named with its own."""
    monkeypatch.setattr(runner_wait, "WHY", {})
    check_tool._DEAD.clear()
    check_tool.runner_rows()["imac:~/g"]["load"] = 400.0  # refused for load
    runner_wait.dead(check_tool._DEAD, "m4:~/g", "whole-tests timed out after 1800 s")  # what train.mark_infra does
    assert "m4:~/g" in check_tool._DEAD
    monkeypatch.setattr(check_tool.machines_, "FIT_WAIT_S", 0.0)
    r = _run(tmp_path)
    assert r["not_run"] and world["sent"] == [] and "no reason was recorded" not in r["stdout_tail"], r["stdout_tail"]
    assert "m4:~/g: marked down: whole-tests timed out after 1800 s" in r["stdout_tail"] and "imac:~/g: load" in r["stdout_tail"], r["stdout_tail"]


def test_a_set_where_one_runner_answers_runs_the_rung(world, tmp_path, monkeypatch):
    """#8559: a reachable, unrefused runner takes the rung; no NOT RUN."""
    check_tool._DEAD.clear()
    check_tool.runner_rows()["imac:~/g"]["load"] = 400.0
    r = _run(tmp_path)
    assert r["ok"] and world["sent"] == ["m4:~/g"]


def test_runners_a_train_marked_dead_are_named_with_the_trains_reason_when_none_comes_back(world, tmp_path, monkeypatch):
    """#8559, the path the trains took: every runner marked dead by the train's own infra marks (no ladder down reason), none back
    after the wait: the NOT RUN names each with the train's reason."""
    monkeypatch.setattr(runner_wait, "WHY", {})
    check_tool._DEAD.clear()
    runner_wait.dead(check_tool._DEAD, "imac:~/g", "the run executed no test")
    runner_wait.dead(check_tool._DEAD, "m4:~/g", "whole-tests timed out after 1800 s")
    r = _run(tmp_path)
    assert r["not_run"] and "imac:~/g: the run executed no test" in r["stdout_tail"] and "m4:~/g: whole-tests timed out after 1800 s" in r["stdout_tail"], r["stdout_tail"]


def test_a_base_run_names_a_runner_refused_for_load_beside_one_marked_dead(world, tmp_path, monkeypatch):
    """#8559 review: a base run skips the fit wait, so the NOT RUN's only word on a runner refused now (load, not dead, no kept reason)
    is the refusal itself (`runner_wait.why`'s `refused`)."""
    monkeypatch.setattr(runner_wait, "WHY", {"m4:~/g": "m4: Connection refused"})
    monkeypatch.setattr(check_tool, "_DEAD", {"m4:~/g": NOW})
    check_tool.runner_rows()["imac:~/g"]["load"] = 400.0
    check_tool.BASE_RUN[0] = True
    try:
        r = _run(tmp_path)
    finally:
        check_tool.BASE_RUN[0] = False
    assert r["not_run"] and world["sent"] == [], r
    assert "imac:~/g: load 400" in r["stdout_tail"] and "m4:~/g: m4: Connection refused" in r["stdout_tail"], r["stdout_tail"]
