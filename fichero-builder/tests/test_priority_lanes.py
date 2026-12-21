"""priority-lanes (#8315): a [loop].priority lane with a queued head takes the next free writer slot before any other lane; a queued
head with no writer for over 2 h raises one alert naming the slot holders; the lanes phase ticks only lanes with work."""
from __future__ import annotations

import pytest

from fichero_builder import journal, lane_priority, queue
from test_queue_verb import Fake


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "ONLY", [()])
    monkeypatch.setattr(lane_priority, "PRIORITY", [()])
    monkeypatch.setattr(lane_priority, "STARVED_TOLD", set())
    (tmp_path / "b").write_text("brief")
    return tmp_path


def _starved(handles, lanes, now):
    return lane_priority.starved_alert(handles, lanes, now, queue._ours, queue.alert, queue.WRITING, "e")


def _lane(i, states, cursor=0, steps_at=None):
    return {"id": i, "cursor": cursor, "worktree": f"/w/{i}", "kind": "worker", "paused": False,
            "steps": [{"step": f"{i}.{n}", "state": st, "entered_at": steps_at or 0.0} for n, st in enumerate(states)]}


def test_a_priority_lane_with_a_queued_head_gets_the_one_free_slot_before_a_lane_listed_first(state):
    queue.add("early", "/w/early", "1.1", str(state / "b"), [1])
    queue.add("late", "/w/late", "1.1", str(state / "b"), [2])
    queue.apply_loop_cfg({"priority": ["late"]})
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["late"]


def test_without_a_priority_the_listed_order_stands(state):
    queue.add("early", "/w/early", "1.1", str(state / "b"), [1])
    queue.add("late", "/w/late", "1.1", str(state / "b"), [2])
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["early"]


def test_priority_is_a_per_tick_key():
    assert "priority" in queue.PER_TICK_KEYS
    queue.apply_loop_cfg({"priority": ["a"]})
    assert lane_priority.PRIORITY[0] == ("a",)


def test_the_lanes_phase_scans_only_lanes_with_work(state):
    lanes = [_lane("idle", ["landed", "landed"], cursor=2), _lane("parked", ["parked"]), _lane("q", ["queued"]), _lane("s", ["landed", "sent"], cursor=1),
             _lane("d", ["done"]), _lane("live", ["landed"], cursor=1)]
    ids = {x["id"] for x in lane_priority.order(lanes, {"live": object()}, queue._green_first, queue._ours, queue.needs_clean_up)}
    assert ids == {"q", "s", "d", "live"}, "idle and parked lanes are not scanned; a lane with a live session or a queued, sent or done step is"


def test_a_queued_head_with_no_writer_for_over_two_hours_alerts_once_naming_the_holders(state):
    lanes = [_lane("starved", ["queued"], steps_at=1000.0), _lane("fresh", ["queued"], steps_at=1000.0 + 3 * 3600), _lane("holder", ["sent"])]
    handles = {"holder": object()}
    now = 1000.0 + 2 * 3600 + 1
    assert _starved(handles, lanes, now) == ["starved"]
    row = [r for r in journal.read() if r["event"] == "alert"][0]
    assert "starved/starved.0" in row["what"] and "holder" in row["what"] and "fresh" not in row["what"]
    assert _starved(handles, lanes, now + 60) == [], "named once"
    assert len([r for r in journal.read() if r["event"] == "alert"]) == 1


def test_a_lane_with_a_session_is_not_starved(state):
    lanes = [_lane("w", ["queued"], steps_at=0.0)]
    assert _starved({"w": object()}, lanes, 10 * 3600) == []
