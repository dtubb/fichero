"""dev-workflows.runner-failover (owner 2026-12-01): a check runner that goes offline never turns a check red. A host that fails to
connect is marked down on disk and skipped by every later call and tick until its mark expires; the build runners are a list tried in
order; the Swift tests hold the train (never red) when none can run; a stale `done` step does not hold the in-flight cap."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import check_tool, journal


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    check_tool._DOWN.clear(), check_tool._DEAD.clear(), check_tool._ALERTED.clear()
    return tmp_path


def _fake_run(monkeypatch, dead: set, calls: list):
    def run(argv, **k):
        calls.append(argv[-2] if len(argv) > 2 else argv)
        if argv[-2] in dead:
            return subprocess.CompletedProcess(argv, 255, b"", b"ssh: connect to host imac port 22: Operation timed out")
        return subprocess.CompletedProcess(argv, 0, b"ok", b"")
    monkeypatch.setattr(subprocess, "run", run)


def test_a_host_that_timed_out_is_skipped_by_the_next_calls_and_the_next_tick(state, monkeypatch):
    calls = []
    _fake_run(monkeypatch, {"imac"}, calls)
    assert check_tool._ssh("imac", "true", 30).returncode == 255
    assert check_tool._ssh("imac", "true", 30).returncode == 255
    assert calls.count("imac") == 1, "the second call never reached ssh"
    check_tool._DEAD.clear()  # a new tick is a new process: only the mark on disk survives
    assert check_tool._ssh("imac", "true", 30).returncode == 255 and calls.count("imac") == 1
    assert check_tool._ssh("m4", "true", 30).returncode == 0, "another host is not affected"


def test_the_mark_expires_and_a_probe_that_connects_clears_it(state, monkeypatch):
    calls, dead = [], {"imac"}
    _fake_run(monkeypatch, dead, calls)
    check_tool._ssh("imac", "true", 30)
    dead.clear()
    assert check_tool._ssh("imac", "true", 30).returncode == 255, "still marked"
    assert check_tool._ssh("imac", "true", 30, probe=True).returncode == 0, "a probe goes through the mark"
    assert check_tool._ssh("imac", "true", 30).returncode == 0, "and its success clears it"
    dead.add("imac")
    check_tool._ssh("imac", "true", 30, probe=True)
    monkeypatch.setattr(check_tool.time, "time", lambda t=check_tool.time.time(): t + check_tool.HOST_DOWN_S + 1)
    assert check_tool._host_marked("imac") is False


def test_a_command_timeout_or_a_failed_job_does_not_mark_the_host(state, monkeypatch):
    def slow(argv, **k):
        raise subprocess.TimeoutExpired(argv, 600)
    monkeypatch.setattr(subprocess, "run", slow)
    r = check_tool._ssh("imac", "tar", 600)
    assert r.returncode == check_tool.SSH_TIMEOUT != 255, "a timeout is not ssh's own failure"
    assert b"timed out after 600" in r.stderr
    assert check_tool._host_marked("imac") is False, "the command ran out of its own budget; the host connected"
    cfg = check_tool.Config()
    monkeypatch.setattr(check_tool, "_runners", lambda c: [])
    check_tool._remote_down(cfg, "guard batch: exit 1", "imac:/x")
    assert check_tool._host_marked("imac") is False, "a failed job or a full disk is not a connect failure"
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: (_ for _ in ()).throw(OSError("no ssh")))
    check_tool._ssh("imac", "true", 30)
    assert check_tool._host_marked("imac") is True


def test_a_name_this_account_cannot_resolve_marks_nothing_so_the_loops_try_scan_still_reaches_the_gate(state, monkeypatch):
    """#8558: the marks are on disk in the state dir every account shares; a writer account has no `imac` ssh alias ("Could not
    resolve hostname"), and its failed ssh marked the loop's gates down for ten minutes, so the loop's try scan said "(unreachable)"
    without connecting. A resolve failure is instant (a mark saves no wait) and is the caller's own config: it marks nothing."""
    calls = []

    def run(argv, **k):
        calls.append(argv[-2])
        return subprocess.CompletedProcess(argv, 255, b"", b"ssh: Could not resolve hostname imac: nodename nor servname provided, or not known")
    monkeypatch.setattr(subprocess, "run", run)
    assert check_tool._ssh("imac", "true", 30).returncode == 255
    assert check_tool._host_marked("imac") is False, "the writer's missing alias is not the gate being down"
    _fake_run(monkeypatch, set(), calls)
    assert check_tool._ssh("imac", "git init --bare", 60).returncode == 0 and calls == ["imac", "imac"], "the loop's next ssh reaches the gate"
