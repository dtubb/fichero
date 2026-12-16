#!/usr/bin/env python3
"""Python file size ratchet: a module over the line may not grow, and the modules over it may not multiply.

spec: code-organization — `code-org.size.python-file`.

Over the four products' Python source (engine, Builder, CLI, MCP server), non-generated (`*_generated.py` is exempt):

  over-line     a module longer than LINE (1,500) lines. Each is baselined at its own length in
                `check_python_file_size_ratchet_baseline.json`: it may not grow, and a module not in the file may not
                cross the line.
  init-logic    a package `__init__.py` longer than INIT_LINE (200) lines: it re-exports and holds no logic.
                Baselined the same way.

A module shorter than its baseline fails until the baseline is lowered (`--generate` prints it); a baselined module
that is gone fails too. Exit 2 is BLIND (fewer than FLOOR modules scanned).

Usage:
    python3 scripts/check_python_file_size_ratchet.py
    python3 scripts/check_python_file_size_ratchet.py --list        every module over a line, longest first
    python3 scripts/check_python_file_size_ratchet.py --generate    print the baseline for today's tree
    python3 scripts/check_python_file_size_ratchet.py --self-test   plant each kind of finding in a scratch tree
"""
from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOTS = (
    "fichero-server/src",
    "fichero-builder/fichero_builder",
    "fichero-cli/src",
    "fichero-mcp/src",
)
BASELINE_FILE = Path(__file__).with_name("check_python_file_size_ratchet_baseline.json")
LINE = 1500
INIT_LINE = 200
FLOOR = 500  # about 0.5 x the modules scanned at 2026-12-16


def _lines(path: Path) -> int:
    with path.open("rb") as fh:
        return sum(1 for _ in fh)


def scan(root: Path | None = None) -> tuple[dict[str, dict[str, int]], int]:
    """({bucket: {repo-relative path: lines}}, modules scanned)."""
    root = root or ROOT
    found: dict[str, dict[str, int]] = {"over-line": {}, "init-logic": {}}
    count = 0
    for src in SOURCE_ROOTS:
        if not (root / src).is_dir():
            continue
        for path in sorted(scan_rglob(root / src, "*.py")):
            if path.name.endswith("_generated.py"):
                continue
            count += 1
            n = _lines(path)
            rel = path.relative_to(root).as_posix()
            if n > LINE:
                found["over-line"][rel] = n
            if path.name == "__init__.py" and n > INIT_LINE:
                found["init-logic"][rel] = n
    return found, count


def check(found: dict[str, dict[str, int]], baseline: dict[str, dict[str, int]]) -> list[str]:
    problems = []
    for bucket, now in found.items():
        base = baseline.get(bucket, {})
        for path, n in sorted(now.items()):
            if path not in base:
                problems.append(f"{bucket}: {path} is {n} lines and is not in the baseline")
            elif n > base[path]:
                problems.append(f"{bucket}: {path} grew to {n} > baseline {base[path]}")
            elif n < base[path]:
                problems.append(f"{bucket}: {path} is {n} < baseline {base[path]}; lower the baseline")
        for path in sorted(set(base) - set(now)):
            problems.append(f"{bucket}: {path} is under its line or gone; drop it from the baseline")
    return problems


def _load_baseline() -> dict[str, dict[str, int]]:
    return json.loads(BASELINE_FILE.read_text(encoding="utf-8"))


def _self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        pkg = root / SOURCE_ROOTS[0] / "p"
        pkg.mkdir(parents=True)
        (pkg / "big.py").write_text("x = 1\n" * (LINE + 1))
        (pkg / "ok.py").write_text("x = 1\n" * LINE)
        (pkg / "api_generated.py").write_text("x = 1\n" * (LINE + 50))
        (pkg / "__init__.py").write_text("x = 1\n" * (INIT_LINE + 1))
        found, n = scan(root)
        assert n == 3, n  # the generated module is not counted
        assert set(found["over-line"]) == {f"{SOURCE_ROOTS[0]}/p/big.py"}, found
        assert set(found["init-logic"]) == {f"{SOURCE_ROOTS[0]}/p/__init__.py"}, found
        exact = {b: dict(v) for b, v in found.items()}
        assert check(found, exact) == []
        assert check(found, {"over-line": {}, "init-logic": exact["init-logic"]}), "a new module over the line passes"
        grown = {"over-line": {k: v - 1 for k, v in exact["over-line"].items()}, "init-logic": exact["init-logic"]}
        assert check(found, grown), "a grown module passes"
        shrunk = {"over-line": {k: v + 1 for k, v in exact["over-line"].items()}, "init-logic": exact["init-logic"]}
        assert check(found, shrunk), "a shrunk module passes without lowering the baseline"
        gone = {"over-line": {**exact["over-line"], "x/gone.py": 2000}, "init-logic": exact["init-logic"]}
        assert check(found, gone), "a vanished baselined module passes"
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return _self_test()
    found, count = scan()
    require_scan_floor(count, FLOOR, "Python modules")
    if "--generate" in argv:
        print(json.dumps({b: dict(sorted(v.items())) for b, v in found.items()}, indent=2))
        return 0
    if "--list" in argv:
        for bucket, now in found.items():
            for path, n in sorted(now.items(), key=lambda kv: -kv[1]):
                print(f"{bucket}: {n} {path}")
        return 0
    problems = check(found, _load_baseline())
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print("ok: " + ", ".join(f"{b} {len(v)}" for b, v in found.items()))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
