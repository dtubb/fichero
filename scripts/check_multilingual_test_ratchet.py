#!/usr/bin/env python3
"""Multilingual test ratchet: the text-touching tests that run over fewer than all script families may not multiply.

spec: testing-constitution — Article 12b.

Over `fichero-server/tests` (`test_*.py`), a test file is
  text-touching   when it mentions one of TEXT_WORDS, as a substring (tokenising, transcription, OCR, translation, bidi, unicode,
                  diacritics, segmentation, language);
  multilingual    when it imports `tests.language_families` (the helper that reads the supported families from the
                  source model spec), which parametrises over every family.
A text-touching file that is not multilingual is a gap. Gaps are counted per spec (the first `spec: <area>` line of the
file, else `(untagged)`) and baselined in `check_multilingual_test_ratchet_baseline.json`: a spec's count may not rise,
and a count that fell fails until the baseline is lowered (`--generate` prints it). Exit 2 is BLIND (fewer than FLOOR
test files scanned).

Usage:
    python3 scripts/check_multilingual_test_ratchet.py
    python3 scripts/check_multilingual_test_ratchet.py --report     coverage per spec, as markdown
    python3 scripts/check_multilingual_test_ratchet.py --generate   print the baseline for today's tree
    python3 scripts/check_multilingual_test_ratchet.py --self-test  plant each kind of finding in a scratch tree
"""
from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path

from _check_floor import require_scan_floor
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
TESTS = "fichero-server/tests"
BASELINE_FILE = Path(__file__).with_name("check_multilingual_test_ratchet_baseline.json")
FLOOR = 1000  # about 0.5 x the 2859 test files scanned at 2026-12-19
TEXT_WORDS = ("tokeniz", "tokenis", "transcri", " ocr", "_ocr", "ocr_", "translat", "bidi", "unicode", "diacrit", "segmentation", "language")
HELPER = re.compile(r"\blanguage_families\b")
SPEC_LINE = re.compile(r"^(?:\"\"\"|# ?|/// ?)?spec: ([A-Za-z0-9_.-]+)", re.M)
UNTAGGED = "(untagged)"


def scan(root: Path | None = None) -> tuple[dict[str, dict[str, int]], int]:
    """({spec: {"text": text-touching files, "multilingual": of them over all families}}, test files scanned)."""
    root = root or ROOT
    per: dict[str, dict[str, int]] = {}
    count = 0
    base = root / TESTS
    if not base.is_dir():
        return per, 0
    for path in sorted(scan_rglob(base, "test_*.py")):
        count += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        lowered = text.lower()
        if not any(w in lowered for w in TEXT_WORDS):
            continue
        m = SPEC_LINE.search(text[:2000])
        row = per.setdefault(m.group(1) if m else UNTAGGED, {"text": 0, "multilingual": 0})
        row["text"] += 1
        if HELPER.search(text):
            row["multilingual"] += 1
    return per, count


def gaps(per: dict[str, dict[str, int]]) -> dict[str, int]:
    return {s: r["text"] - r["multilingual"] for s, r in sorted(per.items()) if r["text"] - r["multilingual"]}


def check(now: dict[str, int], baseline: dict[str, int]) -> list[str]:
    problems = []
    for spec, n in sorted(now.items()):
        if spec not in baseline:
            problems.append(f"{spec}: {n} text-touching test files over fewer than all families, not in the baseline")
        elif n > baseline[spec]:
            problems.append(f"{spec}: {n} > baseline {baseline[spec]}")
        elif n < baseline[spec]:
            problems.append(f"{spec}: {n} < baseline {baseline[spec]}; lower the baseline")
    for spec in sorted(set(baseline) - set(now)):
        problems.append(f"{spec}: no gaps left; drop it from the baseline")
    return problems


def report(per: dict[str, dict[str, int]]) -> str:
    rows = ["| spec | text-touching test files | over all families | gap |", "|---|---|---|---|"]
    for s, r in sorted(per.items(), key=lambda kv: (-(kv[1]["text"] - kv[1]["multilingual"]), kv[0])):
        rows.append(f"| {s} | {r['text']} | {r['multilingual']} | {r['text'] - r['multilingual']} |")
    return "\n".join(rows)


def _self_test() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        t = root / TESTS / "unit"
        t.mkdir(parents=True)
        (t / "test_a.py").write_text('"""spec: alpha — x"""\ndef test_a():\n    tokenize("x")\n')
        (t / "test_b.py").write_text('"""spec: alpha — y"""\nfrom tests.language_families import FAMILIES\n# language\n')
        (t / "test_c.py").write_text("def test_c():\n    translate('x')\n")
        (t / "test_d.py").write_text("def test_d():\n    assert 1\n")
        per, n = scan(root)
        assert n == 4, n
        assert per == {"alpha": {"text": 2, "multilingual": 1}, UNTAGGED: {"text": 1, "multilingual": 0}}, per
        now = gaps(per)
        assert now == {"alpha": 1, UNTAGGED: 1}, now
        assert check(now, dict(now)) == []
        assert check(now, {"alpha": 1}), "a new spec with a gap passes"
        assert check({"alpha": 2, UNTAGGED: 1}, dict(now)), "a risen count passes"
        assert check(now, {"alpha": 2, UNTAGGED: 1}), "a fallen count passes without lowering the baseline"
        assert check(now, {**now, "gone": 1}), "a stale baseline entry passes"
        assert scan(root / "nowhere") == ({}, 0)
    print("self-test ok")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return _self_test()
    per, count = scan()
    require_scan_floor(count, FLOOR, "test files")
    now = gaps(per)
    if "--generate" in argv:
        print(json.dumps(now, indent=2))
        return 0
    if "--report" in argv:
        print(report(per))
        return 0
    problems = check(now, json.loads(BASELINE_FILE.read_text(encoding="utf-8")))
    for p in problems:
        print(f"FAIL {p}")
    if not problems:
        print(f"ok: {sum(now.values())} text-touching test files over fewer than all families, in {len(now)} specs")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
