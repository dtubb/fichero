#!/usr/bin/env python3
"""Fail when a tracked .py, .swift or .sh file uses a weak or quantum-vulnerable primitive that
docs/contributor_manual/specs/transport/crypto-policy-allowlist.json does not list.

Each allowlist entry is {file, pattern, count, reason}. A file with more hits than its count fails,
naming the surplus lines. A file with fewer hits than its count also fails, so the count only falls:
lower it (or delete the entry) in the same commit that removes the site.
Spec: docs/contributor_manual/specs/transport/cryptography-policy.md (crypto.policy.new-weak-use-fails).
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALLOWLIST = ROOT / "docs/contributor_manual/specs/transport/crypto-policy-allowlist.json"
SUFFIXES = (".py", ".swift", ".sh")
SELF = ("scripts/check_crypto_policy.py",)

PATTERNS: dict[str, re.Pattern[str]] = {
    "SECP256R1": re.compile(r"SECP256R1"),
    "P256.": re.compile(r"P256\."),
    "prime256v1": re.compile(r"prime256v1"),
    "ES256": re.compile(r"ES256"),
    "ed25519": re.compile(r"ed25519", re.IGNORECASE),
    "hashlib.sha1": re.compile(r"hashlib\.sha1"),
    "hashlib.md5": re.compile(r"hashlib\.md5"),
    "Insecure.MD5": re.compile(r"Insecure\.MD5"),
    "Insecure.SHA1": re.compile(r"Insecure\.SHA1"),
    "CC_MD5": re.compile(r"CC_MD5"),
    "CC_SHA1": re.compile(r"CC_SHA1"),
}


def tracked_files(root: Path) -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout
    return [p for p in out.decode().split("\0") if p.endswith(SUFFIXES) and p not in SELF]


def hits(root: Path, files: list[str]) -> dict[tuple[str, str], list[int]]:
    """(file, pattern) -> the 1-based lines that match."""
    found: dict[tuple[str, str], list[int]] = {}
    for rel in files:
        path = root / rel
        if not path.is_file():
            continue
        for n, line in enumerate(path.read_text(errors="replace").splitlines(), 1):
            for name, rx in PATTERNS.items():
                if rx.search(line):
                    found.setdefault((rel, name), []).append(n)
    return found


def load_allowlist(path: Path) -> dict[tuple[str, str], int]:
    entries = json.loads(path.read_text())
    table: dict[tuple[str, str], int] = {}
    for e in entries:
        if not e.get("reason", "").strip():
            raise SystemExit(f"allowlist entry {e.get('file')} {e.get('pattern')} has no reason")
        if e["pattern"] not in PATTERNS:
            raise SystemExit(f"allowlist entry {e['file']}: unknown pattern {e['pattern']}")
        key = (e["file"], e["pattern"])
        if key in table:
            raise SystemExit(f"allowlist lists {e['file']} {e['pattern']} twice")
        table[key] = int(e["count"])
    return table


def problems(root: Path, allowlist: Path) -> list[str]:
    allowed = load_allowlist(allowlist)
    found = hits(root, tracked_files(root))
    out: list[str] = []
    for (rel, name), lines in sorted(found.items()):
        limit = allowed.get((rel, name), 0)
        if len(lines) > limit:
            for n in lines[limit:]:
                out.append(f"{rel}:{n}: {name} is not in docs/contributor_manual/specs/transport/crypto-policy-allowlist.json (allowed {limit}, found {len(lines)})")
    for (rel, name), limit in sorted(allowed.items()):
        seen = len(found.get((rel, name), []))
        if seen < limit:
            out.append(f"{rel}: {name} allowlisted {limit} time(s) but found {seen}: lower the count in docs/contributor_manual/specs/transport/crypto-policy-allowlist.json")
    return out


def main() -> int:
    errors = problems(ROOT, ALLOWLIST)
    for e in errors:
        print(f"FAIL: {e}")
    if errors:
        return 1
    total = sum(load_allowlist(ALLOWLIST).values())
    print(f"crypto policy: {total} allowlisted weak-algorithm sites, none outside the allowlist")
    return 0


if __name__ == "__main__":
    sys.exit(main())
