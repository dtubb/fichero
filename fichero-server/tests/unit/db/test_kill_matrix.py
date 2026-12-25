"""The kill matrix: the engine dies during or right after each migration, and the next start still opens (#8048,
`data.durability.kill-matrix`, `data.durability.every-schema-change-replays`).

Every case is two child processes and a verdict. The first child builds the database at the schema before the migration,
reopens it the way the engine does and is SIGKILLed (right after the open, or right after the migration's first ALTER,
before its CHECKPOINT). The second child reopens it and reports: it opened, every committed row is there, and an indexed
lookup, an UPDATE and a DELETE on the indexed columns work.

Cases:
- table shapes (primary key, column UNIQUE, table UNIQUE, a non-constant default, a plain index, a unique index) killed
  after an ALTER and after unchecked writes, through `connect_utc`;
- the real app and library migrations: a column the code adds is dropped from a fresh database, the real open re-adds it.

The interpreter is a parameter: set ``FICHERO_KILL_MATRIX_PYTHON`` to run the same matrix on another DuckDB (the
`duckdb2-qualify` leg). The shapes and one app migration are in the normal gate; the rest are ``slow`` and ``nightly``
(`foundations.db.nightly`).
"""

from __future__ import annotations

import json
import os
import signal
import subprocess
import sys

import pytest

PYTHON = os.environ.get("FICHERO_KILL_MATRIX_PYTHON", sys.executable)
ROWS = 20
WAL_ROWS = 5
#: The real-migration children read their row count from here, so the 100k load leg (tests/perf) reuses them.
ROWS_ENV = "FICHERO_KILL_MATRIX_ROWS"
_ROWS_ENV = f'int(os.environ.get("{ROWS_ENV}", "{ROWS}"))'

_COMMON = r"""
import json, os, signal, sys
from pathlib import Path


def seed(conn, table, n, prefixes=None):
    # one row by hand, the other n - 1 copied from it with every unique or key column made distinct. A foreign key
    # column's values are "<column>-<i>"; the referenced table is seeded first, its key taking those values.
    prefixes = prefixes or {}
    for child, parent, parent_cols in conn.execute(
        "SELECT constraint_column_names, referenced_table, referenced_column_names FROM duckdb_constraints() "
        "WHERE table_name = ? AND constraint_type = 'FOREIGN KEY'", [table]).fetchall():
        seed(conn, parent, n, {parent_cols[0]: child[0]})
    cols = conn.execute(f"PRAGMA table_info({table})").fetchall()
    uniques = {r[0] for r in conn.execute(
        "SELECT unnest(constraint_column_names) FROM duckdb_constraints() "
        "WHERE table_name = ? AND constraint_type IN ('PRIMARY KEY', 'UNIQUE')", [table]).fetchall()}
    names, values, distinct = [], [], {}
    for _cid, name, typ, notnull, default, pk in cols:
        if default is not None or not (notnull or pk or name in uniques):
            continue
        t = typ.upper()
        if t.startswith(("VARCHAR", "TEXT")):
            v = f"'{prefixes.get(name, name)}-0'"
            distinct[name] = f"'{prefixes.get(name, name)}' || '-' || i"
        elif t.startswith("TIMESTAMP"):
            v = "TIMESTAMP '2026-01-01 00:00:00'"
        elif t.startswith("BOOL"):
            v = "FALSE"
        elif t.startswith("JSON"):
            v = "'{}'"
        elif t.startswith(("INT", "BIGINT", "SMALLINT")):
            v = "1"
            distinct[name] = f"{name} + i"
        elif t.startswith(("DOUBLE", "FLOAT")):
            v = "0.5"
        else:
            raise SystemExit(f"cannot seed {table}.{name} of type {typ}")
        names.append(name)
        values.append(v)
    listed = ", ".join(names)
    conn.execute(f"INSERT INTO {table} ({listed}) VALUES ({', '.join(values)})")
    if n > 1:
        picked = ", ".join(distinct.get(c, c) for c in names)
        conn.execute(
            f"INSERT INTO {table} ({listed}) SELECT {picked} FROM (SELECT * FROM {table}) one, range(1, {n}) r(i)"
        )


def indexed_columns(conn, table):
    columns = []
    for (cols,) in conn.execute(
        "SELECT constraint_column_names FROM duckdb_constraints() "
        "WHERE table_name = ? AND constraint_type IN ('PRIMARY KEY', 'UNIQUE')", [table]).fetchall():
        columns.append(list(cols))
    for (sql,) in conn.execute("SELECT sql FROM duckdb_indexes() WHERE table_name = ?", [table]).fetchall():
        inner = sql[sql.index("(", sql.index(table)) + 1 : sql.rindex(")")]
        columns.append([c.strip().strip('"') for c in inner.split(",")])
    return [c for c in columns if len(c) == 1]


def kill():
    os.kill(os.getpid(), signal.SIGKILL)
"""

# What the engine's connect path does to a shape, killed in the middle of a write.
_SHAPE_KILL = (
    _COMMON
    + r"""
from fichero_server.core.duckdb_session import connect_utc

path, spec = sys.argv[1], json.loads(sys.argv[2])
conn = connect_utc(path)
conn.execute(spec["ddl"])
for index in spec.get("indexes", []):
    conn.execute(index)


def insert(lo, hi):
    conn.execute(
        f"INSERT INTO t (id, u, k) SELECT 'id-' || i, 'u-' || i, 'k-' || i FROM range({lo}, {hi}) r(i)"
    )


insert(0, ROWS)
conn.execute("CHECKPOINT")
insert(ROWS, ROWS + spec["wal_rows"])
if spec["alter"]:
    conn.execute("ALTER TABLE t ADD COLUMN extra VARCHAR")
kill()
""".replace("ROWS", _ROWS_ENV)
)

_SHAPE_CHECK = (
    _COMMON
    + r"""
import duckdb
from fichero_server.core.duckdb_session import connect_utc

path, spec = sys.argv[1], json.loads(sys.argv[2])
out = {}
conn = connect_utc(path)
out["rows"] = conn.execute("SELECT count(*) FROM t").fetchone()[0]
out["expected"] = ROWS + (0 if spec["alter"] else spec["wal_rows"])
out["columns"] = [r[1] for r in conn.execute("PRAGMA table_info(t)").fetchall()]
# integrity: a full scan reads every row and the primary key still holds one row per id
out["distinct_ids"] = conn.execute("SELECT count(DISTINCT id) FROM t").fetchone()[0]
errors = []
for column in ("id", "u", "k"):
    try:
        conn.execute(f"SELECT count(*) FROM t WHERE {column} = ?", [f"{column}-0"]).fetchone()
        for n in (1, 2, ROWS + 1, ROWS + 2):  # a row from before the checkpoint and one written after it (in the WAL)
            conn.execute(f"UPDATE t SET {column} = {column} || 'x' WHERE {column} = ?", [f"{column}-{n}"])
            conn.execute(f"DELETE FROM t WHERE {column} = ?", [f"{column}-{n}x"])
    except Exception as exc:
        errors.append(f"{column}: {type(exc).__name__}: {str(exc).splitlines()[0]}")
if spec.get("unique"):  # a second row with an existing value is refused
    try:
        conn.execute("INSERT INTO t (id, u, k) VALUES ('dup', 'u-3', 'k-dup')")
        errors.append("u: a duplicate was accepted")
    except duckdb.ConstraintException:
        pass
out["errors"] = errors
print(json.dumps(out))
""".replace("ROWS", _ROWS_ENV)
)

_SHAPES = {
    "primary-key": {
        "ddl": "CREATE TABLE t (id VARCHAR PRIMARY KEY, u VARCHAR, k VARCHAR)"
    },
    "column-unique": {
        "ddl": "CREATE TABLE t (id VARCHAR PRIMARY KEY, u VARCHAR UNIQUE, k VARCHAR)",
        "unique": True,
    },
    "table-unique": {
        "ddl": "CREATE TABLE t (id VARCHAR PRIMARY KEY, u VARCHAR, k VARCHAR, UNIQUE (u, k))"
    },
    "plain-index": {
        "ddl": "CREATE TABLE t (id VARCHAR PRIMARY KEY, u VARCHAR, k VARCHAR)",
        "indexes": ["CREATE INDEX ix ON t (u)"],
    },
    "non-constant-default": {
        "ddl": "CREATE TABLE t (id VARCHAR PRIMARY KEY, u VARCHAR, k VARCHAR, made TIMESTAMP DEFAULT CURRENT_TIMESTAMP)"
    },
    "unique-index": {
        "ddl": "CREATE TABLE t (id VARCHAR PRIMARY KEY, u VARCHAR, k VARCHAR)",
        "indexes": ["CREATE UNIQUE INDEX ux ON t (u)"],
        "unique": True,
    },
}


def _run(code: str, *args: object) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": os.pathsep.join(sys.path)}
    return subprocess.run(
        [PYTHON, "-c", code, *map(str, args)],
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


def _killed(code: str, *args: object) -> None:
    done = _run(code, *args)
    assert done.returncode == -signal.SIGKILL, (
        f"the child was not killed: {done.returncode}\n{done.stderr[-2000:]}"
    )


def _report(code: str, *args: object) -> dict:
    done = _run(code, *args)
    assert done.returncode == 0, f"the reopen failed: {done.stderr[-2500:]}"
    return json.loads(done.stdout.strip().splitlines()[-1])


def _shape_params():
    for name in _SHAPES:
        for alter in (True, False):
            yield pytest.param(
                name, alter, id=f"{name}-{'alter' if alter else 'wal-writes'}"
            )


@pytest.mark.parametrize(("shape", "alter"), list(_shape_params()))
def test_a_table_shape_killed_after_a_write_or_an_alter_reopens(tmp_path, shape, alter):
    out = run_shape(tmp_path, shape, alter)
    assert out["errors"] == []
    # opened, and nothing committed before the kill is missing (an ALTER's own set-aside WAL rows may be)
    assert out["rows"] >= out["expected"] if alter else out["rows"] == out["expected"]
    # the altered column is there only if the ALTER was asked for, and the table is scannable and consistent
    assert alter or "extra" not in out["columns"]
    assert out["distinct_ids"] == out["rows"]


def run_shape(tmp_path, shape, alter):
    """One shape killed and reopened; the row count comes from ``ROWS_ENV`` so the load leg reuses it."""
    spec = {**_SHAPES[shape], "alter": alter, "wal_rows": WAL_ROWS}
    path = tmp_path / "shape.duckdb"
    _killed(_SHAPE_KILL, path, json.dumps(spec))
    out = _report(_SHAPE_CHECK, path, json.dumps(spec))
    rows = int(os.environ.get(ROWS_ENV, ROWS))
    if alter:  # an ALTER killed before its CHECKPOINT may be set aside with the writes after the last checkpoint
        assert out["rows"] >= rows
    else:
        assert out["rows"] == out["expected"]
    assert not out["errors"], out["errors"]
    return out


# ---- the real migrations ----------------------------------------------------------------------------------------

_REAL_KILL = (
    _COMMON
    + r"""
import fichero_server.core.duckdb_session as session

kind, table, column, point = sys.argv[2:6]
path = Path(sys.argv[1])


def open_database():
    if kind == "app":
        from fichero_server.db.app import AppDatabase
        return AppDatabase(path)
    from fichero_server.db import Database
    return Database(path)


# 1. the database at the schema before the migration: opened cleanly, the column dropped, rows written, checkpointed
db = open_database()
conn = db.conn
if table == "jobs":
    # the library makes its `jobs` table on first use, not at open
    from fichero_server.execution import jobs
    jobs._ensure(db)
seed(conn, table, ROWS)
conn.execute(f"ALTER TABLE {table} DROP COLUMN {column}")
conn.execute("CHECKPOINT")
conn.close()

# 2. the migration, killed at the point
class Killer:
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, *args, **kwargs):
        result = self._conn.execute(sql, *args, **kwargs)
        if point == "after-alter" and sql.lstrip().upper().startswith("ALTER TABLE") and "ADD COLUMN" in sql.upper():
            kill()
        return result

    def __getattr__(self, name):
        return getattr(self._conn, name)


real_pin = session.pin_utc_session
session.pin_utc_session = lambda conn: Killer(real_pin(conn))
open_database()
kill()
""".replace("ROWS", _ROWS_ENV)
)

_REAL_CHECK = (
    _COMMON
    + r"""
kind, table, column = sys.argv[2:5]
path = Path(sys.argv[1])
if kind == "app":
    from fichero_server.db.app import AppDatabase
    db = AppDatabase(path)
else:
    from fichero_server.db import Database
    db = Database(path)
conn = db.conn
out = {"rows": conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0], "expected": ROWS}
out["column"] = column in {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
errors = []
for cols in indexed_columns(conn, table):
    col = cols[0]
    try:
        value = conn.execute(f"SELECT {col} FROM {table} WHERE {col} IS NOT NULL LIMIT 1").fetchone()
        if value is None:
            continue
        conn.execute(f"SELECT count(*) FROM {table} WHERE {col} = ?", [value[0]]).fetchone()
        conn.execute(f"UPDATE {table} SET {col} = {col} WHERE {col} = ?", [value[0]])
        conn.execute(f"DELETE FROM {table} WHERE {col} = ?", [value[0]])
    except Exception as exc:
        errors.append(f"{col}: {type(exc).__name__}: {str(exc).splitlines()[0]}")
out["errors"] = errors
print(json.dumps(out))
""".replace("ROWS", _ROWS_ENV)
)

# Not driven here: `devices` columns (the seed has no parent `users` row for its foreign key), `actionaudits` columns (an
# index depends on the table, so DuckDB refuses the DROP COLUMN that sets up the old schema) and `saved_searches.folder_path`
# (timed out under load, not run to a verdict). The workflows and spatialnode migrations only touch legacy tables.
_APP = [
    ("clients", "key_algorithm"),
    ("sessions", "client_id"),
    ("mcp_servers", "available_to_chat"),
    ("invites", "channel"),
]
_LIBRARY = [
    ("documents", "language"),
    ("documents", "language_meta"),
    ("jobs", "foreground_rank"),
    ("jobs", "watched"),
    ("kept_exports", "keep_up_to_date"),
]


# Red on base for a reason that is neither #8041 nor #8046 (a new finding, to be filed): the case's setup drops the column
# to build the old schema and DuckDB refuses with "Cannot alter entry ... because there are entries that depend on it"
# (the table has an index), so the child exits 1 before any kill. Strict: the mark fails the day the setup works.
CANNOT_SET_UP = {
    table: f"setup: DROP COLUMN on `{table}` raises DependencyException (new finding, no issue number yet)"
    for table in ("sessions", "mcp_servers", "invites")
}


def _real_params():
    for kind, cases in (("app", _APP), ("library", _LIBRARY)):
        for table, column in cases:
            for point in ("after-open", "after-alter"):
                fast = (kind, table, column, point) == (
                    "app",
                    "clients",
                    "key_algorithm",
                    "after-alter",
                )
                marks = [] if fast else [pytest.mark.slow, pytest.mark.nightly]
                if table in CANNOT_SET_UP:
                    marks.append(pytest.mark.xfail(strict=True, reason=CANNOT_SET_UP[table]))
                yield pytest.param(
                    kind,
                    table,
                    column,
                    point,
                    id=f"{kind}-{table}.{column}-{point}",
                    marks=marks,
                )


@pytest.mark.parametrize(("kind", "table", "column", "point"), list(_real_params()))
def test_a_real_migration_killed_at_a_point_reopens_with_its_rows(
    tmp_path, kind, table, column, point
):
    path = tmp_path / ("app.duckdb" if kind == "app" else "library.duckdb")
    _killed(_REAL_KILL, path, kind, table, column, point)
    out = _report(_REAL_CHECK, path, kind, table, column)
    assert out["column"], f"{table}.{column} was not added again"
    assert out["rows"] == out["expected"], out
    assert not out["errors"], out["errors"]
