"""`app.duckdb` is backed up and its WAL is short (#8052, `data.backup.app-database`, `data.backup.before-a-migration`,
`data.durability.app-database-wal-is-short`)."""

from __future__ import annotations

import os
import signal
import stat
import subprocess
import sys
from pathlib import Path

import pytest

from fichero_server.db import app_backup
from fichero_server.db.app import AppDatabase

_CHILD = r"""
import os, signal, sys
from pathlib import Path
from fichero_server.db.app import AppDatabase

db = AppDatabase(Path(sys.argv[1]))
db.create_user(username="ada", display_name="Ada", password_hash="h")
db.set_setting("theme", "dark")
os.kill(os.getpid(), signal.SIGKILL)
"""


def test_a_write_survives_a_kill_even_when_the_wal_is_lost(tmp_path):
    path = tmp_path / "app.duckdb"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    done = subprocess.run([sys.executable, "-c", _CHILD, str(path)], env=env, capture_output=True, text=True, timeout=600)
    assert done.returncode == -signal.SIGKILL, done.stderr[-2000:]
    Path(f"{path}.wal").unlink(missing_ok=True)
    db = AppDatabase(path)
    assert db.conn.execute("SELECT count(*) FROM users WHERE username = 'ada'").fetchone()[0] == 1
    assert db.get_setting("theme") == "dark"


def test_a_backup_exists_after_start_and_is_owner_only(tmp_path):
    path = tmp_path / "app.duckdb"
    AppDatabase(path)
    found = app_backup.backups(path)
    assert len(found) == 1
    assert stat.S_IMODE(found[0].stat().st_mode) == 0o600


def test_backups_are_capped_to_the_newest(tmp_path):
    path = tmp_path / "app.duckdb"
    for _ in range(app_backup.KEEP + 3):
        AppDatabase(path).conn.close()
    assert len(app_backup.backups(path)) == app_backup.KEEP


def test_a_failed_copy_leaves_no_partial_backup(tmp_path, monkeypatch):
    path = tmp_path / "app.duckdb"
    AppDatabase(path).conn.close()
    before = sorted(p.name for p in tmp_path.iterdir())

    def boom(src, dst):
        Path(dst).write_bytes(b"half")
        raise OSError("disk full")

    monkeypatch.setattr(app_backup.shutil, "copyfile", boom)
    with pytest.raises(OSError):
        app_backup.back_up(path)
    assert sorted(p.name for p in tmp_path.iterdir() if ".wal" not in p.name) == [n for n in before if ".wal" not in n]


def test_the_first_open_by_a_release_copies_before_migrating_once(tmp_path, monkeypatch):
    path = tmp_path / "app.duckdb"
    monkeypatch.setattr(app_backup, "_release", lambda: "1.0")
    AppDatabase(path).conn.close()  # a fresh file: nothing to protect
    assert not (tmp_path / "app.duckdb.before-1.0").exists()
    AppDatabase(path).conn.close()
    assert (tmp_path / "app.duckdb.before-1.0").exists()
    first = (tmp_path / "app.duckdb.before-1.0").stat().st_mtime_ns
    AppDatabase(path).conn.close()
    assert (tmp_path / "app.duckdb.before-1.0").stat().st_mtime_ns == first


def test_the_health_note_for_a_set_aside_wal_names_the_newest_backup(tmp_path):
    from fichero_server.core import duckdb_session

    path = tmp_path / "app.duckdb"
    AppDatabase(path).conn.close()
    newest = app_backup.newest_backup(path)
    assert newest is not None
    assert newest.name in duckdb_session._newest_backup_note(path.resolve())
    assert duckdb_session._newest_backup_note(tmp_path / "global.fichero") == ""
