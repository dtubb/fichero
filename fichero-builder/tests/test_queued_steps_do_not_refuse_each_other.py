"""#9170: two queued steps in one lane must not refuse each other. A queued step is not in flight, so it never holds the lane:
one tick sends the cursor's step and writes no claim-refused row."""
from __future__ import annotations

import pytest

from fichero_builder import journal, queue
from test_queue_verb import Fake, steps


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "ONLY", [()])
    monkeypatch.setattr(queue, "DISPATCH", [()])
    monkeypatch.setattr(queue, "IDLE", {"since": 0.0, "alerted": set()})
    for n in ("A", "B"):
        (tmp_path / f"b{n}").write_text(f"brief {n}")
    return tmp_path


def test_two_queued_steps_in_one_lane_do_not_refuse_each_other(state):
    queue.add("m1", "/w/m1", "A", str(state / "bA"), [1])
    queue.add("m1", "/w/m1", "B", str(state / "bB"), [2], alone=True)
    assert [x["state"] for x in queue.load()[0]["steps"]] == ["queued", "queued"]
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert steps()["A"]["state"] == "sent", "one tick sends the cursor's step"
    assert not [r for r in journal.read() if r.get("state") == "claim-refused"], "no claim-refused row: queued steps never refuse each other"


def test_two_queued_fix_rounds_in_one_lane_do_not_refuse_each_other(state):
    # a queued step with a fix round reads as `fixing` (state_view), which the claim counts as in flight: both would refuse each other
    queue.add("m1", "/w/m1", "A", str(state / "bA"), [1])
    queue.add("m1", "/w/m1", "B", str(state / "bB"), [2], alone=True)
    lanes = queue.load()
    for x in lanes[0]["steps"]:
        x["rounds"] = 1
    queue.save(lanes)
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert not [r for r in journal.read() if r.get("state") == "claim-refused"], "no claim-refused row: a queued step never refuses another"
    assert steps()["A"]["state"] == "sent", "one tick sends the cursor's step"
