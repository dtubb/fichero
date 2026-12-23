"""Stage 0 never opens a person's library (#7356, `hands.stage0.no-product-code-scratch-only`). Offline."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("blind_hands_scratch", REPO_ROOT / "scripts" / "blind_hands" / "scratch.py")
s = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s)


def test_no_scratch_path_refuses():
    for none in (None, "", "  "):
        with pytest.raises(s.ScratchRefused, match="no scratch"):
            s.require_scratch(none)


def test_a_path_holding_a_library_the_script_did_not_make_refuses(tmp_path):
    (tmp_path / "library.fichero").mkdir()
    with pytest.raises(s.ScratchRefused, match="did not make"):
        s.require_scratch(tmp_path)
    (tmp_path / "x").mkdir()
    with pytest.raises(s.ScratchRefused, match="did not make"):
        s.require_scratch(tmp_path / "x")


def test_a_missing_path_refuses(tmp_path):
    with pytest.raises(s.ScratchRefused, match="does not exist"):
        s.require_scratch(tmp_path / "nope")


def test_a_path_the_script_made_is_accepted(tmp_path):
    made = s.make_scratch(tmp_path)
    assert s.require_scratch(made) == made.resolve()
    assert made.parent == tmp_path.resolve() and made.name.startswith("blind-hands-")


def test_a_real_library_folder_refuses_even_with_the_marker(tmp_path):
    home = tmp_path / "home"
    lib = home / "Fichero" / "scratch"
    lib.mkdir(parents=True)
    (lib / s.MARKER).write_text("x")
    with pytest.raises(s.ScratchRefused, match="real libraries"):
        s.require_scratch(lib, home=home)


def test_the_engine_base_path_must_be_the_scratch_path(tmp_path, monkeypatch):
    made = s.make_scratch(tmp_path)
    monkeypatch.setenv("FICHERO_BASE_PATH", str(tmp_path))
    with pytest.raises(s.ScratchRefused, match="FICHERO_BASE_PATH"):
        s.require_scratch(made, engine_base=True)
    monkeypatch.setenv("FICHERO_BASE_PATH", str(made))
    assert s.require_scratch(made, engine_base=True) == made.resolve()
