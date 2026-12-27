"""The Site row's mkdocs is installed by setup_venv.sh and checked in release-all.sh Preflight (#8495).

WHY: three releases reached the Site row with mkdocs missing from the venv, so Site FAILED at the end.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CHECK = ROOT / "scripts/check_site_mkdocs.sh"


def _fake_python(tmp_path: Path, exit_code: int) -> Path:
    py = tmp_path / "python"
    py.write_text(f"#!/bin/sh\nexit {exit_code}\n")
    py.chmod(0o755)
    return py


def test_a_venv_without_mkdocs_fails_naming_the_fix(tmp_path):
    r = subprocess.run(["bash", str(CHECK), str(_fake_python(tmp_path, 1))], capture_output=True, text=True)
    assert r.returncode != 0
    assert "mkdocs" in r.stderr and "setup_venv.sh" in r.stderr


def test_a_venv_with_mkdocs_passes(tmp_path):
    r = subprocess.run(["bash", str(CHECK), str(_fake_python(tmp_path, 0))], capture_output=True, text=True)
    assert r.returncode == 0


def test_release_all_runs_the_check_in_preflight_before_the_site_row():
    text = (ROOT / "scripts/release-all.sh").read_text()
    assert text.index("check_site_mkdocs.sh") < text.index('mark Preflight OK') < text.index("site_part()")


def test_setup_venv_installs_the_docs_requirements_and_requires_mkdocs():
    script = (ROOT / "scripts/setup_venv.sh").read_text()
    assert '-r "$ROOT/requirements-docs.txt"' in script
    assert '"mkdocs"' in script


def test_the_site_row_builds_with_the_venv_mkdocs():
    assert "-m mkdocs build" in (ROOT / "scripts/deploy-site.sh").read_text()
