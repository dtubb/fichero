"""The release smoke stops only the dev engine on the app's container socket, not other lanes' engines (#6244),
and only while the pid in that socket's pid file is a fichero_server process (#7247)."""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "smoke-release-embedded-backend.sh"
PIDFILE_UNDER_HOME = "Library/Containers/app.fichero.fichero/Data/tmp/fichero.sock.pid"


def _function_and_pidfile() -> str:
    """The pid-file assignment and `dev_engine_pids`, as the script writes them."""
    lines = SCRIPT.read_text().splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("DEV_ENGINE_PIDFILE="))
    end = next(i for i in range(start, len(lines)) if lines[i] == "}")
    return "\n".join(lines[start:end + 1])


def _pids(home: Path) -> str:
    out = subprocess.run(
        ["bash", "-c", f'{_function_and_pidfile()}\ndev_engine_pids'],
        env={"HOME": str(home), "PATH": "/usr/bin:/bin"}, capture_output=True, text=True, check=True,
    )
    return out.stdout.strip()


def _pidfile(home: Path) -> Path:
    path = home / PIDFILE_UNDER_HOME
    path.parent.mkdir(parents=True)
    return path


def _sleeper(*extra: str) -> subprocess.Popen:
    return subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", *extra])


def test_the_engine_on_the_container_socket_is_the_one_named(tmp_path):
    engine = _sleeper("-m", "fichero_server")
    try:
        _pidfile(tmp_path).write_text(str(engine.pid))
        assert _pids(tmp_path) == str(engine.pid)
    finally:
        engine.kill()
        engine.wait()


def test_a_pid_that_is_not_a_fichero_server_process_is_not_named(tmp_path):
    other = _sleeper()
    try:
        _pidfile(tmp_path).write_text(str(other.pid))
        assert _pids(tmp_path) == ""
    finally:
        other.kill()
        other.wait()


def test_no_pid_file_names_nothing(tmp_path):
    assert _pids(tmp_path) == ""


def test_every_stop_goes_through_the_named_pids():
    text = SCRIPT.read_text()
    assert "uds_transport:app --uds'" not in text
    assert text.count("$(dev_engine_pids)") >= 3
