"""#8721 local.reliable.silent-run-is-whole: a sent step on a runner-hosted lane is judged by its host's own session file, never by the
Pro's local tmux; an unknown silence alerts and kills nothing."""
from __future__ import annotations

import subprocess
import sys

import pytest

from fichero_builder import hosted_silence, journal, queue


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(hosted_silence, "ALERTED", {})
    monkeypatch.setattr(queue, "run_alive", lambda j, feed: True)
    return tmp_path


class J:
    user, sudo, workroot = "w", "sudo", "/w"


def hosted() -> dict:
    return {"id": "m1", "feed": "/f/feed-m1", "host": "mac-mini", "steps": [{"step": "1.1", "state": "sent"}]}


def alerts() -> list:
    return [r for r in journal.read() if r.get("event") == "alert"]


def test_a_hosted_lane_quiet_on_its_host_is_judged_there_and_the_alert_names_the_host(state, monkeypatch):
    monkeypatch.setattr(hosted_silence, "idle_s", lambda lane: 3600.0)
    why = queue.silent_run(J, hosted(), 1800)
    assert "mac-mini" in why and "60 min" in why, "a hosted lane quiet on its host is silent, with the host named"
    (a,) = alerts()
    assert "mac-mini" in a["what"] and a["lane"] == "m1"


def test_a_hosted_lane_whose_host_shows_recent_output_is_not_killed_and_not_alerted(state, monkeypatch):
    monkeypatch.setattr(hosted_silence, "idle_s", lambda lane: 10.0)
    assert queue.silent_run(J, hosted(), 1800) == ""
    assert alerts() == [], "the local tmux pane is never the evidence for a hosted lane"


def test_a_hosted_lane_whose_silence_cannot_be_read_alerts_once_and_is_not_killed(state, monkeypatch):
    monkeypatch.setattr(hosted_silence, "idle_s", lambda lane: None)
    assert queue.silent_run(J, hosted(), 1800) == "", "unknown silence is never a kill"
    assert queue.silent_run(J, hosted(), 1800) == ""
    (a,) = alerts()
    assert "could not be confirmed on the host mac-mini" in a["what"]


def test_a_hosted_silent_run_kills_a_real_child_whose_command_line_holds_its_feed(state, monkeypatch, tmp_path):
    monkeypatch.setattr(hosted_silence, "idle_s", lambda lane: 3600.0)
    feed = str(tmp_path / "feed-x")
    child = subprocess.Popen([sys.executable, "-c", "import signal; signal.pause()", "--feed", feed])
    shim = tmp_path / "sudo"  # drops `-n -u <user>` and runs the command as this user, as sudo would
    shim.write_text('#!/bin/sh\nshift 3\nexec "$@"\n')
    shim.chmod(0o755)

    class JJ:
        user, sudo, workroot = "w", str(shim), str(tmp_path)
    try:
        lane = {**hosted(), "feed": feed}
        assert queue.silent_run(JJ, lane, 1800) != ""
        queue.kill_run(JJ, lane)
        assert child.wait(timeout=30) != 0, "the silent hosted run's real child is killed"
    finally:
        if child.poll() is None:
            child.kill()
