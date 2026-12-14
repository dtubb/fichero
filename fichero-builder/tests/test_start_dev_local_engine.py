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
