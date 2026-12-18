"""Release gate: the engine about to ship opens a user's older app-support folder (#8041, #8049).

Two checks, each on a throwaway HOME built by tests/fixtures/upgrade_launch/build_fixture.py:

  launch  an old-schema app.duckdb (+ optionally a `.wal` left by a killed process) is opened by the engine and
          /api/health must answer within the budget; if not, the problem names the last Error line of the log.
  kill    the engine is SIGKILLed at the first `.wal`, 0.5 s later and after health, started again each time, and must
          still answer; the seeded clients row must survive. A failure names app.duckdb and the migration (the
          build_fixture.MIGRATIONS column found in the leftover `.wal`).

A poisoned WAL (the `clients` ALTER) is set aside by the engine (engine.unreplayable-wal-is-set-aside): `launch` on
it passes only when the engine starts, /api/health says `wal_set_aside` and the WAL sits next to app.duckdb as
`app.duckdb.wal.unreplayable-<stamp>`. A corrupt app.duckdb main file cannot be opened by anything, so `launch` on
the `corrupt` fixture is the case that must FAIL. The kill matrix is what keeps a build from poisoning a WAL.

Usage: python upgrade_launch_gate.py --engine src|<Fichero Server.app> [--mode launch|kill|both] [--budget SECONDS]
Exit 0 when clean, 1 with the problems printed one per line.
"""

from __future__ import annotations

import argparse
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve()
SERVER = HERE.parents[1]
sys.path.insert(0, str(SERVER / "tests" / "fixtures" / "upgrade_launch"))
import build_fixture  # noqa: E402

KILL_POINTS = ("wal-appears", "wal+0.5s", "after-health")


def _command(engine: str) -> tuple[list[str], dict[str, str]]:
    if engine == "src":
        return [sys.executable, "-m", "fichero_server"], {"PYTHONPATH": f"{SERVER / 'src'}:{SERVER}"}
    binary = Path(engine) / "Contents" / "MacOS" / "Fichero Server"
    if not binary.exists():
        raise SystemExit(f"no engine executable at {binary}")
    return [str(binary)], {}


def _start(engine: str, home: Path, sock: str, log: Path) -> subprocess.Popen:
    cmd, extra = _command(engine)
    env = dict(os.environ, HOME=str(home), FICHERO_UDS_PATH=sock, FICHERO_MULTIUSER="0", **extra)
    for name in ("FICHERO_BASE_PATH", "FICHERO_TOKEN_DIR", "FICHERO_MODEL_STORE_ROOT"):
        env.pop(name, None)
    proc = subprocess.Popen(
        cmd, env=env, stdout=log.open("ab"), stderr=subprocess.STDOUT, start_new_session=True,
    )
    proc.gate_engine, proc.gate_started = engine, time.monotonic()  # for the sandbox-trap refusal in _wait
    return proc


def _healthy(sock: str) -> bool:
    import httpx

    try:
        with httpx.Client(transport=httpx.HTTPTransport(uds=sock), base_url="http://localhost", timeout=2, verify=False) as c:
            r = c.get("/api/health")
            # An engine whose app database will not open still answers 200, with status "unhealthy", and then exits.
            return r.status_code == 200 and r.json().get("status") != "unhealthy"
    except Exception:  # noqa: BLE001 -- not up yet
        return False


def _health(sock: str) -> dict:
    import httpx

    with httpx.Client(transport=httpx.HTTPTransport(uds=sock), base_url="http://localhost", timeout=5, verify=False) as c:
        return c.get("/api/health").json()


def _end(proc: subprocess.Popen, sig: int) -> None:
    try:
        os.killpg(proc.pid, sig)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()


def _last_error(log: Path) -> str:
    lines = [ln for ln in log.read_text(errors="replace").splitlines() if "Error" in ln or "Traceback" in ln]
    return lines[-1].strip() if lines else "no Error line in the log"


#: exit 133 = 128 + SIGTRAP; Popen reports the signal as -5.
SANDBOX_TRAP_CODES = (133, -signal.SIGTRAP)


def _refuse_sandbox_trap(proc: subprocess.Popen) -> None:
    """The shipped engine is signed with app-sandbox + inherit: run alone it traps in libsecinit before any Python runs.
    That is not an upgrade failure, so the gate refuses instead of reporting a launch problem."""
    if proc.returncode in SANDBOX_TRAP_CODES and time.monotonic() - proc.gate_started < 2:
        raise SystemExit(
            f"the packaged engine {proc.gate_engine} exited {proc.returncode} (SIGTRAP) within 2 s: it is signed with "
            "app-sandbox + inherit and cannot run standalone (libsecinit traps before any Python runs). Run the gate on "
            "the staged engine before it is signed into the sandbox, or launch it through the parent Fichero.app."
        )


def _wait(proc: subprocess.Popen, sock: str, budget: float, until=None) -> bool:
    """True when health answers (or `until()` holds, if given) before the budget; False if the engine exits or time ends."""
    end = time.monotonic() + budget
    while time.monotonic() < end:
        if until is not None and until():
            return True
        if until is None and _healthy(sock):
            return True
        if proc.poll() is not None:
            _refuse_sandbox_trap(proc)
            return False
        time.sleep(0.1 if until else 0.3)
    return False


def launch_check(engine: str, wal_mode: str, budget: float = 120) -> list[str]:
    work = Path(tempfile.mkdtemp(prefix="fich_gate_", dir="/tmp"))
    sock, log = f"/tmp/fich_gate_{secrets.token_hex(4)}.sock", work / "engine.log"
    try:
        state = build_fixture.build(work / "home", wal_mode)
        proc = _start(engine, work / "home", sock, log)
        try:
            ok = _wait(proc, sock, budget)
            if ok and wal_mode == "poisoned":
                aside = sorted(state.glob("app.duckdb.wal.unreplayable-*"))
                if not aside or "wal_set_aside" not in _health(sock).get("dependencies", {}):
                    return [f"launch (poisoned wal): app.duckdb opened but its WAL was not set aside "
                            f"(files {[p.name for p in aside]}, health dependencies have no wal_set_aside)"]
        finally:
            _end(proc, signal.SIGTERM)
        if ok:
            return []
        return [f"launch ({wal_mode} wal): the engine did not answer /api/health within {budget:g}s "
                f"on an older app.duckdb: {_last_error(log)}"]
    finally:
        Path(sock).unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)


def _seed_survives(home: Path) -> bool:
    import duckdb

    conn = duckdb.connect(str(build_fixture.state_dir(home) / "app.duckdb"), read_only=False)
    try:
        return conn.execute("SELECT count(*) FROM clients WHERE id = ?", [build_fixture.SEED_CLIENT_ID]).fetchone()[0] == 1
    finally:
        conn.close()


def kill_check(engine: str, budget: float = 120) -> list[str]:
    problems: list[str] = []
    for point in KILL_POINTS:
        work = Path(tempfile.mkdtemp(prefix="fich_gate_", dir="/tmp"))
        sock, log = f"/tmp/fich_gate_{secrets.token_hex(4)}.sock", work / "engine.log"
        try:
            home = work / "home"
            state = build_fixture.build(home, "none")
            wal = state / "app.duckdb.wal"
            proc = _start(engine, home, sock, log)
            if point == "after-health":
                _wait(proc, sock, budget)
            else:
                _wait(proc, sock, budget, until=lambda: wal.exists())
                if point == "wal+0.5s":
                    time.sleep(0.5)
            leftover = wal.read_bytes() if wal.exists() else b""
            _end(proc, signal.SIGKILL)
            leftover = wal.read_bytes() if wal.exists() else leftover
            named = [f"{t}.{c}" for t, c in build_fixture.MIGRATIONS if c.encode() in leftover]
            again = _start(engine, home, sock, log)
            try:
                ok = _wait(again, sock, budget)
            finally:
                _end(again, signal.SIGTERM)
            if not ok:
                problems.append(
                    f"kill ({point}): after SIGKILL the engine did not answer again; app.duckdb.wal holds the "
                    f"migration {', '.join(named) or 'unknown'} that was not checkpointed: {_last_error(log)}"
                )
            elif not _seed_survives(home):
                problems.append(f"kill ({point}): app.duckdb lost the seeded clients row after the kill and restart")
        finally:
            Path(sock).unlink(missing_ok=True)
            shutil.rmtree(work, ignore_errors=True)
    return problems


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--engine", required=True, help="`src` or a Fichero Server.app")
    ap.add_argument("--mode", choices=("launch", "kill", "both"), default="both")
    ap.add_argument("--budget", type=float, default=120)
    ap.add_argument("--wal", choices=build_fixture.WAL_MODES, default="replayable")
    args = ap.parse_args(argv)
    problems: list[str] = []
    if args.mode in ("launch", "both"):
        problems += launch_check(args.engine, args.wal, args.budget)
    if args.mode in ("kill", "both"):
        problems += kill_check(args.engine, args.budget)
    for p in problems:
        print(f"UPGRADE-LAUNCH GATE: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
