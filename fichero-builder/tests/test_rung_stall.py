"""#9096: a train rung with no progress and no live child process for its limit is logged as stuck, ended, its locks released and
run again once, then alerted; the hourly report lists the stall minutes per train. (train-20261228-124553: silent 30+ min after
its Swift canary, only a loop restart moved it.)"""
from __future__ import annotations

import threading
import time

from fichero_builder import health, journal, rung_stall, train


def _idle(ev):
    while not ev.is_set():  # Python code, not one C call: the monitor's exception lands between sleeps
        time.sleep(0.01)


def _rows(event="rung-watch"):
    return [r for r in journal.read() if r.get("event") == event]


def test_a_rung_that_sleeps_without_a_child_is_ended_and_run_again_once_and_the_stall_is_journaled(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    stuck, calls = threading.Event(), []

    def rung(name, cand, **kw):
        calls.append(name)
        if len(calls) == 1:
            _idle(stuck)  # the canary's silence: no output, no child
            return False, "ended"
        return True, "ok"
    got = rung_stall.supervise(rung, "swift-tests", "cand", tid="t1", limit=0.2, poll_s=0.02, kids=lambda: 0)
    stuck.set()
    assert got == (True, "ok") and calls == ["swift-tests", "swift-tests"]
    row = next(r for r in _rows() if r.get("state") == "stalled")
    assert (row["id"], row["rung"], row["retry"]) == ("t1", "swift-tests", True) and row["stall_s"] >= 0.2


def test_a_rung_with_a_live_child_is_never_stalled(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    got = rung_stall.supervise(lambda n, c, **kw: (time.sleep(0.5), (True, "ok"))[1], "build", "c", tid="t1", limit=0.1, poll_s=0.02, kids=lambda: 2)
    assert got == (True, "ok") and not [r for r in _rows() if r.get("state") == "stalled"]


def test_a_second_stall_alerts_and_holds_the_rung(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    stuck = threading.Event()
    got = rung_stall.supervise(lambda n, c, **kw: (_idle(stuck), (True, "late"))[1], "build", "c", tid="t1", limit=0.1, poll_s=0.02, kids=lambda: 0)
    stuck.set()
    assert got[0] is None and "stalled twice" in got[1], "held: the train ends instead of waiting on a silent rung"
    assert len([r for r in _rows() if r.get("state") == "stalled"]) == 2
    assert any("build" in r.get("what", "") for r in _rows("alert"))


def test_a_stalled_rung_releases_the_locks_it_held_by_unwinding(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    stuck, calls = threading.Event(), []

    def rung(name, cand, **kw):
        calls.append(1)
        with journal.Lock("build", what="swift-canary"):
            if len(calls) == 1:
                _idle(stuck)
        return True, "ok"
    got = rung_stall.supervise(rung, "swift-tests", "c", tid="t1", limit=0.2, poll_s=0.02, kids=lambda: 0)
    stuck.set()
    assert got == (True, "ok"), "the second run took the build lock the first still held"


def test_the_limit_is_three_times_the_rungs_p90_and_never_under_the_floor():
    ts = lambda i: f"2026-12-28T10:{i:02d}:00"  # noqa: E731
    rows = [{"event": "activity", "state": "rung", "rung": "unit", "seconds": 1000, "ts": ts(i)} for i in range(10)]
    assert rung_stall.limit_s(rows, "unit") == 3000
    assert rung_stall.limit_s(rows, "build") == rung_stall.FLOOR_S, "no durations: the floor"


def test_the_hourly_report_lists_stall_minutes_per_train():
    rs = [{"event": "rung-watch", "state": "stalled", "id": "t1", "rung": "swift-tests", "stall_s": 1200},
          {"event": "rung-watch", "state": "stalled", "id": "t1", "rung": "swift-tests", "stall_s": 600}]
    assert rung_stall.stall_minutes(rs) == {"t1": 30.0}
    c = health.compute(rs, [], time.time(), 1.0)
    assert c["stall_min"] == {"t1": 30.0} and any("t1" in f and "30" in f for f in c["flags"])
    assert "stalled" in health.text(c) and "t1 30" in health.text(c)


def test_run_train_supervises_each_rung(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(rung_stall, "FLOOR_S", 0.2)
    monkeypatch.setattr(rung_stall, "POLL_S", 0.02)
    monkeypatch.setattr(rung_stall, "children", lambda: 0)
    stuck, calls = threading.Event(), []

    def rung(name, cand, only=(), retry=False):
        calls.append(name)
        if len(calls) == 1:
            _idle(stuck)
        return True, "ok"
    r = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: ["unit"], tid="t9")
    stuck.set()
    assert r.result == "green" and calls == ["unit", "unit"]
    assert rung_stall.stall_minutes(journal.read()) == {"t9": round(next(x for x in _rows() if x.get("state") == "stalled")["stall_s"] / 60, 1)}


def test_a_rung_waiting_on_a_held_lock_with_no_child_is_not_stalled(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(journal.Lock, "WARN_S", 0)  # the wait writes its `waiting` row (a nested journal Lock) while it goes on
    holder = journal.Lock("build", what="owner")
    holder.__enter__()
    threading.Timer(2.5, lambda: holder.__exit__(None, None, None)).start()  # the wait polls once a second: longer than the 1 s limit

    def rung(name, cand, **kw):
        with journal.Lock("build", what="train"):
            return True, "ok"
    got = rung_stall.supervise(rung, "build", "c", tid="t1", limit=1.0, poll_s=0.05, kids=lambda: 0)
    assert got == (True, "ok") and not [r for r in _rows() if r.get("state") == "stalled"]


def test_an_exception_landing_inside_lock_acquisition_leaks_no_flock(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)

    def boom(*a):
        raise rung_stall.Stalled
    monkeypatch.setattr(journal.os, "ftruncate", boom)  # after flock succeeded, before __enter__ returns
    try:
        journal.Lock("build", what="x").__enter__()
    except rung_stall.Stalled:
        pass
    monkeypatch.undo()
    monkeypatch.setattr(journal, "STATE", tmp_path)
    again = journal.Lock("build", wait=False).__enter__()  # BlockingIOError if the flock leaked
    again.__exit__(None, None, None)
    assert threading.get_ident() not in journal.ACQUIRING


_REAL_LOCK = threading.Lock


class _LateStall:
    """A lock whose first entry raises Stalled: the monitor's exception landing as the rung ends."""
    def __init__(self):
        self.real, self.fired = _REAL_LOCK(), False

    def __enter__(self):
        if not self.fired:
            self.fired = True
            raise rung_stall.Stalled
        return self.real.__enter__()

    def __exit__(self, *a):
        return self.real.__exit__(*a)


def test_a_stalled_landing_as_the_rung_ends_neither_replaces_its_exception_nor_reruns_a_passed_rung(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    made = []
    monkeypatch.setattr(threading, "Lock", lambda: _REAL_LOCK() if made else made.append(1) or _LateStall())  # only _once's own lock (made first)
    calls = []
    got = rung_stall.supervise(lambda n, c, **kw: (monkeypatch.setattr(threading, "Lock", _REAL_LOCK), calls.append(1), (True, "ok"))[2], "build", "c", tid="t1", limit=60, poll_s=0.02, kids=lambda: 1)
    assert got == (True, "ok") and calls == [1]
    try:
        rung_stall.supervise(lambda n, c, **kw: 1 / 0, "build", "c", tid="t1", limit=60, poll_s=0.02, kids=lambda: 1)
    except ZeroDivisionError:
        return
    raise AssertionError("the rung's own exception must propagate")


def test_children_counts_descendants_from_the_queue_process_table_without_the_listing_itself(monkeypatch):
    import os

    from fichero_builder import queue
    me = os.getpid()
    monkeypatch.setattr(queue, "process_table", lambda: f"{me} 1\n{me + 1} {me}\n{me + 2} {me + 1}\n{me + 3} {me}\n999 1\n")  # a child and its child, one `ps`
    assert rung_stall.children() == 2
    monkeypatch.setattr(queue, "process_table", lambda: f"{me} 1\n{me + 3} {me}\n")  # only the `ps`
    assert rung_stall.children() == 0
