"""local.train.areas-run-at-once (#8567): what a running train keeps when another area lands on its tip. Pure: no processes."""
from __future__ import annotations

import pytest

from fichero_builder import journal, train_rebase as tr


@pytest.fixture(autouse=True)
def _state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")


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


class Res:
    """A stand-in for train.Result: the fields the restart reads and writes."""
    def __init__(self):
        self.result, self.why, self.bisect = "cancelled", "the tip moved", ["cancelled 3 s in: the tip moved"]


def _runners(conflicts=None, guards=True):
    calls = []

    def merge(heads):
        calls.append(list(heads))
        return "new-tip-candidate", dict(conflicts or {})

    return (lambda: (merge, lambda cand: guards)), calls


def _run_again(out):
    def run(resume):
        out.append(resume)
        return "ran"
    return run


TRAIN_FILES = frozenset({"app/Fichero/A.swift", "app/src/a.py"})


def test_the_rungs_a_landing_reaches_are_the_train_files_of_their_kind():
    assert tr.reach_of("swift-tests", TRAIN_FILES) == frozenset({"app/Fichero/A.swift"})
    assert tr.reach_of("unit", TRAIN_FILES) == frozenset({"app/src/a.py"})
    assert tr.reach_of("security", TRAIN_FILES) == frozenset({"app/src/a.py"})
    assert tr.reach_of("ui", TRAIN_FILES) == frozenset({"app/Fichero/A.swift"})


def test_a_cancelled_train_with_no_pending_landing_is_returned_as_it_was():
    tr.PENDING.clear()
    res, out = Res(), []
    runners, calls = _runners()
    assert tr.restart_on_tip(res, "t1", ["h2"], {"unit": {"name": "unit"}}, runners, _run_again(out)) is res
    assert out == [] and calls == []


def test_an_overlapping_clean_landing_restarts_on_the_new_tip_with_the_unreached_rungs_passed():
    tr.PENDING["t1"] = (frozenset({"app/Fichero/A.swift"}), TRAIN_FILES)
    passed = {"swift-tests": {"name": "swift-tests"}, "unit": {"name": "unit"}}
    res, out = Res(), []
    runners, calls = _runners()
    assert tr.restart_on_tip(res, "t1", ["h2"], passed, runners, _run_again(out)) == "ran"
    assert calls == [["h2"]], "the train's own steps merge onto the tip as it is now"
    assert out == [{"candidate": "new-tip-candidate", "passed": {"unit": {"name": "unit"}}, "conflicts": {}}], "only the unreached rung is passed"
    assert "t1" not in tr.PENDING


def test_a_merge_conflict_on_the_new_tip_restarts_the_train_and_runs_nothing():
    tr.PENDING["t1"] = (frozenset({"app/Fichero/A.swift"}), TRAIN_FILES)
    res, out = Res(), []
    runners, _calls = _runners(conflicts={"h2": "conflict in h2"})
    assert tr.restart_on_tip(res, "t1", ["h2"], {"unit": {"name": "unit"}}, runners, _run_again(out)) is res
    assert out == [] and "conflict" in res.why


def test_a_red_guard_on_the_merge_restarts_the_train_and_runs_nothing():
    tr.PENDING["t1"] = (frozenset({"app/Fichero/A.swift"}), TRAIN_FILES)
    res, out = Res(), []
    runners, _calls = _runners(guards=False)
    assert tr.restart_on_tip(res, "t1", ["h2"], {"unit": {"name": "unit"}}, runners, _run_again(out)) is res
    assert out == [] and "red" in res.why


def test_an_unreadable_landing_restarts_with_no_rung_kept():
    tr.PENDING["t1"] = (frozenset(), None)
    res, out = Res(), []
    runners, calls = _runners()
    assert tr.restart_on_tip(res, "t1", ["h2"], {"unit": {"name": "unit"}}, runners, _run_again(out)) is res
    assert out == [] and calls == []


def test_a_shared_project_file_reaches_both_the_swift_and_the_python_rungs():
    files = TRAIN_FILES | {"app/Fichero.xcodeproj/project.pbxproj", "app/data/fixture.json"}
    assert "app/Fichero.xcodeproj/project.pbxproj" in tr.reach_of("build", files) and "app/data/fixture.json" in tr.reach_of("swift-tests", files)
    assert "app/data/fixture.json" in tr.reach_of("whole-tests", files) and "app/Fichero/A.swift" not in tr.reach_of("whole-tests", files)


def test_a_run_that_did_not_end_cancelled_is_never_restarted():
    tr.PENDING["t1"] = (frozenset({"app/Fichero/A.swift"}), TRAIN_FILES)
    res, out = Res(), []
    res.result = "green"
    runners, calls = _runners()
    assert tr.restart_on_tip(res, "t1", ["h2"], {"unit": {"name": "unit"}}, runners, _run_again(out)) is res
    assert out == [] and calls == [] and "t1" not in tr.PENDING
