"""#7193: a remote run puts its temp on the gate dir's own disk, and only that disk's free space is measured.

WHY: the M4's internal disk holds its owner's data at 2-4 GB free; its gate dir is on an external disk. Measuring the
internal temp dir refused every slot ("m4: 2 GiB free, under 2.5"), and pytest's temp would have filled that disk.
"""
from __future__ import annotations

import subprocess
import sys

import pytest

from fichero_builder import check_tool

INTERNAL = "/" + "tmp"  # the runner's internal temp dir


def _script(tmp_path, monkeypatch):
    seen = {}
    (tmp_path / "gate" / "run-1").mkdir(parents=True)
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, remote="": str(tmp_path / "gate" / "run-1"))
    monkeypatch.setattr(check_tool, "_gate_python", lambda cfg, gate: sys.executable)
    monkeypatch.setattr(check_tool, "_remote_heavy", lambda py, lock, script: script)
    monkeypatch.setattr(check_tool, "_remote_back", lambda remote: None)
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: seen.setdefault("script", argv[-1]) and {"exit_code": 0, "stderr_tail": ""})
    check_tool._remote_run("t", [sys.executable, "-c", "import os; print(os.environ.get('TMPDIR', '-'))"], tmp_path, 60,
                           check_tool.Config(remote="m4:/gate"), None, None)
    return seen["script"]


def test_the_remote_script_sets_tmpdir_to_the_gate_dirs_tmp_made_if_missing(tmp_path, monkeypatch):
    script = _script(tmp_path, monkeypatch)
    out = subprocess.run(["sh", "-c", script], capture_output=True, text=True, env={"HOME": str(tmp_path), "TMPDIR": "/runner/internal", "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == str(tmp_path / "gate" / "tmp")
    assert (tmp_path / "gate" / "tmp").is_dir()


def test_a_runner_with_low_internal_temp_and_a_big_gate_dir_is_not_refused_and_the_command_carries_tmpdir(tmp_path, monkeypatch):
    """A fake ssh whose `df` answers by the paths asked: the internal temp dir is nearly full, the gate dir has room."""
    monkeypatch.setattr(check_tool, "_SHIPPED", {})
    scripts = []

    def ssh(host, script, timeout_s, stdin=None):
        scripts.append(script)
        if script.startswith("df -g"):
            paths = script.split("|")[0].split()[2:]
            return subprocess.CompletedProcess([], 0, b"2\n" if INTERNAL in paths else b"60\n", b"")
        return subprocess.CompletedProcess([], 1, b"", b"stop here")
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    monkeypatch.setattr(check_tool.runner_prep, "spec_of_checkout", lambda root: None)
    with pytest.raises(OSError, match="stop here"):  # past the free-space check, at the run dir
        check_tool._ship(tmp_path, check_tool.Config(remote="m4:/gate"))
    assert scripts[0].startswith("df -g /gate ") and INTERNAL not in scripts[0]
    assert INTERNAL not in check_tool.PROBE
    assert "TMPDIR" in _script(tmp_path, monkeypatch)
