"""dev-workflows.runner-failover (owner 2026-12-01): a check runner that goes offline never turns a check red. A host that fails to
connect is marked down on disk and skipped by every later call and tick until its mark expires; the build runners are a list tried in
order; the Swift tests hold the train (never red) when none can run; a stale `done` step does not hold the in-flight cap."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import check_tool, journal, queue


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    check_tool._DOWN.clear(), check_tool._DEAD.clear(), check_tool._ALERTED.clear()
    return tmp_path


def _fake_run(monkeypatch, dead: set, calls: list):
    def run(argv, **k):
        calls.append(argv[-2] if len(argv) > 2 else argv)
        if argv[-2] in dead:
            raise subprocess.TimeoutExpired(argv, 10)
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
