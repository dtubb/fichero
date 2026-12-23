"""The stress catalogue guard (scripts/check_stress_catalogue.py, #8300 step 1.1)."""
from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "check_stress_catalogue.py"
_SPEC = importlib.util.spec_from_file_location("check_stress_catalogue", _SCRIPT)
guard = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(guard)

PAGES = ["p1", "p2", "p3"]
GOOD = {
    "id": "demo-set", "name": "Demo", "url": "https://example.org/demo", "status": "VERIFIED",
    "stress": {
        "cells": ["script.latn", "mix.marginalia"], "pin": "abc123", "pages": PAGES,
        "files": {p: {"path": f"{p}.xml", "sha256": "a" * 64} for p in PAGES},
        "licence_id": "CC-BY-4.0", "language": "lat", "script": "Latn", "direction": "ltr", "hand": "print",
        "doc_type": "register", "max_mb": 20,
        "convention": {f: "x" for f in guard.CONVENTION_FIELDS},
    },
}
TWIN = "## Candidates\n\n| id | name |\n|---|---|\n| demo-set | Demo |\n\n## Stress cells\n\n- `demo-set`\n"


def variant(**changes):
    e = copy.deepcopy(GOOD)
    for path, value in changes.items():
        node = e
        *head, last = path.split("__")
        for k in head:
            node = node[k]
        if value is None:
            node.pop(last, None)
        else:
            node[last] = value
    return e


def test_stress_rows_carry_pin_pages_hashes_and_convention():
    assert guard.judge_entry(GOOD) == []
    for change in ({"stress__pin": None}, {"stress__pages": PAGES[:2]}, {"stress__max_mb": None},
                   {"stress__convention__order": None}, {"stress__files": {p: {"sha256": "zz"} for p in PAGES}},
                   {"stress__cells": ["not a cell"]}):
        assert guard.judge_entry(variant(**change)), change


def test_unverified_or_unlicensed_row_fills_no_cell():
    assert any("VERIFIED" in p for p in guard.judge_entry(variant(status="UNVERIFIED")))
    assert any("allowed list" in p for p in guard.judge_entry(variant(stress__licence_id="CC-BY-NC-4.0")))
    assert any("private" in p for p in guard.judge_entry(variant(notes="from a private archive")))


def test_yaml_and_prose_twin_agree():
    assert guard.judge([GOOD], TWIN) == []
    assert any("not in the prose twin" in p for p in guard.judge([GOOD, {"id": "other"}], TWIN))
    assert any("not in the YAML" in p for p in guard.judge([], TWIN))
    assert any("Stress cells" in p for p in guard.judge([GOOD], TWIN.replace("- `demo-set`", "")))


def test_the_real_catalogue_passes(capsys):
    assert guard.main() == 0
