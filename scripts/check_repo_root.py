#!/usr/bin/env python3
"""Repo-root guard: the repo root holds only the allowlisted files and folders.

spec: code-organization — `code-org.folders.root`.

Reads the top-level names of the tracked tree (`git ls-files`) and refuses any name that is neither allowlisted nor in
BASELINED (a name that exists today and is on its way out; the set may only shrink).

Usage:
    python3 scripts/check_repo_root.py
    python3 scripts/check_repo_root.py --root DIR   read DIR's top-level entries instead of the git tree
    python3 scripts/check_repo_root.py --self-test

Exit 0 clean, 1 a misplaced name, 2 BLIND (no entries read).
"""
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ALLOWED = frozenset({
    # governance docs
    "AGENTS.md", "CLAUDE.md", "CONSTITUTION.md", "CONTRIBUTING.md", "README.md", "USER.md", "CHANGELOG.md",
    "RELEASE_NOTES.md", "LICENSE", "LICENSING.md", "NOTICE", "CLA.md", "CODE_OF_CONDUCT.md",
    # repo-wide config
    "mkdocs.yml", "features.yaml", "harness.toml", "ruff.toml", ".swiftlint.yml", "coverage-baseline.json",
    "requirements-docs.txt", ".python-version", ".gitignore", ".gitattributes", ".gitmodules",
    # product and tooling directories
    "fichero", "fichero-server", "fichero-cli", "fichero-mcp", "fichero-builder", "scripts", "docs", "agents",
    "agent-work", "test-fixtures", "icons", "web", ".github",
})
# On the spec's allowlist or tracked today, not yet placed; the set may only shrink.
BASELINED = frozenset({"pipeline", ".semgrep", ".metadata_never_index"})
FLOOR = 10  # the root holds ~40 entries; below this the read is blind


def misplaced(names: list[str]) -> list[str]:
    return sorted(n for n in names if n not in ALLOWED and n not in BASELINED)


def tracked_root_names(repo: Path) -> list[str]:
    out = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True, check=True).stdout
    return sorted({line.split("/", 1)[0] for line in out.splitlines() if line})


def _self_test() -> int:
    with tempfile.TemporaryDirectory() as d:
        Path(d, "README.md").write_text("x")
        Path(d, "stray.txt").write_text("x")
        names = sorted(p.name for p in Path(d).iterdir())
    assert misplaced(names) == ["stray.txt"], names
    assert misplaced(["pipeline", "scripts"]) == []
    print("self-test OK")
    return 0


def main(argv: list[str]) -> int:
    if "--self-test" in argv:
        return _self_test()
    if "--root" in argv:
        names = sorted(p.name for p in Path(argv[argv.index("--root") + 1]).iterdir())
    else:
        names = tracked_root_names(ROOT)
    if len(names) < FLOOR:
        print(f"BLIND: read only {len(names)} root entries (floor {FLOOR})")
        return 2
    bad = misplaced(names)
    for n in bad:
        print(f"MISPLACED: {n}: the repo root holds only governance, config and product folders; put it in docs/, scripts/ or its product")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
