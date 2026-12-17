#!/usr/bin/env python3
"""Layer direction — the models and services name no view and import no UI framework.

spec: code-organization — `code-org.core.no-upward-names`, `code-org.core.models-services-import-no-ui`.

Over `fichero/fichero/Models` and `fichero/fichero/Services`:
  1. upward-name   a file names a type declared (top level) only under `Views/` or `App/`.
  2. ui-import     a file imports a UI framework (UI_FRAMEWORKS).
Each rule holds a count of files in a committed baseline (`BASELINE_UPWARD`, `BASELINE_UI`) that may only fall.

Usage:
    python3 scripts/check_swift_layer_direction.py
    python3 scripts/check_swift_layer_direction.py --list        each upward type with the files that name it, most-named first, then each UI importer
    python3 scripts/check_swift_layer_direction.py --generate    print both baselines for today's tree
    python3 scripts/check_swift_layer_direction.py --self-test
Exit 1 is a count above its baseline; exit 2 is BLIND (fewer than FLOOR Swift files scanned).
"""
from __future__ import annotations

import re
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob
from check_swift_one_type_per_file import analyze, strip_comments_and_strings

ROOT = Path(__file__).resolve().parent.parent
LOW = ("Models", "Services")
HIGH = ("Views", "App")
FLOOR = 300  # 0.5 x the Models and Services files on the day the guard was written
UI_FRAMEWORKS = frozenset(
    "SwiftUI AppKit UIKit WebKit PDFKit MapKit QuickLook QuickLookUI Charts AVKit SceneKit RealityKit Sparkle AppIntents".split()
)
BASELINE_UPWARD = 81  # files, measured by --generate on the day the guard was written
BASELINE_UI = 53

_IMPORT = re.compile(r"^[ \t]*(?:@\w+[ \t]+)*import[ \t]+(?:(?:struct|class|enum|protocol|func|var|let|typealias)[ \t]+)?([A-Za-z_]\w*)", re.MULTILINE)
_IDENT = re.compile(r"[A-Za-z_]\w*")


def _top(rel: str) -> str:
    return rel.split("/", 1)[0]


def scan(root: Path) -> tuple[dict[str, set[str]], list[str], int]:
    """({upward type: files naming it}, files importing a UI framework, low-layer files scanned); root is `fichero/fichero`."""
    declared: dict[str, set[str]] = defaultdict(set)
    sources: dict[str, str] = {}
    for path in sorted(scan_rglob(root, "*.swift")):
        rel = path.relative_to(root).as_posix()
        if "fichero-api-client" in rel or rel.endswith(("Generated.swift", ".generated.swift")):
            continue
        src = path.read_text(encoding="utf-8", errors="replace")
        sources[rel] = src
        facts = analyze(src)
        for t in facts.types:
            declared[t.name].add(_top(rel))
        for name in facts.aliases:
            declared[name].add(_top(rel))
    upward_names = {n for n, tops in declared.items() if tops <= set(HIGH)}
    upward: dict[str, set[str]] = defaultdict(set)
    ui: list[str] = []
    scanned = 0
    for rel, src in sources.items():
        if _top(rel) not in LOW:
            continue
        scanned += 1
        code = strip_comments_and_strings(src)
        if any(m.group(1) in UI_FRAMEWORKS for m in _IMPORT.finditer(code)):
            ui.append(rel)
        for name in set(_IDENT.findall(code)) & upward_names:
            upward[name].add(rel)
    return upward, sorted(ui), scanned


def upward_files(upward: dict[str, set[str]]) -> set[str]:
    return {f for files in upward.values() for f in files}


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _write(root / "Views/Feature/ActivityDetails.swift", "struct ActivityDetails {}\n")
        _write(root / "Models/Shared.swift", "struct Shared {}\n")
        _write(root / "Views/Feature/Shared.swift", "struct Shared {}\n")  # also under Models: not upward
        _write(root / "Models/Bad.swift", "import Foundation\nstruct Bad { let d: ActivityDetails; let s: Shared }\n")
        _write(root / "Services/Ui.swift", "import SwiftUI\nstruct Ui {}\n")
        _write(root / "Services/Clean.swift", "import Foundation\n// ActivityDetails in a comment\nstruct Clean { let s = \"ActivityDetails\" }\n")
        upward, ui, scanned = scan(root)
        assert scanned == 4, scanned
        assert dict(upward) == {"ActivityDetails": {"Models/Bad.swift"}}, upward
        assert ui == ["Services/Ui.swift"], ui
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    upward, ui, scanned = scan(ROOT / "fichero" / "fichero")
    n_up, n_ui = len(upward_files(upward)), len(ui)
    if "--generate" in argv:
        print(f"BASELINE_UPWARD = {n_up}\nBASELINE_UI = {n_ui}")
        return 0
    if "--list" in argv:
        for name, files in sorted(upward.items(), key=lambda kv: (-len(kv[1]), kv[0])):
            print(f"upward-name {name}: {len(files)} files: {', '.join(sorted(files))}")
        for rel in ui:
            print(f"ui-import {rel}")
        return 0
    require_scan_floor(scanned, FLOOR, "Models and Services Swift files")
    print(f"upward-name files {n_up} (baseline {BASELINE_UPWARD}); ui-import files {n_ui} (baseline {BASELINE_UI})")
    bad = False
    if n_up > BASELINE_UPWARD:
        print("FAIL upward-name: a Models or Services file names a type declared under Views or App; move the declaration down")
        bad = True
    if n_ui > BASELINE_UI:
        print("FAIL ui-import: a Models or Services file imports a UI framework; move the UI part to an extension file under Views")
        bad = True
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
