"""local.tip.watch-runs-everything: the watch's decisions, over fakes of the runners."""
import tomllib

import pytest

from fichero_builder import journal, tip_watch, train
from fichero_builder.tip_watch import Cfg, Env, Rung

ON = Cfg(every_min=60)


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)


class Fake:
    def __init__(self, tip="t1", results=None, rerun=None):
        self.tip_sha, self.results, self.rerun_res = tip, results or [Rung("unit", True, runner="imac")], rerun
        self.rows, self.alerts, self.held, self.fixes, self.reverts, self.runs = [], [], [], [], [], 0

    def env(self) -> Env:
        def run_all(sha, last):
            self.runs += 1
            return self.results

        return Env(tip=lambda: self.tip_sha, run_all=run_all, rerun=lambda sha, n: self.rerun_res or Rung(n, False, ("c",), "imac"),
                   bisect=lambda a, b, r: {"step": "s3", "lane": "L", "area": "app", "landing": "x3", "exposed": ["x1", "x2", "x3"]},
                   hold=self.held.append, file_fix=lambda c, r, cs: self.fixes.append(c) or "tip-fix-s3",
                   revert_step=lambda c, f: self.reverts.append(c) or "tip-revert-s3", alert=self.alerts.append,
                   row=lambda event, **f: self.rows.append({"event": event, **f}))


def test_a_seeded_break_is_named_in_one_cycle_with_an_escape_row_and_its_area_held():
    tip_watch.write({"last_green": "g0"})
    f = Fake(results=[Rung("unit", True, runner="imac"), Rung("whole-tests", False, ("t::a",), "imac")])
    assert tip_watch.cycle(ON, f.env(), now=1000) == "escape"
    esc = next(r for r in f.rows if r["event"] == "escape")
    assert (esc["step"], esc["rung"], esc["cases"], esc["landings_exposed"]) == ("s3", "whole-tests", ["t::a"], ["x1", "x2", "x3"])
    assert f.held == ["app"] and tip_watch.held_areas() == {"app"} and f.fixes
    assert any("OPEN escape" in x for x in tip_watch.status_lines(1000, f.rows))


def test_a_flaky_case_red_once_and_green_on_the_rerun_writes_no_escape():
    f = Fake(results=[Rung("unit", False, ("t::a",), "imac")], rerun=Rung("unit", True, runner="imac"))
    assert tip_watch.cycle(ON, f.env(), now=1000) == "flaky"
    assert not [r for r in f.rows if r["event"] == "escape"] and [r for r in f.rows if r["event"] == "tip-watch-flaky"]
    assert tip_watch.read()["last_green"] == "t1"


def test_an_unmoved_tip_starts_no_run_and_no_watch_row_has_runner_localhost():
    f = Fake(results=[Rung("unit", True, runner="localhost")])
    assert tip_watch.cycle(ON, f.env(), now=1) == "not-run"  # a localhost result is not a result
    f2 = Fake(results=[Rung("unit", True, runner="imac")])
    assert tip_watch.cycle(ON, f2.env(), now=2) == "green"
    assert tip_watch.cycle(ON, f2.env(), now=3) == "unmoved" and f2.runs == 1
    assert all(x["runner"] != "localhost" or x["ok"] is None for r in f.rows + f2.rows if r["event"] == "tip-watch" for x in r["rungs"])


def test_a_watch_without_a_build_slot_is_not_run_and_last_green_does_not_move():
    f = Fake(results=[Rung("unit", True, runner="imac"), Rung("build", None, why="no build slot in one cycle")])
    assert tip_watch.cycle(ON, f.env(), now=1) == "not-run"
    assert "last_green" not in tip_watch.read()


def test_tip_with_the_watch_off_is_refused_at_load():
    with pytest.raises(ValueError, match="every_min"):
        train.load(tomllib.loads('[train]\nsecurity_perf = "tip"\n'))
    with pytest.raises(ValueError, match="every_min"):
        train.load(tomllib.loads('[train]\nsecurity_perf = "tip"\n[tip]\nevery_min = 0\n'))
    assert train.load(tomllib.loads('[train]\nsecurity_perf = "tip"\n[tip]\nevery_min = 60\n')).scans_at_tip
    old = train.load(tomllib.loads("[train]\nsecurity_perf = true\n"))
    assert old.security_perf and not old.scans_at_tip  # the key off: today's behaviour
    assert tip_watch.cycle(Cfg(0), Fake().env(), now=1) == "off"


def test_two_not_run_cycles_put_security_and_perf_back_on_the_train_with_one_alert():
    f = Fake(results=[Rung("build", None, why="no slot")])
    assert not tip_watch.scans_on_train(False, True)
    tip_watch.cycle(ON, f.env(), now=1)
    assert not tip_watch.scans_on_train(False, True) and not f.alerts
    tip_watch.cycle(ON, f.env(), now=2)
    assert tip_watch.scans_on_train(False, True) and len(f.alerts) == 1
    tip_watch.cycle(ON, f.env(), now=3)
    assert len(f.alerts) == 1  # one alert, not one per cycle
    f.results = [Rung("unit", True, runner="imac")]
    tip_watch.cycle(ON, f.env(), now=4)
    assert not tip_watch.scans_on_train(False, True)  # a full green restores it


def test_a_fix_not_green_in_120_min_boards_a_revert_first_and_alerts_once():
    f = Fake(results=[Rung("unit", False, ("t::a",), "imac")])
    assert tip_watch.cycle(ON, f.env(), now=0) == "escape"
    assert tip_watch.cycle(ON, f.env(), now=60 * 60) == "waiting" and not f.reverts
    assert tip_watch.cycle(ON, f.env(), now=121 * 60) == "waiting" and len(f.reverts) == 1
    assert tip_watch.cycle(ON, f.env(), now=130 * 60) == "waiting" and len(f.reverts) == 1
    assert len([a for a in f.alerts if "revert" in a]) == 1
    f.results, f.tip_sha = [Rung("unit", True, runner="imac")], "t2"  # a fix landed and the tip turns green: the area is free
    assert tip_watch.cycle(ON, f.env(), now=140 * 60) == "green" and tip_watch.held_areas() == set()


def test_an_open_escape_runs_no_rung_while_the_tip_has_not_moved_and_a_localhost_green_does_not_close_it():
    tip_watch.write({"last_green": "g0"})
    f = Fake(results=[Rung("unit", False, ("t::a",), "imac")])
    tip_watch.cycle(ON, f.env(), now=0)
    runs = f.runs
    assert tip_watch.cycle(ON, f.env(), now=3600 * 5) == "waiting" and f.runs == runs  # same sha: nothing to run
    f.tip_sha, f.results = "t2", [Rung("unit", True, runner="localhost")]
    assert tip_watch.cycle(ON, f.env(), now=3600 * 6) == "waiting" and tip_watch.held_areas() == {"app"}
    assert tip_watch.read()["escape"]


def test_wake_honours_the_interval_after_a_not_run_and_the_revert_clock_without_running_a_rung():
    f = Fake(results=[Rung("build", None, why="no slot")])
    tip_watch.cycle(ON, f.env(), now=1000)
    assert not tip_watch.wake(ON, 1000 + 60) and tip_watch.wake(ON, 1000 + 3600) and not tip_watch.wake(Cfg(0), 1e9)
    g = Fake(results=[Rung("unit", False, ("c",), "imac")])
    tip_watch.write({})
    tip_watch.cycle(ON, g.env(), now=10_000)
    assert not tip_watch.wake(ON, 10_000 + 3000) and tip_watch.wake(ON, 10_000 + 121 * 60 - 3600 + 3600)


def test_no_last_green_files_the_escape_against_the_tip_without_a_bisect():
    f = Fake(results=[Rung("unit", False, ("c",), "imac")])
    env = f.env()
    env.bisect = lambda *a: pytest.fail("the whole history is not bisected")
    assert tip_watch.cycle(ON, env, now=1) == "escape"
    assert tip_watch.read()["escape"]["landings_exposed"] == ["t1"]


def test_first_red_finds_the_break_seeded_in_the_third_of_five_landings_and_the_step_is_named_from_the_message():
    landings, probes = ["l1", "l2", "l3", "l4", "l5"], []

    def red(x):
        probes.append(x)
        return landings.index(x) >= 2

    assert tip_watch.first_red(landings, red) == 2 and len(probes) <= 3
    assert tip_watch.step_of("train: merge of lane/s3-fix and s3", ["s3", "s3-fix", "s9"]) == "s3-fix"
    assert tip_watch.step_of("unrelated", ["s3"]) == ""


def _whole_green(sha="g0"):
    (journal.STATE / "tip-green.json").write_text('{"sha": "%s", "time": 1, "counts": {}}' % sha)


def test_the_whole_suite_rung_red_is_one_escape_with_a_tip_row_and_a_tip_green_file_only_from_a_green():
    tip_watch.write({"last_green": "g0"})
    _whole_green()
    f = Fake(results=[Rung("unit", True, runner="imac"), Rung(tip_watch.WHOLE, False, ("t/test_a.py::test_x",), "imac", counts={"passed": 99, "failed": 1})])
    assert tip_watch.cycle(ON, f.env(), now=1000) == "escape"
    tip = next(r for r in f.rows if r["event"] == "tip")
    assert (tip["sha"], tip["ok"], tip["reds"], tip["new"], tip["counts"]) == ("t1", False, ["t/test_a.py::test_x"], ["t/test_a.py::test_x"], {"passed": 99, "failed": 1})
    assert tip_watch.read()["reds"] == ["t/test_a.py::test_x"]


def test_the_tip_row_marks_a_case_red_at_the_previous_cycle_as_not_new_and_a_green_tip_writes_tip_green_json():
    tip_watch.write({"last_green": "g0", "reds": ["t/test_a.py::test_x"]})
    f = Fake(results=[Rung(tip_watch.WHOLE, False, ("t/test_a.py::test_x", "t/test_b.py::test_y"), "imac")])
    tip_watch.cycle(ON, f.env(), now=1000)
    assert next(r for r in f.rows if r["event"] == "tip")["new"] == ["t/test_b.py::test_y"]
    g = Fake(tip="t2", results=[Rung(tip_watch.WHOLE, True, (), "imac", counts={"passed": 100, "failed": 0})])
    tip_watch.write({})
    assert tip_watch.cycle(ON, g.env(), now=2000) == "green"
    import json
    assert json.loads((journal.STATE / "tip-green.json").read_text()) == {"sha": "t2", "time": 2000, "counts": {"passed": 100, "failed": 0}}
    assert tip_watch.read()["reds"] == []


def test_the_whole_suite_rung_reads_cases_and_counts_and_is_bisected_with_one_probe_per_landing():
    calls = []
    out = "===== suite: the whole failure output =====\nFAILED tests/unit/test_a.py::test_x - assert 0\n1 failed, 99 passed in 5s\n"
    rung = tip_watch.whole_rung(lambda sha: (calls.append(("whole", sha)) or (1, out)), "imac", "tipsha")
    assert (rung.name, rung.ok, rung.cases, rung.runner, rung.counts) == (tip_watch.WHOLE, False, ("tests/unit/test_a.py::test_x",), "imac", {"passed": 99, "failed": 1})
    probe = lambda sha, c: calls.append(("probe", sha, c)) or sha in ("l2", "l3")  # noqa: E731
    assert tip_watch.whole_is_red(probe, lambda sha: (0, ""), rung.cases)("l2") is True
    assert ("probe", "l2", "tests/unit/test_a.py::test_x") in calls and ("whole", "l2") not in calls
    assert tip_watch.first_red(["l1", "l2", "l3"], tip_watch.whole_is_red(probe, lambda sha: (0, ""), rung.cases)) == 1
    assert tip_watch.whole_is_red(None, lambda sha: (1, "x"), ("c",))("l1") is True, "no probe: the whole suite runs at each landing"
    assert tip_watch.whole_rung(lambda sha: (1, "guard x failed\n"), "imac", "t").cases == ("verify-all --full",)


def test_a_whole_suite_red_with_no_whole_green_or_only_base_reds_holds_nothing_and_reverts_nothing():
    f = Fake(results=[Rung(tip_watch.WHOLE, False, ("t/test_a.py::test_x",), "imac")])
    env = f.env()
    env.bisect = lambda *a: pytest.fail("no landing is blamed for a red the whole rung never saw green")
    tip_watch.write({"last_green": "g0"})  # a green the whole rung never checked
    assert tip_watch.cycle(ON, env, now=1) == "known-red"
    assert not f.held and not f.fixes and "escape" not in tip_watch.read() and len(f.alerts) == 1
    tip_watch.write({**tip_watch.read(), "watched": "old"})
    assert tip_watch.cycle(ON, env, now=2) == "known-red" and len(f.alerts) == 1, "one alert, not one per cycle"
    _whole_green()
    (journal.STATE / "pytest-base-reds.json").write_text('{"t/test_a.py::test_x": {}}')
    tip_watch.write({"last_green": "g0", "watched": "old"})
    assert tip_watch.cycle(ON, env, now=3) == "green" and not f.held and not f.fixes and not f.reverts
    assert tip_watch.held_areas() == set()


def test_a_new_whole_suite_red_whose_first_cycle_lost_its_rerun_runner_opens_the_escape_on_the_next_cycle():
    tip_watch.write({"last_green": "g0"})
    _whole_green()
    red = Rung(tip_watch.WHOLE, False, ("t/test_a.py::test_x",), "imac")
    f = Fake(results=[red], rerun=Rung(tip_watch.WHOLE, None, (), "", "runner lost"))
    assert tip_watch.cycle(ON, f.env(), now=1) == "not-run" and not f.held
    f.rerun_res = Rung(tip_watch.WHOLE, False, ("t/test_a.py::test_x",), "imac")
    assert tip_watch.cycle(ON, f.env(), now=2) == "escape" and f.held == ["app"] and f.fixes


def test_a_whole_suite_rung_red_only_on_known_base_reds_is_green_for_the_tip_and_runs_no_rerun_and_closes_an_open_escape():
    (journal.STATE / "pytest-base-reds.json").write_text('{"t/test_a.py::test_x": {}}')
    base = Rung(tip_watch.WHOLE, False, ("t/test_a.py::test_x",), "imac")
    f = Fake(results=[Rung("unit", True, runner="imac"), base], rerun=Rung("unit", None))
    assert tip_watch.cycle(ON, f.env(), now=1) == "green" and tip_watch.read()["last_green"] == "t1"
    assert (journal.STATE / "tip-green.json").exists()
    tip_watch.write({"last_green": "g0", "escape": {"step": "s", "rung": "unit", "cases": [], "area": "app", "lane": "L", "sha": "t0", "at": 1, "landing": "x"}})
    g = Fake(tip="t2", results=[Rung("unit", True, runner="imac"), Rung(tip_watch.WHOLE, False, ("t/test_a.py::test_x",), "imac")])
    assert tip_watch.cycle(ON, g.env(), now=10_000) == "green" and tip_watch.held_areas() == set()


def test_the_bisect_probes_a_new_red_never_a_base_red_that_sorts_first_and_a_flaky_new_red_beside_a_base_red_ends_flaky():
    (journal.STATE / "pytest-base-reds.json").write_text('{"a/test_base.py::test_b": {}}')
    probed = []
    red_at = lambda sha, case: probed.append(case) or (case != "a/test_base.py::test_b" and sha >= "l2")  # noqa: E731
    cases = ("a/test_base.py::test_b", "z/test_new.py::test_n")
    is_red = tip_watch.whole_is_red(red_at, lambda sha: (0, ""), cases)
    assert tip_watch.first_red(["l1", "l2", "l3"], is_red) == 1 and set(probed) == {"z/test_new.py::test_n"}
    tip_watch.write({"last_green": "g0"})
    _whole_green()
    f = Fake(results=[Rung(tip_watch.WHOLE, False, cases, "imac")], rerun=Rung(tip_watch.WHOLE, False, ("a/test_base.py::test_b",), "imac"))
    assert tip_watch.cycle(ON, f.env(), now=1) == "flaky" and not f.held and not f.fixes


BASE_CASE = "t/test_a.py::test_x"
GUARD_RED = (f"RED   guard-x: 1 s: failed\nRED   suite: 2 s: 1 failed\n\n===== guard-x: the whole failure output =====\nguard x failed\n"
             f"\n===== suite: the whole failure output =====\nFAILED {BASE_CASE} - assert 0\n")


def test_a_red_guard_beside_a_base_red_is_red_and_only_base_reds_are_green():
    (journal.STATE / "pytest-base-reds.json").write_text(f'{{"{BASE_CASE}": {{}}}}')
    only_base = f"RED   suite: 2 s: 1 failed\n\n===== suite: the whole failure output =====\nFAILED {BASE_CASE} - assert 0\n"
    red = tip_watch.whole_rung(lambda sha: (1, GUARD_RED), "imac", "t")
    assert tip_watch._new_whole_cases(red) == ("verify-all --full",)
    assert tip_watch.tolerated([red])[0].ok is False
    green = tip_watch.whole_rung(lambda sha: (1, only_base), "imac", "t")
    assert tip_watch.tolerated([green])[0].ok is True
    f = Fake(results=[tip_watch.whole_rung(lambda sha: (1, GUARD_RED), "imac", "t")], rerun=tip_watch.whole_rung(lambda sha: (1, GUARD_RED), "imac", "t"))
    tip_watch.write({"last_green": "g0"})
    assert tip_watch.cycle(ON, f.env(), now=1) != "green" and not (journal.STATE / "tip-green.json").exists()
    assert tip_watch.read()["last_green"] == "g0"


def test_the_bisect_without_a_probe_judges_a_landing_by_new_reds_only():
    (journal.STATE / "pytest-base-reds.json").write_text(f'{{"{BASE_CASE}": {{}}}}')
    only_base = f"FAILED {BASE_CASE} - assert 0\n\n===== suite: the whole failure output =====\nFAILED {BASE_CASE} - assert 0\n"
    assert tip_watch.whole_is_red(None, lambda sha: (1, only_base), ())("l1") is False
    assert tip_watch.whole_is_red(None, lambda sha: (1, GUARD_RED), ())("l1") is True
