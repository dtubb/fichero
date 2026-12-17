"""Briefcase is pinned in one file and scripts/setup_venv.sh installs that pin (#8037).

WHY: nothing pinned briefcase and the set-up script did not install it, so the release's Engine step failed on a Mac
set up by the script.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def test_the_pin_is_one_exact_version():
    assert re.fullmatch(r"\d+\.\d+\.\d+", (ROOT / "scripts/briefcase-version").read_text().strip())


def test_setup_venv_installs_the_pin_into_the_briefcase_venv():
    script = (ROOT / "scripts/setup_venv.sh").read_text()
    assert "fichero-server/.briefcase-venv" in script
    assert '"briefcase==$(tr -d \'[:space:]\' < "$ROOT/scripts/briefcase-version")"' in script


def test_preflight_looks_where_setup_venv_installs_and_prints_the_pin():
    preflight = (ROOT / "scripts/preflight-embedded-engine.sh").read_text()
    assert "$ENGINE_DIR/.briefcase-venv/bin/briefcase" in preflight
    assert "scripts/briefcase-version" in preflight and "BRIEFCASE_FOUND" in preflight
