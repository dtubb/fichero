#!/usr/bin/env python3
"""One spec family per milestone, properly combined (`plan.guard.one-spec-per-topic`, #8622; spec
docs/contributor_manual/specs/harness/building-fichero-locally.md).

A milestone's family is every spec whose `> Milestone:` line names it (read as `check_spec_milestones.py` reads it). For the
families of the milestones at or before the build cursor (`fichero_builder.target_milestones.through_cursor`), it lists:
  * a family of two or more specs with no index spec (its stem is the milestone's slug, or it has a `## Family` section), or two;
  * a member the index's `## Family` section does not list, or a listed path that does not exist;
  * one behaviour id defined in two spec files;
  * two specs on one topic: the same first heading, or stems or headings that differ only by a -v2/-new/-draft/-notes/-plan
    suffix or a date;
  * a build-order or steps heading outside the index spec.
A family after the cursor gets one REPORT line and never fails. The milestone-line and plan-file rules stay in
check_spec_milestones.py (one guard per rule, review ruling i).

Report-only for its first 48 hours (review G2): while STRICT is false it prints FAIL lines and exits 0.

Run: python scripts/check_spec_families.py [ROOT]
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_spec_milestones as spec_milestones  # noqa: E402  (the `> Milestone:` reader and BUILD_ORDER; it puts fichero-builder on the path)
from check_spec_no_duplicates import BULLET  # noqa: E402  (the one behaviour-bullet pattern of the spec guards)
from _scan_files import scan_rglob  # noqa: E402  (never reads a hidden worktree copy)
from fichero_builder import target_milestones  # noqa: E402

STRICT = False  # ponytail: report-only for 48 hours after landing (review G2); a later commit sets True, with no baseline
SPECS = Path("docs/contributor_manual/specs")
FAMILY = re.compile(r"(?m)^## Family\s*$")
STEPS = re.compile(r"(?im)^#{2,6} steps\b")
LISTED = re.compile(r"[\w./-]+\.md")
SUFFIX = re.compile(r"(?:-(?:v\d+|new|draft|notes|plan|design-spec|spec)|-?\d{4}-?\d{2}-?\d{2})$")


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def topic(text: str) -> str:
    """A stem or heading with its version, draft, notes or plan suffixes and dates taken off."""
    key = slug(text)
    while (cut := SUFFIX.sub("", key).strip("-")) != key:
        key = cut
    return key


def _family_section(text: str) -> str | None:
    m = FAMILY.search(text)
    if not m:
        return None
    rest = text[m.end():]
    end = re.search(r"(?m)^## ", rest)
    return rest[: end.start()] if end else rest


def _title(text: str) -> str:
    m = re.search(r"(?m)^# (.+)$", text)
    return m.group(1).strip() if m else ""


def problems(specs_dir: Path) -> list[tuple[set[str], str]]:
    """Every family problem as (the milestones it touches, the line), over the whole tree."""
    texts = {p: p.read_text(encoding="utf-8") for p in sorted(scan_rglob(specs_dir, "*.md")) if not p.name.startswith("_")}
    owner = {p: m for p in texts if (m := spec_milestones._declared_milestone(p))}
    rel = {p: p.relative_to(specs_dir).as_posix() for p in texts}
    found: list[tuple[set[str], str]] = []
    families: dict[str, list[Path]] = {}
    for p, m in owner.items():
        families.setdefault(m, []).append(p)
    index_of: dict[str, Path] = {}
    for m, members in sorted(families.items()):
        if len(members) == 1:
            index_of[m] = members[0]
            continue
        indexes = [p for p in members if p.stem == slug(m) or _family_section(texts[p]) is not None]
        if len(indexes) != 1:
            what = "no index spec" if not indexes else "two index specs: " + ", ".join(rel[p] for p in indexes)
            found.append(({m}, f"{m}: {len(members)} specs and {what} (stem `{slug(m)}`, or a `## Family` section: the index a `Spec:` line names carries one)"))
            continue
        index = index_of[m] = indexes[0]
        listed = set(LISTED.findall(_family_section(texts[index]) or ""))
        for path in sorted(listed):
            if not (specs_dir / path).is_file() and not (index.parent / path).is_file():
                found.append(({m}, f"{rel[index]}: the family lists {path}, which does not exist"))
        for p in members:
            if p != index and rel[p] not in listed and Path(os.path.relpath(p, index.parent)).as_posix() not in listed:
                found.append(({m}, f"{rel[p]}: a member of {m} not listed in {rel[index]}'s `## Family` section"))
    for p, text in texts.items():
        if p in owner and index_of.get(owner[p]) != p and (spec_milestones.BUILD_ORDER.search(text) or STEPS.search(text)):
            found.append(({owner[p]}, f"{rel[p]}: a build order or steps heading outside the index spec of {owner[p]}"))
    defined: dict[str, set[Path]] = {}
    for p, text in texts.items():
        for line in text.splitlines():
            if b := BULLET.match(line):
                defined.setdefault(b.group(1), set()).add(p)
    for bid, where in sorted(defined.items()):
        if len(where) > 1:
            found.append(({owner[p] for p in where if p in owner}, f"`{bid}` is defined in two spec files: " + ", ".join(sorted(rel[p] for p in where))))
    by_topic: dict[str, set[Path]] = {}
    for p, text in texts.items():
        for key in {topic(p.stem), topic(_title(text))} - {""}:
            by_topic.setdefault(key, set()).add(p)
    seen: set[frozenset] = set()
    for key, where in sorted(by_topic.items()):
        if len(where) > 1 and frozenset(where) not in seen:
            seen.add(frozenset(where))
            found.append(({owner[p] for p in where if p in owner}, f"one topic ({key}) in several specs: " + ", ".join(sorted(rel[p] for p in where))))
    return found


def run(root: Path, strict: bool = STRICT) -> tuple[int, list[str]]:
    """FAIL lines for the problems at or before the cursor, one REPORT line per milestone after it."""
    scope = set(target_milestones.through_cursor(root))
    fails, later = [], {}
    for touched, line in problems(Path(root) / SPECS):
        if touched & scope:
            fails.append(f"FAIL {line}")
        for m in touched - scope:
            later[m] = later.get(m, 0) + 1
    lines = fails + [f"REPORT after the cursor: {m}: {n} family problem(s)" for m, n in sorted(later.items())]
    if fails and not strict:
        lines.append(f"report-only (STRICT is false): {len(fails)} problem(s) at or before the cursor would fail")
    return (1 if fails and strict else 0), lines


def main(argv: list[str]) -> int:
    code, lines = run(Path(argv[0]) if argv else Path("."))
    print("\n".join(lines) or "check_spec_families: every family at or before the cursor is one combined family")
    return code


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
