"""engine.dev-local-starts-its-engine: start_dev_local_engine.sh picks its python from FICHERO_PYTHON_BIN, then
fichero-server/.venv, then ../fichero-gate/venv (#7104)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "start_dev_local_engine.sh"
# The script is the Dev Local Xcode scheme's launcher: #!/bin/zsh, and its socket is in the sandboxed app's
# ~/Library/Containers. Running it needs macOS; the builder job on ubuntu-latest has no /bin/zsh.
MACOS_ONLY = pytest.mark.skipif(sys.platform != "darwin", reason="runs the Dev Local scheme's macOS-only zsh launcher")


def _python(tmp_path, env_bin=None, venv=False, gate=False):
    root = tmp_path / "checkout"
    (root / "scripts").mkdir(parents=True)
    shutil.copy(SCRIPT, root / "scripts" / SCRIPT.name)
    for wanted, rel in ((venv, root / "fichero-server/.venv/bin"), (gate, tmp_path / "fichero-gate/venv/bin")):
        if wanted:
            rel.mkdir(parents=True)
            (rel / "python").write_text("#!/bin/sh\n")
            (rel / "python").chmod(0o755)
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path)}
    if env_bin:
        env["FICHERO_PYTHON_BIN"] = env_bin
    run = subprocess.run(["/bin/zsh", str(root / "scripts" / SCRIPT.name), "--print-python"], capture_output=True, text=True, env=env)
    return run, root


@MACOS_ONLY
def test_the_env_override_wins(tmp_path):
    override = tmp_path / "override-python"  # the lookup takes the first candidate that runs, so the override must exist
    override.write_text("#!/bin/sh\n")
    override.chmod(0o755)
    run, _ = _python(tmp_path, env_bin=str(override), venv=True, gate=True)
    assert run.stdout.strip() == str(override), run.stderr


@MACOS_ONLY
def test_the_checkout_venv_comes_before_the_gate_venv(tmp_path):
    run, root = _python(tmp_path, venv=True, gate=True)
    assert run.stdout.strip() == f"{root}/fichero-server/.venv/bin/python", run.stderr


@MACOS_ONLY
def test_the_gate_venv_is_the_last_resort(tmp_path):
    run, root = _python(tmp_path, gate=True)
    assert run.stdout.strip() == f"{root}/../fichero-gate/venv/bin/python", run.stderr


@MACOS_ONLY
def test_no_python_fails_loudly(tmp_path):
    run, _ = _python(tmp_path)
    assert run.returncode == 1 and "no working python" in run.stderr.lower()


@MACOS_ONLY
def test_no_python_keeps_the_log_it_adds_its_line_to(tmp_path):
    """#6532: the log is the only record of earlier starts, so the failed start appends."""
    log = tmp_path / "code/fichero-worktrees/.devlogs/dev_engine.log"
    log.parent.mkdir(parents=True)
    log.write_text("an earlier start\n")
    run, _ = _python(tmp_path)
    assert run.returncode == 1, run.stderr
    assert log.read_text().startswith("an earlier start\n") and "no working python" in log.read_text().lower()


def test_no_script_starts_the_engine_through_uvicorn():
    """engine.one-start-route: a script under scripts/ starts the engine with `python -m fichero_server` (so main() runs)."""
    offenders = []
    for path in sorted(SCRIPT.parent.rglob("*")):
        if path.suffix not in {".sh", ".py"}:
            continue
        for number, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            if "uvicorn fichero_server" in line:
                offenders.append(f"{path.name}:{number}")
    assert not offenders, offenders


def _stop(tmp_path, process_args):
    """Run `--stop` with a pid file naming a live process started with `process_args`; return (process, pid file)."""
    py = tmp_path / "python"
    py.write_text("#!/bin/sh\nexit 0\n")
    py.chmod(0o755)
    run_dir = tmp_path / "Library/Containers/app.fichero.fichero/Data/tmp"
    run_dir.mkdir(parents=True)
    pidfile = run_dir / "fichero.sock.pid"
    process = subprocess.Popen(process_args)
    pidfile.write_text(str(process.pid))
    env = {"PATH": "/usr/bin:/bin", "HOME": str(tmp_path), "FICHERO_PYTHON_BIN": str(py)}
    subprocess.run(["/bin/zsh", str(SCRIPT), "--stop"], capture_output=True, text=True, env=env, timeout=60)
    return process, pidfile


@MACOS_ONLY
def test_stop_ends_a_fichero_server_engine_and_removes_the_pid_file(tmp_path):
    process, pidfile = _stop(tmp_path, ["/bin/sh", "-c", "sleep 60; true", "x", "-m", "fichero_server"])
    try:
        assert process.wait(timeout=20) != 0 and not pidfile.exists()
    finally:
        process.kill()


@MACOS_ONLY
def test_stop_leaves_an_unrelated_process_that_holds_a_stale_pid(tmp_path):
    process, pidfile = _stop(tmp_path, ["/bin/sleep", "60"])
    try:
        assert process.poll() is None and not pidfile.exists()
    finally:
        process.kill()


def test_the_launcher_starts_main_and_appends_to_its_log():
    text = SCRIPT.read_text()
    assert '"$PY" -m fichero_server' in text
    assert 'open(sys.argv[1], "a")' in text


_FAKE_ENGINE = """
import socket, sys
s = socket.socket(socket.AF_UNIX); s.bind(sys.argv[1]); s.listen(5)
while True:
    c, _ = s.accept(); c.recv(4096)
    c.sendall(b'HTTP/1.1 200 OK\\r\\nContent-Length: 0\\r\\nConnection: close\\r\\n\\r\\n'); c.close()
"""


def _pre_action_start(started_in):
    """Run `dev_engine.sh start` against a fake engine started in `started_in` by a Python outside every checkout;
    return (its output, whether the launcher ran)."""
    import tempfile
    import time

    with tempfile.TemporaryDirectory(prefix="deveng") as scratch:  # short: a Unix socket path is at most 104 bytes
        sock = Path(scratch) / "s.sock"
        launcher = Path(scratch) / "launch.sh"
        launcher.write_text(f'echo launched > "{scratch}/launched"\n')
        engine = subprocess.Popen([sys.executable, "-c", _FAKE_ENGINE, str(sock), "-m", "fichero_server"], cwd=started_in or scratch)
        try:
            Path(f"{sock}.pid").write_text(str(engine.pid))
            for _ in range(50):
                if sock.exists():
                    break
                time.sleep(0.1)
            env = {"PATH": "/usr/bin:/bin", "HOME": scratch, "FICHERO_UDS_PATH": str(sock), "DEV_ENGINE_LAUNCH": str(launcher)}
            run = subprocess.run(["/bin/bash", str(SCRIPT.parent / "dev_engine.sh"), "start"], capture_output=True, text=True, env=env, timeout=60)
            return run.stdout + run.stderr, (Path(scratch) / "launched").exists()
        finally:
            engine.kill()
            engine.wait()


@MACOS_ONLY
def test_the_run_pre_action_keeps_this_checkouts_engine_when_its_python_is_outside_the_checkout():
    """#6532: an engine on the gate venv names no checkout in its command line; it was restarted at every Run."""
    output, launched = _pre_action_start(started_in=SCRIPT.parents[1])
    assert "already answering" in output and not launched, output


@MACOS_ONLY
def test_the_run_pre_action_restarts_an_engine_started_in_another_folder():
    output, launched = _pre_action_start(started_in=None)
    assert launched, output


@MACOS_ONLY
def test_every_start_and_stop_writes_who_asked_and_what_became_of_the_previous_engine():
    """#6532: six restarts in a day left no trace of who asked. Each run appends one line to the engine's log:
    the caller's pid and program name (never its arguments), the app's pid and what became of the previous engine."""
    import os
    import shlex
    import tempfile

    with tempfile.TemporaryDirectory(prefix="h", dir="/tmp") as home:  # short: the socket path is at most 104 bytes
        # A stand-in Python: the launch call starts a health server named like the engine and writes its pid file.
        py = Path(home) / "python"
        py.write_text(
            "#!/bin/sh\n"
            'if [ "$1" = "-c" ] && [ $# -gt 2 ]; then\n'
            f'  {shlex.quote(sys.executable)} -c "{_FAKE_ENGINE}" "$FICHERO_UDS_PATH" -m fichero_server >/dev/null 2>&1 &\n'
            '  echo $! > "$4"\n'
            "fi\nexit 0\n"
        )
        py.chmod(0o755)
        env = {"PATH": "/usr/bin:/bin", "HOME": home, "FICHERO_PYTHON_BIN": str(py), "FICHERO_PARENT_PID": "4242"}
        log = Path(home) / "code/fichero-worktrees/.devlogs/dev_engine.log"
        try:
            for _ in range(2):
                subprocess.run(["/bin/zsh", str(SCRIPT)], capture_output=True, text=True, env=env, timeout=120)
            first, second = [line for line in log.read_text().splitlines() if "start_dev_local_engine: start" in line]
        finally:
            subprocess.run(["/bin/zsh", str(SCRIPT), "--stop"], capture_output=True, text=True, env=env, timeout=60)
        stop = [line for line in log.read_text().splitlines() if "start_dev_local_engine: stop" in line]
    program = subprocess.run(["/bin/ps", "-o", "comm=", "-p", str(os.getpid())], capture_output=True, text=True).stdout.strip()
    for line in (first, second, *stop):
        assert f"caller pid {os.getpid()} ({program});" in line and "app pid 4242" in line, line
    assert first.endswith("previous engine: none"), first
    assert second.endswith("stopped by this run"), second
    assert len(stop) == 1 and stop[0].endswith("stopped by this run"), stop
