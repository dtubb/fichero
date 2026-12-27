#!/usr/bin/env python3
"""Engine layer guard: three counts that may only fall.

spec: code-organization — `code-org.layers.routers-are-thin`, `code-org.layers.nothing-imports-routes`,
`code-org.layers.no-private-names-across-routers`.

Over `fichero-server/src/fichero_server/**/*.py`, by the AST (a top-level or in-function import counts alike):

  actions-in-routers   audited actions (`@action(...)`) defined in a module under `api/routes/`.
  outside-importers    import statements, in a module outside `api/`, that import from `fichero_server.api`.
  private-names        import statements in which one module under `api/routes/` imports a leading-underscore name from another.
  root-modules         modules at the package root other than `__init__.py` and `__main__.py` (`code-org.folders.python-packages`).

Each count has a baseline in BASELINE; a count above it exits 1, a count below it exits 1 too until the baseline is
lowered (the number only falls and is written down). Exit 2 is BLIND (fewer than FLOOR modules scanned).

Usage:
    python3 scripts/check_engine_package_layout.py
    python3 scripts/check_engine_package_layout.py --list        every finding, one per line
    python3 scripts/check_engine_package_layout.py --generate    print BASELINE for today's tree
    python3 scripts/check_engine_package_layout.py --self-test   plant each kind of finding in a scratch tree
"""
from __future__ import annotations

import ast
import sys
import tempfile
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
PKG_ROOT = ROOT / "fichero-server" / "src"
PKG = "fichero_server"
FLOOR = 300  # 0.5 x the engine's modules at 2026-12-15

# Baseline of today's tree (`--generate`). A count may only fall.
BASELINE: dict[str, int] = {
    "actions-in-routers": 481,
    "outside-importers": 119,
    "private-names": 84,
    "root-modules": 14,
}


def _module_name(rel: Path) -> str:
    parts = list(rel.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


def _resolve(node: ast.ImportFrom, mod: str, is_pkg: bool) -> str:
    if not node.level:
        return node.module or ""
    base = mod.split(".")
    if not is_pkg:
        base = base[:-1]
    base = base[: len(base) - (node.level - 1)]
    return ".".join(base + ([node.module] if node.module else []))


def _is_action(dec: ast.expr) -> bool:
    call = dec.func if isinstance(dec, ast.Call) else dec
    return (isinstance(call, ast.Name) and call.id == "action") or (isinstance(call, ast.Attribute) and call.attr == "action")


def scan(root: Path | None = None) -> tuple[dict[str, list[str]], int]:
    """({count name: findings}, modules scanned)."""
    root = root or PKG_ROOT
    found: dict[str, list[str]] = {k: [] for k in BASELINE}
    count = 0
    for path in sorted(scan_rglob(root / PKG, "*.py")):
        rel = path.relative_to(root)
        mod = _module_name(rel)
        try:
            tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
        except SyntaxError as exc:
            raise SystemExit(f"cannot parse {rel} with this Python ({exc.msg}); run with the project's Python")
        count += 1
        if len(rel.parts) == 2 and path.name not in ("__init__.py", "__main__.py"):
            found["root-modules"].append(mod)
        in_api = mod == f"{PKG}.api" or mod.startswith(f"{PKG}.api.")
        in_routes = mod.startswith(f"{PKG}.api.routes.")
        for node in ast.walk(tree):
            if in_routes and isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if any(_is_action(d) for d in node.decorator_list):
                    found["actions-in-routers"].append(f"{mod}:{node.lineno} {node.name}")
            if not isinstance(node, ast.ImportFrom):
                continue
            target = _resolve(node, mod, path.name == "__init__.py")
            if not in_api and (target == f"{PKG}.api" or target.startswith(f"{PKG}.api.")):
                found["outside-importers"].append(f"{mod}:{node.lineno} from {target}")
            if in_routes and target.startswith(f"{PKG}.api.routes.") and target != mod:
                private = [a.name for a in node.names if a.name.startswith("_") and not a.name.startswith("__")]
                if private:
                    found["private-names"].append(f"{mod}:{node.lineno} {', '.join(private)} from {target}")
    return found, count


def check(found: dict[str, list[str]], baseline: dict[str, int]) -> list[str]:
    problems = []
    for name, base in baseline.items():
        n = len(found[name])
        if n > base:
            problems.append(f"{name}: {n} > baseline {base}")
        elif n < base:
            problems.append(f"{name}: {n} < baseline {base}; lower BASELINE to {n}")
    return problems


def _self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = {
            "api/routes/a.py": "from fichero_server.api.routes.b import _hidden\n@action('x.y')\ndef f(): ...\n",
            "api/routes/b.py": "def _hidden(): ...\n",
            "svc.py": "def g():\n    from fichero_server.api.routes.b import thing\n",
        }
        for rel, src in files.items():
            p = root / PKG / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(src)
        found, n = scan(root)
        got = {k: len(v) for k, v in found.items()}
        want = {"actions-in-routers": 1, "outside-importers": 1, "private-names": 1, "root-modules": 1}
        assert n == 3 and got == want, (n, got)
        assert check(found, {k: 0 for k in want}) != []
        assert check(found, want) == []
        assert check({k: [] for k in want}, want) != []
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return _self_test()
    found, count = scan()
    require_scan_floor(count, FLOOR, "engine modules")
    if "--generate" in argv:
        print("BASELINE = {")
        for k, v in found.items():
            print(f'    "{k}": {len(v)},')
        print("}")
        return 0
    if "--list" in argv:
        for k, v in found.items():
            for line in v:
                print(f"{k}: {line}")
        return 0
    problems = check(found, BASELINE)
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print("ok: " + ", ".join(f"{k} {len(v)}" for k, v in found.items()))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
