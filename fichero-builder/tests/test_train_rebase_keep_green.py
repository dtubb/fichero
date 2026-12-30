"""#9182: a proven green survives a tip move that touches no file its rung reads; a touched selected test re-runs that rung only."""
from __future__ import annotations

import pytest

from dataclasses import replace

from fichero_builder import check_tool, journal, train_rebase as tr

TRAIN_FILES = frozenset({"app/src/a.py"})
PASSED = {"guards": {"name": "guards"}, "unit": {"name": "unit"}, "whole-tests": {"name": "whole-tests"}, "swift-tests": {"name": "swift-tests"}}


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    tr.train.CANCEL.pop("t1", None)


class Res:
    def __init__(self):
        self.result, self.why, self.bisect = "cancelled", "the tip moved", []


def _restart(landed):
    tr.PENDING["t1"] = (frozenset(landed), TRAIN_FILES)
    tr.train.CANCEL["t1"] = lambda: f"{tr.MOVED}: t0 landed in the app area"
    out = []
    merge = lambda heads: ("cand", {})  # noqa: E731
    tr.restart_on_tip(Res(), "t1", ["h"], dict(PASSED), lambda: (merge, lambda n, c: (True, "")), lambda r: out.append(r) or "ran", replace(check_tool.Config(), guard_glob="scripts/check_*.py"))
    return out[0]["passed"]


def test_a_tip_move_that_only_touches_docs_keeps_every_green_rung():
    assert _restart({"docs/contributor_manual/specs/x.md", "README.md"}) == PASSED


def test_a_tip_move_that_touches_a_selected_python_test_runs_the_python_rungs_only():
    kept = _restart({"fichero-builder/tests/test_x.py"})
    assert set(kept) == {"swift-tests"}
    assert set(_restart({"fichero-server/conftest.py"})) == {"swift-tests"}
    assert set(_restart({"fichero-server/foo_test.py"})) == {"swift-tests"}


def test_a_tip_move_that_touches_a_swift_test_source_runs_the_swift_rungs_only():
    assert set(_restart({"app/FicheroTests/XTests.swift"})) == {"guards", "unit", "whole-tests"}


def test_a_tip_move_that_touches_a_guard_script_runs_the_guards_only():
    kept = _restart({"scripts/check_x.py"})
    assert set(kept) == {"unit", "whole-tests", "swift-tests"}
