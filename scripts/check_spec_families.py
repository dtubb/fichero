#!/usr/bin/env python3
"""One index spec per milestone family, members listed, no topic written twice (plan.family.one-index-spec,
plan.family.index-lists-members, plan.spec.index-holds-steps, gate item 6 of spec-gate-per-area).

A family is every spec whose `> Milestone:` line names one milestone. Its index spec has the milestone's slug as its
file stem and a `## Family` section listing every member by path. Checked per family:
  * exactly one index spec, with a `## Family` section;
  * every member listed, every listed path existing;
  * only the index holds a `## Build order`;
  * no two members of a family share a title or a stem (a `-v2`, `-new`, `-draft`, `-notes`, `-plan` or dated suffix
    is the same stem);
and across the tree: a bullet id defined in two spec files.

Scope (owner 12-26: "since we go by build order it only really has to do the current milestone/spec, and previous
ones"): a violation in a milestone at or before the build cursor (`# cursor:` in milestones.txt, read through
`fichero_builder.target_milestones`) FAILS. One after the cursor, a spec naming no open milestone, and a file naming
no milestone are REPORTED, never failed. The guard is report-only until STRICT_FROM, then strict.

Run: python scripts/check_spec_families.py
"""

from __future__ import annotations

import pathlib
import re
import sys
from datetime import date

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from _scan_files import scan_rglob  # noqa: E402

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "fichero-builder"))
from fichero_builder import target_milestones  # noqa: E402  (the one reader of milestones.txt and its cursor)

SPECS = "docs/contributor_manual/specs"
STRICT_FROM = date(2026, 12, 28)  # report-only for 48 hours from the landing on 12-26, then strict

MILESTONE_RE = re.compile(r"^>\s*\**Milestone:\**\s*(.+?)\s*$", re.M)
TITLE_RE = re.compile(r"^# (.+?)\s*$", re.M)
FAMILY_RE = re.compile(r"^## Family\s*$", re.M)
SECTION_RE = re.compile(r"^#{1,2} ", re.M)
BUILD_ORDER_RE = re.compile(r"^## Build order\b", re.M)
BULLET_RE = re.compile(r"^\s*-\s+`([\w.\-]+)`\s+\[", re.M)
MEMBER_RE = re.compile(r"[\w./-]+\.md\b")
STEM_SUFFIX = re.compile(r"-(?:v\d+|new|draft|notes|plan|\d{4}-?\d{2}-?\d{2})$")
TITLE_SUFFIX = re.compile(r"(?i)\s*[—-]\s*design spec\s*$")


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _stem_key(stem: str) -> str:
    key = stem.lower()
    while (short := STEM_SUFFIX.sub("", key)) != key:
        key = short
    return key


def _title_key(text: str) -> str:
    match = TITLE_RE.search(text)
    if not match:
        return ""
    title = TITLE_SUFFIX.sub("", re.sub(r"\(#\d+\)", "", match.group(1)))
    return re.sub(r"[^a-z0-9]", "", title.lower())


def _listed(text: str) -> list[str]:
    """The member paths under `## Family`, up to the next heading of the same or higher level."""
    head = FAMILY_RE.search(text)
    if not head:
        return []
    rest = text[head.end():]
    end = SECTION_RE.search(rest)
    section = rest[: end.start()] if end else rest
    return MEMBER_RE.findall(section)


def _milestone(text: str) -> str | None:
    match = MILESTONE_RE.search(text)
    return match.group(1) if match else None


def problems(root) -> tuple[list[str], list[str]]:
    """(fails, reports) for the spec tree under `root`; a fail is a violation at or before the build cursor."""
    root = pathlib.Path(root)
    names = [target_milestones.milestone_name(n) for n in target_milestones.names(root)]  # "13 x" is "x" (#8649)
    order = {name: i for i, name in enumerate(names)}
    cursor = order[target_milestones.milestone_name(target_milestones.cursor(root))]
    specs_dir = root / SPECS

    docs: dict[str, str] = {}
    for path in sorted(scan_rglob(specs_dir, "*.md")):
        rel = path.relative_to(specs_dir).as_posix()
        if any(part.startswith("_") for part in rel.split("/")):
            continue
        docs[rel] = path.read_text(encoding="utf-8")

    fails: list[str] = []
    reports: list[str] = []

    def emit(milestone: str | None, message: str) -> None:
        if milestone is None or milestone not in order or order[milestone] > cursor:
            reports.append(message)
        else:
            fails.append(message)

    families: dict[str, list[str]] = {}
    for rel, text in docs.items():
        name = _milestone(text)
        name = target_milestones.milestone_name(name) if name else name
        if name is None:
            emit(None, f"{rel} names no milestone")
        elif name not in order:
            emit(None, f"{rel} names {name!r}, which is not an open milestone")
        else:
            families.setdefault(name, []).append(rel)

    for name, members in families.items():
        slug = _slug(name)
        indexes = [rel for rel in members if pathlib.PurePosixPath(rel).stem == slug]
        if not indexes:
            emit(name, f"milestone {name} has no index spec (a file stem {slug}.md) for its {len(members)} spec(s)")
            continue
        if len(indexes) > 1:
            emit(name, f"milestone {name} has {len(indexes)} index specs: {', '.join(indexes)}")
            continue
        index = indexes[0]
        if not FAMILY_RE.search(docs[index]):
            emit(name, f"{index} is the index of {name} but has no ## Family section")
            continue
        listed = _listed(docs[index])
        for path in listed:
            if path not in docs:
                emit(name, f"{path}, listed in {index}, does not exist")
        for rel in members:
            if rel == index:
                continue
            if rel not in listed:
                emit(name, f"{rel} is not listed in the ## Family section of {index}")
            if BUILD_ORDER_RE.search(docs[rel]):
                emit(name, f"{rel} holds a ## Build order; only the index spec {index} may")
        seen: dict[str, str] = {}
        for rel in members:
            keys = (_stem_key(pathlib.PurePosixPath(rel).stem), _title_key(docs[rel]))
            for key, kind in zip(keys, ("stem", "title")):
                if not key:
                    continue
                other = seen.get(f"{kind}:{key}")
                if other is not None:
                    emit(name, f"{other} and {rel} cover the same topic (the same {kind} in {name})")
                else:
                    seen[f"{kind}:{key}"] = rel

    owners: dict[str, list[str]] = {}
    for rel, text in docs.items():
        for bullet in BULLET_RE.findall(text):
            owners.setdefault(bullet, [])
            if rel not in owners[bullet]:
                owners[bullet].append(rel)
    for bullet, files in sorted(owners.items()):
        if len(files) > 1:
            emit(_milestone(docs[files[-1]]), f"bullet {bullet} is defined in {' and '.join(files)}")

    return fails, reports


def verdict(fails: list[str], _reports: list[str], today: date) -> int:
    """Report-only (0) before STRICT_FROM; from it, any fail is 1."""
    return 1 if fails and today >= STRICT_FROM else 0


def main() -> int:
    fails, reports = problems(pathlib.Path("."))
    for line in reports:
        print(f"report: {line}")
    for line in fails:
        print(f"FAIL: {line}")
    today = date.today()
    if today < STRICT_FROM:
        print(f"report-only until {STRICT_FROM.isoformat()}; {len(fails)} would fail")
    print(f"check_spec_families: {len(fails)} fail, {len(reports)} reported")
    return verdict(fails, reports, today)


if __name__ == "__main__":
    sys.exit(main())
