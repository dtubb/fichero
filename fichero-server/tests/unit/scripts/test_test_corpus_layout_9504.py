"""The test corpus has one root (FICHERO_TEST_CORPUS) and a grouped layout, group/language/set, each set holding an
ORIGINAL_NAME.txt that names its old folder (#9504). The writer and the readers agree on it."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

from tests.corpus_layout import ENV_VAR, find_set, root, set_or_absent

REPO = Path(__file__).parents[4]


def _set(corpus: Path, group: str, language: str, key: str, original: str) -> Path:
    folder = corpus / group / language / key
    folder.mkdir(parents=True)
    (folder / "ORIGINAL_NAME.txt").write_text(original + "\n", encoding="utf-8")
    return folder


def test_the_root_is_the_env_var_or_the_documented_default(monkeypatch, tmp_path):
    monkeypatch.delenv(ENV_VAR, raising=False)
    assert root() == Path.home() / "Fichero Test Corpus"
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    assert root() == tmp_path


def test_a_set_is_found_by_its_original_name(tmp_path):
    folder = _set(tmp_path, "latin", "latin", "catmus-medieval-42-manuscripts", "Medieval Latin (MUFI) - Clm 13027")
    assert find_set("Medieval Latin (MUFI) - Clm 13027", tmp_path) == folder


def test_an_absent_set_or_corpus_is_none_not_an_error(tmp_path):
    assert find_set("Nothing of this name", tmp_path) is None
    assert find_set("Nothing of this name", tmp_path / "not-there") is None


def test_a_set_directly_under_the_root_is_not_found(tmp_path):
    # The old flat layout (<root>/<Language - set>) is not the grouped layout and is not read.
    flat = tmp_path / "Old flat"
    flat.mkdir()
    (flat / "ORIGINAL_NAME.txt").write_text("Old flat\n", encoding="utf-8")
    assert find_set("Old flat", tmp_path) is None


def test_the_writer_output_is_found_by_the_readers(tmp_path):
    spec = importlib.util.spec_from_file_location("make_test_corpus_folder", REPO / "scripts" / "make_test_corpus_folder.py")
    writer = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(writer)

    writer.build(tmp_path)

    fixtures = find_set(writer.FIXTURE_FOLDER, tmp_path)
    assert fixtures is not None
    relative = fixtures.relative_to(tmp_path).as_posix()
    assert len(relative.split("/")) == 3  # group/language/set
    assert relative in (tmp_path / "README.md").read_text(encoding="utf-8")  # the README's mapping table names it


def test_the_dev_engine_allows_the_corpus_root_the_env_var_names(tmp_path):
    # The real script, a scratch HOME (no ~/.zshenv), the corpus root set to a folder of this test's own.
    corpus = tmp_path / "my corpus"
    env = {"PATH": os.environ["PATH"], "HOME": str(tmp_path / "home"), ENV_VAR: str(corpus), "FICHERO_PYTHON_BIN": sys.executable}
    result = subprocess.run(
        ["zsh", str(REPO / "scripts" / "start_dev_local_engine.sh"), "--print-roots"],
        env=env, capture_output=True, text=True, timeout=30, check=True,
    )
    roots = result.stdout.strip().split(":")
    assert str(corpus) in roots
    assert f"{tmp_path / 'home'}/Fichero Test Corpus" not in roots


def test_the_matrix_finds_each_set_by_its_original_name_under_the_grouped_root(tmp_path):
    spec = importlib.util.spec_from_file_location("onboard_defaults_matrix", REPO / "fichero-server" / "scripts" / "onboard_defaults_matrix.py")
    matrix = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(matrix)
    latin = _set(tmp_path, "latin", "latin", "catmus-medieval-42-manuscripts", "Medieval Latin (MUFI) - Clm 13027")
    syriac = _set(tmp_path, "syriac", "syriac", "syriac-onb-syr1", "Syriac - Vienna Cod. Syr. 1 (right-to-left)")

    assert matrix.sets_in(tmp_path, []) == [latin, syriac]
    assert matrix.sets_in(tmp_path, ["vienna"]) == [syriac]
    assert matrix.truth_for(matrix.corpus_layout.original_name(syriac)) is not None


def test_a_missing_set_has_a_path_that_does_not_exist_so_the_skip_checks_skip(monkeypatch, tmp_path):
    monkeypatch.setenv(ENV_VAR, str(tmp_path))
    absent = set_or_absent("Nothing of this name")
    assert absent == tmp_path / "Nothing of this name"
    assert not absent.exists()

    folder = _set(tmp_path, "latin", "latin", "catmus-medieval-42-manuscripts", "Medieval Latin (MUFI) - Clm 13027")
    assert set_or_absent("Medieval Latin (MUFI) - Clm 13027") == folder
