"""2026-12-03 16:00-18:00: no check started while 30 steps sat at done, the runners idle and answering. Each cause has a case here:
a paused lane never landed the step a train cleared, and the alert's `resume` did not unpause it."""
from __future__ import annotations

import pytest

from fichero_builder import journal, queue
from test_queue_verb import Fake


@pytest.fixture
def st(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "b1").write_text("brief 1")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n')
    queue.add("m1", "/w/m1", "1", str(tmp_path / "b1"), [7])
    return tmp_path


def _set(paused: bool, **step):
    lanes = queue.load()
    lanes[0]["paused"] = paused
    lanes[0]["steps"][0].update(step)
    queue.save(lanes)


def test_a_paused_lanes_train_cleared_step_lands_whatever_the_pause(st):
    """builder-fixes, search-correct-and-fast and burn-audited-action-layer sat paused with `cleared by train-...: lands next`."""
    _set(True, state="done", head="h1", why="cleared by train-1: lands next", train_cleared="train-1")
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert fake.landed_calls == [("h1", True)], "the train is the verdict: the pause holds new work, not a cleared landing"
    assert queue.load()[0]["steps"][0]["state"] == "landed"


def test_a_paused_lanes_done_step_that_no_train_cleared_still_waits(st):
    _set(True, state="done", head="h1")
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert not fake.landed_calls and queue.load()[0]["steps"][0]["state"] == "done"


def test_the_alerts_resume_action_unpauses_the_lane(st):
    _set(True, state="done", head="h1")
    aid = queue.alert("m1", "1", "m1 is paused with a DONE head h1", "queue.json", ["resume", "park"])
    rc, out = queue.answer(aid, "resume")
    assert rc == 0, out
    assert queue.load()[0]["paused"] is False
