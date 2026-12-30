"""`data.durability.alter-through-one-door` (#8050): every ALTER TABLE goes through `alter_table`, which checkpoints when
the table has a column whose default is not a constant, so no ALTER stays in a WAL that DuckDB cannot replay (#8041)."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import duckdb
import pytest
from _scan_files import scan_rglob

from fichero_server.core.duckdb_session import alter_table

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


_CREATE = re.compile(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?\"?(\w+)\"?\s*\(", re.IGNORECASE)
_DEFAULT = re.compile(r"\bDEFAULT\s+((?:'(?:[^']|'')*'(?:::\w+)?|[\w.]+(?:\([^()]*\))?|-?\d+(?:\.\d+)?))", re.IGNORECASE)


def _tables_with_a_non_constant_default(strings) -> set[str]:
    """Tables whose CREATE TABLE sql, in `strings` of (text), has a column default `alter_table` would checkpoint for."""
    from fichero_server.core.duckdb_session import _CONSTANT_DEFAULT

    tables: set[str] = set()
    for text in strings:
        for create in _CREATE.finditer(text):
            body = text[create.end() :]
            end = re.search(r"\)\s*;", body)
            body = body[: end.start()] if end else body
            if any(not _CONSTANT_DEFAULT.match(m.group(1).strip()) for m in _DEFAULT.finditer(body)):
                tables.add(create.group(1).lower())
    return tables


def _alters_outside_the_door(texts_by_site, tables: set[str]) -> list[str]:
    """Sites whose sql string has `ALTER TABLE <table>` for one of `tables`, anywhere in the string."""
    found = []
    for site, text in texts_by_site:
        for match in re.finditer(r"ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?\"?(\w+)\"?", text, re.IGNORECASE):
            if match.group(1).lower() in tables:
                found.append(f"{site}: ALTER TABLE {match.group(1)}")
    return found


def _every_string_in_src(skip: Path | None):
    for path in sorted(scan_rglob(SRC, "*.py")):
        if path == skip:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                yield f"{path.relative_to(SRC)}:{node.lineno}", node.value


def test_every_project_table_with_a_non_constant_default_is_altered_only_through_the_helper():
    sites = list(_every_string_in_src(skip=None))
    tables = _tables_with_a_non_constant_default(text for _, text in sites)
    assert tables, "the scan must find the project tables with a non-constant default, or it guards nothing"
    found = _alters_outside_the_door([(s, t) for s, t in sites if not s.startswith("core/duckdb_session.py:")], tables)
    assert not found, f"ALTER TABLE on a table with a non-constant default outside alter_table: {found}"


def test_the_second_guard_is_red_on_an_alter_outside_the_door():
    create = "CREATE TABLE IF NOT EXISTS stamped (id INTEGER, at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);"
    tables = _tables_with_a_non_constant_default([create, "CREATE TABLE plain (id INTEGER, n INTEGER DEFAULT 0);"])
    assert tables == {"stamped"}
    assert _alters_outside_the_door([("x.py:1", "ALTER TABLE stamped ADD COLUMN c INTEGER")], tables)
    assert _alters_outside_the_door([("x.py:2", "BEGIN; ALTER TABLE stamped ADD COLUMN c INTEGER; COMMIT")], tables)
    assert not _alters_outside_the_door([("x.py:3", "ALTER TABLE plain ADD COLUMN c INTEGER")], tables)
