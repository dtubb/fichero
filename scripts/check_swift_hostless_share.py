#!/usr/bin/env python3
"""Host-less share — how many Swift unit tests run with no app host.

spec: code-organization — `code-org.core.hostless-share`.

Counts test declarations (`@Test` and `func test...`, comments and strings stripped) in the hosted target's unit tests
(`fichero/Tests/Unit`) and in the two local packages' tests (`fichero/fichero-core/Tests`,
`fichero/fichero-api-client/Tests`), which run with `swift test` and no host. Prints both counts and the share in
per-mille. `BASELINE_PER_MILLE` never falls: a batch that moves a test back into the hosted target is red. Raise it in the
batch that moves tests into a package.

Usage:
    python3 scripts/check_swift_hostless_share.py
    python3 scripts/check_swift_hostless_share.py --generate    print the share to commit as the baseline
    python3 scripts/check_swift_hostless_share.py --self-test
Exit 1 is a share under the baseline; exit 2 is BLIND (fewer than FLOOR tests counted).
"""
from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob
from check_swift_one_type_per_file import strip_comments_and_strings

ROOT = Path(__file__).resolve().parent.parent
HOSTED = "fichero/Tests/Unit"
HOSTLESS = ("fichero/fichero-core/Tests", "fichero/fichero-api-client/Tests")
FLOOR = 4000  # 0.5 x the tests counted on the day the guard was written (about 9,400)
BASELINE_PER_MILLE = 39  # 394 of 10,079 tests, measured by --generate after the automation, integration and tool types moved into FicheroCore

_TEST = re.compile(r"^[ \t]*(?:@Test\b|(?:@\w+[ \t]+)*(?:public[ \t]+)?func[ \t]+test\w*)", re.MULTILINE)


def count_tests(root: Path) -> int:
    if not root.is_dir():
        return 0
    total = 0
    for path in scan_rglob(root, "*.swift"):
        code = strip_comments_and_strings(path.read_text(encoding="utf-8", errors="replace"))
        total += len(_TEST.findall(code))
    return total


def measure(repo: Path) -> tuple[int, int]:
    """(hostless tests, all unit tests)."""
    hosted = count_tests(repo / HOSTED)
    hostless = sum(count_tests(repo / rel) for rel in HOSTLESS)
    return hostless, hosted + hostless


def per_mille(hostless: int, total: int) -> int:
    return hostless * 1000 // total if total else 0


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        for i in range(3):
            _write(repo / HOSTED / f"H{i}Tests.swift", f"struct H{i}Tests {{\n    @Test func a() {{}}\n}}\n")
        _write(repo / HOSTLESS[0] / "FicheroCoreTests" / "PTests.swift", "struct PTests {\n    @Test func a() {}\n}\n")
        _write(repo / HOSTED / "Commented.swift", "// @Test func ghost() {}\nlet s = \"@Test func ghost2()\"\n")
        hostless, total = measure(repo)
        assert (hostless, total) == (1, 4), (hostless, total)
        assert per_mille(hostless, total) == 250  # 25 in 100
        assert per_mille(hostless, total) < 300  # a baseline of 30 in 100 fails
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return self_test()
    hostless, total = measure(ROOT)
    share = per_mille(hostless, total)
    print(f"host-less tests {hostless} of {total}: {share / 10:.1f} in 100 (baseline {BASELINE_PER_MILLE / 10:.1f})")
    if "--generate" in argv:
        print(f"BASELINE_PER_MILLE = {share}")
        return 0
    require_scan_floor(total, FLOOR, "Swift unit tests")
    if share < BASELINE_PER_MILLE:
        print("FAIL: the host-less share fell; a test went back into the hosted target")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
