"""The App Store build must launch without Sparkle.framework (#7106).

The 'Remove Sparkle (App Store)' phase deletes the framework from the bundle, so a strong
LC_LOAD_DYLIB for it makes dyld abort before main. scripts/check_app_store_binary.py reads the
built binary's load commands and the bundle.
"""

from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
SCRIPT = REPO_ROOT / "scripts" / "check_app_store_binary.py"
XCCONFIG = REPO_ROOT / "fichero" / "Configs" / "Version.xcconfig"
RELEASE_ALL = REPO_ROOT / "scripts" / "release-all.sh"

spec = importlib.util.spec_from_file_location("check_app_store_binary", SCRIPT)
mod = importlib.util.module_from_spec(spec)
sys.modules["check_app_store_binary"] = mod
spec.loader.exec_module(mod)


def _cmd(kind: str, name: str) -> str:
    return (
        "Load command 9\n"
        f"          cmd {kind}\n"
        "      cmdsize 56\n"
        f"         name {name} (offset 24)\n"
        "   time stamp 2 Thu Jan  1 01:00:02 1970\n"
    )


STRONG = _cmd("LC_LOAD_DYLIB", "@rpath/Sparkle.framework/Versions/B/Sparkle")
WEAK = _cmd("LC_LOAD_WEAK_DYLIB", "@rpath/Sparkle.framework/Versions/B/Sparkle")
OTHER = _cmd("LC_LOAD_DYLIB", "/usr/lib/libSystem.B.dylib")


def test_a_strong_sparkle_load_command_is_found() -> None:
    assert mod.strong_sparkle_loads(OTHER + STRONG) == ["@rpath/Sparkle.framework/Versions/B/Sparkle"]


def test_a_weak_sparkle_load_command_is_allowed() -> None:
    assert mod.strong_sparkle_loads(OTHER + WEAK) == []


def test_no_sparkle_load_command_is_allowed() -> None:
    assert mod.strong_sparkle_loads(OTHER) == []


def _bundle(tmp_path: Path, sparkle: bool) -> Path:
    app = tmp_path / "Fichero.app"
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "MacOS" / "Fichero").write_bytes(b"")
    if sparkle:
        (app / "Contents" / "Frameworks" / "Sparkle.framework").mkdir(parents=True)
    return app


def test_sparkle_inside_the_bundle_fails(tmp_path: Path) -> None:
    problems = mod.check(_bundle(tmp_path, sparkle=True), otool=lambda _b: OTHER)
    assert any("Sparkle.framework" in p and "bundle" in p for p in problems)


def test_a_strong_load_command_in_the_binary_fails(tmp_path: Path) -> None:
    problems = mod.check(_bundle(tmp_path, sparkle=False), otool=lambda _b: STRONG)
    assert any("LC_LOAD_DYLIB" in p for p in problems)


def test_a_clean_bundle_passes(tmp_path: Path) -> None:
    assert mod.check(_bundle(tmp_path, sparkle=False), otool=lambda _b: WEAK) == []


def test_a_missing_binary_fails(tmp_path: Path) -> None:
    problems = mod.check(tmp_path / "Nope.app", otool=lambda _b: OTHER)
    assert problems and any("no executable" in p for p in problems)


def test_the_script_exits_nonzero_on_a_missing_app(tmp_path: Path) -> None:
    r = subprocess.run([sys.executable, str(SCRIPT), "--app", str(tmp_path / "Nope.app")], capture_output=True, text=True)
    assert r.returncode != 0


def test_the_guards_rung_runs_it_with_no_arguments_and_it_skips() -> None:
    r = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True)
    assert r.returncode == 0 and "skipped" in r.stdout


def test_the_app_store_configuration_does_not_link_sparkle_strongly() -> None:
    text = XCCONFIG.read_text(encoding="utf-8")
    line = re.search(r"^OTHER_LDFLAGS\[config=App Store\]\[sdk=macosx\*\]\s*=\s*(.*)$", text, re.M)
    assert line, "Version.xcconfig must set OTHER_LDFLAGS[config=App Store][sdk=macosx*] (macOS only: Sparkle is not linked on iOS) (#7106)"
    assert "-weak_framework,Sparkle" in line.group(1)
    assert "-dead_strip_dylibs" in line.group(1)


def test_release_all_runs_the_binary_guard_on_the_archive_before_export() -> None:
    text = RELEASE_ALL.read_text(encoding="utf-8")
    assert "check_app_store_binary.py" in text
    assert text.index("check_app_store_binary.py") < text.index("mac-export \"$MAC_EXPORT_DIR\"")
    assert text.index("check_app_store_binary.py") > text.index('resign_engine_in_archive.sh" \\')
