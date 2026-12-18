#!/usr/bin/env python3
"""Functions exist once — a function copied into a second file is counted per tree against a baseline that never rises.

spec: code-organization — `code-org.dup.no-second-copy-of-a-function`.

Two functions are identical when their name and body are equal after comments and white space are removed and the body
holds at least MIN_LINES lines. Per tree, a group of N identical functions in N different files counts N - 1.
  python   `fichero-server/src/**/*.py`, by the AST (docstrings and comments do not count).
  swift    `fichero/fichero/**/*.swift` (`func` blocks found by brace matching, line comments removed).
Each count has a baseline (BASELINE); a count above it fails, a count below it fails too until the baseline is lowered.

Usage:
    python3 scripts/check_duplicate_functions_ratchet.py
    python3 scripts/check_duplicate_functions_ratchet.py --list        each group, its files
    python3 scripts/check_duplicate_functions_ratchet.py --generate    print BASELINE for today's tree
    python3 scripts/check_duplicate_functions_ratchet.py --self-test
Exit 1 is a count off its baseline; exit 2 is BLIND (fewer than FLOOR functions read in a tree).
"""
from __future__ import annotations

import ast
import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
MIN_LINES = 8
FLOOR = {"python": 4600, "swift": 2500}  # 0.5 x the 9325 and 5102 functions read on 2026-12-18
BASELINE: dict[str, int] = {"python": 20, "swift": 36}  # --generate, 2026-12-18
_LINE_COMMENT = re.compile(r"//[^\n]*")
_BRACE = re.compile(r"[{}]")
_SWIFT_FUNC = re.compile(r"\bfunc[ \t]+(\w+)[^{;\n]*\{")


def _python_functions(path: Path) -> list[tuple[str, str]]:
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return []
    out: list[tuple[str, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.end_lineno and node.end_lineno - node.lineno + 1 >= MIN_LINES:
            body = node.body[1:] if ast.get_docstring(node, clean=False) is not None else node.body
            out.append((node.name, ast.dump(ast.Module(body=body, type_ignores=[])) + ast.dump(node.args)))
    return out


def _swift_functions(path: Path) -> list[tuple[str, str]]:
    text = _LINE_COMMENT.sub("", path.read_text(encoding="utf-8", errors="replace"))
    out: list[tuple[str, str]] = []
    for m in _SWIFT_FUNC.finditer(text):
        depth, i = 1, m.end()
        for brace in _BRACE.finditer(text, i):
            depth += 1 if brace.group() == "{" else -1
            if depth == 0:
                i = brace.end()
                break
        block = text[m.start():i]
        if depth == 0 and block.count("\n") + 1 >= MIN_LINES:
            out.append((m.group(1), " ".join(block.split())))
    return out


def scan(root: Path, kind: str) -> tuple[int, dict[tuple[str, str], list[str]]]:
    """(functions read, {(name, body): files} for each group spread over two files or more)."""
    reader, pattern = (_python_functions, "*.py") if kind == "python" else (_swift_functions, "*.swift")
    groups: dict[tuple[str, str], set[str]] = defaultdict(set)
    total = 0
    for p in scan_rglob(root, pattern):
        for name, body in reader(p):
            total += 1
            groups[(name, body)].add(p.relative_to(root).as_posix())
    return total, {k: sorted(v) for k, v in groups.items() if len(v) > 1}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def self_test() -> int:
    fn = "def f(x):\n    a = x + 1\n    b = a * 2\n    c = b - 3\n    d = c / 4\n    e = d + 5\n    g = e * 6\n    return g\n"
    sw = "func g(_ x: Int) -> Int {\n let a = x + 1\n let b = a * 2\n let c = b - 3\n let d = c / 4\n let e = d + 5\n let f = e * 6\n return f\n}\n"
    with tempfile.TemporaryDirectory() as tmp:
        py, swift = Path(tmp) / "py", Path(tmp) / "swift"
        _write(py / "a.py", fn)
        _write(py / "b.py", '"""other file"""\n' + fn.replace("def f(x):\n", 'def f(x):\n    """a docstring differs"""\n'))
        _write(py / "c.py", fn.replace("def f", "def other"))  # another name: not a copy
        _write(py / "d.py", "def f(x):\n    return x\n")  # under MIN_LINES
        _write(swift / "A.swift", sw)
        _write(swift / "B.swift", "// the same function\n" + sw)
        _write(swift / "C.swift", sw.replace("x + 1", "x + 2"))
        total, groups = scan(py, "python")
        assert total == 3 and list(groups.values()) == [["a.py", "b.py"]], (total, groups)
        total, groups = scan(swift, "swift")
        assert total == 3 and list(groups.values()) == [["A.swift", "B.swift"]], (total, groups)
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    trees = {"python": ROOT / "fichero-server" / "src", "swift": ROOT / "fichero" / "fichero"}
    counts: dict[str, int] = {}
    for kind, root in trees.items():
        total, groups = scan(root, kind)
        require_scan_floor(total, FLOOR[kind], f"{kind} functions")
        counts[kind] = sum(len(files) - 1 for files in groups.values())
        if "--list" in argv:
            for (name, _), files in sorted(groups.items()):
                print(f"{kind} {name}: {', '.join(files)}")
    if "--generate" in argv:
        print("BASELINE = " + repr(counts))
        return 0
    if "--list" in argv:
        return 0
    bad = False
    for k, base in BASELINE.items():
        print(f"{k}: {counts[k]} (baseline {base})")
        if counts[k] > base:
            print(f"FAIL {k}: a function was copied into a second file; call the one, or move it to where both can import it")
            bad = True
        elif counts[k] < base:
            print(f"FAIL {k}: {counts[k]} < baseline {base}; lower BASELINE to {counts[k]}")
            bad = True
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
