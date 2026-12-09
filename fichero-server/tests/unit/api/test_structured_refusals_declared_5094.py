"""A refusal with an OBJECT detail is declared as one (#5094).

Some routes refuse with a structured body (a stale note's `current_body`, an ingest 403's `code`), not a sentence.
The generated Swift client decodes against the declared body, so a body whose `detail` is only a string throws on
exactly the refusals that carry the information. Two halves are pinned here: `ErrorDetail` accepts an object, and no
module that raises an object detail overrides a refusal status with a body other than `ErrorDetail`.

The raise usually sits in a helper, not in the decorated route, so the check is per module, not per route.
"""

from __future__ import annotations

import ast
import importlib.util
import inspect
import json
import re
import sys
from pathlib import Path

from fichero_server.api.errors import ErrorDetail

ROUTES = Path(__file__).resolve().parents[3] / "src" / "fichero_server" / "api" / "routes"

# scripts/ is not a package: load the repo's scan helper by path (see test_scan_files_skips_nested_worktrees).
_SCAN = Path(__file__).resolve().parents[4] / "scripts" / "_scan_files.py"
_spec = importlib.util.spec_from_file_location("_scan_files", _SCAN)
assert _spec and _spec.loader
scan_files = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(scan_files)

REFUSAL_STATUSES = {400, 403, 404, 409}
REFUSAL_MODELS = {"ErrorDetail", "_RefusalBody"}  # the module-level alias used by the routes


def _object_detail_statuses(tree: ast.AST) -> set[int]:
    """The statuses this module refuses with an OBJECT detail. An unreadable status counts as every refusal status."""
    statuses: set[int] = set()
    for call in ast.walk(tree):
        if not (isinstance(call, ast.Call) and _name(call.func) == "HTTPException"):
            continue
        if not any(kw.arg == "detail" and isinstance(kw.value, ast.Dict) for kw in call.keywords):
            continue
        code = next((kw.value for kw in call.keywords if kw.arg == "status_code"), None)
        if code is None and call.args:
            code = call.args[0]
        if isinstance(code, ast.Constant) and isinstance(code.value, int):
            statuses.add(code.value)
        else:
            statuses |= REFUSAL_STATUSES
    return statuses


def _name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _undeclared_refusal_bodies(tree: ast.AST, statuses: set[int]) -> list[tuple[int, int, str]]:
    """(lineno, status, model name) for each status in `statuses` declared with a body that is not ErrorDetail."""
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.keyword) or node.arg != "responses" or not isinstance(node.value, ast.Dict):
            continue
        for status, entry in zip(node.value.keys, node.value.values):
            if not (isinstance(status, ast.Constant) and status.value in statuses):
                continue
            if not isinstance(entry, ast.Dict):
                continue
            for key, value in zip(entry.keys, entry.values):
                if isinstance(key, ast.Constant) and key.value == "model":
                    model = _name(value)
                    if model not in REFUSAL_MODELS:
                        found.append((status.lineno, status.value, model or ast.dump(value)))
    return found


def test_error_detail_accepts_an_object_detail():
    body = ErrorDetail(detail={"reason": "stale", "current_body": "x"}).model_dump()
    assert body == {"detail": {"reason": "stale", "current_body": "x"}}
    assert ErrorDetail(detail="a sentence").detail == "a sentence"


def test_modules_raising_an_object_detail_declare_it_as_error_detail():
    raisers = []
    for path in scan_files.scan_rglob(ROUTES, "*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        statuses = _object_detail_statuses(tree)
        if not statuses:
            continue
        raisers.append(str(path.relative_to(ROUTES)))
        problems = _undeclared_refusal_bodies(tree, statuses)
        assert not problems, (
            f"{path.relative_to(ROUTES)} raises an object detail but declares a refusal body that is not "
            f"ErrorDetail (its detail is a string only): {problems}"
        )
    # Non-vacuous: the six known object-detail refusals (notes, documents, content representations, references,
    # reading orders, ingest) must be among the modules this test actually inspected.
    assert raisers, "no object-detail refusals found; the scan is looking at nothing"


def test_execute_declares_its_400_refusal_as_error_detail():
    """The run's door refusal (a cloud refusal carries an object detail) is declared with the shared ErrorDetail body."""
    from fichero_server.api.main import app

    body = app.openapi()["paths"]["/api/workflow-execution/execute"]["post"]["responses"]["400"]
    assert body["content"]["application/json"]["schema"]["$ref"].endswith("/ErrorDetail")


# --- #7265: an operation the app calls declares the refusal it sends as a sentence ------------------------------

_PARITY = Path(__file__).resolve().parents[4] / "scripts" / "check_openapi_client_parity.py"
UNDECLARED_BASELINE = Path(__file__).with_name("refusals_undeclared_7265.json")


def _load_parity():
    sys.path.insert(0, str(_PARITY.parent))
    try:
        spec = importlib.util.spec_from_file_location("check_openapi_client_parity", _PARITY)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module  # its dataclass looks its own module up by name
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(_PARITY.parent))
    return module


_SWIFT_CALL = re.compile(r"\.api\.([a-z][A-Za-z0-9]*)\(")
_SWIFT_APP_SOURCES = _PARITY.parents[1] / "fichero" / "fichero"


def _swift_name(operation_id: str) -> str:
    """The generated client's method name for an operationId (snake_case -> lowerCamelCase)."""
    head, *rest = operation_id.split("_")
    return head + "".join(word[:1].upper() + word[1:] for word in rest)


def _client_called_operations(parity) -> list:
    """The operations (from the parity script's list) the app's Swift sources call as `client.api.<operation>(`."""
    called: set[str] = set()
    for path in scan_files.scan_rglob(_SWIFT_APP_SOURCES, "*.swift"):
        called.update(_SWIFT_CALL.findall(path.read_text(encoding="utf-8", errors="ignore")))
    operations = parity._operations(json.loads(parity.CANONICAL_OPENAPI.read_text(encoding="utf-8")))
    return [operation for operation in operations if _swift_name(operation.operation_id) in called]


def _sentence_statuses(handler) -> set[int]:
    """4xx statuses `handler` (and the same-module functions it calls by name) raises with a non-object detail."""
    module = inspect.getmodule(handler)
    tree = ast.parse(inspect.getsource(module))
    functions = {
        node.name: node for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    statuses: set[int] = set()
    seen: set[str] = set()
    pending = [handler.__name__]
    while pending:
        name = pending.pop()
        if name in seen or name not in functions:
            continue
        seen.add(name)
        for call in ast.walk(functions[name]):
            if not isinstance(call, ast.Call) or not isinstance(call.func, ast.Name):
                continue
            if call.func.id != "HTTPException":
                pending.append(call.func.id)
                continue
            code = next((kw.value for kw in call.keywords if kw.arg == "status_code"), None)
            detail = next((kw.value for kw in call.keywords if kw.arg == "detail"), None)
            if code is None and call.args:
                code = call.args[0]
            if detail is None and len(call.args) > 1:
                detail = call.args[1]
            if not (isinstance(code, ast.Constant) and isinstance(code.value, int) and 400 <= code.value < 500):
                continue
            if detail is None or isinstance(detail, ast.Dict):
                continue
            if isinstance(detail, ast.Constant) and not isinstance(detail.value, str):
                continue
            statuses.add(code.value)
    return statuses


def _handlers(app) -> dict[tuple[str, str], object]:
    """(path, lowercase method) -> endpoint, through the included routers."""
    found: dict[tuple[str, str], object] = {}
    for top in app.routes:
        if type(top).__name__ == "_IncludedRouter":
            for context in top.effective_route_contexts():
                for method in context.original_route.methods:
                    found[(context.path, method.lower())] = context.endpoint
        elif hasattr(top, "endpoint") and hasattr(top, "methods"):
            for method in top.methods:
                found[(top.path, method.lower())] = top.endpoint
    return found


def _undeclared_app_refusals() -> tuple[set[str], int]:
    """(operations the app calls that raise a 4xx sentence the contract does not declare, operations inspected)."""
    from fichero_server.api.main import app

    parity = _load_parity()
    contract = json.loads(parity.CANONICAL_OPENAPI.read_text(encoding="utf-8"))
    handlers = _handlers(app)
    found: set[str] = set()
    inspected = 0
    for operation in _client_called_operations(parity):
        handler = handlers.get((operation.path, operation.method.lower()))
        if handler is None:
            continue
        inspected += 1
        declared = set(contract["paths"][operation.path][operation.method.lower()]["responses"])
        for status in _sentence_statuses(handler):
            if str(status) not in declared:
                found.add(f"{operation.operation_id} {status}")
    return found, inspected


def test_sentence_statuses_reads_a_handler_and_its_helpers():
    from fastapi import HTTPException

    def _helper():
        raise HTTPException(status_code=409, detail="a sentence")

    def _handler():
        _helper()
        raise HTTPException(404, "also a sentence")
        raise HTTPException(status_code=403, detail={"code": "x"})  # noqa: B012  an object detail is not a sentence

    assert _sentence_statuses(_handler) == {404, 409}  # the helper's 409 counts; the object detail's 403 does not


def test_app_called_operations_declare_the_refusals_they_send_as_sentences():
    """New offenders fail; the baseline may only shrink (a fixed operation must be removed from it)."""
    found, inspected = _undeclared_app_refusals()
    assert inspected > 100, "the scan matched too few app-called operations to mean anything"
    baseline = set(json.loads(UNDECLARED_BASELINE.read_text(encoding="utf-8")))
    new = sorted(found - baseline)
    assert not new, (
        "an operation the app calls raises a 4xx sentence its contract does not declare; declare it with "
        f"responses={{<status>: {{'model': ErrorDetail}}}} on the route: {new}"
    )
    stale = sorted(baseline - found)
    assert not stale, f"declared now: remove from {UNDECLARED_BASELINE.name}: {stale}"
