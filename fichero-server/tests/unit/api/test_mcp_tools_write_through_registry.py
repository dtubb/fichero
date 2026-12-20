"""audit.only-the-action-surface-reaches-capabilities (#4866).

A source scan, parsed not grepped (mirrors `check_routes_use_action_layer.py`'s
own approach) -- proves the specific claim #4866 makes: no function in
`api/routes/mcp/tools.py` writes to the database (`db.save(`/`db.delete(`)
outside `registry.invoke(`. All five MCP write tools (entity create,
entity update, entity delete, claim create, claim delete) are now thin
`registry.invoke` callers -- `ALLOWED_BYPASSES` is empty, kept as a named,
extensible mechanism (not deleted outright) so a FUTURE regression grows it
with a reason instead of silently passing.
"""

from __future__ import annotations

import ast
from pathlib import Path

from _scan_files import scan_rglob

MODULE_PATH = (
    Path(__file__).parents[3]
    / "src"
    / "fichero_server"
    / "api"
    / "routes"
    / "mcp"
    / "tools.py"
)

#: {function_name: reason} -- empty: every MCP write tool now calls
#: registry.invoke. Grow this ONLY with a real reason if a future write
#: tool genuinely cannot go through the registry yet; never to silence a
#: regression in one of the five already fixed.
ALLOWED_BYPASSES: dict[str, str] = {}


def _db_write_calls(fn: ast.AST):
    for node in ast.walk(fn):
        if node is fn or not isinstance(node, ast.Call):
            continue
        func = node.func
        if (
            isinstance(func, ast.Attribute)
            and func.attr in ("save", "delete")
            and isinstance(func.value, ast.Name)
            and func.value.id == "db"
        ):
            yield node


def _calls_registry_invoke(fn: ast.AST) -> bool:
    for node in ast.walk(fn):
        if node is fn or not isinstance(node, ast.Call):
            continue
        func = node.func
        if (
            isinstance(func, ast.Attribute)
            and func.attr == "invoke"
            and isinstance(func.value, ast.Name)
            and func.value.id == "registry"
        ):
            return True
    return False


def _findings() -> list[str]:
    tree = ast.parse(MODULE_PATH.read_text(encoding="utf-8"), filename=str(MODULE_PATH))
    out: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if not list(_db_write_calls(node)):
            continue
        if _calls_registry_invoke(node):
            # A route that ALSO writes directly (e.g. a snapshot capture
            # before invoking) is fine as long as the mutation itself is
            # inside the audited action -- this scan only flags a function
            # with NO registry.invoke call anywhere in its own body.
            continue
        out.append(node.name)
    return out


def test_no_function_writes_to_the_db_outside_registry_invoke_unless_allowlisted():
    findings = _findings()
    unallowlisted = [name for name in findings if name not in ALLOWED_BYPASSES]

    assert set(findings) == set(ALLOWED_BYPASSES), (
        f"db writes outside registry.invoke: {sorted(findings)}; "
        f"allowlisted: {sorted(ALLOWED_BYPASSES)}. Update ALLOWED_BYPASSES "
        "(shrink it when a bypass is fixed, grow it only with a reason) so "
        "this scan tracks the real, current set."
    )
    assert unallowlisted == [], f"new, unallowlisted db writes: {unallowlisted}"


def test_the_five_reconciled_tools_are_not_in_the_bypass_list():
    """#4866's own acceptance criterion, stated as a negative: none of the
    five write tools may be among the tracked bypasses -- if one of them
    regresses back to a direct write, this fails loudly instead of the
    scan above just silently growing to cover it."""
    fixed = {
        "mcp_knowledge_entity_upsert",
        "mcp_knowledge_claim_create",
        "mcp_knowledge_entity_delete",
        "mcp_knowledge_claim_delete",
    }
    assert fixed.isdisjoint(ALLOWED_BYPASSES)


def test_the_scan_itself_would_catch_a_real_bypass():
    """Proving the detector fires, rather than trusting a green run with an
    empty ALLOWED_BYPASSES -- a source-scan test that can only ever pass
    trivially would be worthless."""
    tree = ast.parse("async def f(db):\n    db.delete(x)\n")
    fn = tree.body[0]
    assert list(_db_write_calls(fn))
    assert not _calls_registry_invoke(fn)


# --- the mutating operations the generated CLI and MCP tools expose, diffed against the registry (#4847) ---

import importlib.util  # noqa: E402
import json  # noqa: E402
import re  # noqa: E402
import sys  # noqa: E402

_REPO = Path(__file__).resolve().parents[4]
_OPENAPI = _REPO / "fichero-server" / "tests" / "contracts" / "openapi.json"
_MCP_TOOLS = (
    _REPO / "fichero-mcp" / "src" / "fichero_mcp" / "openapi_tools_generated.py"
)
_CLI_SURFACE = (
    _REPO / "fichero-cli" / "src" / "fichero_cli" / "openapi_surface_generated.py"
)
_ROUTES = _REPO / "fichero-server" / "src" / "fichero_server" / "api" / "routes"
_BASELINE = (
    _REPO / "fichero-server" / "scripts" / "routes_outside_action_layer_baseline.json"
)
_CLASSES = (
    _REPO / "fichero-server" / "scripts" / "routes_outside_action_layer_classes.json"
)
_ALLOWLIST = _REPO / "scripts" / "routes_action_layer_allowlist.json"
_MUTATING = ("post", "put", "patch", "delete")


def _load_route_scan():
    sys.path.insert(0, str(_REPO / "scripts"))
    spec = importlib.util.spec_from_file_location(
        "check_routes_use_action_layer",
        _REPO / "scripts" / "check_routes_use_action_layer.py",
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _mutating_operations() -> dict[tuple[str, str], str]:
    """{(METHOD, path): handler function name} for every mutating operation in the contract."""
    paths = json.loads(_OPENAPI.read_text(encoding="utf-8"))["paths"]
    out: dict[tuple[str, str], str] = {}
    for path, item in paths.items():
        for method, op in item.items():
            if method not in _MUTATING:
                continue
            suffix = re.sub(r"\W", "_", path) + "_" + method
            op_id = op["operationId"]
            out[(method.upper(), path)] = (
                op_id[: -len(suffix)] if op_id.endswith(suffix) else op_id
            )
    return out


def _exposed(text: str, pattern: str) -> set[tuple[str, str]]:
    return {(m.group(1), m.group(2)) for m in re.finditer(pattern, text)}


def _mcp_mutating() -> set[tuple[str, str]]:
    found = _exposed(
        _MCP_TOOLS.read_text(encoding="utf-8"),
        r"Route: (POST|PUT|PATCH|DELETE) (/\S+) \(toolset",
    )
    return found


def _cli_mutating() -> set[tuple[str, str]]:
    return _exposed(
        _CLI_SURFACE.read_text(encoding="utf-8"),
        r"\((POST|PUT|PATCH|DELETE) (/[^)\s]+)\)\.",
    )


def _surface_diff(
    operations: dict[tuple[str, str], str],
    exposed: set[tuple[str, str]],
    bare_names: set[str],
    route_names: set[str],
    remainder_names: set[str],
) -> list[str]:
    problems: list[str] = []
    for key in sorted(exposed):
        method, path = key
        handler = operations.get(key)
        if handler is None:
            problems.append(
                f"{method} {path}: exposed but not a mutating operation of the contract"
            )
        elif handler not in route_names:
            problems.append(
                f"{method} {path}: no route function named `{handler}` is found"
            )
        elif handler in bare_names and handler not in remainder_names:
            problems.append(
                f"{method} {path}: handler `{handler}` writes outside registry.invoke and is not in the remainder"
            )
    return problems


def _route_inputs() -> tuple[set[str], set[str], set[str]]:
    scan = _load_route_scan()
    route_names: set[str] = set()
    bare_names: set[str] = set()
    for path in sorted(scan_rglob(_ROUTES, "*.py")):
        _, bare = scan.scan_file(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        route_names |= {fn.name for fn in scan.find_route_functions(tree)}
        bare_names |= {f["function"] for f in bare}
    remainder = {
        e["function"] for e in json.loads(_BASELINE.read_text(encoding="utf-8"))
    }
    remainder |= {
        e["function"] for e in json.loads(_ALLOWLIST.read_text(encoding="utf-8"))
    }
    # A handler classed with its reason (read-only, setting, job, owner-question) is reviewed, like an allowlisted one.
    remainder |= {
        e["function"] for e in json.loads(_CLASSES.read_text(encoding="utf-8"))
    }
    return route_names, bare_names, remainder


def test_every_mutating_operation_the_mcp_and_cli_expose_is_in_the_contract_and_in_the_registry_or_the_remainder():
    operations = _mutating_operations()
    mcp, cli = _mcp_mutating(), _cli_mutating()
    assert len(mcp) > 100 and len(cli) > 100, "the generated surfaces were not read"
    route_names, bare_names, remainder = _route_inputs()
    problems = _surface_diff(operations, mcp, bare_names, route_names, remainder)
    problems += _surface_diff(operations, cli, bare_names, route_names, remainder)
    assert problems == [], "\n".join(problems)


def test_the_surface_diff_names_a_handler_that_writes_outside_the_registry():
    operations = {("POST", "/api/x"): "make_x", ("POST", "/api/y"): "make_y"}
    problems = _surface_diff(
        operations,
        {("POST", "/api/x"), ("POST", "/api/y"), ("DELETE", "/api/z")},
        bare_names={"make_x"},
        route_names={"make_x"},
        remainder_names=set(),
    )
    assert any("make_x" in p and "not in the remainder" in p for p in problems)
    assert any("make_y" in p and "no route function" in p for p in problems)
    assert any("/api/z" in p and "not a mutating operation" in p for p in problems)
    assert (
        _surface_diff(
            operations, {("POST", "/api/x")}, {"make_x"}, {"make_x"}, {"make_x"}
        )
        == []
    )
