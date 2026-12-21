#!/usr/bin/env python3
"""Stress catalogue guard (#8300, spec stress-corpus.md step 1.1).

Judges docs/contributor_manual/testing/ground-truth-catalogue.yaml and its prose twin ground-truth-catalogue.md:
- the two list the same ids;
- an entry with a `stress` block fills cells only when it is VERIFIED, has a licence on the allowed list, a pin,
  3 or more pages each with a SHA-256, a size cap and a complete convention record, and names no private archive.
No entry has a stress block yet, so the guard passes on the catalogue as it is.

Usage: python3 scripts/check_stress_catalogue.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
YAML = ROOT / "docs" / "contributor_manual" / "testing" / "ground-truth-catalogue.yaml"
TWIN = ROOT / "docs" / "contributor_manual" / "testing" / "ground-truth-catalogue.md"

# The rules live in the engine package, where the fetch applies them; the guard re-exports them.
sys.path.insert(0, str(ROOT / "fichero-server" / "src"))
from fichero_server.evaluation.stress_corpus import (  # noqa: E402,F401
    ALLOWED_LICENCES, AXES, CONVENTION_FIELDS, MIN_PAGES, STRESS_FIELDS, judge_entry)


def judge(entries: list[dict], twin_text: str) -> list[str]:
    problems = []
    yaml_ids = [e.get("id") for e in entries]
    candidates = twin_text.split("## Candidates", 1)[-1].split("\n## ", 1)[0]
    twin_ids = [i for i in re.findall(r"^\| ([a-z0-9][a-z0-9-]*) \|", candidates, re.M) if i != "id"]
    for i in sorted(set(yaml_ids) - set(twin_ids)):
        problems.append(f"{i}: in the YAML, not in the prose twin")
    for i in sorted(set(twin_ids) - set(yaml_ids)):
        problems.append(f"{i}: in the prose twin, not in the YAML")
    for e in entries:
        problems += judge_entry(e)
        if e.get("stress") is not None and f"`{e.get('id')}`" not in twin_text.split("## Stress cells")[-1]:
            problems.append(f"{e.get('id')}: stress block not listed under 'Stress cells' in the prose twin")
    return problems


def main() -> int:
    entries = yaml.safe_load(YAML.read_text())["entries"]
    problems = judge(entries, TWIN.read_text())
    for p in problems:
        print(f"FAIL: {p}")
    if not problems:
        print(f"OK: {len(entries)} catalogue entries agree with the prose twin; {sum('stress' in e for e in entries)} fill cells")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
