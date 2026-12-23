"""The test corpus index tool (#8327). Spec: docs/contributor_manual/specs/testing/test-corpus.md. Sets are built in a temporary folder."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import yaml

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "test_corpus_index.py"
_SPEC = importlib.util.spec_from_file_location("test_corpus_index", _SCRIPT)
assert _SPEC and _SPEC.loader
idx = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = idx
_SPEC.loader.exec_module(idx)  # type: ignore[attr-defined]


def _set(**over):
    d = {"id": "es-bills", "title": "Spanish bills", "suits": {"languages": ["es", "la"], "scripts": ["Latn"],
         "material": ["handwriting"], "period": [1701, 1705]}, "layout": {"direction": ["ltr"]},
         "ground_truth": {"level": "line", "formats": ["pagexml"], "tool": "Transkribus", "checked": True},
         "licence": "CC-BY-4.0", "use": ["test", "train"], "split": "test", "added": "2026-12-21"}
    d.update(over)
    return d


def _make(corpus: Path, folder: str, data: dict | None) -> None:
    (corpus / folder).mkdir(parents=True)
    if data is not None:
        (corpus / folder / "set.yaml").write_text(yaml.safe_dump(data))


def test_valid_set_is_indexed_with_links(tmp_path):
    _make(tmp_path, "Spanish - bills", _set())
    assert idx.main(["x", str(tmp_path)]) == 0
    assert "Spanish - bills" in (tmp_path / "INDEX.md").read_text()
    for view in ("script/Latn", "language/es", "language/la", "material/handwriting", "direction/ltr",
                 "format/pagexml", "period/1700-1799"):
        link = tmp_path / "by" / view / "Spanish - bills"
        assert link.is_symlink() and (link / "set.yaml").is_file(), view


def test_by_links_are_replaced_not_stale(tmp_path):
    _make(tmp_path, "A", _set())
    idx.main(["x", str(tmp_path)])
    (tmp_path / "A" / "set.yaml").write_text(yaml.safe_dump(_set(suits={**_set()["suits"], "scripts": ["Grek"]})))
    assert idx.main(["x", str(tmp_path)]) == 0
    assert not (tmp_path / "by" / "script" / "Latn").exists()
    assert (tmp_path / "by" / "script" / "Grek" / "A").is_symlink()


def test_missing_set_yaml_fails_and_writes_nothing(tmp_path, capsys):
    _make(tmp_path, "Bare", None)
    assert idx.main(["x", str(tmp_path)]) == 1
    assert "Bare: no set.yaml" in capsys.readouterr().err
    assert not (tmp_path / "INDEX.md").exists()


def test_missing_key_fails(tmp_path, capsys):
    bad = _set()
    del bad["licence"]
    _make(tmp_path, "A", bad)
    assert idx.main(["x", str(tmp_path)]) == 1
    assert "licence" in capsys.readouterr().err


def test_unknown_script_code_fails(tmp_path, capsys):
    _make(tmp_path, "A", _set(suits={**_set()["suits"], "scripts": ["Qqqq"]}))
    assert idx.main(["x", str(tmp_path)]) == 1
    assert "unknown ISO 15924 code 'Qqqq'" in capsys.readouterr().err


def test_licence_rules(tmp_path, capsys):
    _make(tmp_path, "A", _set(licence="research-only"))
    _make(tmp_path, "B", _set(id="b", licence="owner-private", use=["publish"]))
    _make(tmp_path, "C", _set(id="c", ground_truth={"level": "line", "formats": ["pagexml"], "checked": False}))
    assert idx.main(["x", str(tmp_path)]) == 1
    err = capsys.readouterr().err
    assert "research-only set is test only" in err
    assert "never published" in err
    assert "ground truth is not checked" in err


def test_gaps_list_what_no_checked_set_meets(tmp_path):
    _make(tmp_path, "A", _set())
    idx.main(["x", str(tmp_path)])
    gaps = (tmp_path / "GAPS.md").read_text()
    assert "script: Arab" in gaps and "material: early print" in gaps and "direction: rtl" in gaps
    assert "script: Latn" not in gaps
    assert "format: pagexml from a second tool" in gaps


def test_by_ignores_its_own_output_on_a_second_run(tmp_path):
    _make(tmp_path, "A", _set())
    idx.main(["x", str(tmp_path)])
    assert idx.main(["x", str(tmp_path)]) == 0
