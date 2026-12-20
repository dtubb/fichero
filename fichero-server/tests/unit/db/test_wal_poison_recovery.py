"""An ALTER that dies in the WAL does not brick the next start (#8041).

DuckDB cannot replay ``ALTER TABLE ... ADD COLUMN`` on a table with a non-constant default (``DEFAULT CURRENT_TIMESTAMP``):
the next open fails with ``Failure while replaying WAL ... GetDefaultDatabase``. These tests make that file for real (a
subprocess killed with SIGKILL), then open it the way the engine does.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

from _scan_files import scan_rglob
from fichero_server.core import duckdb_session

_POISON = r"""
import os, signal, sys, duckdb
c = duckdb.connect(sys.argv[1])
c.execute("CREATE TABLE clients (id VARCHAR PRIMARY KEY, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
c.execute("INSERT INTO clients (id) VALUES ('kept')")
c.execute("CHECKPOINT")
c.execute("ALTER TABLE clients ADD COLUMN key_algorithm VARCHAR")
os.kill(os.getpid(), signal.SIGKILL)
"""


def _run(code: str, *args: object) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    return subprocess.run([sys.executable, "-c", code, *map(str, args)], env=env, capture_output=True, text=True, timeout=180)


def _poisoned(path: Path) -> None:
    done = _run(_POISON, path)
    assert done.returncode == -signal.SIGKILL, done.stderr
    assert Path(f"{path}.wal").exists()
    with pytest.raises(duckdb.InternalException, match="Failure while replaying WAL"):
        duckdb.connect(str(path))  # the fixture is poisoned: a plain open fails first


@pytest.fixture(autouse=True)
def _fresh_registry():
    duckdb_session._wal_set_aside.clear()
    yield
    duckdb_session._wal_set_aside.clear()


def test_connect_utc_sets_an_unreplayable_wal_aside_and_opens(tmp_path, caplog):
    path = tmp_path / "poisoned.duckdb"
    _poisoned(path)
    conn = duckdb_session.connect_utc(str(path))
    try:
        assert conn.execute("SELECT id FROM clients").fetchall() == [("kept",)]
    finally:
        conn.close()
    aside = list(tmp_path.glob("poisoned.duckdb.wal.unreplayable-*"))
    assert len(aside) == 1 and aside[0].stat().st_size > 0  # kept, never deleted
    assert not Path(f"{path}.wal").exists() or Path(f"{path}.wal").stat().st_size == 0
    assert any("set it aside" in r.message and "not checkpointed" in r.message for r in caplog.records)
    assert "poisoned.duckdb" in duckdb_session.wal_set_aside_notes()[0]
    assert str(tmp_path) not in duckdb_session.wal_set_aside_notes()[0]  # health is unauthenticated: no paths


def test_a_second_failure_on_the_same_file_is_not_set_aside_again(tmp_path):
    path = tmp_path / "poisoned.duckdb"
    _poisoned(path)
    duckdb_session.connect_utc(str(path)).close()
    # the same file poisoned again in the same process: once per file per process, so the error surfaces
    Path(f"{path}.wal").write_bytes(next(tmp_path.glob("*.unreplayable-*")).read_bytes())
    with pytest.raises(duckdb.InternalException):
        duckdb_session.connect_utc(str(path))


def test_another_internal_error_is_not_swallowed(tmp_path):
    garbage = tmp_path / "not-a-db.duckdb"
    garbage.write_bytes(b"this is not a duckdb file" * 100)
    with pytest.raises(duckdb.Error):
        duckdb_session.connect_utc(str(garbage))
    assert not list(tmp_path.glob("*.unreplayable-*"))


_APP_KILLED = r"""
import os, signal, sys
from fichero_server.db.app import AppDatabase
db = AppDatabase(sys.argv[1])
if sys.argv[2] == "old":  # the schema of v2026.12.05: no key_algorithm
    db.conn.execute("ALTER TABLE clients DROP COLUMN key_algorithm")
    db.conn.execute("CHECKPOINT")
    db.conn.close()
else:
    os.kill(os.getpid(), signal.SIGKILL)  # the 12.17 code migrated, then the process died before a clean quit
"""


def test_app_database_of_an_older_release_survives_a_kill_after_migrating(tmp_path):
    path = tmp_path / "app.duckdb"
    assert _run(_APP_KILLED, path, "old").returncode == 0
    assert _run(_APP_KILLED, path, "new").returncode == -signal.SIGKILL
    from fichero_server.db.app import AppDatabase

    db = AppDatabase(path)
    try:
        cols = {r[1] for r in db.conn.execute("PRAGMA table_info(clients)").fetchall()}
        assert "key_algorithm" in cols
    finally:
        db.conn.close()
    assert not list(tmp_path.glob("*.unreplayable-*"))  # nothing to set aside: the ALTER never sat in the WAL


_LIBRARY_KILLED = r"""
import os, signal, sys
from pathlib import Path
from fichero_server.db import Database
db = Database(Path(sys.argv[1]))
os.kill(os.getpid(), signal.SIGKILL)
"""


def test_a_library_killed_right_after_open_leaves_no_migration_in_the_wal(tmp_path):
    path = tmp_path / "lib.duckdb"
    assert _run(_LIBRARY_KILLED, path).returncode == -signal.SIGKILL
    wal = Path(f"{path}.wal")
    assert not wal.exists() or wal.stat().st_size <= 4096, "the open's migrations were left in the WAL"
    from fichero_server.db import Database

    db = Database(path)
    db.conn.close()
    assert not list(tmp_path.glob("*.unreplayable-*"))


def test_every_app_database_add_column_is_followed_by_a_checkpoint():
    import re

    import fichero_server.db.app as app_module

    lines = Path(app_module.__file__).read_text().splitlines()
    for i, line in enumerate(lines):
        if re.search(r"ALTER TABLE .* (ADD|DROP) COLUMN", line):
            assert any('"CHECKPOINT"' in later or "checkpoint_tolerating_writers(" in later for later in lines[i + 1 : i + 14]), f"app.py:{i + 1} has no CHECKPOINT after it"


def test_schema_initialisation_ends_in_a_checkpoint():
    import inspect

    from fichero_server.db import Database
    from fichero_server.db.app import AppDatabase

    app_body = inspect.getsource(AppDatabase._initialize_schema).rstrip().splitlines()
    assert "checkpoint_tolerating_writers(self.conn" in "\n".join(app_body[-4:])
    assert "self._checkpoint_after_migrations()" in inspect.getsource(Database._reconnect_after_invalidated)


def test_a_write_in_flight_does_not_stop_the_open_from_succeeding(tmp_path, monkeypatch):
    import duckdb

    from fichero_server.core import duckdb_session
    from fichero_server.db import Database

    monkeypatch.setattr("time.sleep", lambda _s: None)
    db = Database(tmp_path / "lib.duckdb")
    other = db.conn.cursor()
    other.execute("BEGIN")
    other.execute("CREATE TABLE held (x INTEGER)")
    other.execute("INSERT INTO held VALUES (1)")
    try:
        with pytest.raises(duckdb.TransactionException):
            db.conn.execute("CHECKPOINT")  # the fixture is real: a bare checkpoint is refused
        assert duckdb_session.checkpoint_tolerating_writers(db.conn, "test", attempts=2, wait=0) is False
        db._checkpoint_after_migrations()  # does not raise
    finally:
        other.execute("ROLLBACK")
    assert duckdb_session.checkpoint_tolerating_writers(db.conn, "test") is True


#: Files with an ALTER ... ADD COLUMN that run only inside `Database`'s open-time migrations, which end in one CHECKPOINT.
_RUNS_UNDER_THE_OPEN_CHECKPOINT = {"db/migrations/schema.py"}


def test_every_module_that_adds_a_column_checkpoints_after_it():
    import re

    src = Path(__file__).resolve().parents[3] / "src" / "fichero_server"
    bare = []
    for path in sorted(scan_rglob(src, "*.py")):
        text = path.read_text()
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("#", '"""')))
        if not re.search(r"ALTER TABLE[^\n]*\n?[^\n]*ADD COLUMN", code):
            continue
        rel = path.relative_to(src).as_posix()
        if rel in _RUNS_UNDER_THE_OPEN_CHECKPOINT:
            continue
        if not re.search(r"CHECKPOINT|checkpoint_tolerating_writers\(|_checkpoint_after_migrations\(", code):
            bare.append(rel)
    assert not bare, f"ALTER ... ADD COLUMN with no CHECKPOINT in the module (an ALTER left in the WAL cannot be replayed): {bare}"
