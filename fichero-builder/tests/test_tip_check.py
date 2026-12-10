"""local.tip.check-the-whole-suite (#7410): the tip check's cycle with fakes: nothing runs, bisects or queues for real."""
from __future__ import annotations

import json

import pytest

from fichero_builder import journal, queue, tip_check

RED = "FAILED tests/unit/test_a.py::test_x - assert 0\nE assert 0 in test_x\n1 failed, 99 passed in 5s\n"
GREEN = "100 passed in 5s\n"
CASE = "tests/unit/test_a.py::test_x"


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


class Fake:
    """landings l1 l2 l3: the test fails from l2 on, and l2's step is owned by lane-1 unless `owner` says otherwise."""
    def __init__(self, outs, owner=("step-1", "lane-1")):
        self.outs, self.ran, self.filed, self.alerts, self.rows, self.probes, self.owner = list(outs), [], [], [], [], [], owner

    def env(self, tip="t1"):
        def run(sha):
            self.ran.append(sha)
            r = self.outs.pop(0)
            if isinstance(r, Exception):
                raise r
            return r

        def fails(sha, case):
            self.probes.append(sha)
            return sha in ("l2", "l3")
        return tip_check.Env(tip=lambda: tip, run=run, fails=fails, landings=lambda last, t: ["l1", "l2", "l3"],
                             owner=lambda sha: self.owner, file_step=lambda c, kind, text: (self.filed.append((c, kind, text)), "tip-fix-x")[1],
                             alert=self.alerts.append, row=lambda e, **f: self.rows.append((e, f)))


def test_a_green_tip_records_its_sha_and_counts_and_waits_three_hours(state):
    f = Fake([(0, GREEN)])
    assert tip_check.cycle(f.env(), now=1000) == "green"
    assert json.loads((journal.STATE / "tip-green.json").read_text()) == {"sha": "t1", "time": 1000, "counts": {"passed": 100, "failed": 0}}
    assert tip_check.cycle(f.env(), now=1000 + tip_check.EVERY_S - 1) == "wait" and f.ran == ["t1"]
    assert tip_check.wake(1000 + tip_check.EVERY_S) and not tip_check.wake(1001)


def test_a_new_red_is_bisected_to_its_landing_and_sent_to_the_lane_that_owns_it(state):
    tip_check.write(tip_check.STATE, {"last_green": "g0"})
    f = Fake([(1, RED)])
    assert tip_check.cycle(f.env(), now=10_000) == "red"
    (culprit, kind, text), = f.filed
    assert culprit == {"lane": "lane-1", "step": "step-1", "landing": "l2"} and kind.startswith("fix-") and CASE in text
    assert "l2" in text and "assert 0" in text and not f.alerts
    assert f.probes == ["l2", "l1"] and not (journal.STATE / "tip-green.json").exists()


def test_a_red_that_was_already_red_at_the_previous_check_is_not_filed_again(state):
    tip_check.write(tip_check.STATE, {"last_green": "g0"})
    f = Fake([(1, RED), (1, RED)])
    tip_check.cycle(f.env(), now=10_000)
    tip_check.cycle(f.env(), now=10_000 + tip_check.EVERY_S)
    assert len(f.filed) == 1 and [r[1]["new"] for r in f.rows if r[0] == "tip"] == [[CASE], []]


def test_a_red_no_lane_owns_is_an_alert(state):
    tip_check.write(tip_check.STATE, {"last_green": "g0"})
    f = Fake([(1, RED)], owner=("", ""))
    assert tip_check.cycle(f.env(), now=10_000) == "red" and not f.filed and "no lane" in f.alerts[0] and CASE in f.alerts[0]


def test_a_run_that_fails_with_no_test_named_is_one_alert_and_is_never_bisected(state):
    f = Fake([(1, "guard x failed\n")])
    assert tip_check.cycle(f.env(), now=10_000) == "red" and f.probes == [] and "no test named" in f.alerts[0] and not f.filed


def test_a_runner_that_cannot_run_is_red_with_its_reason(state):
    f = Fake([OSError("ssh down")])
    assert tip_check.cycle(f.env(), now=10_000) == "red" and "ssh down" in f.alerts[0]


def test_the_loop_starts_one_check_at_a_time_and_only_when_due(state, monkeypatch):
    started = []
    monkeypatch.setattr(tip_check, "cycle", lambda env: started.append(1))
    p = queue.Procs.__new__(queue.Procs)
    p.tip_check_env = lambda: None
    queue.tip_check_tick(p)
    queue.TIP_CHECK_THREAD[0].join()
    assert started == [1]
    tip_check.write(tip_check.STATE, {"at": 1e12})
    queue.tip_check_tick(p)
    assert started == [1]
