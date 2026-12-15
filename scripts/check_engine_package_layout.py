#!/usr/bin/env python3
"""Engine layout guard — the engine package root, its shims and its test mirror.

spec: code-organization — `code-org.folders.python-packages`, `code-org.folders.python-no-shim-modules`,
`code-org.folders.python-test-mirror`.

Over `fichero-server/src/fichero_server/` and `fichero-server/tests/unit/`:

  1. package-root   a `.py` file at the package root other than `__init__.py` and `__main__.py`.
  2. shim           a module whose body assigns `sys.modules[__name__]` (AGENTS.md rule 0).
  3. test-mirror    a `tests/unit/<dir>/` that is neither a package of `fichero_server` nor one of the sibling-product
                    folders (EXEMPT_TEST_DIRS).

Each rule has a baseline of today's offenders (BASELINE_*); a baseline entry that no longer offends is stale and fails, so the
sets only shrink. A new offender, or a stale entry, exits 1. Exit 2 is BLIND (too few packages scanned).

Usage:
    python3 scripts/check_engine_package_layout.py
    python3 scripts/check_engine_package_layout.py --list
    python3 scripts/check_engine_package_layout.py --self-test
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

from _check_floor import require_scan_floor

ROOT = Path(__file__).resolve().parent.parent
PKG = Path("fichero-server/src/fichero_server")
UNIT = Path("fichero-server/tests/unit")
FLOOR = 10  # 0.5 x the 22 packages of 2026-12-15, rounded up

ROOT_FILES_OK = frozenset({"__init__.py", "__main__.py"})
EXEMPT_TEST_DIRS = frozenset({"scripts", "cli", "mcp", "__pycache__"})
SHIM = re.compile(r"^\s*sys\.modules\[__name__\]\s*=", re.MULTILINE)

BASELINE_ROOT = frozenset({
    "_pdfium_probe.py", "bookmarks.py", "canvas_picture.py", "catalogue_sheet.py", "errors.py", "export_service.py",
    "feast_days.py", "histdate.py", "image_op_job.py", "kept_export.py", "page_export.py", "sharing_host_file.py",
    "spatial_arrange.py", "split_carry.py", "startup_warnings.py", "sync_folder.py", "tool_context.py",
    "verification_targets.py",
})
BASELINE_SHIMS = frozenset({
    "workflows/policy_hook.py", "workflows/jail.py", "workflows/check_tool.py", "workflows/start_tool.py",
    "workflows/land_tool.py", "workflows/brief_tool.py",
})
BASELINE_TEST_DIRS = frozenset({
    "activity", "check", "export", "harness", "jobs", "kg", "packaging", "seams", "transport",
})


def packages(repo: Path) -> set[str]:
    return {p.name for p in (repo / PKG).iterdir() if p.is_dir() and (p / "__init__.py").exists()}


def findings(repo: Path) -> dict[str, set[str]]:
    pkgs = packages(repo)
    require_scan_floor(len(pkgs), FLOOR, "engine packages")
    root = {p.name for p in (repo / PKG).glob("*.py") if p.name not in ROOT_FILES_OK}
    shims = {
        str(p.relative_to(repo / PKG)) for p in (repo / PKG).rglob("*.py")
        if SHIM.search(p.read_text(encoding="utf-8", errors="replace"))
    }
    tests = {
        d.name for d in (repo / UNIT).iterdir()
        if d.is_dir() and d.name not in pkgs and d.name not in EXEMPT_TEST_DIRS
    }
    return {"package-root": root, "shim": shims, "test-mirror": tests}


BASELINES = {"package-root": BASELINE_ROOT, "shim": BASELINE_SHIMS, "test-mirror": BASELINE_TEST_DIRS}
HINT = {
    "package-root": "move it into the package that owns it: the package root holds only __init__ and __main__",
    "shim": "import the real module where it is used: a module that aliases itself into sys.modules is a shim",
    "test-mirror": "rename the folder to the package it tests, or move its files there",
}


def judge(found: dict[str, set[str]], baselines: dict[str, frozenset[str]] = BASELINES) -> list[str]:
    out: list[str] = []
    for rule, names in found.items():
        for n in sorted(names - baselines[rule]):
            out.append(f"{rule}: {n}: {HINT[rule]}")
        for n in sorted(baselines[rule] - names):
            out.append(f"{rule}: {n}: stale baseline entry, remove it (the set only shrinks)")
    return out


def _self_test() -> int:
    with tempfile.TemporaryDirectory() as d:
        repo = Path(d)
        (repo / PKG).mkdir(parents=True)
        (repo / UNIT).mkdir(parents=True)
        for i in range(FLOOR):
            (repo / PKG / f"p{i}").mkdir()
            (repo / PKG / f"p{i}" / "__init__.py").write_text("")
        (repo / PKG / "__init__.py").write_text("")
        (repo / PKG / "loose.py").write_text("")
        (repo / PKG / "p0" / "alias.py").write_text("import sys\nsys.modules[__name__] = object()\n")
        (repo / UNIT / "p1").mkdir()
        (repo / UNIT / "orphan").mkdir()
        (repo / UNIT / "scripts").mkdir()
        got = judge(findings(repo), {k: frozenset() for k in BASELINES})
        assert [g.split(":")[0] + ":" + g.split(":")[1] for g in got] == [
            "package-root: loose.py", "shim: p0/alias.py", "test-mirror: orphan",
        ], got
        # a baseline entry that no longer offends is stale
        stale = judge(findings(repo), {**{k: frozenset() for k in BASELINES}, "package-root": frozenset({"loose.py", "gone.py"})})
        assert any("gone.py: stale" in s for s in stale), stale
    try:
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / PKG).mkdir(parents=True)
            (Path(d) / UNIT).mkdir(parents=True)
            findings(Path(d))
    except SystemExit as e:
        assert e.code == 2
    else:
        raise AssertionError("an empty tree must be BLIND")
    print("self-test OK")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return _self_test()
    found = findings(ROOT)
    if "--list" in argv:
        for rule, names in found.items():
            for n in sorted(names):
                print(f"{rule}: {n}")
        return 0
    bad = judge(found)
    for line in bad:
        print(line)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
