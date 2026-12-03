#!/usr/bin/env python3
"""An App Store build must launch without Sparkle.framework (#7106).

The 'Remove Sparkle (App Store)' build phase deletes Sparkle.framework from the App Store bundle. A
strong LC_LOAD_DYLIB for it in the binary makes dyld abort before main ("Library not loaded").
This reads a BUILT app (or an .xcarchive) and fails when Sparkle.framework is in the bundle or the
main executable has a non-weak Sparkle load command.

Run: python3 scripts/check_app_store_binary.py --app <Fichero.app | Fichero.xcarchive>
release-all.sh runs it on the Mac archive before the TestFlight export.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

from _scan_files import scan_rglob


def run_otool(binary: Path) -> str:
    return subprocess.run(["otool", "-l", str(binary)], capture_output=True, text=True, check=True).stdout


def strong_sparkle_loads(otool_l: str) -> list[str]:
    """Names of the Sparkle dylibs the `otool -l` text loads with LC_LOAD_DYLIB (not the weak form)."""
    found = []
    for block in re.split(r"(?=^Load command \d+)", otool_l, flags=re.M):
        cmd = re.search(r"^\s*cmd (\S+)", block, re.M)
        name = re.search(r"^\s*name (\S+)", block, re.M)
        if cmd and name and cmd.group(1) == "LC_LOAD_DYLIB" and "Sparkle" in name.group(1):
            found.append(name.group(1))
    return found


def resolve_app(path: Path) -> Path:
    if path.suffix == ".xcarchive":
        apps = sorted((path / "Products" / "Applications").glob("*.app"))
        return apps[0] if apps else path
    return path


def check(app: Path, otool: Callable[[Path], str] = run_otool) -> list[str]:
    app = resolve_app(app)
    problems = []
    contents = app / "Contents"
    for framework in sorted(scan_rglob(contents, "Sparkle.framework")) if contents.is_dir() else []:
        problems.append(f"{framework} is in the App Store bundle (App Review 2.4.5(vii))")
    macos = contents / "MacOS"
    binaries = sorted(p for p in macos.iterdir() if p.is_file()) if macos.is_dir() else []
    if not binaries:
        problems.append(f"{app}: no executable in Contents/MacOS")
    for binary in binaries:
        for name in strong_sparkle_loads(otool(binary)):
            problems.append(
                f"{binary.name} has LC_LOAD_DYLIB for {name}: dyld aborts before main once the framework is "
                "removed; the App Store configuration must weak-link or not link Sparkle (LC_LOAD_WEAK_DYLIB or absent)"
            )
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--app", type=Path)
    args = parser.parse_args()
    if args.app is None:
        # the guards rung runs every check_*.py with no arguments before any build: no bundle named, nothing to read
        print("check_app_store_binary: skipped: no build to read (pass --app)")
        return 0
    problems = check(args.app)
    for p in problems:
        print(f"error: {p}", file=sys.stderr)
    if problems:
        return 1
    print("✓ App Store binary OK: no Sparkle.framework in the bundle, no strong Sparkle load command")
    return 0


if __name__ == "__main__":
    sys.exit(main())
