"""Release gate: the engine about to ship opens a user's older app-support folder (#8041, #8049).

Three checks, each on a throwaway HOME built by tests/fixtures/upgrade_launch/build_fixture.py:

  launch  an old-schema app.duckdb (+ optionally a `.wal` left by a killed process) is opened by the engine and
          /api/health must answer within the budget; if not, the problem names the last Error line of the log.
  kill    the engine is SIGKILLed at the first `.wal`, 0.5 s later and after health, started again each time, and must
          still answer; the seeded clients row must survive. A failure names app.duckdb and the migration (the
          build_fixture.MIGRATIONS column found in the leftover `.wal`).

A poisoned WAL (the `clients` ALTER) is set aside by the engine (engine.unreplayable-wal-is-set-aside): `launch` on
it passes only when the engine starts, /api/health says `wal_set_aside` and the WAL sits next to app.duckdb as
`app.duckdb.wal.unreplayable-<stamp>`. A corrupt app.duckdb main file cannot be opened by anything, so `launch` on
the `corrupt` fixture is the case that must FAIL. The kill matrix is what keeps a build from poisoning a WAL.

  backlog a project holds a backlog of PDFs; thumbnails and displays of every one are asked for concurrently, the engine is
          SIGKILLed mid-work and started again, the requests are made again, and after the derivative queue empties
          the restarted engine must still be running, no job unfinished, and no new Fichero crash report since the gate began.

Usage: python upgrade_launch_gate.py --engine src|<Fichero Server.app> [--mode launch|kill|backlog|both] [--budget SECONDS]
Exit 0 when clean, 1 with the problems printed one per line.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import os
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from _engine_harness import EngineProcess, _install_hooks

HERE = Path(__file__).resolve()
SERVER = HERE.parents[1]
# The release interpreter runs this file with no PYTHONPATH (#8495): the engine is imported from its own checkout.
sys.path.insert(0, str(SERVER / "src"))
sys.path.insert(0, str(HERE.parents[2] / "scripts"))  # the repository's ios_launch_check, the one crash-report scanner
sys.path.insert(0, str(SERVER / "tests" / "fixtures" / "upgrade_launch"))
import build_fixture  # noqa: E402
from ios_launch_check import crash_reports  # noqa: E402

KILL_POINTS = ("wal-appears", "wal+0.5s", "after-health")


def _command(engine: str) -> tuple[list[str], dict[str, str]]:
    if engine == "src":
        return [sys.executable, "-m", "fichero_server"], {"PYTHONPATH": f"{SERVER / 'src'}:{SERVER}"}
    binary = Path(engine) / "Contents" / "MacOS" / "Fichero Server"
    if not binary.exists():
        raise SystemExit(f"no engine executable at {binary}")
    return [str(binary)], {}


def _auth_headers(token: str, library: Path) -> dict[str, str]:
    """What the app and CLI send a staged engine: the library, and its shared-secret token as a Bearer (#742, #9540)."""
    return {"X-Fichero-Library-Path": str(library), "Authorization": f"Bearer {token}"}


def _start(engine: str, home: Path, sock: str, log: Path, token: str | None = None) -> EngineProcess:
    """Launch the engine with HOME at `home` and `token` (a new one when none is given) as its bootstrap token. It is registered with the harness, so a gate killed mid-run (a timeout,
    a Ctrl-C during release-all) still stops it at exit or on a signal."""
    from fichero_server.security.real_data_guard import refuse_real_base

    refuse_real_base(str(home))  # the gate's engine runs on a scratch HOME, never the owner's real libraries
    cmd, extra = _command(engine)
    token = token or secrets.token_urlsafe(24)
    env = dict(os.environ, HOME=str(home), FICHERO_UDS_PATH=sock, FICHERO_MULTIUSER="0", FICHERO_BOOTSTRAP_TOKEN=token, **extra)
    for name in ("FICHERO_BASE_PATH", "FICHERO_TOKEN_DIR", "FICHERO_MODEL_STORE_ROOT"):
        env.pop(name, None)
    _install_hooks()
    with log.open("ab") as out:
        proc = subprocess.Popen(cmd, env=env, stdout=out, stderr=subprocess.STDOUT, start_new_session=True)
    return EngineProcess(proc, token=token, base_path=str(home), uds_path=sock, log_path=str(log))


def _health(sock: str, timeout: float = 5):
    with httpx.Client(transport=httpx.HTTPTransport(uds=sock), base_url="http://localhost", timeout=timeout) as c:
        return c.get("/api/health")


def _healthy(sock: str) -> bool:
    try:
        r = _health(sock, 2)
        # An engine whose app database will not open still answers 200, with status "unhealthy", and then exits.
        return r.status_code == 200 and r.json().get("status") != "unhealthy"
    except (httpx.TransportError, ValueError):  # not up yet, or not JSON yet
        return False


def _end(ep: EngineProcess, sig: int) -> None:
    """Send `sig` to the engine's group and wait for it; `stop` then deregisters it from the harness."""
    ep._signal_group(sig)
    try:
        ep.proc.wait(timeout=20)
    except subprocess.TimeoutExpired:
        ep._signal_group(signal.SIGKILL)
        ep.proc.wait()
    ep.stop()


def _last_error(log: Path) -> str:
    lines = [ln for ln in log.read_text(errors="replace").splitlines() if "Error" in ln or "Traceback" in ln]
    return lines[-1].strip() if lines else "no Error line in the log"


#: exit 133 = 128 + SIGTRAP; Popen reports the signal as -5.
SANDBOX_TRAP_CODES = (133, -signal.SIGTRAP)


def _refuse_sandbox_trap(proc: subprocess.Popen, engine: str, started: float) -> None:
    """The shipped engine is signed with app-sandbox + inherit: run alone it traps in libsecinit before any Python runs.
    That is not an upgrade failure, so the gate refuses instead of reporting a launch problem."""
    if proc.returncode in SANDBOX_TRAP_CODES and time.monotonic() - started < 2:
        raise SystemExit(
            f"the packaged engine {engine} exited {proc.returncode} (SIGTRAP) within 2 s: it is signed with "
            "app-sandbox + inherit and cannot run standalone (libsecinit traps before any Python runs). Run the gate on "
            "the staged engine before it is signed into the sandbox, or launch it through the parent Fichero.app."
        )


def _wait(ep: EngineProcess, engine: str, sock: str, budget: float, until=None) -> bool:
    """True when health answers (or `until()` holds, if given) before the budget; False if the engine exits or time ends."""
    proc = ep.proc
    started = time.monotonic()
    end = started + budget
    while time.monotonic() < end:
        if proc.poll() is not None:  # first, so a slow httpx import cannot push a fast exit past the 2 s window
            _refuse_sandbox_trap(proc, engine, started)
            return False
        if until is not None and until():
            return True
        if until is None and _healthy(sock):
            return True
        time.sleep(0.1 if until else 0.3)
    return False


def launch_check(engine: str, wal_mode: str, budget: float = 120) -> list[str]:
    work = Path(tempfile.mkdtemp(prefix="fich_gate_", dir="/tmp"))
    sock, log = f"/tmp/fich_gate_{secrets.token_hex(4)}.sock", work / "engine.log"
    try:
        state = build_fixture.build(work / "home", wal_mode)
        ep = _start(engine, work / "home", sock, log)
        try:
            ok = _wait(ep, engine, sock, budget)
            if ok and wal_mode == "poisoned":
                aside = sorted(state.glob("app.duckdb.wal.unreplayable-*"))
                if not aside or "wal_set_aside" not in _health(sock).json().get("dependencies", {}):
                    return [f"launch (poisoned wal): app.duckdb opened but its WAL was not set aside "
                            f"(files {[p.name for p in aside]}, health dependencies have no wal_set_aside)"]
        finally:
            _end(ep, signal.SIGTERM)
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
            ep = _start(engine, home, sock, log)
            if point == "after-health":
                _wait(ep, engine, sock, budget)
            else:
                _wait(ep, engine, sock, budget, until=lambda: wal.exists())
                if point == "wal+0.5s":
                    time.sleep(0.5)
            leftover = wal.read_bytes() if wal.exists() else b""
            _end(ep, signal.SIGKILL)
            leftover = wal.read_bytes() if wal.exists() else leftover
            named = [f"{t}.{c}" for t, c in build_fixture.MIGRATIONS if c.encode() in leftover]
            again = _start(engine, home, sock, log)
            try:
                ok = _wait(again, engine, sock, budget)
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


CRASH_REPORTS = Path.home() / "Library" / "Logs" / "DiagnosticReports"


def _request_derivatives(sock: str, headers: dict, doc_ids: list[str]) -> None:
    """Ask for the thumbnail and the display of every document at once; answers and failures are not judged here:
    the engine being killed under these requests is the point."""
    urls = [f"/api/storage/{kind}/{d}" for d in doc_ids for kind in ("thumbnail", "display")]
    with httpx.Client(transport=httpx.HTTPTransport(uds=sock), base_url="http://localhost", timeout=30) as c:
        def one(url: str) -> None:
            try:
                c.get(url, headers=headers)
            except httpx.HTTPError:
                pass

        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as pool:
            list(pool.map(one, urls))


def _unfinished(sock: str, headers: dict) -> list[str]:
    """`kind:state` of every job running, waiting, paused or stalled (a row left stalled by the kill counts); a list that cannot be read is one `unreadable:` entry."""
    try:
        with httpx.Client(transport=httpx.HTTPTransport(uds=sock), base_url="http://localhost", timeout=10) as c:
            r = c.get("/api/activity/jobs", headers=headers)
        if r.status_code != 200:
            return [f"unreadable: {r.status_code} {r.text[:150]}"]
        # An embed row waits paused for the search model, which the scratch HOME does not have: not derivative work.
        return [f"{j.get('task_type')}:{j.get('state')}" for j in r.json().get("jobs", [])
                if j.get("state") in ("running", "waiting", "paused", "stalled") and (j.get("task_type"), j.get("state")) != ("embed", "paused")]
    except (httpx.HTTPError, ValueError) as exc:
        return [f"unreadable: {type(exc).__name__} {exc}"]


def _queue_empty(sock: str, headers: dict) -> bool:
    return _unfinished(sock, headers) == []


def backlog_check(engine: str, budget: float = 120, reports_dir: Path | None = None) -> list[str]:
    reports_dir = CRASH_REPORTS if reports_dir is None else reports_dir
    work = Path(tempfile.mkdtemp(prefix="fich_gate_", dir="/tmp"))
    sock, log = f"/tmp/fich_gate_{secrets.token_hex(4)}.sock", work / "engine.log"
    started_at = time.time()
    try:
        home = work / "home"
        build_fixture.build(home, "none")
        pdfs = build_fixture.build_pdfs(work / "pdfs")
        library = work / "Backlog.fichero"
        ep = _start(engine, home, sock, log)
        headers = _auth_headers(ep.token, library)
        try:
            if not _wait(ep, engine, sock, budget):
                return [f"backlog: the engine did not answer /api/health within {budget:g}s: {_last_error(log)}"]
            with httpx.Client(transport=httpx.HTTPTransport(uds=sock), base_url="http://localhost", timeout=60) as c:
                made = c.post("/api/library", json={"path": str(library)}, headers=headers)
                if made.status_code != 200:
                    return [f"backlog: the project was not created ({made.status_code}): {made.text[:200]}"]
                ids = []
                for pdf in pdfs:
                    r = c.post("/api/ingest/file", json={"path": str(pdf), "copy_mode": True, "auto_embed": False}, headers=headers)
                    if r.status_code != 200:
                        return [f"backlog: ingest of {pdf.name} answered {r.status_code}: {r.text[:200]}"]
                    ids.append(r.json()["id"])
            with concurrent.futures.ThreadPoolExecutor(max_workers=1) as one:
                requests = one.submit(_request_derivatives, sock, headers, ids)
                time.sleep(0.5)
                _end(ep, signal.SIGKILL)  # mid-work: the requests above are still in flight
                requests.result()
        finally:
            ep.stop()
        again = _start(engine, home, sock, log, ep.token)
        try:
            if not _wait(again, engine, sock, budget):
                return [f"backlog: after SIGKILL under {len(pdfs)} PDFs the engine did not answer again: {_last_error(log)}"]
            _request_derivatives(sock, headers, ids)
            if not _wait(again, engine, sock, budget, until=lambda: _queue_empty(sock, headers)):
                return [f"backlog: the derivative queue did not empty within {budget:g}s or the engine exited; still unfinished: {_unfinished(sock, headers)}; {_last_error(log)}"]
            time.sleep(2)  # a native crash after the last answer shows here
            problems = []
            if again.proc.poll() is not None or not _queue_empty(sock, headers):
                problems.append(f"backlog: the engine exited, or work was queued again, after the derivative queue emptied: {_last_error(log)}")
            crashes = crash_reports(reports_dir, started_at)  # `Fichero*` only: a source engine's own crash is a `Python*` report and is not counted
            if crashes:
                problems.append(f"backlog: new crash report(s) since the gate began: {', '.join(p.name for p in crashes)}")
            return problems
        finally:
            _end(again, signal.SIGTERM)
    finally:
        Path(sock).unlink(missing_ok=True)
        shutil.rmtree(work, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--engine", required=True, help="`src` or a Fichero Server.app")
    ap.add_argument("--mode", choices=("launch", "kill", "backlog", "both"), default="both")
    ap.add_argument("--budget", type=float, default=120)
    ap.add_argument("--wal", choices=build_fixture.WAL_MODES, default=None,
                    help="one WAL case; by default `--mode both` runs replayable and poisoned, otherwise replayable")
    args = ap.parse_args(argv)
    problems: list[str] = []
    if args.mode in ("launch", "both"):
        wals = [args.wal] if args.wal else (["replayable", "poisoned"] if args.mode == "both" else ["replayable"])
        for wal in wals:
            problems += launch_check(args.engine, wal, args.budget)
    if args.mode in ("kill", "both"):
        problems += kill_check(args.engine, args.budget)
    if args.mode in ("backlog", "both"):
        problems += backlog_check(args.engine, args.budget)
    for p in problems:
        print(f"UPGRADE-LAUNCH GATE: {p}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
