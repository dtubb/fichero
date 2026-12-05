"""local.flow.shortcut-runner-storm (#6589, 2026-12-05): macOS BackgroundShortcutRunner processes spun the iMac to load 500-750 and refused
every gate. One GUI proof per host and account; the account's own runners reaped over four; a `load_suspect` runner named by the velocity report."""
from __future__ import annotations

import subprocess
import time

import pytest

from fichero_builder import check_tool, watchdog

RES = b"10\n620.0\n10.0\n50\n2\n1.0\nme me 0 1\ngui-launch 0 1 tree ok\n"


def _ssh(monkeypatch, tail: bytes, scripts: list):
    def ssh(host, script, t, stdin=None, probe=False):
        scripts.append(script)
        return subprocess.CompletedProcess([], 0, RES + tail, b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)


def test_the_probe_counts_the_accounts_runners_kills_over_four_and_marks_a_loaded_idle_runner_load_suspect(monkeypatch):
    scripts: list = []
    _ssh(monkeypatch, b"shortcut-runners 39 39\ncpu-idle 17.5\n", scripts)
    row = check_tool.probe_runner("imac:~/g1", max_load=2.5)
    assert row["shortcut_runners"] == 39 and row["reaped_shortcut_runners"] == 39
    assert row["cpu_idle_pct"] == 17.5 and row["load_suspect"] is True
    s = scripts[0]
    assert "pgrep -u $(id -u) -x BackgroundShortcutRunner" in s and "kill -9" in s and '-gt 4' in s and "sudo" not in s


def test_four_runners_are_left_alone_and_a_busy_cpu_is_real_load_not_suspect(monkeypatch):
    _ssh(monkeypatch, b"shortcut-runners 4 0\ncpu-idle 3.0\n", [])
    row = check_tool.probe_runner("imac:~/g1", max_load=2.5)
    assert row["shortcut_runners"] == 4 and "reaped_shortcut_runners" not in row
    assert row["load_suspect"] is False, "load 62 a core with the CPU 3% idle is work"


def test_one_gui_launch_answers_for_every_gate_dir_of_one_account(monkeypatch):
    scripts: list = []
    _ssh(monkeypatch, b"shortcut-runners 0 0\ncpu-idle 90\n", scripts)
    rows = [check_tool.probe_runner(f"imac:~/g{i}") for i in range(6)]
    assert sum("launchctl bootstrap" in s for s in scripts) == 1, "one launch for six gates"
    assert all(r["gui"] is True and r["gui_at"] == rows[0]["gui_at"] for r in rows)
    check_tool.probe_runner("m4:~/g1")
    assert sum("launchctl bootstrap" in s for s in scripts) == 2, "another account launches its own"
    check_tool.GUI_PROOFS["imac"]["gui_at"] -= check_tool.GUI_PROOF_S + 1
    check_tool.probe_runner("imac:~/g2")
    assert sum("launchctl bootstrap" in s for s in scripts) == 3, "a stale proof is launched again"


def test_the_velocity_report_names_a_load_suspect_runner():
    now = time.time()
    from datetime import datetime
    ts = datetime.fromtimestamp(now - 60).isoformat(timespec="seconds")
    rows = [{"ts": ts, "event": "runner", "runner": "imac:~/g1", "reachable": True, "cores": 10, "load": 620.0, "load_suspect": True},
            {"ts": ts, "event": "runner", "runner": "m4:~/g1", "reachable": True, "cores": 10, "load": 1.0, "load_suspect": False}]
    hits = {h["metric"]: h for h in watchdog.velocity(rows, [], 0, now)}
    assert list(hits) == ["load-suspect:imac:~/g1"] and hits["load-suspect:imac:~/g1"]["number"] == 62.0


@pytest.fixture(autouse=True)
def _no_proof_left_over():
    check_tool.GUI_PROOFS.clear()
    yield
    check_tool.GUI_PROOFS.clear()
