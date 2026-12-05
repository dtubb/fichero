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
    f.results = [Rung("unit", True, runner="imac")]  # the tip turns green: the area is free
    assert tip_watch.cycle(ON, f.env(), now=140 * 60) == "green" and tip_watch.held_areas() == set()
