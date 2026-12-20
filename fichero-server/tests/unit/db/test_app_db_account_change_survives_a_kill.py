"""An account change that dies half way loses nothing (#8051, `data.durability.committed-survives-a-kill`).

`set_password`, `set_active`, `set_display_name` and `set_is_owner` used to set a person's devices, sessions, library roles and
ACL overrides aside in memory, delete them, update the user and put them back, each statement committed alone: a process
killed after the UPDATE lost every row that pointed at the person. The child below is killed right after the UPDATE
statement returns; the parent reopens and finds every row. `delete_user` leaves no `clients` row.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys

import pytest

from fichero_server.db.app import AppDatabase

_CHILD = r"""
import os, signal, sys
from pathlib import Path
from fichero_server.db.app import AppDatabase

db = AppDatabase(Path(sys.argv[1]))
operation = sys.argv[2]
user = db.create_user(username="ada", display_name="Ada", password_hash="h")
for sql in (
    "INSERT INTO sessions (id, user_id, token_hash, expires_at) VALUES ('s1', ?, 't1', TIMESTAMP '2099-01-01')",
    "INSERT INTO devices (id, name, user_id, token_hash, expires_at) VALUES ('d1', 'phone', ?, 't2', TIMESTAMP '2099-01-01')",
    "INSERT INTO enrollment_secrets (id, user_id, token_hash) VALUES ('e1', ?, 't3')",
    "INSERT INTO library_roles (id, user_id, library_path, role) VALUES ('r1', ?, '/lib', 'viewer')",
    "INSERT INTO library_acl_overrides (id, user_id, library_path, target_id, effect) VALUES ('a1', ?, '/lib', 'x', 'deny')",
):
    db.conn.execute(sql, [user.id])
db.conn.execute("CHECKPOINT")


class Killer:
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, *args, **kwargs):
        result = self._conn.execute(sql, *args, **kwargs)
        if sql.lstrip().upper().startswith("UPDATE USERS"):
            os.kill(os.getpid(), signal.SIGKILL)
        return result

    def __getattr__(self, name):
        return getattr(self._conn, name)


db.conn = Killer(db.conn)
{"password": lambda: db.set_password(user.id, "new"), "active": lambda: db.set_active(user.id, False),
 "name": lambda: db.set_display_name(user.id, "Ada L"), "owner": lambda: db.set_is_owner(user.id, True)}[operation]()
"""

_TABLES = ("sessions", "devices", "enrollment_secrets", "library_roles", "library_acl_overrides")


@pytest.mark.parametrize("operation", ["password", "active", "name", "owner"])
def test_a_person_keeps_every_credential_and_grant_when_the_engine_dies_after_the_update(tmp_path, operation):
    path = tmp_path / "app.duckdb"
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    done = subprocess.run(
        [sys.executable, "-c", _CHILD, str(path), operation], env=env, capture_output=True, text=True, timeout=600
    )
    assert done.returncode == -signal.SIGKILL, f"the child was not killed: {done.returncode}\n{done.stderr[-2000:]}"
    db = AppDatabase(path)
    counts = {t: db.conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in _TABLES}
    assert counts == dict.fromkeys(_TABLES, 1)


def test_deleting_a_person_leaves_no_client_key_behind(tmp_path):
    db = AppDatabase(tmp_path / "app.duckdb")
    user = db.create_user(username="bob", display_name="Bob", password_hash="h")
    other = db.create_user(username="eve", display_name="Eve", password_hash="h")
    for client_id, owner in (("c1", user.id), ("c2", other.id)):
        db.conn.execute(
            "INSERT INTO clients (id, user_id, kind, name, public_key_pem) VALUES (?, ?, 'cli', 'k', 'pem')",
            [client_id, owner],
        )
    assert db.delete_user(user.id)
    assert [r[0] for r in db.conn.execute("SELECT id FROM clients").fetchall()] == ["c2"]
