"""local.train.areas-run-at-once (#8567): what a running train keeps when another area lands on its tip. Pure: no processes."""
from __future__ import annotations

from fichero_builder import train_rebase as tr


SWIFT = tr.Rung("swift-tests", frozenset({"app/Fichero/A.swift", "app/Fichero/B.swift"}))
PY = tr.Rung("unit", frozenset({"app/src/a.py"}))
RUNGS = [SWIFT, PY]


def test_a_landing_outside_the_train_paths_reruns_nothing_and_keeps_every_green_rung():
    d = tr.decide(RUNGS, ["fichero-builder/fichero_builder/train.py"])
    assert d.restart is False and d.rerun == frozenset() and d.keep == frozenset({"swift-tests", "unit"})


def test_a_landed_swift_file_in_the_train_paths_reruns_only_the_swift_rung():
    d = tr.decide(RUNGS, ["app/Fichero/A.swift"])
    assert d.restart is False and d.rerun == frozenset({"swift-tests"}) and d.keep == frozenset({"unit"})


def test_a_landed_python_file_in_the_train_paths_reruns_only_the_python_rung():
    d = tr.decide(RUNGS, ["app/src/a.py", "fichero-builder/x.py"])
    assert d.restart is False and d.rerun == frozenset({"unit"}) and d.keep == frozenset({"swift-tests"})


def test_a_merge_conflict_restarts_every_rung_even_when_nothing_is_reached():
    d = tr.decide(RUNGS, ["fichero-builder/x.py"], merge_conflict=True)
    assert d.restart is True and d.rerun == frozenset({"swift-tests", "unit"}) and d.keep == frozenset()
    assert "conflict" in d.why


def test_a_red_guard_on_the_merge_restarts_every_rung():
    d = tr.decide(RUNGS, ["fichero-builder/x.py"], merge_red=True)
    assert d.restart is True and d.rerun == frozenset({"swift-tests", "unit"}) and d.keep == frozenset()
    assert "red" in d.why


def test_a_conflict_wins_over_a_red_merge_and_both_restart():
    d = tr.decide(RUNGS, [], merge_conflict=True, merge_red=True)
    assert d.restart is True and d.keep == frozenset()


def test_no_rungs_and_no_landing_is_a_clean_keep_of_nothing():
    d = tr.decide([], [])
    assert d.restart is False and d.rerun == frozenset() and d.keep == frozenset()
