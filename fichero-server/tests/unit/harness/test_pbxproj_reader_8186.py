"""The pbxproj guards read the project without plutil, and agree with it where it exists (#8186)."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[4]
SCRIPTS = REPO / "scripts"
PROJ = REPO / "fichero" / "fichero.xcodeproj" / "project.pbxproj"
GUARDS = ["check_mac_app_store_target.py", "check_test_plans_runnable.py"]


def _reader():
    sys.path.insert(0, str(SCRIPTS))
    try:
        import _pbxproj
    finally:
        sys.path.remove(str(SCRIPTS))
    return _pbxproj


def test_reader_parses_openstep_forms() -> None:
    text = '// !$*UTF8*$!\n{ a = b; /* c */ "d e" = ( x, "y\\n", ); n = { k = "v\\"q"; }; p = Foo/Bar.swift; }'
    assert _reader().parse(text) == {"a": "b", "d e": ["x", "y\n"], "n": {"k": 'v"q'}, "p": "Foo/Bar.swift"}


def test_reader_refuses_a_broken_plist() -> None:
    with pytest.raises(ValueError):
        _reader().parse("{ a = b }")


@pytest.mark.skipif(shutil.which("plutil") is None, reason="plutil is the macOS cross-check; absent elsewhere")
def test_reader_matches_plutil_on_the_project() -> None:
    raw = subprocess.run(["plutil", "-convert", "json", "-o", "-", str(PROJ)], capture_output=True, check=True).stdout
    assert _reader().load_objects(PROJ) == json.loads(raw)["objects"]


@pytest.mark.parametrize("guard", GUARDS)
def test_guard_runs_with_plutil_absent_from_path(guard: str, tmp_path: Path) -> None:
    # a PATH holding only the python's own directory: no plutil, whatever the host
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "python").symlink_to(sys.executable)
    env = {**os.environ, "PATH": str(bindir)}
    r = subprocess.run([str(bindir / "python"), str(SCRIPTS / guard)], capture_output=True, text=True, env=env, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "plutil" not in r.stderr
