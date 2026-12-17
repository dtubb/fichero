"""Briefcase is pinned in setup_venv.sh and scripts/setup_venv.sh installs that pin (#8037).

WHY: nothing pinned briefcase and the set-up script did not install it, so the release's Engine step failed on a Mac
set up by the script.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]


def test_the_pin_is_one_exact_version():
    pin = re.findall(r"^BRIEFCASE_VERSION=(\S+)$", (ROOT / "scripts/setup_venv.sh").read_text(), re.M)
    assert len(pin) == 1 and re.fullmatch(r"\d+\.\d+\.\d+", pin[0])


def test_setup_venv_installs_the_pin_into_the_briefcase_venv():
    script = (ROOT / "scripts/setup_venv.sh").read_text()
    assert "fichero-server/.briefcase-venv" in script
    assert '"briefcase==$BRIEFCASE_VERSION"' in script


def test_preflight_looks_where_setup_venv_installs_and_prints_the_pin():
    preflight = (ROOT / "scripts/preflight-embedded-engine.sh").read_text()
    assert "$ENGINE_DIR/.briefcase-venv/bin/briefcase" in preflight
    assert "BRIEFCASE_VERSION=" in preflight and "BRIEFCASE_FOUND" in preflight
