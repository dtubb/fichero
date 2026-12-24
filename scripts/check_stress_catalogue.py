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

AXES = ("script", "mix", "hand", "doc", "model")
ALLOWED_LICENCES = ("CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "public-domain", "Etalab-2.0", "OGL-UK-3.0")
CONVENTION_FIELDS = ("level", "abbreviations", "unicode_form", "private_use", "line_breaks", "deletions_additions",
                     "illegible", "case_punctuation", "order", "truth_level", "source")
STRESS_FIELDS = ("cells", "pin", "pages", "files", "licence_id", "convention", "language", "script", "direction",
                 "hand", "doc_type", "max_mb")
MIN_PAGES = 3
PRIVATE_WORDS = re.compile(r"private archive|person'?s library|my library", re.I)
CELL_ID = re.compile(r"^(%s)\.[a-z0-9]+(-[a-z0-9]+)*$" % "|".join(AXES))
SHA256 = re.compile(r"^[0-9a-f]{64}$")


def judge_entry(entry: dict) -> list[str]:
    """The problems of one catalogue entry's stress block (empty when it has none or is sound)."""
    stress = entry.get("stress")
    if stress is None:
        return []
    eid = entry.get("id", "?")
    out = []
    if entry.get("status") != "VERIFIED":
        out.append(f"{eid}: fills cells but its status is {entry.get('status')!r}, not VERIFIED")
    if PRIVATE_WORDS.search(" ".join(str(entry.get(k, "")) for k in ("name", "url", "notes"))):
        out.append(f"{eid}: names a private archive or a person's library")
    for field in STRESS_FIELDS:
        if stress.get(field) in (None, "", [], {}):
            out.append(f"{eid}: stress.{field} is missing")
    for cell in stress.get("cells") or []:
        if not CELL_ID.match(str(cell)):
            out.append(f"{eid}: {cell!r} is not a cell id <axis>.<value>")
    if stress.get("licence_id") and stress["licence_id"] not in ALLOWED_LICENCES:
        out.append(f"{eid}: licence {stress['licence_id']!r} is not on the allowed list")
    pages = stress.get("pages") or []
    if 0 < len(pages) < MIN_PAGES:
        out.append(f"{eid}: {len(pages)} pages, at least {MIN_PAGES} needed")
    files = stress.get("files") or {}
    for page in pages:
        digest = (files.get(page) or {}).get("sha256") if isinstance(files.get(page), dict) else files.get(page)
        if not (isinstance(digest, str) and SHA256.match(digest)):
            out.append(f"{eid}: page {page!r} has no SHA-256")
    convention = stress.get("convention") or {}
    for field in CONVENTION_FIELDS:
        if convention.get(field) in (None, ""):
            out.append(f"{eid}: convention.{field} is missing")
    return out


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
