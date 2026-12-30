"""Builds the app-support folder the upgrade-launch gate starts the engine on (#8041, #8049).

Nothing here is a real user's data: every row is made up. The folder is the engine's default state dir under a
throwaway HOME (`<home>/Library/Application Support/Fichero`) and holds

  * app.duckdb made by an OLDER schema: the current one with `clients.key_algorithm` removed, so the engine's
    open runs that ALTER ... ADD COLUMN as a migration (MIGRATIONS names every such column);
  * a seeded `clients` row (SEED_CLIENT_ID), so a lost row is visible;
  * a small library, global.fichero, with no documents;
  * optionally a `.wal` left by a process that was SIGKILLed after an ALTER ... ADD COLUMN that was never
    checkpointed: `replayable` is one DuckDB replays (a table with nothing hanging off it), `poisoned` is the
    `clients` ALTER, which DuckDB cannot replay ("GetDefaultDatabase with no default database set") and which
    kills every open natively; the engine sets such a WAL aside (engine.unreplayable-wal-is-set-aside) and starts;
  * `corrupt` leaves no WAL but overwrites app.duckdb's main file with bytes that are not a DuckDB file: nothing
    can open it, so the launch gate must be red on it.

Usage: python build_fixture.py <home> [none|replayable|poisoned|corrupt]   (needs fichero_server and duckdb importable)
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve()
SRC = HERE.parents[3] / "src"

#: (table, column) pairs the old-schema app.duckdb lacks: the migrations the engine runs at open.
MIGRATIONS = (("clients", "key_algorithm"),)
SEED_CLIENT_ID = "upgrade-launch-seed-client"
WAL_MODES = ("none", "replayable", "poisoned", "corrupt")


def state_dir(home: Path) -> Path:
    return home / "Library" / "Application Support" / "Fichero"


def _schema(state: Path) -> None:
    sys.path.insert(0, str(SRC))
    os.environ["FICHERO_MULTIUSER"] = "0"
    from fichero_server.db import Database
    from fichero_server.db.app import AppDatabase

    app = AppDatabase(state / "app.duckdb")
    app.conn.execute(
        "INSERT INTO clients (id, user_id, kind, name, public_key_pem) VALUES (?, 'u', 'cli', 'seed', 'pem')",
        [SEED_CLIENT_ID],
    )
    for table, column in MIGRATIONS:
        app.conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
    app.conn.execute("CREATE TABLE upgrade_probe (id VARCHAR PRIMARY KEY)")
    app.conn.execute("CHECKPOINT")
    app.conn.close()
    library = Database(state / "global.fichero")
    library.close()


def _leave_wal(state: Path, mode: str) -> None:
    import duckdb

    conn = duckdb.connect(str(state / "app.duckdb"))
    if mode == "poisoned":
        conn.execute("ALTER TABLE clients ADD COLUMN key_algorithm VARCHAR")
    else:
        conn.execute("ALTER TABLE upgrade_probe ADD COLUMN note VARCHAR")
    os.kill(os.getpid(), signal.SIGKILL)  # no close, no checkpoint: the ALTER stays in the WAL


def build_pdfs(folder: Path, count: int = 12, pages: int = 6) -> list[Path]:
    """`count` made-up PDFs of `pages` pages each (the backlog the built-engine gate asks derivatives of, #8676)."""
    if str(HERE.parents[3]) not in sys.path:
        sys.path.insert(0, str(HERE.parents[3]))
    from tests.pdf_writer import write_pdf

    folder.mkdir(parents=True, exist_ok=True)
    paths = []
    for n in range(count):
        path = folder / f"backlog-{n:02d}.pdf"
        write_pdf(path, [f"Backlog document {n}, page {p}" for p in range(pages)])
        paths.append(path)
    return paths


def build(home: Path, wal: str = "none") -> Path:
    """Make the fixture under HOME and return the state dir (the running Python must import fichero_server's dependencies)."""
    if wal not in WAL_MODES:
        raise ValueError(f"wal must be one of {WAL_MODES}, not {wal!r}")
    state = state_dir(home)
    state.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, str(HERE), "--step", "schema", str(state)], check=True, capture_output=True, text=True)
    if wal == "corrupt":
        (state / "app.duckdb").write_bytes(b"not a duckdb file " * 512)
    elif wal != "none":
        step = subprocess.run([sys.executable, str(HERE), "--step", wal, str(state)], capture_output=True, text=True)
        if step.returncode != -signal.SIGKILL or not (state / "app.duckdb.wal").exists():
            raise RuntimeError(f"the {wal} step left no WAL (exit {step.returncode}): {step.stderr[-500:]}")
    return state


if __name__ == "__main__":
    if sys.argv[1] == "--step":
        (_schema if sys.argv[2] == "schema" else lambda s: _leave_wal(s, sys.argv[2]))(Path(sys.argv[3]))
    else:
        print(build(Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "none"))
