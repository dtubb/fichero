"""#7766: a runner's Python rungs run in a venv synced from the commit's own uv.lock, so a step that adds a dependency imports it in red-on-base.

A fake `uv` stands in for the real one: `uv venv` makes the interpreter, `uv export` writes the lock's requirements, `uv pip install`
records what went in. The script runs for real under sh.
"""
from __future__ import annotations

import subprocess
import sys
import time

import pytest

from fichero_builder import check_tool, journal, lock_venv

FAKE_UV = """#!/bin/sh
case "$1 $2" in
  "venv -q") for last; do :; done; sleep 1; mkdir -p "$last/bin"; printf '#!/bin/sh\\n' > "$last/bin/python"; chmod +x "$last/bin/python" ;;
  "pip freeze") echo "pytest==9.0" ;;
  "export --frozen") while [ "$1" != "-o" ]; do shift; done; echo "pypdf==6.0" > "$2" ;;
  "pip install") for last; do :; done; cat "$last" >> "$UV_LOG" ;;
esac
"""


def _run_script(script: str, home, log):
    return subprocess.run(["sh", "-c", script], capture_output=True, text=True,
                          env={"HOME": str(home), "PATH": f"{home}/.local/bin:/usr/bin:/bin", "UV_LOG": str(log)})


def test_the_lock_venv_is_built_from_the_commits_lock_once(tmp_path):
    (tmp_path / ".local/bin").mkdir(parents=True)
    uv = tmp_path / ".local/bin/uv"
    uv.write_text(FAKE_UV)
    uv.chmod(0o755)
    lock = tmp_path / "run-1/fichero-server/uv.lock"
    lock.parent.mkdir(parents=True)
    lock.write_text("version = 1\n")
    log = tmp_path / "uv.log"
    script = lock_venv.script("/gate/venv/bin/python", str(tmp_path / "gate"), str(lock))
    first = _run_script(script, tmp_path, log)
    assert first.returncode == 0, first.stderr
    py = first.stdout.strip().splitlines()[-1]
    assert py.startswith(str(tmp_path / "gate/lockvenv/")) and py.endswith("/bin/python")
    assert "pypdf==6.0" in log.read_text() and "pytest==9.0" in log.read_text()
    log.unlink()
    again = _run_script(script, tmp_path, log)  # same lock: the cached venv, nothing installed
    assert again.stdout.strip().splitlines()[-1] == py and not log.exists()  # #9315: the status line comes before the path
    lock.write_text("version = 1\n# pypdf\n")  # a new lock is a new venv
    assert _run_script(script, tmp_path, log).stdout.strip() != py


def _fake_uv(tmp_path):
    (tmp_path / ".local/bin").mkdir(parents=True)
    uv = tmp_path / ".local/bin/uv"
    uv.write_text(FAKE_UV)
    uv.chmod(0o755)
    lock = tmp_path / "run-1/fichero-server/uv.lock"
    lock.parent.mkdir(parents=True)
    lock.write_text("version = 1\n")
    return lock


def test_two_rungs_asking_for_one_lock_build_it_once(tmp_path):
    lock = _fake_uv(tmp_path)
    log = tmp_path / "uv.log"
    script = lock_venv.script("/gate/venv/bin/python", str(tmp_path / "gate"), str(lock))
    env = {"HOME": str(tmp_path), "PATH": f"{tmp_path}/.local/bin:/usr/bin:/bin", "UV_LOG": str(log)}
    procs = [subprocess.Popen(["sh", "-c", script], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env) for _ in range(2)]
    outs = [p.communicate() for p in procs]
    assert [p.returncode for p in procs] == [0, 0], outs
    assert outs[0][0] == outs[1][0] and "/lockvenv/" in outs[0][0]
    installed = log.read_text() if log.exists() else "<no log>"
    assert installed.count("pytest==9.0") == 1, f"the second rung waited and reused the first's venv: log={installed!r} outs={outs!r}"
    assert not list((tmp_path / "gate/lockvenv").glob("*.lock")), "the build lock is released"


def test_only_the_newest_venvs_are_kept(tmp_path):
    lock = _fake_uv(tmp_path)
    log = tmp_path / "uv.log"
    for n in range(lock_venv.KEEP + 2):
        lock.write_text(f"version = {n}\n")
        assert _run_script(lock_venv.script("/g/python", str(tmp_path / "gate"), str(lock)), tmp_path, log).returncode == 0
        time.sleep(1.1)  # ls -t orders by whole-second mtime
    assert len([d for d in (tmp_path / "gate/lockvenv").iterdir() if (d / ".ok").exists()]) == lock_venv.KEEP


def test_a_remote_run_uses_the_lock_venv_python(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, remote="": str(tmp_path / "gate/run-1"))
    monkeypatch.setattr(check_tool, "_gate_python", lambda cfg, gate: "/gate/venv/bin/python")
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, **k: seen.setdefault("sync", script) and subprocess.CompletedProcess([], 0, b"LOCKVENV=miss\n/gate/lockvenv/abc/bin/python\n", b""))
    monkeypatch.setattr(check_tool, "_remote_heavy", lambda py, lock, script, **k: script)
    monkeypatch.setattr(check_tool, "_remote_back", lambda remote: None)
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: seen.setdefault("script", argv[-1]) and {"exit_code": 0, "stderr_tail": ""})
    cfg = check_tool.Config(remote="m4:/gate", lock_venv="fichero-server/uv.lock")
    check_tool._remote_run("t", [check_tool._py(cfg), "-c", "pass"], tmp_path, 60, cfg, None, None)
    assert "run-1/fichero-server/uv.lock" in seen["sync"]
    assert "/gate/lockvenv/abc/bin/python" in seen["script"] and "/gate/venv/bin/python" not in seen["script"]


def test_a_failed_sync_is_an_outage_not_a_red(tmp_path, monkeypatch):
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, remote="": str(tmp_path / "gate/run-1"))
    monkeypatch.setattr(check_tool, "_gate_python", lambda cfg, gate: sys.executable)
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, **k: subprocess.CompletedProcess([], 1, b"", b"uv: no such lock"))
    downs = []
    monkeypatch.setattr(check_tool, "_remote_down", lambda cfg, why, remote="": downs.append(why))
    cfg = check_tool.Config(remote="m4:/gate", lock_venv="fichero-server/uv.lock")
    assert check_tool._remote_run("t", [check_tool._py(cfg)], tmp_path, 60, cfg, None, None) is None
    assert "uv: no such lock" in downs[0]


def test_a_sync_reports_a_miss_when_it_builds_and_a_hit_when_it_reuses(tmp_path):
    """#9315: each sync says whether its venv was cached, so the metrics can count hit rates."""
    lock = _fake_uv(tmp_path)
    log = tmp_path / "uv.log"
    gate = str(tmp_path / "gate")
    env = {"HOME": str(tmp_path), "PATH": f"{tmp_path}/.local/bin:/usr/bin:/bin", "UV_LOG": str(log)}

    def ssh(host, script, timeout, **kwargs):
        return subprocess.run(["sh", "-c", script], capture_output=True, env=env)

    first_py, first = lock_venv.python_status(ssh, "h", "/g/python", gate, str(lock))
    assert first == "miss" and first_py.endswith("/bin/python")
    again_py, again = lock_venv.python_status(ssh, "h", "/g/python", gate, str(lock))
    assert (again_py, again) == (first_py, "hit")
    lock.write_text("version = 1\n# new\n")
    assert lock_venv.python_status(ssh, "h", "/g/python", gate, str(lock))[1] == "miss"
    assert lock_venv.python_status(ssh, "h", "/g/python", gate, "")  == ("/g/python", "off")


@pytest.mark.parametrize("status", ["hit", "miss"])
def test_a_remote_run_journals_the_lock_venv_cache(tmp_path, monkeypatch, status):
    """#9315: each remote rung writes one `lock-venv` ci row with whether its venv was cached, the input of the Python hit rate."""
    rows = []
    monkeypatch.setattr(journal, "append", lambda event, **fields: rows.append((event, fields)))
    monkeypatch.setattr(check_tool, "_ship", lambda root, cfg, remote="": str(tmp_path / "gate/run-1"))
    monkeypatch.setattr(check_tool, "_gate_python", lambda cfg, gate: "/gate/venv/bin/python")
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, **k: subprocess.CompletedProcess([], 0, f"LOCKVENV={status}\n/gate/lockvenv/abc/bin/python\n".encode(), b""))
    monkeypatch.setattr(check_tool, "_remote_heavy", lambda py, lock, script, **k: script)
    monkeypatch.setattr(check_tool, "_remote_back", lambda remote: None)
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: {"exit_code": 0, "stderr_tail": ""})
    cfg = check_tool.Config(remote="m4:/gate", lock_venv="fichero-server/uv.lock")
    check_tool._remote_run("t", [check_tool._py(cfg), "-c", "pass"], tmp_path, 60, cfg, None, None)
    venv = [f for e, f in rows if e == "ci" and f.get("state") == "lock-venv"]
    assert len(venv) == 1, rows
    assert venv[0]["cache"] == status and venv[0]["host"] == "m4" and venv[0]["seconds"] >= 0
