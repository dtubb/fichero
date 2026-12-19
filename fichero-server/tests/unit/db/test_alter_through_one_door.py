"""`data.durability.alter-through-one-door` (#8050): every ALTER TABLE goes through `alter_table`, which checkpoints when
the table has a column whose default is not a constant, so no ALTER stays in a WAL that DuckDB cannot replay (#8041)."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import duckdb
import pytest

from fichero_server.core.duckdb_session import alter_table

sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "scripts"))
from _scan_files import scan_rglob  # noqa: E402

SRC = Path(__file__).resolve().parents[3] / "src" / "fichero_server"
HELPER = SRC / "core" / "duckdb_session.py"
_ALTER = re.compile(r"^\s*ALTER\s+TABLE\b", re.IGNORECASE)


def _sql_strings(tree: ast.AST):
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.lineno, node.value
        elif isinstance(node, ast.JoinedStr) and node.values:
            first = node.values[0]
            if isinstance(first, ast.Constant) and isinstance(first.value, str):
                yield node.lineno, first.value


def test_no_alter_table_string_sits_in_src_outside_the_helper():
    found = []
    for path in sorted(scan_rglob(SRC, "*.py")):
        if path == HELPER:
            continue
        for line, text in _sql_strings(ast.parse(path.read_text(encoding="utf-8"))):
            if _ALTER.match(text):
                found.append(f"{path.relative_to(SRC)}:{line}")
    assert not found, f"ALTER TABLE outside core.duckdb_session.alter_table: {found}"


@pytest.mark.parametrize(
    ("default", "checkpoints"),
    [
        ("", 0),
        ("DEFAULT 0", 0),
        ("DEFAULT 'qr'", 0),
        ("DEFAULT FALSE", 0),
        ("DEFAULT CURRENT_TIMESTAMP", 1),
        ("DEFAULT now()", 1),
        ("DEFAULT nextval('s')", 1),
    ],
)
def test_the_helper_checkpoints_only_when_the_table_has_a_non_constant_default(default, checkpoints):
    conn = duckdb.connect(":memory:")
    conn.execute("CREATE SEQUENCE s")
    conn.execute(f"CREATE TABLE t (id INTEGER, stamp TIMESTAMP {default})")
    calls = []
    alter_table(conn.execute, "t", "ADD COLUMN extra VARCHAR", checkpoint=lambda: calls.append(1))
    assert len(calls) == checkpoints
    assert "extra" in {r[1] for r in conn.execute("PRAGMA table_info(t)").fetchall()}


def test_the_helper_checkpoints_with_the_connection_by_default(tmp_path):
    conn = duckdb.connect(str(tmp_path / "x.duckdb"))
    conn.execute("CREATE TABLE t (id INTEGER, stamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP)")
    seen = []

    class Spy:
        def execute(self, sql, *args):
            seen.append(sql)
            return conn.execute(sql, *args)

    alter_table(Spy().execute, "t", "ADD COLUMN extra VARCHAR")
    assert seen[0].startswith("ALTER TABLE t ADD COLUMN extra")
    assert "CHECKPOINT" in seen
