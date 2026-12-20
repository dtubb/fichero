#!/usr/bin/env python3
"""Core boundary — the Swift core package imports no UI framework, holds no second copy of a test, and a move only moves.

spec: code-organization — `code-org.core.no-ui-imports`, `code-org.core.tests-run-hostless` (rule 4),
`code-org.core.move-is-only-a-move`.

Over `fichero/fichero-core/Sources` and `fichero/fichero-core/Tests`:
  3. import     a file imports a module outside ALLOWED_IMPORTS (a UI framework is never on the list).
  4. duplicate  a test file name exists in `fichero/fichero-core/Tests` and in `fichero/Tests/Unit` (a moved test leaves the hosted tree).
  7. condition  a file under `Sources/` has a compile condition the package does not define (`#if FICHERO_APP_STORE`).
  1. pins       the pins the three `Package.resolved` files share differ in version; held at PIN_BASELINE (21) and never rising
                (Step 0.1 brings it to zero). names: a file name under `Sources/` is also under `fichero/fichero` (a file is in one tree).
  2. settings   the package's language mode, default isolation and upcoming features differ from the `Fichero` target's (sources)
                or the `FicheroTests` target's (tests) in `project.pbxproj`.
  5. exported   `@_exported import FicheroCore` is not exactly once in the app target, in `App/CoreModule.swift`.
  6. changed    (`--since <base>`) a file renamed into `Sources/` differs from its old body by more than its access words and import lines.
Every rule but the pin count has a baseline of zero: the package starts empty, so a finding is a finding.

Usage:
    python3 scripts/check_swift_core_boundary.py
    python3 scripts/check_swift_core_boundary.py --since <base>   also rule 6, against the base commit
    python3 scripts/check_swift_core_boundary.py --self-test
Exit 1 is a finding; exit 2 is BLIND (fewer than FLOOR Swift files scanned).
"""
from __future__ import annotations

import json
import re
import shutil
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
APP = ROOT / "fichero" / "fichero"
PBXPROJ = ROOT / "fichero" / "fichero.xcodeproj" / "project.pbxproj"
PIN_FILES = (
    "fichero/fichero-api-client/Package.resolved",
    "fichero/fichero-core/Package.resolved",
    "fichero/fichero.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved",
)
PIN_BASELINE = 21  # identities pinned at different versions on 2026-12-20; falls to 0 with Step 0.1, never rises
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


def _pins(path: Path) -> dict[str, str]:
    data = json.loads(path.read_text(encoding="utf-8"))
    return {p["identity"]: p["state"].get("version") or p["state"].get("revision", "") for p in data["pins"]}


def pin_findings(root: Path) -> list[str]:
    """Rule 1, pins: an identity pinned in two of the three files at two versions (one finding per identity)."""
    pins = [_pins(root / f) for f in PIN_FILES]
    out = []
    for ident in sorted(set().union(*pins)):
        seen = [(f, p[ident]) for f, p in zip(PIN_FILES, pins) if ident in p]
        if len({v for _, v in seen}) > 1:
            out.append(f"{ident}: pinned at " + " and ".join(sorted({v for _, v in seen})))
    return out


def name_findings(core: Path, app: Path) -> list[str]:
    """Rule 1, names: a Swift file name under the package's `Sources/` that is also under the app target."""
    app_names = {p.name for p in scan_rglob(app, "*.swift")} if app.is_dir() else set()
    return [
        f"{p.relative_to(core).as_posix()}: also under fichero/fichero"
        for p in sorted(scan_rglob(core / "Sources", "*.swift")) if p.name in app_names
    ]


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def _pbx_settings(pbx: str, bundle_id: str) -> list[tuple[str, str, frozenset[str]]]:
    """(language mode, default isolation, upcoming features) of each build configuration of the target with this bundle id."""
    out = []
    for body in re.findall(r"buildSettings = \{(.*?)\n\t+\};", pbx, re.DOTALL):
        if not re.search(rf"PRODUCT_BUNDLE_IDENTIFIER = {re.escape(bundle_id)};", body):
            continue
        mode = re.search(r"SWIFT_VERSION = (\d+)", body)
        iso = re.search(r"SWIFT_DEFAULT_ACTOR_ISOLATION = (\w+)", body)
        feats = {_norm(m) for m in re.findall(r"SWIFT_UPCOMING_FEATURE_(\w+) = YES", body)}
        if "SWIFT_APPROACHABLE_CONCURRENCY = YES" in body:
            feats.add("approachableconcurrency")
        out.append((mode.group(1) if mode else "", iso.group(1) if iso else "none", frozenset(feats)))
    return out


def _package_settings(manifest: str, target_kind: str) -> tuple[str, str, frozenset[str]] | None:
    m = re.search(rf"\.{target_kind}\(\s*name:.*?swiftSettings: \[(.*?)\]\s*\)", manifest, re.DOTALL)
    if not m:
        return None
    body = m.group(1)
    mode = re.search(r"swiftLanguageMode\(\.v(\d+)", body)
    iso = re.search(r"defaultIsolation\((\w+)", body)
    feats = frozenset(_norm(f) for f in re.findall(r'enable(?:Upcoming|Experimental)Feature\("(\w+)"', body))
    return (mode.group(1) if mode else "", iso.group(1) if iso else "none", feats)


def settings_findings(manifest: Path, pbxproj: Path) -> list[str]:
    """Rule 2: the package's compile settings against the target's, sources and tests each."""
    man, pbx = manifest.read_text(encoding="utf-8"), pbxproj.read_text(encoding="utf-8")
    out = []
    for label, kind, bundle in (("sources", "target", "app.fichero.fichero"), ("tests", "testTarget", "app.fichero.fichero.tests")):
        pkg = _package_settings(man, kind)
        configs = _pbx_settings(pbx, bundle)
        if pkg is None or not configs:
            out.append(f"{label}: no {'package target' if pkg is None else 'project target ' + bundle} found to compare")
            continue
        for config in sorted(set(configs), key=str):
            if config != pkg:
                out.append(f"{label}: package (mode, isolation, features) = {pkg[0]}, {pkg[1]}, {sorted(pkg[2])}; target = {config[0]}, {config[1]}, {sorted(config[2])}")
    return out


def exported_findings(app: Path) -> list[str]:
    """Rule 5: `@_exported import FicheroCore` exactly once in the app target, in `App/CoreModule.swift`."""
    hits = [
        p.relative_to(app).as_posix() for p in sorted(scan_rglob(app, "*.swift"))
        if re.search(r"^[ \t]*@_exported[ \t]+import[ \t]+FicheroCore\b", strip_comments_and_strings(p.read_text(encoding="utf-8", errors="replace")), re.MULTILINE)
    ]
    if hits == ["App/CoreModule.swift"]:
        return []
    return [f"expected exactly App/CoreModule.swift to re-export FicheroCore, found {hits or 'no file'}"]


def wiring(root: Path) -> dict[str, list[str]]:
    core = root / "fichero" / "fichero-core"
    pins = pin_findings(root)
    return {
        "pins": pins if len(pins) > PIN_BASELINE else [],
        "names": name_findings(core, root / "fichero" / "fichero"),
        "settings": settings_findings(core / "Package.swift", root / "fichero" / "fichero.xcodeproj" / "project.pbxproj"),
        "exported": exported_findings(root / "fichero" / "fichero"),
    }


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


def _wiring_fixture(
    root: Path, pin_b: str = "1.0.0", extra_app_file: str = "", mode: str = "6.0", feature: str = "", exported: int = 1,
) -> None:
    """A tree on which every wiring rule is green; each argument breaks one rule."""
    shutil.rmtree(root / "fichero", ignore_errors=True)
    for f, version in zip(PIN_FILES, ("1.0.0", pin_b, "1.0.0")):
        _write(root / f, json.dumps({"pins": [{"identity": "x", "state": {"version": version}}]}))
    _write(root / "fichero/fichero-core/Package.swift", (
        '.target(name: "FicheroCore", swiftSettings: [.swiftLanguageMode(.v6)]),\n'
        '.testTarget(name: "FicheroCoreTests", swiftSettings: [.swiftLanguageMode(.v5), .defaultIsolation(MainActor.self)])\n'
    ))
    _write(root / "fichero/fichero-core/Sources/FicheroCore/Dup.swift", "import Foundation\n")
    if extra_app_file:
        _write(root / "fichero/fichero" / extra_app_file, "import Foundation\n")
    cfg = "buildSettings = {{\n\t\tPRODUCT_BUNDLE_IDENTIFIER = {};\n\t\tSWIFT_VERSION = {};\n{}\t}};\n"
    _write(root / "fichero/fichero.xcodeproj/project.pbxproj", (
        cfg.format("app.fichero.fichero", mode, f"\t\t{feature}\n" if feature else "")
        + cfg.format("app.fichero.fichero.tests", "5.0", "\t\tSWIFT_DEFAULT_ACTOR_ISOLATION = MainActor;\n")
    ))
    (root / "fichero/fichero/App").mkdir(parents=True, exist_ok=True)
    for i in range(exported):
        _write(root / "fichero/fichero/App" / ("CoreModule.swift" if i == 0 else f"Other{i}.swift"), "@_exported import FicheroCore\n")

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
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        _wiring_fixture(root)
        assert wiring(root) == {"pins": [], "names": [], "settings": [], "exported": []}, wiring(root)
        _wiring_fixture(root, pin_b="1.1.0")
        assert len(pin_findings(root)) == 1 and "x: pinned at 1.0.0 and 1.1.0" == pin_findings(root)[0], pin_findings(root)
        _wiring_fixture(root, extra_app_file="Models/Dup.swift")
        assert wiring(root)["names"] == ["Sources/FicheroCore/Dup.swift: also under fichero/fichero"], wiring(root)
        _wiring_fixture(root, mode="5.0")
        assert len(wiring(root)["settings"]) == 1 and "sources" in wiring(root)["settings"][0], wiring(root)
        _wiring_fixture(root, feature="SWIFT_DEFAULT_ACTOR_ISOLATION = MainActor;")
        assert len(wiring(root)["settings"]) == 1, wiring(root)
        _wiring_fixture(root, feature="SWIFT_UPCOMING_FEATURE_MEMBER_IMPORT_VISIBILITY = YES;")
        assert len(wiring(root)["settings"]) == 1, wiring(root)
        _wiring_fixture(root, exported=0)
        assert len(wiring(root)["exported"]) == 1, wiring(root)
        _wiring_fixture(root, exported=2)
        assert len(wiring(root)["exported"]) == 1, wiring(root)
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    found, scanned = scan(CORE, HOSTED_TESTS)
    require_scan_floor(scanned, FLOOR, "Swift files of the core package")
    found.update(wiring(ROOT))
    if "--since" in argv:
        found["changed"] = changed_moves(ROOT, argv[argv.index("--since") + 1])
    for rule, items in found.items():
        for item in items:
            print(f"FAIL {rule}: {item}")
    print(f"core boundary: {sum(map(len, found.values()))} findings over {scanned} Swift files")
    return 1 if any(found.values()) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
