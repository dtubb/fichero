#!/usr/bin/env python3
"""No `async def` under `fichero-server/src/fichero_server/api/` calls `registry.invoke(` in its
own body (#6355). The action is synchronous, so an async caller runs it on the event loop and
every client waits until it returns. A plain `def` route is run in FastAPI's threadpool instead.

Ratchet: `scripts/async_route_invoke_baseline.json` lists every `{file, function}` that does this
today. A site not in it fails (a new async caller); a baseline entry that no longer calls
`registry.invoke(` in an `async def` fails too, so the baseline only shrinks. Hand-edit only.

A nested `def` inside an async function is its own scope and is not counted for its parent.
`asyncio.to_thread(registry.invoke, ...)` passes the function and is not a call, so it is not counted.

Run: python scripts/check_async_route_invoke.py
"""

from __future__ import annotations

import ast
import json
import pathlib
import sys

REPO = pathlib.Path(__file__).resolve().parents[1]
ROOT = REPO / "fichero-server" / "src" / "fichero_server" / "api"
BASELINE = REPO / "scripts" / "async_route_invoke_baseline.json"


def _calls_invoke(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "invoke"
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "registry"
    )


def _own_body_calls(fn: ast.AsyncFunctionDef) -> bool:
    stack: list[ast.AST] = list(fn.body)
    while stack:
        node = stack.pop()
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if _calls_invoke(node):
            return True
        stack.extend(ast.iter_child_nodes(node))
    return False


def scan(root: pathlib.Path) -> set[tuple[str, str]]:
    """The `(file, function)` of every async def under `root` whose own body calls `registry.invoke(`."""
    sites: set[tuple[str, str]] = set()
    for path in sorted(root.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.AsyncFunctionDef) and _own_body_calls(node):
                try:
                    shown = path.relative_to(REPO).as_posix()
                except ValueError:  # a file outside the repository (the tests scan a temp directory)
                    shown = path.as_posix()
                sites.add((shown, node.name))
    return sites


def main(argv: list[str]) -> int:
    found = scan(ROOT)
    baseline = {(e["file"], e["function"]) for e in json.loads(BASELINE.read_text(encoding="utf-8"))}
    new = sorted(found - baseline)
    stale = sorted(baseline - found)
    for file, fn in new:
        print(f"{file}: async def {fn} calls registry.invoke on the event loop; make it a plain def (#6355)")
    for file, fn in stale:
        print(f"{file}: async def {fn} is in the baseline but no longer calls registry.invoke; delete its entry")
    if new or stale:
        print(f"{len(new)} new, {len(stale)} stale; the baseline may only shrink")
        return 1
    print(f"{len(found)} async callers of registry.invoke, all in the baseline")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
