#!/usr/bin/env python3
"""Fail when Version.xcconfig's MARKETING_VERSION is older than the newest v* tag reachable from HEAD (#7107).

A release that stamps its version only in its own build copy leaves every Xcode build wearing an old version.
Usage: check_version_not_stale.py [--root DIR]
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path


def _key(version: str) -> tuple[int, ...]:
    """'2026.11.27.2-beta' -> (2026, 11, 27, 2); the beta suffix is display only."""
    return tuple(int(part) for part in re.findall(r"\d+", version.split("-")[0]))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=Path(__file__).resolve().parents[1], type=Path)
    root: Path = parser.parse_args().root

    text = (root / "fichero" / "Configs" / "Version.xcconfig").read_text(encoding="utf-8")
    match = re.search(r"^MARKETING_VERSION\s*=\s*(\S+)", text, re.M)
    if not match:
        print("error: no MARKETING_VERSION in Version.xcconfig", file=sys.stderr)
        return 1
    version = match.group(1)

    tags = subprocess.run(
        ["git", "-C", str(root), "tag", "--merged", "HEAD", "--list", "v*"], capture_output=True, text=True, check=True
    ).stdout.split()
    if not tags:
        print("error: no v* tag reachable from HEAD to compare Version.xcconfig against", file=sys.stderr)
        return 1
    newest = max(tags, key=lambda tag: _key(tag[1:]))

    if _key(version) < _key(newest[1:]):
        print(
            f"error: Version.xcconfig says {version}, older than the newest tag {newest}; "
            "a release must commit its version stamp",
            file=sys.stderr,
        )
        return 1
    print(f"ok: Version.xcconfig {version} is not older than {newest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
