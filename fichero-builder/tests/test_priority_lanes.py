"""priority-lanes (#8315): a [loop].priority lane with a queued head takes the next free writer slot before any other lane; a queued
head with no writer for over 2 h raises one alert naming the slot holders; the lanes phase ticks only lanes with work."""
from __future__ import annotations

from pathlib import Path

import pytest

from fichero_builder import journal, lane_priority, queue
from test_queue_verb import Fake


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "ONLY", [()])
    monkeypatch.setattr(lane_priority, "PRIORITY", [()])
    monkeypatch.setattr(lane_priority, "STARVED_TOLD", set())
    monkeypatch.setattr(lane_priority, "DEMAND", [False])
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


def _two_lanes(state, workers=1):
    queue.add("ord", "/w/ord", "1.1", str(state / "b"), [1])
    queue.add("pri", "/w/pri", "1.1", str(state / "b"), [2])
    queue.apply_loop_cfg({"priority": ["pri"]})


def test_a_retained_ordinary_session_waits_for_its_continuation_while_a_priority_head_waits(state):
    """local.flow.priority-admission: the free slot goes to the priority head, not to a retained session's next brief or fix round."""
    _two_lanes(state)
    fake = Fake()
    handles = {"ord": "proc-0"}
    lane = queue.load()[0]
    lane["steps"][0].update(state="queued", rounds=1, resume_brief=str(state / "b"))
    queue.store(lane)
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["pri"], "the priority head took the one slot"
    assert fake.sent == [], "the retained session got no brief while it waited"
    assert {x["id"]: x["steps"][0]["state"] for x in queue.load()}["ord"] == "queued"


def test_without_priority_demand_a_retained_session_still_gets_its_continuation(state):
    queue.add("ord", "/w/ord", "1.1", str(state / "b"), [1])
    fake = Fake()
    lane = queue.load()[0]
    lane["steps"][0].update(state="queued", rounds=1)
    queue.store(lane)
    queue.tick(fake.procs, {"ord": "proc-0"}, workers_n=1, push=False, out=lambda s: None)
    assert len(fake.sent) == 1 and fake.starts == []


def test_a_non_priority_worker_closes_at_its_validated_done_while_a_priority_head_waits(state):
    """local.flow.priority-yield-at-done: its head and pending checks stay; its session closes."""
    _two_lanes(state)
    lane = queue.load()[0]
    lane["steps"][0].update(state="sent")
    queue.store(lane)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "a test is red", "findings": "fix it"}]})
    fake.seqs.add(lane["seq"])
    handles = {"ord": "proc-0"}
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    ord_ = next(x for x in queue.load() if x["id"] == "ord")["steps"][0]
    assert "ord" in fake.stops and "ord" not in handles and fake.sent == [], "the session closed at DONE; the red was not told to it"
    assert ord_["state"] == "queued" and "fix it" in Path(ord_["resume_brief"]).read_text(), "the red became a deferred fix brief"


def test_a_priority_worker_keeps_its_session_at_done(state):
    _two_lanes(state)
    lanes = queue.load()
    lanes[1]["steps"][0].update(state="sent")
    queue.save(lanes)
    fake = Fake()
    fake.seqs.add(lanes[1]["seq"])
    handles = {"pri": "proc-0"}
    queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    assert "pri" not in fake.stops and "pri" in handles


def test_without_priority_demand_a_worker_keeps_its_session_at_done(state):
    queue.add("ord", "/w/ord", "1.1", str(state / "b"), [1])
    lane = queue.load()[0]
    lane["steps"][0].update(state="sent")
    queue.store(lane)
    fake = Fake()
    fake.seqs.add(lane["seq"])
    handles = {"ord": "proc-0"}
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert "ord" not in fake.stops and "ord" in handles


def _blocked_pair(state, age_s):
    """Two lanes with a kept session whose step has been blocked for `age_s`, and one queued head with no session."""
    for n in ("b1", "b2", "head"):
        queue.add(n, f"/w/{n}", "1.1", str(state / "b"), [1])
    for lane in queue.load():
        if lane["id"] != "head":
            lane["steps"][0].update(state="blocked", why="a question", entered_at=queue._now() - age_s)
            queue.store(lane)


def test_two_steps_blocked_on_a_person_past_the_threshold_free_their_slots_for_a_queued_head(state):
    """#8635: with a cap of 2, two steps blocked for over [loop].blocked_free_minutes plus one queued head: the head is sent in one tick."""
    _blocked_pair(state, 21 * 60)
    fake = Fake()
    queue.tick(fake.procs, {"b1": "proc-0", "b2": "proc-1"}, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["head"]


def test_a_step_blocked_for_less_than_the_threshold_holds_no_slot(state):
    _blocked_pair(state, 5 * 60)
    fake = Fake()
    queue.tick(fake.procs, {"b1": "proc-0", "b2": "proc-1"}, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["head"], "#8698: a blocked step holds no slot, whatever its age"


def test_the_blocked_threshold_is_a_per_tick_key_and_defaults_to_twenty(state):
    assert "blocked_free_minutes" in queue.PER_TICK_KEYS
    queue.apply_loop_cfg({})
    assert lane_priority.BLOCKED_FREE_MIN[0] == 20
    _blocked_pair(state, 8 * 60)
    queue.apply_loop_cfg({"blocked_free_minutes": 5})
    fake = Fake()
    queue.tick(fake.procs, {"b1": "proc-0", "b2": "proc-1"}, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["head"]
    queue.apply_loop_cfg({})


def test_an_answered_step_gets_its_slot_back_before_a_new_head(state):
    """#8635: answered, the step leaves `blocked`; its kept session counts again and the new head waits for a slot."""
    _blocked_pair(state, 21 * 60)
    handles = {"b1": "proc-0", "b2": "proc-1"}
    for lane in queue.load():
        if lane["id"] == "b1":
            lane["steps"][0].update(state="sent", entered_at=queue._now())
            queue.store(lane)
    assert queue._working(handles) == 1, "b1 holds a slot again, b2 stays freed"
    fake = Fake()
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert fake.starts == [], "with a cap of 1 the answered step's slot is not given to the new head"


def test_the_starved_alert_says_how_many_holders_are_blocked_and_lists_their_alert_ids(state):
    queue.add("b1", "/w/b1", "1.1", str(state / "b"), [1])
    queue.add("starved", "/w/starved", "1.1", str(state / "b"), [2])
    now = queue._now()
    lanes = queue.load()
    for x in lanes:
        x["steps"][0]["entered_at"] = now - (3 * 3600 if x["id"] == "starved" else 30 * 60)
        if x["id"] == "b1":
            x["steps"][0]["state"] = "blocked"
    aid = queue.alert("b1", lanes[0]["steps"][0]["step"], "needs an answer", "e", [])
    got = lane_priority.starved_alert({"b1": object()}, lanes, now, queue._ours, queue.alert, queue.WRITING, "e", journal.alert_rows())
    assert got == ["starved"]
    row = [r for r in journal.read() if r["event"] == "alert" and r["step"] == "starved"][0]
    assert "1 of them blocked on the manager" in row["what"] and aid in row["what"]


def test_blocked_steps_hold_no_slot_so_a_priority_lane_starts_when_every_worker_is_blocked(state):
    """#8698 (ruling 2026-12-28): with workers=2 and both workers' steps blocked on an answer, a queued lane first in [loop].priority starts."""
    _blocked_pair(state, 0)
    queue.apply_loop_cfg({"priority": ["head"]})
    fake = Fake()
    queue.tick(fake.procs, {"b1": "proc-0", "b2": "proc-1"}, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["head"]


def test_a_blocked_step_counts_against_the_slots_again_once_it_resumes_writing(state):
    """#8698: a blocked session holds no slot; the moment its step is written again it counts."""
    _blocked_pair(state, 0)
    handles = {"b1": "proc-0", "b2": "proc-1"}
    assert queue._working(handles) == 0, "both steps blocked on an answer: no slot held"
    for lane in queue.load():
        if lane["id"] == "b1":
            lane["steps"][0].update(state="fixing", entered_at=queue._now())
            queue.store(lane)
    assert queue._working(handles) == 1, "b1 writes again and holds a slot; b2 is still blocked"


def _sent_low_lane(state, lane_id):
    """#9156: a non-priority lane whose one step is sent and holds a worker slot."""
    queue.add(lane_id, f"/w/{lane_id}", "1.1", str(state / "b"), [1])
    lane = next(x for x in queue.load() if x["id"] == lane_id)
    lane["steps"][0]["state"] = "sent"
    queue.store(lane)


def test_a_priority_head_waiting_for_full_workers_starts_and_one_idle_low_lane_closes_with_its_handoff_kept(state):
    """#9156: workers=2, two low lanes idle at a prompt, one wave head queued: the head starts, one low lane is closed idle, its handoff kept
    and its step queued to resume from it; the other keeps its window."""
    _sent_low_lane(state, "lo1")
    _sent_low_lane(state, "lo2")
    queue.add("wave", "/w/wave", "1.1", str(state / "b"), [3])
    queue.apply_loop_cfg({"priority": ["wave"]})
    fake = Fake()
    fake.procs.handoff_of = lambda lane: "handoff text" if lane["id"] in ("lo1", "lo2") else ""
    handles = {"lo1": "proc-a", "lo2": "proc-b"}
    queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["wave"], "the wave head took the slot the low lane freed"
    assert len(fake.stops) == 1 and fake.stops[0] in ("lo1", "lo2"), "exactly one low lane was closed"
    closed = fake.stops[0]
    kept = ({"lo1", "lo2"} - {closed}).pop()
    assert closed not in handles and kept in handles
    step = {x["id"]: x["steps"][0] for x in queue.load()}[closed]
    assert step["state"] == "queued" and "handoff" not in step, "the handoff moved into the resume brief"
    assert "handoff text" in Path(step["resume_brief"]).read_text()


def test_a_low_lane_mid_call_is_not_killed_while_a_priority_head_waits(state):
    """#9156: a low lane with no handoff is mid tool call: it finishes that call, its window stays open."""
    _sent_low_lane(state, "lo1")
    _sent_low_lane(state, "lo2")
    queue.add("wave", "/w/wave", "1.1", str(state / "b"), [3])
    queue.apply_loop_cfg({"priority": ["wave"]})
    fake = Fake()
    handles = {"lo1": "proc-a", "lo2": "proc-b"}
    queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    assert fake.stops == [] and set(handles) == {"lo1", "lo2"}, "no low lane was closed"
    assert fake.starts == [], "the head waits: no slot was freed"


def test_with_no_priority_head_waiting_no_low_lane_yields(state):
    """#9156: the yield runs only while a priority head waits for a worker slot."""
    _sent_low_lane(state, "lo1")
    _sent_low_lane(state, "lo2")
    queue.apply_loop_cfg({"priority": ["wave"]})
    fake = Fake()
    fake.procs.handoff_of = lambda lane: "handoff text"
    handles = {"lo1": "proc-a", "lo2": "proc-b"}
    queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    assert fake.stops == [] and set(handles) == {"lo1", "lo2"}


def test_the_lowest_priority_idle_holder_is_the_one_that_closes(state):
    """#9156: of two idle low lanes, the one later in the tick order (the lowest priority) closes."""
    _sent_low_lane(state, "lo1")
    _sent_low_lane(state, "lo2")
    queue.add("wave", "/w/wave", "1.1", str(state / "b"), [3])
    queue.apply_loop_cfg({"priority": ["wave"]})
    fake = Fake()
    fake.procs.handoff_of = lambda lane: "handoff text"
    last = [x["id"] for x in lane_priority.order(queue.load(), {"lo1": 1, "lo2": 2}, queue._green_first, queue._ours, queue.needs_clean_up) if x["id"] != "wave"][-1]
    queue.tick(fake.procs, {"lo1": "proc-a", "lo2": "proc-b"}, workers_n=2, push=False, out=lambda s: None)
    assert fake.stops == [last]


def test_a_low_lane_start_leaves_the_one_free_slot_to_a_waiting_priority_head(state, monkeypatch):
    """#9156: workers=2, one slot held, one free: an earlier-ordered low lane with a queued head does not take it while a priority head waits."""
    _sent_low_lane(state, "holder")
    queue.add("early", "/w/early", "1.1", str(state / "b"), [1])
    queue.add("wave", "/w/wave", "1.1", str(state / "b"), [3])
    queue.apply_loop_cfg({"priority": ["wave"]})
    monkeypatch.setattr(lane_priority, "load_orders", lambda st: lane_priority.ORDERS.__setitem__(0, {1: 1, 3: 2}))  # build order: early (issue 1) ticks before wave (issue 3)
    fake = Fake()
    queue.tick(fake.procs, {"holder": "proc-a"}, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["wave"], "the slot went to the priority head, not to the earlier low lane"
