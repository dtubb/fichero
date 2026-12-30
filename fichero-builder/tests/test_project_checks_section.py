"""#9252: project.md's "Checks your branch must pass" section quotes the harness's diff bound, so the numbers cannot drift."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = (ROOT / "fichero-builder" / "agents" / "projects" / "fichero" / "project.md").read_text()
CHECK = tomllib.loads((ROOT / "harness.toml").read_text())["check"]


def _section() -> str:
    m = re.search(r"^## Checks your branch must pass\n(.*?)(?=^## |\Z)", PROJECT, re.S | re.M)
    assert m, "project.md has no '## Checks your branch must pass' section"
    return m.group(1)


def test_diff_bound_numbers_match_harness():
    text = _section()
    line = next((ln for ln in text.splitlines() if ln.startswith("- diff-bound")), None)
    assert line, "no diff-bound line"
    assert f"{CHECK['max_files']} files" in line
    assert f"{CHECK['max_lines']} changed lines" in line


def test_every_common_red_is_named():
    text = _section()
    for name in ("diff-bound", "spec-touched", "guards", "pinned files", "red-on-base", "ready",
                 "check_python_file_size_ratchet_baseline.json", "lane_ready_check.sh", "lower number"):
        assert name in text, name
