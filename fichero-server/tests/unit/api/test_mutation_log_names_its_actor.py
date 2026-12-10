"""No source writes a `MutationLog` row (`audit.one-log-not-two`).

`MutationLog.created_by` defaults to `"human"`, so a row written without naming its actor claimed a
human edit whoever made it. The writers now record the one `ActionAudit` row, which carries the
actor; a construction of `MutationLog` anywhere in the source would be a second trail again.

Nothing here skips.
"""

from __future__ import annotations

import ast
from pathlib import Path

from _scan_files import scan_rglob

SRC = Path(__file__).parents[3] / "src" / "fichero_server"


def _mutation_log_calls(tree: ast.AST):
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
        if name == "MutationLog":
            yield node


def test_no_source_constructs_a_mutation_log():
    offenders: list[str] = []
    for path in sorted(scan_rglob(SRC, "*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        offenders.extend(f"{path.relative_to(SRC)}:{call.lineno}" for call in _mutation_log_calls(tree))
    assert offenders == [], f"MutationLog constructed at {offenders}; write the ActionAudit row instead"


def test_the_detector_finds_a_construction():
    tree = ast.parse("MutationLog(entity_type='X', entity_id='1', operation=op)")
    assert len(list(_mutation_log_calls(tree))) == 1


def test_no_source_points_at_the_deleted_mutations_route():
    offenders = [
        str(path.relative_to(SRC))
        for path in sorted(scan_rglob(SRC, "*.py"))
        if "/api/kg/mutations" in path.read_text(encoding="utf-8")
    ]
    assert offenders == [], (
        f"{offenders} name /api/kg/mutations, a route that no longer exists"
    )
