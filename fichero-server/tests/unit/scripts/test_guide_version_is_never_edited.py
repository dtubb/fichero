"""The guide ledger guard (#9564, `guides.data.versions-never-edited`): it fails on a planted edit and passes on the tree."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("check_guide_version", REPO_ROOT / "scripts" / "check_guide_version_is_never_edited.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

GUIDE = {"id": "g", "version": 1, "title": "G", "status": "shipped", "layer": "tradition", "suits": {"scripts": ["Latn"]},
         "sources": [{"id": "s", "reference": "R", "identifier": "https://example.org", "read": "pages"}],
         "abbreviations": [{"id": "r", "text": "t", "steps": ["read"], "citations": [{"kind": "literature", "source": "s", "locator": "p. 1"}]}]}


def _tree(tmp_path, guide=GUIDE):
    (tmp_path / "g.v1.yaml").write_text(yaml.safe_dump(guide), encoding="utf-8")
    (tmp_path / "ledger.json").write_text("{}", encoding="utf-8")
    guard.record(tmp_path, tmp_path / "ledger.json")
    return tmp_path, tmp_path / "ledger.json"


def test_the_tree_passes():
    assert guard.problems(guard.guides.GUIDES_DIR, guard.guides.GUIDES_DIR / "ledger.json") == []


def test_a_recorded_guide_passes_and_record_never_rewrites_an_entry(tmp_path):
    d, ledger = _tree(tmp_path)
    assert guard.problems(d, ledger) == []
    entry = json.loads(ledger.read_text())
    (d / "g.v1.yaml").write_text(yaml.safe_dump({**GUIDE, "title": "Other"}), encoding="utf-8")
    guard.record(d, ledger)
    assert json.loads(ledger.read_text()) == entry


def test_a_planted_edit_with_the_same_version_fails_naming_the_guide(tmp_path):
    d, ledger = _tree(tmp_path)
    (d / "g.v1.yaml").write_text(yaml.safe_dump({**GUIDE, "title": "Edited"}), encoding="utf-8")
    assert any("g@1" in p and "content changed" in p for p in guard.problems(d, ledger))


def test_a_ledger_entry_whose_guide_is_gone_fails(tmp_path):
    d, ledger = _tree(tmp_path)
    (d / "g.v1.yaml").unlink()
    assert any("g@1" in p and "no shipped guide" in p for p in guard.problems(d, ledger))


def test_a_shipped_guide_missing_from_the_ledger_fails(tmp_path):
    d, ledger = _tree(tmp_path)
    ledger.write_text("{}", encoding="utf-8")
    assert any("g@1" in p and "not in the ledger" in p for p in guard.problems(d, ledger))


def test_a_guide_that_does_not_load_fails_naming_the_file(tmp_path):
    d, ledger = _tree(tmp_path)
    (d / "g.v1.yaml").write_text(yaml.safe_dump({**GUIDE, "flavour": 1}), encoding="utf-8")
    assert any("g.v1.yaml" in p and "flavour" in p for p in guard.problems(d, ledger))


def test_the_guards_own_self_test_plants_each_defect_and_finds_it():
    assert guard.self_test() == []
