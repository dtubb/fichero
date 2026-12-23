"""#8484: one outstanding step per lane. A step that is `sent` holds its lane: a queued step is not claimed beside it, and a move
cannot put a queued step on the cursor of an in-flight one."""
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


def _lane_with_a_sent(state):
    queue.add("m1", "/w/m1", "A", str(state / "bA"), [1])
    queue.add("m1", "/w/m1", "B", str(state / "bB"), [2], alone=True)
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "sent"
    queue.save(lanes)


def _tick(fake, handles):
    return queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)


def test_a_move_cannot_put_a_queued_step_on_the_cursor_of_a_sent_one(state):
    _lane_with_a_sent(state)
    assert queue.reorder("m1", "B", "move", to=0) == ""
    lane = queue.load()[0]
    assert [x["step"] for x in lane["steps"]] == ["A", "B"] and lane["cursor"] == 0, "A keeps the cursor"
    fake = Fake()
    _tick(fake, {"m1": object()})
    assert steps()["B"]["state"] == "queued" and steps()["A"]["state"] == "sent"
    assert not fake.starts, "A's session is not replaced"


def test_after_a_restart_with_b_already_on_the_cursor_b_is_not_claimed_beside_a_sent_a(state):
    _lane_with_a_sent(state)
    lanes = queue.load()
    lanes[0]["steps"].reverse()  # the displaced file a restart finds: B on the cursor, A sent behind it
    queue.save(lanes)
    lane = queue.load()[0]
    assert queue.claim(lane, lane["steps"][0]) is False, "the claim refuses while another step is sent"
    fresh = queue.load()[0]
    assert [x["step"] for x in fresh["steps"]] == ["A", "B"] and fresh["cursor"] == 0, "the sent step takes the cursor"
    assert [r for r in journal.read() if r.get("state") == "claim-refused" and r["step"] == "B" and "A" in r["detail"]], "a row names the blocking step"
    fake = Fake()
    _tick(fake, {})
    assert steps()["B"]["state"] == "queued" and not fake.starts


def test_a_sent_step_behind_the_cursor_whose_session_ended_is_recovered_and_the_lane_moves_again(state):
    _lane_with_a_sent(state)
    lanes = queue.load()
    lanes[0]["cursor"] = 1  # A is behind the cursor (a fix round sent it again); B queued on the cursor
    queue.save(lanes)
    fake = Fake()
    fake.alive_now = False  # no live session for A
    _tick(fake, {})
    assert queue.load()[0]["cursor"] == 0, "the cursor goes back to the sent step"
    assert [r for r in journal.read() if r.get("state") == "claim-refused"]
    for _ in range(4):
        _tick(fake, {})
    assert steps()["A"]["state"] != "sent" or fake.starts, "A's dead session is restarted or moved, not left sent forever"
    assert steps()["B"]["state"] == "queued" and all(st[1] != "B" for st in fake.starts), "B waits for A"


def test_the_claim_still_takes_a_queued_step_when_no_other_is_sent(state):
    queue.add("m1", "/w/m1", "A", str(state / "bA"), [1])
    lane = queue.load()[0]
    assert queue.claim(lane, lane["steps"][0]) is True
    assert steps()["A"]["state"] == "sent"
