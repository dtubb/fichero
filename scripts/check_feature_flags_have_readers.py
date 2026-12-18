#!/usr/bin/env python3
"""Feature flags have readers — an accessor of the flag store that nothing outside the store reads is counted.

spec: code-organization — `code-org.dup.flag-has-a-reader-and-an-end`.

Over the Bool accessors of `FeatureManager+Accessors.swift`:
  no-reader    the name appears in no file of `fichero/fichero` outside `FeatureManager*.swift`, and in no test outside `FeatureManager*` test files.
  tests-only   the name appears in a test outside `FeatureManager*` test files and in no app file outside `FeatureManager*.swift`.
Each count has a baseline (BASELINE) that may only fall; a count below it fails too until the baseline is lowered.

Usage:
    python3 scripts/check_feature_flags_have_readers.py
    python3 scripts/check_feature_flags_have_readers.py --list        each flag with its class
    python3 scripts/check_feature_flags_have_readers.py --generate    print BASELINE for today's tree
    python3 scripts/check_feature_flags_have_readers.py --self-test
Exit 1 is a count off its baseline; exit 2 is BLIND (fewer than FLOOR accessors read).
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
FLOOR = 25  # 0.5 x the accessors on the day the guard was written
BASELINE: dict[str, int] = {"no-reader": 24, "tests-only": 0}  # --generate, 2026-12-18
_LINE_COMMENT = re.compile(r"//[^\n]*")
_IDENT = re.compile(r"\w+")
_ACCESSOR = re.compile(r"^[ \t]*(?:static[ \t]+)?var[ \t]+(\w+)[ \t]*:[ \t]*Bool\b", re.MULTILINE)


def _identifiers(root: Path) -> set[str]:
    """Identifiers of every file under root except the flag store (`FeatureManager*`), line comments removed."""
    out: set[str] = set()
    for p in scan_rglob(root, "*.swift"):
        if not p.name.startswith("FeatureManager"):
            out.update(_IDENT.findall(_LINE_COMMENT.sub("", p.read_text(encoding="utf-8", errors="replace"))))
    return out


def scan(app: Path, tests: Path) -> dict[str, list[str]]:
    """{class: flags}; app is `fichero/fichero`, tests is `fichero/Tests/Unit`."""
    accessors_file = app / "Models" / "FeatureManager+Accessors.swift"
    flags = sorted(set(_ACCESSOR.findall(_LINE_COMMENT.sub("", accessors_file.read_text(encoding="utf-8")))))
    app_ids, test_ids = _identifiers(app), _identifiers(tests)
    found: dict[str, list[str]] = {"no-reader": [], "tests-only": [], "read": []}
    for flag in flags:
        if flag in app_ids:
            found["read"].append(flag)
        elif flag in test_ids:
            found["tests-only"].append(flag)
        else:
            found["no-reader"].append(flag)
    return found


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        app, tests = Path(tmp) / "app", Path(tmp) / "tests"
        _write(app / "Models/FeatureManager+Accessors.swift",
               "extension FeatureManager {\n var readFlag: Bool { true }\n var orphanFlag: Bool { true }\n var testedFlag: Bool { true }\n var commentedFlag: Bool { true }\n}\n")
        _write(app / "Views/A.swift", "struct A { let x = fm.readFlag\n // commentedFlag only in a comment\n }\n")
        _write(tests / "FeatureManagerTests.swift", "let _ = fm.orphanFlag\n")
        _write(tests / "Other.swift", "let _ = fm.testedFlag\n")
        found = scan(app, tests)
        assert found["read"] == ["readFlag"], found
        assert found["tests-only"] == ["testedFlag"], found
        assert found["no-reader"] == ["commentedFlag", "orphanFlag"], found
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    found = scan(ROOT / "fichero" / "fichero", ROOT / "fichero" / "Tests" / "Unit")
    require_scan_floor(sum(map(len, found.values())), FLOOR, "feature-flag accessors")
    counts = {k: len(found[k]) for k in BASELINE}
    if "--generate" in argv:
        print("BASELINE = " + repr(counts))
        return 0
    if "--list" in argv:
        for k in ("no-reader", "tests-only"):
            for flag in found[k]:
                print(f"{k} {flag}")
        return 0
    bad = False
    for k, base in BASELINE.items():
        print(f"{k}: {counts[k]} (baseline {base})")
        if counts[k] > base:
            print(f"FAIL {k}: a flag accessor has no reader outside the flag store; read it, or delete it")
            bad = True
        elif counts[k] < base:
            print(f"FAIL {k}: {counts[k]} < baseline {base}; lower BASELINE to {counts[k]}")
            bad = True
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
