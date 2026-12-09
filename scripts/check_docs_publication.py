#!/usr/bin/env python3
"""Docs publication guardrail.

Rule: mkdocs builds EVERY `.md` under `docs_dir` into a public page. `nav` controls
site navigation, NOT publication. A page left out of `nav` is still live at its URL,
just unlinked — which is how /ROADMAP/, /CLAUDE/ and /archive/ all shipped publicly
without anyone deciding to publish them. See agents/ROADMAP.md.

So every built page must be either:
  - reachable from `nav`, or
  - listed in check_docs_publication_allowlist.json (public on purpose, unlinked).

And the pages kept for the agents are never public (owner 2026-12-01: the site is for
people who use the app): nothing under `contributor_manual/`, and not `contributors.md`,
may be built or named in `nav`. `exclude_docs` in mkdocs.yml keeps them out; a config
that stops excluding them, or a nav line that names one, fails this check. A new
contributor page therefore needs no nav line.

Pictures follow the same rule. mkdocs copies every file under `docs_dir`, so a folder under
`assets/` is public unless `exclude_docs` names it: only `assets/screens/` (the site's
screenshots) and `assets/users/` are public, and a spec's figures must be excluded. A
screenshot in `assets/screens/` is under 400 KB (owner 2026-12-03), and a built page that
names one that is not there fails.

A NEW unlinked page fails this check. That is the point: publishing is a decision,
not a side effect of putting a file in a folder. Anything that must never be public
belongs outside docs/ (working notes -> outside the repo, their findings -> the specs; priority spine -> agents/).

ponytail: regex over mkdocs.yml, not a yaml parse — pyyaml is not stdlib and the nav
is a flat list of `key: path.md` lines. Guardrails stay cheap enough for every worker.

Usage:
    scripts/check_docs_publication.py
    scripts/check_docs_publication.py --list
    scripts/check_docs_publication.py --write-allowlist   # ratchet after a review
    scripts/check_docs_publication.py --self-test
    scripts/check_docs_publication.py --help
"""
from __future__ import annotations

import json
import re
import sys

from _check_floor import require_scan_floor
from pathlib import Path
from _scan_files import scan_rglob

ROOT = Path(__file__).resolve().parent.parent
MKDOCS = ROOT / "mkdocs.yml"
ALLOWLIST = Path(__file__).resolve().parent / "check_docs_publication_allowlist.json"
RULE_DOC = "agents/ROADMAP.md"

_MD_IN_NAV = re.compile(r":\s*([A-Za-z0-9_][A-Za-z0-9_./-]*\.md)\s*$")
_DOCS_DIR = re.compile(r"^docs_dir:\s*(\S+)", re.M)
_EXCLUDE_BLOCK = re.compile(r"^exclude_docs:\s*\|\s*$((?:\n[ \t]+.*)*)", re.M)


def docs_dir(text: str) -> Path:
    m = _DOCS_DIR.search(text)
    return ROOT / (m.group(1) if m else "docs")


def nav_pages(text: str) -> set[str]:
    """Every `.md` path referenced from the nav block."""
    nav = text.split("\nnav:", 1)
    if len(nav) != 2:
        return set()
    return {m.group(1) for line in nav[1].splitlines() if (m := _MD_IN_NAV.search(line))}


def excluded(text: str) -> set[str]:
    """Paths mkdocs is told not to build. Leading `/` means docs_dir-relative."""
    m = _EXCLUDE_BLOCK.search(text)
    if not m:
        return set()
    out = set()
    for raw in m.group(1).splitlines():
        line = raw.strip()
        if line and not line.startswith("#"):
            out.add(line.lstrip("/"))
    return out


#: `docs/user_manual/` is written BY HAND by the maintainer and is deliberately not
#: guarded (ruled 2026-09-27). The AI-written manuals — `reference_manual` and
#: `contributor_manual` — are exactly what this check is for: a machine writing about
#: code it can read should be held to what the code does. A human writing a user manual
#: is describing what the software is FOR, at their own pace and in their own order, and a
#: guard that fails on a half-written chapter is telling the author to stop writing.
#:
#: It was also the only remaining reason this guard and check_docs_paths were red, so
#: guarding it cost two real signals to enforce a rule nobody wanted.
HAND_WRITTEN_MANUAL = "user_manual"


def built_pages(text: str) -> set[str]:
    root = docs_dir(text)
    skip = excluded(text)
    pages = set()
    for p in scan_rglob(root, "*.md"):
        rel = p.relative_to(root).as_posix()
        if rel in skip or any(rel.startswith(s.rstrip("/") + "/") for s in skip):
            continue
        if rel.split("/", 1)[0] == HAND_WRITTEN_MANUAL:
            continue
        pages.add(rel)
    return pages


#: Kept in the repository for the agents, never built into the site (owner 2026-12-01).
INTERNAL_DIR = "contributor_manual"
INTERNAL_PAGE = "contributors.md"


def is_internal(rel: str) -> bool:
    return rel == INTERNAL_PAGE or rel.split("/", 1)[0] == INTERNAL_DIR


def internal_published(text: str) -> set[str]:
    """Agent-only pages this config would build or link from nav."""
    return {p for p in built_pages(text) | nav_pages(text) if is_internal(p)}


#: The asset folders the site publishes: its screenshots and its icon. Every other folder under
#: `assets/` holds a spec's figures and must be named in `exclude_docs`, because mkdocs copies
#: every file under `docs_dir` that is not (website review 2026-12-01, finding 15).
PUBLIC_ASSET_DIRS = ("screens", "users")
SCREENS = "assets/screens"
#: Owner 2026-12-03: each site screenshot is under 400 KB.
SCREEN_LIMIT = 400 * 1024

_COMMENT = re.compile(r"<!--.*?-->", re.S)
_SCREEN_REF = re.compile(r"assets/screens/[A-Za-z0-9_.-]+")


def published_figure_folders(text: str) -> list[str]:
    """Folders under `assets/` that would be built and are not the site's own."""
    assets = docs_dir(text) / "assets"
    if not assets.is_dir():
        return []
    skip = {s.rstrip("/") for s in excluded(text)}
    return sorted(
        f"assets/{d.name}"
        for d in assets.iterdir()
        if d.is_dir() and d.name not in PUBLIC_ASSET_DIRS and f"assets/{d.name}" not in skip
    )


def screenshot_faults(text: str) -> list[str]:
    """A screenshot at or over the limit, or a built page naming one that is not there."""
    root = docs_dir(text)
    faults = []
    screens = root / SCREENS
    if screens.is_dir():
        for shot in sorted(p for p in screens.iterdir() if p.is_file() and not p.name.startswith(".")):
            size = shot.stat().st_size
            if size >= SCREEN_LIMIT:
                faults.append(f"{SCREENS}/{shot.name} is {size // 1024} KB; the limit is under {SCREEN_LIMIT // 1024} KB")
    for page in sorted(built_pages(text)):
        shown = _COMMENT.sub("", (root / page).read_text(encoding="utf-8"))
        for ref in sorted(set(_SCREEN_REF.findall(shown))):
            if not (root / ref).is_file():
                faults.append(f"{page} names {ref}, which is not there")
    return faults


def load_allowlist() -> set[str]:
    if not ALLOWLIST.exists():
        return set()
    return set(json.loads(ALLOWLIST.read_text()).get("unlinked_public_pages", []))


def scan() -> tuple[set[str], set[str]]:
    """Return (new unlinked pages, stale allowlist entries)."""
    text = MKDOCS.read_text()
    unlinked = built_pages(text) - nav_pages(text)
    allowed = load_allowlist()
    return unlinked - allowed, allowed - unlinked


def main() -> int:
    argv = sys.argv[1:]
    if any(a in ("-h", "--help") for a in argv):
        print(__doc__)
        return 0

    if "--self-test" in argv:
        t = "docs_dir: docs\nexclude_docs: |\n  /README.md\n\nnav:\n  - Home: index.md\n"
        assert nav_pages(t) == {"index.md"}, nav_pages(t)
        assert excluded(t) == {"README.md"}, excluded(t)
        assert docs_dir(t) == ROOT / "docs"
        print("check_docs_publication self-test passed")
        return 0

    text = MKDOCS.read_text()
    unlinked_all = built_pages(text) - nav_pages(text)

    if "--write-allowlist" in argv:
        ALLOWLIST.write_text(
            json.dumps(
                {
                    "_doc": (
                        "Pages built as public URLs but not linked from mkdocs nav. "
                        "Public on purpose. Adding an entry is a decision to publish; "
                        f"see {RULE_DOC}."
                    ),
                    "unlinked_public_pages": sorted(unlinked_all),
                },
                indent=2,
            )
            + "\n"
        )
        print(f"wrote {ALLOWLIST.relative_to(ROOT)} ({len(unlinked_all)} entries)")
        return 0

    new, stale = scan()

    if "--list" in argv:
        print(f"unlinked public pages ({len(unlinked_all)}):\n")
        for p in sorted(unlinked_all):
            print(f"  {'[NEW]' if p in new else '[known]'} {p}")
        return 0

    print("docs publication guardrail")
    print(f"  mkdocs.yml: {MKDOCS.relative_to(ROOT)}")
    # #4487 scan floor: built-pages population on 2026-08-02.
    require_scan_floor(len(built_pages(text)), 61, "built docs pages (~122 on 2026-08-02)")
    print(f"  built pages: {len(built_pages(text))}, in nav: {len(nav_pages(text))}")
    print(f"  unlinked but public: {len(unlinked_all)} ({len(new)} unaccounted)")

    internal = internal_published(text)
    if internal:
        print(f"\nFAIL {len(internal)} agent-only page(s) would be public. Rule: this file's docstring.")
        for p in sorted(internal)[:20]:
            print(f"  built or in nav: {p}")
        print(f"    -> keep `{INTERNAL_DIR}/` and `/{INTERNAL_PAGE}` in mkdocs.yml exclude_docs, and out of nav.")
        return 1

    figures = published_figure_folders(text)
    if figures:
        print(f"\nFAIL {len(figures)} asset folder(s) would be public. Rule: this file's docstring.")
        for p in figures:
            print(f"  built: {p}/")
        print("    -> a spec's figures: name the folder in mkdocs.yml exclude_docs. Site screenshots go in assets/screens/.")
        return 1

    shots = screenshot_faults(text)
    if shots:
        print(f"\nFAIL {len(shots)} screenshot fault(s). Rule: this file's docstring.")
        for line in shots:
            print(f"  {line}")
        return 1

    if new or stale:
        print(f"\nFAIL docs publication drift. Rule: {RULE_DOC}")
        for p in sorted(new):
            print(f"  NEW public page not in nav and not allowlisted: {p}")
            print("    -> link it from nav, move it out of docs/, or allowlist it.")
        for p in sorted(stale):
            print(f"  stale allowlist entry (page gone or now in nav): {p}")
        if stale and not new:
            print("\n  Fix stale entries with: scripts/check_docs_publication.py --write-allowlist")
        return 1

    print("\nPASS every built page is navigated or consciously allowlisted.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
