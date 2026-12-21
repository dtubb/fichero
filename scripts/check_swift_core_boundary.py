#!/usr/bin/env python3
"""Core boundary — the Swift core package imports no UI framework, holds no second copy of a test, and a move only moves.

spec: code-organization — `code-org.core.no-ui-imports`, `code-org.core.tests-run-hostless` (rule 4),
`code-org.core.move-is-only-a-move`.

Over `fichero/fichero-core/Sources` and `fichero/fichero-core/Tests`:
  3. import     a file imports a module outside ALLOWED_IMPORTS (a UI framework is never on the list).
  4. duplicate  a test file name exists in `fichero/fichero-core/Tests` and in `fichero/Tests/Unit` (a moved test leaves the hosted tree).
  7. condition  a file under `Sources/` has a compile condition the package does not define (`#if FICHERO_APP_STORE`).
  6. changed    (`--since <base>`) a file renamed into `Sources/` differs from its old body by more than its access words and import lines.
All four rules have a baseline of zero: the package starts empty, so a finding is a finding.

Usage:
    python3 scripts/check_swift_core_boundary.py
    python3 scripts/check_swift_core_boundary.py --since <base>   also rule 6, against the base commit
    python3 scripts/check_swift_core_boundary.py --self-test
Exit 1 is a finding; exit 2 is BLIND (fewer than FLOOR Swift files scanned).
"""
from __future__ import annotations

import re
import subprocess
import sys
import tempfile
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob
from check_swift_one_type_per_file import strip_comments_and_strings

ROOT = Path(__file__).resolve().parent.parent
CORE = ROOT / "fichero" / "fichero-core"
HOSTED_TESTS = ROOT / "fichero" / "Tests" / "Unit"
FLOOR = 2  # FicheroCore.swift and PackageShapeTests.swift, the package on the day the guard was written
# The closed list of code-org.core.no-ui-imports plus the package's own name and its two test frameworks.
# A new entry is added in its own commit with its reason.
ALLOWED_IMPORTS = frozenset(
    "Foundation Observation OSLog os CoreGraphics Combine CryptoKit Security Network UniformTypeIdentifiers "
    "SystemConfiguration Darwin simd FicheroAPIClient OpenAPIRuntime HTTPTypes FicheroCore Testing XCTest".split()
)
# Conditions the package's own build defines or the compiler knows; anything else is an app flag.
_KNOWN_CONDITION = re.compile(r"^(?:!\s*)?(?:DEBUG|os\(|canImport\(|targetEnvironment\(|arch\(|swift\(|compiler\(|true|false)")
_IMPORT = re.compile(r"^[ \t]*(?:@\w+[ \t]+)*import[ \t]+(?:(?:struct|class|enum|protocol|func|var|let|typealias)[ \t]+)?([A-Za-z_]\w*)", re.MULTILINE)
_IMPORT_LINE = re.compile(r"^[ \t]*(?:@\w+[ \t]+)*import[ \t].*\n?", re.MULTILINE)
_ACCESS = re.compile(r"\b(?:public|open|package)\b[ \t]*")
_IF = re.compile(r"^[ \t]*#(?:if|elseif)[ \t]+(.+)$", re.MULTILINE)


def moved_body(src: str) -> str:
    """The text a move may not change: the source with import lines and access words removed, blank lines dropped."""
    text = _ACCESS.sub("", _IMPORT_LINE.sub("", src))
    return "\n".join(line.rstrip() for line in text.splitlines() if line.strip())


def scan(core: Path, hosted: Path) -> tuple[dict[str, list[str]], int]:
    """({rule: findings}, Swift files scanned in the package); core is `fichero/fichero-core`."""
    found: dict[str, list[str]] = {"import": [], "duplicate": [], "condition": []}
    scanned = 0
    core_tests: set[str] = set()
    for path in sorted(scan_rglob(core, "*.swift")):
        rel = path.relative_to(core).as_posix()
        if rel.startswith((".build/", "Package.swift")):
            continue
        scanned += 1
        code = strip_comments_and_strings(path.read_text(encoding="utf-8", errors="replace"))
        for name in sorted({m.group(1) for m in _IMPORT.finditer(code)} - ALLOWED_IMPORTS):
            found["import"].append(f"{rel}: imports {name}")
        if rel.startswith("Sources/"):
            for cond in _IF.findall(code):
                if not _KNOWN_CONDITION.match(cond.strip()):
                    found["condition"].append(f"{rel}: #if {cond.strip()}")
        elif rel.startswith("Tests/"):
            core_tests.add(path.name)
    if hosted.is_dir():
        for path in sorted(scan_rglob(hosted, "*.swift")):
            if path.name in core_tests:
                found["duplicate"].append(f"{path.relative_to(hosted).as_posix()}: also under fichero-core/Tests")
    return found, scanned


def changed_moves(root: Path, base: str) -> list[str]:
    """Files renamed into `fichero/fichero-core/Sources` since base whose body is not the old body."""
    out = subprocess.run(
        ["git", "diff", "-M", "--name-status", base, "HEAD"],
        cwd=root, capture_output=True, text=True, check=True,
    ).stdout
    bad: list[str] = []
    for line in out.splitlines():
        parts = line.split("\t")
        if not parts[0].startswith("R") or len(parts) != 3 or not parts[2].startswith("fichero/fichero-core/Sources/"):
            continue
        old = subprocess.run(["git", "show", f"{base}:{parts[1]}"], cwd=root, capture_output=True, text=True, check=True).stdout
        new = (root / parts[2]).read_text(encoding="utf-8", errors="replace")
        if moved_body(old) != moved_body(new):
            bad.append(f"{parts[2]}: body differs from {parts[1]} by more than access words and imports")
    return bad


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        core, hosted = Path(tmp) / "core", Path(tmp) / "hosted"
        _write(core / "Sources/FicheroCore/Ok.swift", "import Foundation\nimport Observation\nstruct Ok {}\n")
        _write(core / "Sources/FicheroCore/Ui.swift", "import SwiftUI\nstruct Ui {}\n")
        _write(core / "Sources/FicheroCore/Odd.swift", "import Sparkle // not a real use\n#if FICHERO_APP_STORE\nstruct Odd {}\n#endif\n#if os(macOS)\n#endif\n")
        _write(core / "Tests/FicheroCoreTests/DupTests.swift", "@testable import FicheroCore\nimport Testing\n")
        _write(hosted / "Models/DupTests.swift", "import XCTest\n")
        _write(hosted / "Models/OnlyHosted.swift", "import XCTest\n")
        found, scanned = scan(core, hosted)
        assert scanned == 4, scanned
        assert found["import"] == ["Sources/FicheroCore/Odd.swift: imports Sparkle", "Sources/FicheroCore/Ui.swift: imports SwiftUI"], found
        assert found["condition"] == ["Sources/FicheroCore/Odd.swift: #if FICHERO_APP_STORE"], found
        assert found["duplicate"] == ["Models/DupTests.swift: also under fichero-core/Tests"], found
    old = "import SwiftUI\n\nstruct A {\n    func f() -> Int { 1 }\n}\n"
    assert moved_body(old) == moved_body("import Foundation\n\npublic struct A {\n    public func f() -> Int { 1 }\n}\n")
    assert moved_body(old) != moved_body("import Foundation\npublic struct A {\n    public func f() -> Int { 2 }\n}\n")
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)

        def git(*args: str) -> None:
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=repo, check=True, capture_output=True)

        git("init", "-q")
        body = "struct M {\n" + "".join(f"    func f{i}() -> Int {{ {i} }}\n" for i in range(12)) + "    func h() -> Int { 3 }\n}\n"
        _write(repo / "fichero/fichero/Models/M.swift", "import Foundation\n" + body)
        _write(repo / "fichero/fichero/Models/N.swift", "import Foundation\n" + body.replace("struct M", "struct N"))
        git("add", "-A")
        git("commit", "-qm", "base")
        base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
        (repo / "fichero/fichero-core/Sources/FicheroCore").mkdir(parents=True)
        (repo / "fichero/fichero/Models/M.swift").rename(repo / "fichero/fichero-core/Sources/FicheroCore/M.swift")
        (repo / "fichero/fichero/Models/N.swift").rename(repo / "fichero/fichero-core/Sources/FicheroCore/N.swift")
        _write(repo / "fichero/fichero-core/Sources/FicheroCore/M.swift", "import Foundation\npublic " + body.replace("    func", "    public func"))
        _write(repo / "fichero/fichero-core/Sources/FicheroCore/N.swift", "import Foundation\n" + body.replace("struct M", "struct N").replace("{ 3 }", "{ 4 }"))
        git("add", "-A")
        git("commit", "-qm", "move")
        assert changed_moves(repo, base) == [
            "fichero/fichero-core/Sources/FicheroCore/N.swift: body differs from fichero/fichero/Models/N.swift by more than access words and imports"
        ], changed_moves(repo, base)
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    found, scanned = scan(CORE, HOSTED_TESTS)
    require_scan_floor(scanned, FLOOR, "Swift files of the core package")
    if "--since" in argv:
        found["changed"] = changed_moves(ROOT, argv[argv.index("--since") + 1])
    for rule, items in found.items():
        for item in items:
            print(f"FAIL {rule}: {item}")
    print(f"core boundary: {sum(map(len, found.values()))} findings over {scanned} Swift files")
    return 1 if any(found.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
