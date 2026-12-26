"""`GET /api/pages/{page_id}/compare-readers` never holds the event loop (#8466, `engine.no-sync-work-on-loop`).

WHY: `page_compare` and `try_compare` read the database synchronously and align the lines. On a page with many lines and several
readers that takes seconds; called from an `async` route it holds the loop, so /health and page changes answer late (the app-log
warnings of 2026-12-22). FastAPI runs a plain `def` route in its threadpool, so the route is a plain `def`: its database work
leaves the loop, and the answer is the same as before."""
from __future__ import annotations

import ast
from pathlib import Path

from fichero_server.api.routes.document import compare_readings


def _route() -> ast.FunctionDef | ast.AsyncFunctionDef:
    tree = ast.parse(Path(compare_readings.__file__).read_text())
    return next(n for n in ast.walk(tree)
                if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == "get_compare_readers")


def test_the_compare_route_is_a_plain_def_so_its_work_runs_in_the_threadpool():
    assert isinstance(_route(), ast.FunctionDef), "get_compare_readers is async: its database reads hold the loop"
