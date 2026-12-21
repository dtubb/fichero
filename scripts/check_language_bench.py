#!/usr/bin/env python3
"""Language bench plumbing guard (#8272).

Runs fichero_server.evaluation.language_bench --mode fake-cloud --stand-in over the two tiny fixture sets in
fichero-server/tests/fixtures/language_bench and judges the history rows it writes: every set has a row, every row holds both
passes (first-read and review), and each pass scores the error rate its canned reading was built with. A pass dropped from the
export, a set skipped or a scorer that drifted fails the guard. The stand-in answers the CLI's commands in process: a real engine
start and each CLI call take minutes on a loaded Mac, far past the guards' budget (the nightly local job drives the real engine).

Usage: python3 scripts/check_language_bench.py
"""
from __future__ import annotations

import json
import shutil
import struct
import sys
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "fichero-server" / "tests" / "fixtures" / "language_bench"
PASSES = ("first-read", "review")
TOLERANCE = 0.005  # absolute; the fixture lines are 100 characters, so a pass built with every Nth dropped scores about 1/N


def tiny_png() -> bytes:
    """A white 8x8 PNG: the fixtures keep only their PAGE files (a diff holds no binary), the images are made here."""
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    rows = b"".join(b"\x00" + b"\xff" * 8 for _ in range(8))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 0, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def judge(rows: list[dict], expected_sets: list[str], expected_cer: dict[str, float]) -> list[str]:
    """The problems in a run's history rows (empty when it is sound)."""
    problems = []
    by_set = {r.get("set"): r for r in rows}
    for slug in expected_sets:
        row = by_set.get(slug)
        if row is None:
            problems.append(f"{slug}: no history row")
        elif row.get("skipped"):
            problems.append(f"{slug}: skipped ({row['skipped']})")
        else:
            passes = row.get("passes") or {}
            for name in PASSES:
                if name not in passes:
                    problems.append(f"{slug}: the pass {name!r} is missing from the export")
                elif abs(passes[name]["cer"] - expected_cer[name]) > TOLERANCE:
                    problems.append(f"{slug}: {name} CER {passes[name]['cer']:.4f}, expected about {expected_cer[name]:.4f}")
    return problems


def main() -> int:
    from fichero_server.evaluation import language_bench as bench

    sets = sorted(p.name for p in FIXTURES.iterdir() if p.is_dir()) if FIXTURES.is_dir() else []
    if len(sets) < 2:
        print(f"BLIND: {len(sets)} fixture sets under {FIXTURES}, expected at least 2")
        return 2
    with tempfile.TemporaryDirectory(prefix="langbench_guard_") as tmp:
        history = Path(tmp) / "history.jsonl"
        staged = Path(tmp) / "sets"
        shutil.copytree(FIXTURES, staged)
        for page in staged.glob("*/*.xml"):
            page.with_suffix(".png").write_bytes(tiny_png())
        code = bench.main(["--sets", str(staged), "--history", str(history), "--mode", "fake-cloud", "--stand-in",
                           "--pages-per-set", "2", "--work", str(Path(tmp) / "work")])
        rows = [json.loads(line) for line in history.read_text().splitlines()] if history.exists() else []
    expected = {"first-read": 1 / bench.FIRST_READ_DROP, "review": 1 / bench.REVIEW_DROP}
    problems = judge(rows, sets, expected) + ([f"the bench exited {code}"] if code else [])
    for p in problems:
        print(f"FAIL: {p}")
    if not problems:
        print(f"OK: {len(sets)} fixture sets, passes {', '.join(PASSES)} scored as built")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
