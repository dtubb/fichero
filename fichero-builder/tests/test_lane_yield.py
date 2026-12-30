"""#9174: writer slots follow landings; a lane with hours of writing and no landing gives its slot up."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from fichero_builder import journal, lane_priority, lane_yield, queue, queue_stop

H = 3600.0
REAL_STOP = queue_stop.stop_lane


def _lane(i, state="sent"):
    return {"id": i, "cursor": 0, "paused": False, "worktree": "/w", "feed": "", "seq": 0, "steps": [{"step": "s0", "state": state, "restarts": 0}]}


def _land(lane):
    lane["steps"][lane["cursor"]]["state"] = "landed"
    lane["steps"].append({"step": f"s{len(lane['steps'])}", "state": "sent", "restarts": 0})
    lane["cursor"] += 1


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    now = [1000.0]
    monkeypatch.setattr(lane_yield, "CLOCK", [lambda: now[0]])
    monkeypatch.setattr(lane_yield, "MAX_DT", 1e9)
    monkeypatch.setattr(lane_yield, "LIMIT_H", [4.0])
    alerts, stored = [], []
    monkeypatch.setattr(queue_stop, "stop_lane", lambda lane_id, grace, why="": stored.append(lane_id))
    q = SimpleNamespace(alert=lambda *a: alerts.append(a))
    return SimpleNamespace(now=now, q=q, alerts=alerts, stored=stored, started=[])


def _run(env, lanes, writing, hours, step_h=0.5):
    """Advance `hours`, one tick every `step_h`; the lanes in `writing` hold a session. The first call starts the tally with a tick at 0."""
    if not env.started:
        env.started.append(1)
        lane_yield.tick(lanes, {k: 1 for k in writing}, env.q)
    for _ in range(round(hours / step_h)):
        env.now[0] += step_h * H
        lane_yield.tick(lanes, {k: 1 for k in writing}, env.q)


def test_three_lanes_two_slots_the_lane_past_four_hours_with_no_landing_gives_its_slot_up_with_one_alert(env):
    a, b, c = _lane("a"), _lane("b"), _lane("c", "queued")
    lanes = [a, b, c]
    _run(env, lanes, {"a", "b"}, 2.0)
    _land(b)  # b lands: its count resets
    _run(env, lanes, {"a", "b"}, 1.5)  # a is at 3.5 h
    assert not env.alerts and not a["paused"]
    _run(env, lanes, {"a", "b"}, 1.0)  # 4.5 h
    assert a["paused"] and a["stop_at"] and not b["paused"] and not c["paused"]
    assert [x[0] for x in env.alerts] == ["a"] and env.stored == ["a"] and "writer-hours and no landing" in env.alerts[0][2]
    _run(env, lanes, {"b"}, 1.0)
    assert len(env.alerts) == 1, "set aside once"


def test_a_set_aside_lane_comes_back_after_resume_with_a_fresh_count(env):
    a = _lane("a")
    _run(env, [a], {"a"}, 4.5)
    assert a["paused"] and lane_yield.stats("a")["set_aside"]
    a["paused"] = False  # `builder queue resume`
    _run(env, [a], {"a"}, 2.0)
    assert not a["paused"] and not lane_yield.stats("a")["set_aside"] and len(env.alerts) == 1
    _run(env, [a], {"a"}, 3.0)
    assert a["paused"] and len(env.alerts) == 2, "it is judged again from a fresh count"


def test_three_silent_kills_of_a_step_with_no_landing_set_the_lane_aside(env):
    a = _lane("a", "queued")
    for kills in (0, 2):
        a["steps"][0]["silent_kills"] = kills
        lane_yield.tick([a], {}, env.q)
    assert not a["paused"]
    a["steps"][0]["silent_kills"] = 3
    lane_yield.tick([a], {}, env.q)
    assert a["paused"] and "3 silent kills" in env.alerts[0][2]


def test_lanes_rank_by_landings_per_writer_hour_after_the_build_order(env, monkeypatch):
    a, b = _lane("a"), _lane("b")
    _run(env, [a, b], {"a", "b"}, 2.0)
    _land(b)
    lane_yield.tick([a, b], {"a": 1, "b": 1}, env.q)
    assert lane_yield.rate("b") > lane_yield.rate("a") == 0
    monkeypatch.setattr(lane_priority, "ORDERS", [{}])
    got = lane_priority.order([a, b], {}, lambda x: x["id"], lambda x: True, lambda x: False)
    assert [x["id"] for x in got] == ["b", "a"], "the lane that lands comes first although its key sorts later"


def test_a_lane_set_aside_stays_paused_through_the_real_queue_store_and_the_next_tick(env, monkeypatch):
    monkeypatch.setattr(queue_stop, "stop_lane", REAL_STOP)  # the real stop path is under test, not the fixture's recorder
    queue.save([_lane("a")])
    for _ in range(10):
        lane_yield.tick(queue.load(), {"a": 1}, env.q)
        env.now[0] += 0.5 * H
    got = queue.load()[0]
    assert got["paused"] and got["stop_at"]
    queue.store(got)  # the tick's own store keeps the file's pause
    lane_yield.tick(queue.load(), {}, env.q)
    assert queue.load()[0]["paused"] and len(env.alerts) == 1
