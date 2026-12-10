"""Nothing a quit left queued starts while its library is still opening (#6588; owner 2026-11-13, spec
docs/contributor_manual/specs/ui/activity-pane.md `activity.launch.nothing-starts-one-alert`; owner 2026-11-21: an interrupted
recipe run is held at open and offered Resume, never resumed by itself).

The library is registered as open before `jobs.resume` holds what the quit left, so a lane woken in between (a heartbeat,
another enqueue) claimed a waiting row, a parked recipe run, and started it by itself. The lane now looks past a library
whose open has not finished (`jobs.begin_open` .. `jobs.end_open`)."""
from __future__ import annotations

import time

import pytest

from fichero_server.execution import jobs

KIND = "test-held-at-open"


@pytest.fixture
def started():
    ran: list[str] = []
    jobs.register_kind(KIND, run=lambda _db, subject: ran.append(subject) or {}, model=None)
    yield ran
    jobs.KINDS.pop(KIND, None)


def _wait_for(predicate, seconds=5.0):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline and not predicate():
        time.sleep(0.05)
    return predicate()


def test_a_waiting_row_is_held_not_started_by_a_lane_woken_during_the_open(db, started):
    jobs.begin_open(db)
    try:
        job = jobs.enqueue(db, KIND, "left-by-the-quit")  # wakes the lane, as a heartbeat would
        jobs.wake_lane(db)
        time.sleep(1.0)
        assert started == [], "a lane woken mid-open started a row the open has not held yet"
        jobs.resume(db)  # the open's hold: every unfinished row is paused for the alert
    finally:
        jobs.end_open(db)
    time.sleep(1.0)
    assert started == []
    assert jobs.read_job(db, job)["state"] == "paused"


def test_the_lane_takes_a_library_up_again_when_its_open_ends(db, started):
    jobs.begin_open(db)
    jobs.enqueue(db, KIND, "queued-during-the-open")
    time.sleep(0.5)
    assert started == []
    jobs.end_open(db)
    assert _wait_for(lambda: started == ["queued-during-the-open"]), "a library whose open ended is looked at again"
