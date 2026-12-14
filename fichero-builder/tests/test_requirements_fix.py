"""#6589: check_requirements_matches_pyproject.py --fix rewrites requirements.txt from pyproject and leaves a match alone."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[2]
    / "scripts"
    / "check_requirements_matches_pyproject.py"
)

PYPROJECT = """[project]
dependencies = ["fastapi", "ultralytics>=8.4.175", "lxml"]
[tool.briefcase.app.fichero_server]
requires = ["fastapi", "ultralytics>=8.4.175"]
[tool.briefcase.app.fichero_server.macOS]
requires = ["pylance"]
"""


@pytest.fixture
def mod(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("req_check_under_test", SCRIPT)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    monkeypatch.setattr(m, "PYPROJECT", tmp_path / "pyproject.toml")
    monkeypatch.setattr(m, "REQUIREMENTS", tmp_path / "requirements.txt")
    monkeypatch.setattr(m, "ROOT", tmp_path)
    return m


def _run(m, monkeypatch, *args):
    monkeypatch.setattr("sys.argv", ["check", *args])
    return m.main()


def test_a_mismatch_is_fixed_keeping_header_and_comments_and_a_match_is_left_byte_for_byte(
    mod, monkeypatch, capsys
):
    req = mod.REQUIREMENTS
    req.write_text(
        "# header\n\nfastapi\nultralytics>=8.0  # the floor\nstale-dep\n# --- section ---\nlxml\n"
    )
    assert _run(mod, monkeypatch) == 1  # the plain check still fails
    assert _run(mod, monkeypatch, "--fix") == 0
    fixed = req.read_text()
    assert (
        fixed
        == "# header\n\nfastapi\nultralytics>=8.4.175  # the floor\n# --- section ---\nlxml\npylance\n"
    )
    assert _run(mod, monkeypatch) == 0
    # a match: no write at all, even for a file that is not newline-terminated or has odd spacing
    odd = "# header\nFastAPI  # any case\nultralytics>=8.4.175\n\nlxml\npylance"
    req.write_text(odd)
    before = req.stat().st_mtime_ns
    assert _run(mod, monkeypatch, "--fix") == 0
    assert req.read_text() == odd and req.stat().st_mtime_ns == before
