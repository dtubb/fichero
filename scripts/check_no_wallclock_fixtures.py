#!/usr/bin/env python3
"""A fichero-builder test must not read the real clock against fixed fixture dates (velocity-fix/builder-suite-guard item 4).

A test that builds its data on a fixed date ("2026-11-28") and then lets the code under test, or itself, read today's date, passes on the
day it was written and fails on a later one: five builder tests went red on integration on 2026-12-12 for this and for config drift.
This fails a test function in fichero-builder/tests that has BOTH a fixed date (a "YYYY-MM-DD" string, a `date(2026, ...)`/`datetime(2026, ...)`
call, or a module constant holding one) AND a real clock read (`time.strftime(fmt)` with no time argument, `time.localtime()`,
`time.gmtime()`, `datetime.now()`, `datetime.utcnow()`, `date.today()`) that the test does not pin: a function that sets the clock through
`monkeypatch` (`time`, `now`, `today`, `clock` named in its source), `freeze_time`, or passes `now=`/`today=` is pinned. The fix is to pass the
date in, or pin the clock, never to skip the test.

Run: python scripts/check_no_wallclock_fixtures.py [tests dir ...]   (default fichero-builder/tests)
Exit 0: no test reads the clock against a fixed date. Exit 1: names each file:line and test. Exit 2: a path that cannot be read.
Stdlib only."""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _scan_files import scan_rglob  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DIRS = ("fichero-builder/tests",)
DATE = re.compile(r"\b20\d\d-\d\d-\d\d\b")
CLOCK_ATTRS = {("datetime", "now"), ("datetime", "utcnow"), ("date", "today"),
               ("dt", "now"), ("dt", "utcnow")}
PIN = re.compile(r"monkeypatch\.setattr\([^)]*(?:time|now|today|clock)|freeze_time|\bnow=|\btoday=", re.I)


def _is_date_string(node: ast.AST) -> bool:
    return isinstance(node, ast.Constant) and isinstance(node.value, str) and bool(DATE.search(node.value))


def _module_dates(tree: ast.Module) -> set[str]:
    """Names a module assigns a fixed date string to (`TODAY = "2026-11-28"`)."""
    return {t.id for n in tree.body if isinstance(n, ast.Assign) and _is_date_string(n.value) for t in n.targets if isinstance(t, ast.Name)}


def _clock_read(node: ast.AST) -> bool:
    """`time.localtime()`, `time.gmtime()`, `time.strftime(fmt)` with no time given, `datetime.now()`, `datetime.utcnow()`, `date.today()`."""
    if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
        return False
    owner = node.func.value
    owner = owner.id if isinstance(owner, ast.Name) else owner.attr if isinstance(owner, ast.Attribute) else ""  # `dt.date.today()` is date.today
    key = (owner, node.func.attr)
    if key in (("time", "localtime"), ("time", "gmtime")):
        return not node.args
    if key == ("time", "strftime"):
        return len(node.args) < 2
    return key in CLOCK_ATTRS


def _fixed_date(node: ast.AST, names: set[str]) -> bool:
    if _is_date_string(node) or (isinstance(node, ast.Name) and node.id in names):
        return True
    return (isinstance(node, ast.Call) and isinstance(node.func, (ast.Name, ast.Attribute))
            and getattr(node.func, "id", getattr(node.func, "attr", "")) in ("date", "datetime") and bool(node.args)
            and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, int) and 2000 <= node.args[0].value < 2100)


def offenders(path: Path) -> list[tuple[int, str]]:
    """(line, test name) of each test function in `path` that reads the real clock against a fixed date without pinning it."""
    source = path.read_text()
    tree = ast.parse(source, str(path))
    names = _module_dates(tree)
    out = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) or not fn.name.startswith("test"):
            continue
        skip = {id(c) for n in ast.walk(fn) for c in ast.walk(n) if (isinstance(n, ast.Assert) and n.msg is not None and c is not n.test and c in ast.walk(n.msg))}
        if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant):
            skip.add(id(fn.body[0].value))  # the docstring names dates in prose
        nodes = [n for n in ast.walk(fn) if id(n) not in skip]
        if any(_clock_read(n) for n in nodes) and any(_fixed_date(n, names) for n in nodes) and not PIN.search(ast.get_source_segment(source, fn) or ""):
            out.append((fn.lineno, fn.name))
    return out


def scan(dirs: list[Path]) -> list[str]:
    found = []
    for d in dirs:
        if not d.is_dir():
            raise FileNotFoundError(f"{d} is not a directory: a scan of it would read clean while looking at nothing")
        for p in sorted(scan_rglob(d, "test_*.py")):
            found += [f"{p.relative_to(ROOT) if p.is_relative_to(ROOT) else p}:{line}: {name} reads the real clock against a fixed date" for line, name in offenders(p)]
    return found


def main(argv: list[str]) -> int:
    try:
        found = scan([Path(a) for a in argv] or [ROOT / d for d in DEFAULT_DIRS])
    except (OSError, SyntaxError) as e:
        print(f"check_no_wallclock_fixtures: {e}", file=sys.stderr)
        return 2
    for line in found:
        print(line)
    if found:
        print(f"{len(found)} test(s) read the real clock against fixed fixture dates: pass the date in or pin the clock", file=sys.stderr)
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
