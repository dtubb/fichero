#!/usr/bin/env python3
"""Core boundary — the Swift core package imports no UI framework, holds no second copy of a test, and a move only moves.

spec: code-organization — `code-org.core.no-ui-imports`, `code-org.core.tests-run-hostless` (rule 4),
`code-org.core.move-is-only-a-move`.

Over `fichero/fichero-core/Sources` and `fichero/fichero-core/Tests`:
  1. pins       the pins of the core, client and workspace `Package.resolved` files that differ: no more than PIN_BASELINE (it never rises).
  2. settings   the package's language mode, default isolation or upcoming features differ from the `Fichero` target (sources)
                or the `FicheroTests` target (tests), read from `Package.swift` and `project.pbxproj`.
  5. reexport   the app target holds other than exactly one `@_exported import FicheroCore`.
  3. import     a file imports a module outside ALLOWED_IMPORTS (a UI framework is never on the list).
  4. duplicate  a test file name exists in `fichero/fichero-core/Tests` and in `fichero/Tests/Unit` (a moved test leaves the hosted tree).
  7. condition  a file under `Sources/` has a compile condition the package does not define (`#if FICHERO_APP_STORE`).
  6. changed    (`--since <base>`) a file renamed into `Sources/` differs from its old body by more than its access words and import lines.
Rules 2 to 7 have a baseline of zero; rule 1 holds PIN_BASELINE, which only falls (Step 0.1 brings the pins to one set).

Usage:
    python3 scripts/check_swift_core_boundary.py
    python3 scripts/check_swift_core_boundary.py --since <base>   also rule 6, against the base commit
    python3 scripts/check_swift_core_boundary.py --self-test
Exit 1 is a finding; exit 2 is BLIND (fewer than FLOOR Swift files scanned).
"""
from __future__ import annotations

import json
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
APP_SOURCES = ROOT / "fichero" / "fichero"
PBXPROJ = ROOT / "fichero" / "fichero.xcodeproj" / "project.pbxproj"
PIN_FILES = (
    CORE / "Package.resolved",
    ROOT / "fichero" / "fichero-api-client" / "Package.resolved",
    ROOT / "fichero" / "fichero.xcodeproj" / "project.xcworkspace" / "xcshareddata" / "swiftpm" / "Package.resolved",
)
PIN_BASELINE = 21  # pins of the core and client packages whose version differs across the three files; never rises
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


def pin_differences(files: tuple[Path, ...]) -> list[str]:
    """Rule 1: each pin of the first two files (the packages) whose version or revision is not the same in all files."""
    sets = []
    for f in files:
        pins = json.loads(f.read_text(encoding="utf-8"))["pins"]
        sets.append({p["identity"]: p["state"].get("version") or p["state"].get("revision") for p in pins})
    ids = sorted(set(sets[0]) | set(sets[1]))
    return [f"{i}: " + " / ".join(str(s.get(i)) for s in sets) for i in ids if len({s.get(i) for s in sets}) > 1]


def _config_settings(pbx: str, target: str) -> list[dict[str, str]]:
    """The build settings of each configuration of the native target `target`."""
    head = re.search(r'Build configuration list for PBXNativeTarget "%s" \*/ = \{.*?buildConfigurations = \((.*?)\);' % re.escape(target), pbx, re.DOTALL)
    if not head:
        raise SystemExit(f"BLIND: no configuration list for target {target} in project.pbxproj")
    out = []
    for cid in re.findall(r"^\s*(\w+) /\*", head.group(1), re.MULTILINE):
        block = re.search(r"^\t\t%s /\*.*?buildSettings = \{(.*?)^\t\t\t\};" % cid, pbx, re.DOTALL | re.MULTILINE)
        if not block:
            raise SystemExit(f"BLIND: no build settings for configuration {cid} of {target}")
        out.append({k: v.strip('"') for k, v in re.findall(r"^\s*([A-Z_0-9]+) = (.*?);$", block.group(1), re.MULTILINE)})
    return out


def _target_shape(settings: dict[str, str]) -> tuple:
    version = settings.get("SWIFT_VERSION", "").split(".")[0]
    features = sorted(k.removeprefix("SWIFT_UPCOMING_FEATURE_") for k, v in settings.items() if k.startswith("SWIFT_UPCOMING_FEATURE_") and v == "YES")
    return (version, settings.get("SWIFT_DEFAULT_ACTOR_ISOLATION"), tuple(features))


def _package_shape(package_swift: str, target_kind: str) -> tuple:
    body = re.search(r"\.%s\(.*?swiftSettings: \[(.*?)\]" % target_kind, package_swift, re.DOTALL)
    settings = body.group(1) if body else ""
    mode = re.search(r"\.swiftLanguageMode\(\.v(\d+)", settings)
    iso = re.search(r"\.defaultIsolation\((\w+)\.self", settings)
    feats = [re.sub(r"(?<!^)(?=[A-Z])", "_", f).upper() for f in re.findall(r'\.enableUpcomingFeature\("(\w+)"', settings)]
    return (mode.group(1) if mode else "", iso.group(1) if iso else None, tuple(sorted(feats)))


def settings_problems(package_swift: str, pbx: str) -> list[str]:
    """Rule 2: the package compiles sources as `Fichero` and tests as `FicheroTests` do."""
    bad: list[str] = []
    for kind, target in (("target", "Fichero"), ("testTarget", "FicheroTests")):
        want = _package_shape(package_swift, kind)
        for cfg in _config_settings(pbx, target):
            have = _target_shape(cfg)
            if have != want:
                bad.append(f"Package.swift .{kind} has (mode, isolation, features) {want}; target {target} has {have}")
                break
    return bad


def reexport_problems(app: Path) -> list[str]:
    """Rule 5: exactly one `@_exported import FicheroCore` in the app target."""
    hits = [p.relative_to(app).as_posix() for p in sorted(scan_rglob(app, "*.swift"))
            if re.search(r"^[ \t]*@_exported[ \t]+import[ \t]+FicheroCore\b", p.read_text(encoding="utf-8", errors="replace"), re.MULTILINE)]
    if len(hits) == 1:
        return []
    return [f"{len(hits)} files hold `@_exported import FicheroCore` ({', '.join(hits) or 'none'}); exactly one is required"]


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


def _pins(**pins: str) -> str:
    return json.dumps({"pins": [{"identity": k, "state": {"version": v}} for k, v in pins.items()]})


_PBX = """\t\tL1 /* Build configuration list for PBXNativeTarget "Fichero" */ = {
\t\t\tbuildConfigurations = (
\t\t\t\tA1 /* Debug */,
\t\t\t);
\t\t};
\t\tL2 /* Build configuration list for PBXNativeTarget "FicheroTests" */ = {
\t\t\tbuildConfigurations = (
\t\t\t\tB1 /* Debug */,
\t\t\t);
\t\t};
\t\tA1 /* Debug */ = {
\t\t\tbuildSettings = {
\t\t\t\tSWIFT_VERSION = 6.0;
\t\t\t};
\t\t};
\t\tB1 /* Debug */ = {
\t\t\tbuildSettings = {
\t\t\t\tSWIFT_DEFAULT_ACTOR_ISOLATION = MainActor;
\t\t\t\tSWIFT_VERSION = 5.0;
\t\t\t};
\t\t};
"""
_PKG = """.target(name: "FicheroCore", swiftSettings: [.swiftLanguageMode(.v6)]),
.testTarget(name: "FicheroCoreTests", swiftSettings: [.swiftLanguageMode(.v5), .defaultIsolation(MainActor.self)])"""


def _self_test_pins_settings_reexport() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        files = tuple(d / n for n in ("a.json", "b.json", "c.json"))
        for f, text in zip(files, (_pins(x="1", y="1"), _pins(x="1", y="1"), _pins(x="1", y="1", app="9"))):
            f.write_text(text)
        assert pin_differences(files) == [], pin_differences(files)
        files[2].write_text(_pins(x="2", y="1"))  # broken: the workspace resolves another x
        assert pin_differences(files) == ["x: 1 / 1 / 2"], pin_differences(files)
        assert settings_problems(_PKG, _PBX) == []
        # broken: language mode, then isolation, then an upcoming feature
        assert settings_problems(_PKG.replace(".v6", ".v5"), _PBX), "language mode"
        assert settings_problems(_PKG.replace("MainActor.self", "Other.self"), _PBX), "default isolation"
        assert settings_problems(_PKG.replace(".v6)", '.v6), .enableUpcomingFeature("MemberImportVisibility")'), _PBX), "upcoming feature"
        assert settings_problems(_PKG, _PBX.replace("SWIFT_VERSION = 6.0;", "SWIFT_VERSION = 6.0;\n\t\t\t\tSWIFT_UPCOMING_FEATURE_MEMBER_IMPORT_VISIBILITY = YES;")), "target feature"
        app = d / "app"
        _write(app / "App/CoreModule.swift", "@_exported import FicheroCore\n")
        assert reexport_problems(app) == []
        _write(app / "Views/Second.swift", "@_exported import FicheroCore\n")  # broken: two
        assert len(reexport_problems(app)) == 1 and "2 files" in reexport_problems(app)[0]
        (app / "Views/Second.swift").unlink()
        (app / "App/CoreModule.swift").unlink()  # broken: none
        assert "0 files" in reexport_problems(app)[0]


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
    _self_test_pins_settings_reexport()
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    found, scanned = scan(CORE, HOSTED_TESTS)
    require_scan_floor(scanned, FLOOR, "Swift files of the core package")
    diffs = pin_differences(PIN_FILES)
    found["pins"] = [f"{len(diffs)} pins differ across the three Package.resolved files, baseline {PIN_BASELINE}: " + "; ".join(diffs)] if len(diffs) > PIN_BASELINE else []
    found["settings"] = settings_problems((CORE / "Package.swift").read_text(encoding="utf-8"), PBXPROJ.read_text(encoding="utf-8"))
    found["reexport"] = reexport_problems(APP_SOURCES)
    if "--since" in argv:
        found["changed"] = changed_moves(ROOT, argv[argv.index("--since") + 1])
    for rule, items in found.items():
        for item in items:
            print(f"FAIL {rule}: {item}")
    print(f"core boundary: {sum(map(len, found.values()))} findings over {scanned} Swift files")
    return 1 if any(found.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
