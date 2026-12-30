"""Manager 2026-11-04 (alerts 315, 316): the LaunchAgent loop took an old build-order milestone the hand loop had long skipped and started
a worker in a fresh worktree on steps another lane had landed. The loop ticks only the lanes [loop].only names, takes milestones only when
[loop].feed_milestones is on, and a jail-user command never runs from the caller's working directory."""
from __future__ import annotations

import plistlib
import subprocess
import types

import pytest

from fichero_builder import journal, queue, work
from test_queue_verb import Fake


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "ONLY", [()])
    (tmp_path / "b").write_text("brief")
    return tmp_path


@pytest.fixture(autouse=True)
def _memory_plenty(monkeypatch):
    monkeypatch.setattr(queue.budget, "machine", lambda: {"free_mb": 100000, "pressure": "normal", "load1": 0.0})
    monkeypatch.setattr(queue.budget, "free_mb", lambda: 100000.0)
    monkeypatch.setattr(queue.budget, "session_rss_mb", lambda: 200.0)


def test_the_loop_ticks_only_the_lanes_it_names(state):
    queue.add("mine", "/w/mine", "1.1", str(state / "b"), [7])
    queue.add("old-milestone", "/w/old", "0.3", str(state / "b"), [8])
    queue.ONLY[0] = ("mine",)
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["mine"], "a lane the loop does not name is never started"


def test_milestones_are_taken_only_when_feed_milestones_is_on(state):
    fake, asked = Fake(), []
    fake.procs.next_milestone = lambda taken: asked.append(taken)
    queue.run(fake.procs, workers_n=1, push=False, once=True, out=lambda s: None, feed_milestones=False)
    assert asked == [], "off: no milestone is taken"
    queue.run(fake.procs, workers_n=1, push=False, once=True, out=lambda s: None, feed_milestones=True)
    assert asked, "on: the build order is asked"


def test_a_jail_command_runs_from_the_workroot_never_the_callers_cwd_and_the_plist_works_from_the_state_dir(state, monkeypatch):
    seen = {}
    monkeypatch.setattr(work, "owner_tree", lambda a: False)
    monkeypatch.setattr(work, "_jail", lambda a: types.SimpleNamespace(sudo="/usr/bin/sudo", user="wuser", workroot=str(state / "wr")))
    monkeypatch.setattr(subprocess, "run", lambda argv, **k: (seen.update(k), subprocess.CompletedProcess(argv, 0, "", ""))[1])
    work.as_worker(types.SimpleNamespace(), "true")
    assert seen["cwd"] == str(state / "wr")
    monkeypatch.undo()
    monkeypatch.setattr(journal, "STATE", state / "s")
    loop = plistlib.loads(queue.launch_agents(state, state / "la", state=state / "s", branch="main")[0].read_bytes())
    assert loop["WorkingDirectory"] == str(state / "s"), "the owner's state dir, never a checkout the jail user cannot read"


def _waiting_lanes(state, states_, pre="w", queued=True):
    """One lane per state, its cursor step in that state with a live session; plus one queued lane q."""
    handles = {}
    for i, st in enumerate(states_):
        queue.add(f"{pre}{i}", f"/w/{pre}{i}", "1.1", str(state / "b"), [i])
        lanes = queue.load()
        next(x for x in lanes if x["id"] == f"{pre}{i}")["steps"][0].update(state=st, head=f"h{i}")
        queue.save(lanes)
        handles[f"{pre}{i}"] = object()
    if queued:
        queue.add("q", "/w/q", "1.1", str(state / "b"), [99])
    return handles


def test_a_step_waiting_for_its_check_or_the_train_holds_no_writer_so_the_next_queued_step_starts(state, monkeypatch):
    """local.flow.writers-are-not-capped-by-checks: [loop].lanes counts writers (sent, fixing, blocked, red); a step that is done,
    checking, reviewing or waiting for the train holds none."""
    monkeypatch.setattr(queue, "MAX_IN_FLIGHT", [0])
    monkeypatch.setattr(queue, "IN_FLIGHT_SAID", [False])
    handles = _waiting_lanes(state, ["done-not-landed", "said-done"])
    assert queue._working(handles) == 0
    fake = Fake()
    fake.procs.alive = lambda h: True
    queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["q"], "two lanes past DONE, lanes = 2: q still starts"
    assert queue._working(_waiting_lanes(state, ["sent", "red", "fixing", "blocked"], pre="x", queued=False)) == 3, "#8698: sent, fixing and red keep their slot; a blocked step holds none"


def test_no_step_starts_past_max_in_flight_and_one_row_says_so(state, monkeypatch):
    monkeypatch.setattr(queue, "MAX_IN_FLIGHT", [2])
    monkeypatch.setattr(queue, "IN_FLIGHT_SAID", [False])
    handles = _waiting_lanes(state, ["train", "train"])
    fake = Fake()
    fake.procs.alive = lambda h: True
    for _ in range(2):
        queue.tick(fake.procs, handles, workers_n=5, push=False, out=lambda s: None)
    assert not [s for s in fake.starts if s[0] == "q"]
    assert len([r for r in journal.read() if r.get("state") == "in-flight-cap"]) == 1


def test_a_later_milestones_work_at_the_cap_never_holds_the_front_milestones_step(state, monkeypatch):
    """#8700 (2026-12-27 16:30): 33 steps past DONE of milestone 9 held every step, the front milestone's wave steps too. The cap counts a
    step's own milestone and the ones before it, so milestone 1 still starts while milestone 9 waits."""
    monkeypatch.setattr(queue, "MAX_IN_FLIGHT", [2])
    monkeypatch.setattr(queue, "IN_FLIGHT_SAID", [False])
    monkeypatch.setattr(queue, "ORDER", [("M1", "M9")])
    handles = _waiting_lanes(state, ["train", "train"], queued=False)
    lanes = queue.load()
    for x in lanes:
        if x["id"] in ("w0", "w1"):
            x["milestone"] = "M9"
    queue.save(lanes)
    queue.add("late", "/w/late", "1.1", str(state / "b"), [98], milestone="M9")
    queue.add("front", "/w/front", "1.1", str(state / "b"), [99], milestone="M1")
    fake = Fake()
    fake.procs.alive = lambda h: True
    queue.tick(fake.procs, handles, workers_n=5, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["front"], "milestone 1 starts; milestone 9 is held at the cap by its own WIP"


def test_a_prefixed_github_milestone_title_ranks_by_its_plain_name(state, monkeypatch):
    """#8700: GitHub titles carry a build-order prefix ("9 M9"); the rank compares plain names, so the front milestone still starts."""
    monkeypatch.setattr(queue, "MAX_IN_FLIGHT", [2])
    monkeypatch.setattr(queue, "IN_FLIGHT_SAID", [False])
    monkeypatch.setattr(queue, "ORDER", [("M1", "M9")])
    handles = _waiting_lanes(state, ["train", "train"], queued=False)
    lanes = queue.load()
    for x in lanes:
        if x["id"] in ("w0", "w1"):
            x["milestone"] = "9 M9"
    queue.save(lanes)
    queue.add("late", "/w/late", "1.1", str(state / "b"), [98], milestone="9 M9")
    queue.add("front", "/w/front", "1.1", str(state / "b"), [99], milestone="1 M1")
    fake = Fake()
    fake.procs.alive = lambda h: True
    queue.tick(fake.procs, handles, workers_n=5, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts] == ["front"], "milestone 1 starts; milestone 9 is held at the cap by its own WIP"


def test_a_done_step_whose_check_never_starts_holds_no_in_flight_place(state, monkeypatch):
    """Speed review 12 (2026-12-01: 16 such steps held [loop].max_in_flight 01:21-06:35): a `done` step on a paused lane, or one not at its
    lane's cursor, is never checked, so it is counted out of the cap; a step its check will take still counts."""
    monkeypatch.setattr(queue, "MAX_IN_FLIGHT", [2])
    monkeypatch.setattr(queue, "IN_FLIGHT_SAID", [False])
    handles = _waiting_lanes(state, ["done", "train"], queued=False)
    lanes = queue.load()
    next(x for x in lanes if x["id"] == "w0")["paused"] = True
    queue.save(lanes)
    queue.add("off", "/w/off", "1.1", str(state / "b"), [5])
    queue.add("off", "/w/off", "1.2", str(state / "b"), [6])
    lanes = queue.load()
    off = next(x for x in lanes if x["id"] == "off")
    off["steps"][0].update(state="done", head="hoff")
    off["steps"][1].update(state="landed", head="hoff2")
    off["cursor"] = 2
    queue.save(lanes)
    queue.add("q", "/w/q", "1.1", str(state / "b"), [99])
    fake = Fake()
    fake.procs.alive = lambda h: True
    queue.tick(fake.procs, handles, workers_n=5, push=False, out=lambda s: None)
    assert [s[0] for s in fake.starts if s[0] == "q"] == ["q"], "one train step counts, the paused and the off-cursor done steps do not"
    assert not [r for r in journal.read() if r.get("state") == "in-flight-cap"]


def test_a_paused_lanes_done_head_with_commits_not_on_integration_is_one_alert_a_day(state):
    """Speed review 12: a paused lane's DONE head is never checked; while its commits are not on integration the manager hears of it
    once a day, never once a tick, and a head already on integration raises none."""
    queue.add("p", "/w/p", "1.1", str(state / "b"), [7])
    lanes = queue.load()
    lane = next(x for x in lanes if x["id"] == "p")
    lane["paused"] = True
    lane["steps"][0].update(state="done", head="hp")
    queue.save(lanes)
    fake = Fake()
    ahead, calls = [False], []
    fake.procs.ahead_of_origin = lambda lane: calls.append(1) or ahead[0]

    def alerts():
        return [r for r in journal.read() if r.get("event") == "alert" and r.get("lane") == "p"]

    def set_lane(**kw):
        lanes = queue.load()
        lane = next(x for x in lanes if x["id"] == "p")
        lane.update({k: v for k, v in kw.items() if k != "head"})
        if "head" in kw:
            lane["steps"][0]["head"] = kw["head"]
        queue.save(lanes)

    for _ in range(3):
        queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert alerts() == [], "its commits are on integration: nothing to say"
    assert len(calls) == 1, "a paused tree cannot change: its head is looked up once a day, never once a tick"
    ahead[0] = True
    set_lane(head="hp2")  # a new DONE head: looked up again
    for _ in range(3):
        queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert len(calls) == 2
    assert len(alerts()) == 1 and "paused" in alerts()[0]["what"] and "resume" in alerts()[0]["actions"]
    set_lane(paused_done_told="2000-01-01T00:00:00", paused_done_checked="2000-01-01 hp2")  # the next day
    queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert len(alerts()) == 2, "the next day: one more"
    assert len(calls) == 3
    assert next(x for x in queue.load() if x["id"] == "p")["steps"][0]["state"] == "done", "the alert never moves the step"


def test_a_done_step_older_than_done_stale_hours_is_not_in_flight_and_one_alert_names_it(state, monkeypatch):
    monkeypatch.setattr(queue, "MAX_IN_FLIGHT", [2])
    monkeypatch.setattr(queue, "IN_FLIGHT_SAID", [False])
    monkeypatch.setattr(queue, "STALE_DONE_SAID", [frozenset()])
    monkeypatch.setattr(queue, "DONE_STALE_H", [6.0])
    _waiting_lanes(state, ["done", "said-done"])
    lanes = queue.load()
    for x in lanes:
        for st in x["steps"]:
            st["entered_at"] = 0
    queue.save(lanes)
    q = next(x for x in lanes if x["id"] == "q")
    assert [queue._in_flight_full(q, q["steps"][0], 5) for _ in range(2)] == [False, False], "two stale done steps hold no in-flight slot"
    assert len([r for r in journal.read() if r.get("event") == "alert" and r.get("step") == "in-flight"]) == 1
    lanes = queue.load()
    for x in lanes:
        for st in x["steps"]:
            st["entered_at"] = queue._now()
    queue.save(lanes)
    assert queue._in_flight_full(q, q["steps"][0], 5) is True, "fresh done steps count again"


def test_writers_follow_the_checks_inside_lanes_max_and_the_day_cap_one_row_per_change(state, monkeypatch):
    """local.flow.writers-follow-the-checks (#6589, owner 2026-12-01 "be more dynamic"): with [loop].lanes_max, each tick the writers
    go up one while the steps waiting for a check are under the slots, the load per core under 1.5 and the day's spend under the cap;
    down one when the waiting steps reach twice the slots; never past lanes_max nor under 1. Off (lanes_max 0) nothing moves."""
    monkeypatch.setattr(queue, "LANES_MAX", [0])
    monkeypatch.setattr(queue, "WRITERS", [0])
    monkeypatch.setattr(queue.budget, "swap_mb", lambda: 0.0)
    (state / "harness.toml").write_text("[spend]\nday_usd = 100\n")
    assert queue.follow_capacity(state, 2, slots=4, per_core=0.1, spent=0) == 0, "off: workers_n as started"
    queue.LANES_MAX[0] = 3
    assert queue.follow_capacity(state, 2, slots=4, per_core=0.1, spent=0) == 3, "checks keep pace: up one"
    assert queue.follow_capacity(state, 2, slots=4, per_core=0.1, spent=0) == 3, "never past lanes_max"
    _waiting_lanes(state, ["said-done", "checking", "done"], queued=False)
    assert queue.follow_capacity(state, 2, slots=1, per_core=0.1, spent=0) == 2, "three waiting on one slot: down one"
    assert queue.follow_capacity(state, 2, slots=2, per_core=0.1, spent=0) == 2, "between the bounds: held"
    assert queue.follow_capacity(state, 2, slots=4, per_core=2.0, spent=0) == 2, "a loaded machine: held"
    assert queue.follow_capacity(state, 2, slots=4, per_core=0.1, spent=100) == 2, "the day cap reached: held"
    rows = [r for r in journal.read() if r.get("event") == "capacity"]
    assert [(r["was"], r["writers"]) for r in rows] == [(2, 3), (3, 2)], "one row per change"
    assert rows[1]["waiting"] == 3 and rows[1]["slots"] == 1
    fake = Fake()
    queue.WRITERS[0] = 1
    queue.add("a", "/w/a", "1.1", str(state / "b"), [50])
    queue.add("c", "/w/c", "1.1", str(state / "b"), [51])
    queue.tick(fake.procs, {}, workers_n=5, push=False, out=lambda s: None)
    assert len(fake.starts) == 1, "the tick starts no more writers than WRITERS"


def test_writers_go_down_on_swap_and_load_never_under_lanes_min_and_each_row_names_its_reason(state, monkeypatch):
    """local.flow.writers-follow-the-checks (#6589, manager msg-4 2026-12-01): the loop also lowers the writers by one while the swap
    in use is tight (#7762, budget.swap_tight: over SWAP_MB_MAX WITH memory pressure, or over SWAP_MB_HARD; before #7762 the total
    alone lowered them) or the load per core reaches twice LOAD_PER_CORE_MAX, never raises them while the swap is over half
    SWAP_MB_MAX unless the memory pressure is normal, and never goes under [loop].lanes_min; each `capacity` row names its reason."""
    monkeypatch.setattr(queue, "LANES_MAX", [0])
    monkeypatch.setattr(queue, "LANES_MIN", [1])
    monkeypatch.setattr(queue, "WRITERS", [0])
    monkeypatch.setattr(queue, "SWAP_UNREAD", [False])
    queue.apply_loop_cfg({"lanes_max": 4, "lanes_min": 2})
    assert (queue.LANES_MAX[0], queue.LANES_MIN[0]) == (4, 2)
    assert "lanes_min" in queue.PER_TICK_KEYS, "read at every tick, like lanes_max"
    (state / "harness.toml").write_text("[spend]\nday_usd = 100\n")
    swap = queue.budget.SWAP_MB_MAX
    assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0, swap_mb=swap + 1, pressure="warn") == 2, "swapping: down one"
    assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0, swap_mb=swap + 1, pressure="warn") == 2, "never under lanes_min"
    assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0, swap_mb=swap * 0.75, pressure="warn") == 2, "still some swap, under pressure: never up"
    assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0, swap_mb=0, pressure="warn") == 3, "room: up one"
    queue.WRITERS[0] = 2
    assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0, swap_mb=swap + 300, pressure="normal") == 3, "#7762: old swap, normal pressure: up"
    assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0, swap_mb=queue.budget.SWAP_MB_HARD + 1, pressure="normal") == 2, "over the hard bound: down"
    assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0, swap_mb=0, pressure="normal") == 3
    assert queue.follow_capacity(state, 3, slots=4, per_core=2 * queue.LOAD_PER_CORE_MAX, spent=0, swap_mb=0) == 2, "loaded: down"
    rows = [r for r in journal.read() if r.get("event") == "capacity" and "writers" in r]
    assert [(r["was"], r["writers"], r["reason"]) for r in rows] == [(3, 2, "swap"), (2, 3, "room"), (2, 3, "room"), (3, 2, "swap"), (2, 3, "room"), (3, 2, "load")]
    assert all(r["reason"] in r["detail"] for r in rows)
    monkeypatch.setattr(queue.budget, "swap_mb", lambda: None)
    monkeypatch.setattr(queue.budget, "pressure", lambda: "normal")
    for _ in range(2):
        assert queue.follow_capacity(state, 3, slots=4, per_core=0.1, spent=0) == 2, "swap unread: never up"
    unread = [r for r in journal.read() if r.get("event") == "capacity" and r.get("state") == "swap-unread"]
    assert len(unread) == 1, "one row a spell when the swap cannot be read"


def _trains(n, seconds=1800, result="green"):
    for _ in range(n):
        journal.append("train", id="t", result=result, seconds=seconds, steps=[])


def test_the_pile_against_what_the_trains_land_moves_the_writers_one_a_spell(state, monkeypatch):
    """local.flow.writers-follow-the-checks: steps waiting to land (state train included) against trains per hour x size x green share:
    over 2 h of it the writers go down one, under 1 h up one (not while the swap grows), one change a 20 min spell, one row each;
    with fewer than 10 trains, or lanes_max unset, the pile rule does not act."""
    monkeypatch.setattr(queue, "LANES_MAX", [4])
    monkeypatch.setattr(queue, "LANES_MIN", [1])
    monkeypatch.setattr(queue, "WRITERS", [3])
    monkeypatch.setattr(queue, "PACE_LAST", [0.0])
    monkeypatch.setattr(queue, "TRAIN_SIZE", [2])
    monkeypatch.setattr(queue.budget, "swap_mb", lambda: 0.0)
    (state / "harness.toml").write_text("[spend]\nday_usd = 100\n")
    kw = dict(slots=40, per_core=0.1, spent=0)
    _trains(9)
    _waiting_lanes(state, ["train"] * 5, queued=False)
    assert queue.follow_capacity(state, 3, now=1000.0, **kw) == 4, "nine trains: the pile rule does not act, the old rule goes up"
    queue.WRITERS[0] = 3
    _trains(1)  # 10 trains of 30 min, size 2: 4 steps an hour; 5 steps = 1.25 h
    assert queue.follow_capacity(state, 3, now=2000.0, **kw) == 3, "between 1 h and 2 h: held, not raised"
    _waiting_lanes(state, ["train"] * 5, pre="x", queued=False)  # 10 steps: 2.5 h
    assert queue.follow_capacity(state, 3, now=3000.0, **kw) == 2, "over 2 h: down one"
    assert queue.follow_capacity(state, 3, now=3600.0, **kw) == 2, "inside 20 min: nothing changes"
    rows = [r for r in journal.read() if r["event"] == "capacity" and r.get("reason") == "pile"]
    assert len(rows) == 1 and rows[0]["pile"] == 10 and rows[0]["landing_per_h"] == 4.0
    lanes = queue.load()
    for x in lanes:
        x["steps"][0]["state"] = "landed"
    queue.save(lanes)
    monkeypatch.setattr(queue.budget, "swap_mb", lambda: queue.budget.SWAP_MB_MAX * 0.75)
    assert queue.follow_capacity(state, 3, now=9000.0, pressure="warn", **kw) == 2, "swap over half the bound under pressure: not up"
    monkeypatch.setattr(queue.budget, "swap_mb", lambda: 0.0)
    assert queue.follow_capacity(state, 3, now=9000.0, **kw) == 3, "an empty pile, room: up one"
    queue.LANES_MAX[0] = 0
    assert queue.follow_capacity(state, 3, now=20000.0, **kw) == 0, "lanes_max unset: no pacing"


def test_the_20_minute_hold_never_delays_the_swap_load_or_checks_downs(state, monkeypatch):
    """With 10 trains in the journal and a pile change just made, swap over SWAP_MB_MAX still lowers the writers at once."""
    monkeypatch.setattr(queue, "LANES_MAX", [4])
    monkeypatch.setattr(queue, "LANES_MIN", [1])
    monkeypatch.setattr(queue, "WRITERS", [3])
    monkeypatch.setattr(queue, "PACE_LAST", [0.0])
    monkeypatch.setattr(queue, "TRAIN_SIZE", [2])
    monkeypatch.setattr(queue.budget, "swap_mb", lambda: 0.0)
    (state / "harness.toml").write_text("[spend]\nday_usd = 100\n")
    _trains(10)
    _waiting_lanes(state, ["train"] * 10, queued=False)
    kw = dict(slots=40, per_core=0.1, spent=0)
    assert queue.follow_capacity(state, 3, now=5000.0, **kw) == 2, "pile: down one"
    assert queue.follow_capacity(state, 3, now=5100.0, swap_mb=queue.budget.SWAP_MB_MAX + 1, pressure="warn", **kw) == 1, "swap: down at once"
    assert queue.PACE_LAST[0] == 5000.0, "only a pile or room change restarts the hold"


def test_writers_follow_the_free_memory_two_writers_to_go_up_under_one_to_go_down(state, monkeypatch):
    """#9188: a writer is added only with free memory for two of them (2 x rss_mb), taken away under one's; the row journals both."""
    monkeypatch.setattr(queue, "LANES_MAX", [4])
    monkeypatch.setattr(queue, "LANES_MIN", [1])
    monkeypatch.setattr(queue, "WRITERS", [0])
    (state / "harness.toml").write_text("[spend]\nday_usd = 100\n")
    kw = dict(slots=4, per_core=0.1, spent=0, swap_mb=0, pressure="normal", rss_mb=500)
    assert queue.follow_capacity(state, 2, free_mb=999, **kw) == 2, "under two writers' worth: held"
    assert queue.follow_capacity(state, 2, free_mb=1000, **kw) == 3, "two writers' worth: up one"
    assert queue.follow_capacity(state, 3, free_mb=499, **kw) == 2, "under one writer's: down one"
    row = [r for r in journal.read() if r.get("event") == "capacity"][-1]
    assert (row["reason"], row["free_mb"], row["rss_mb"]) == ("memory", 499, 500)


def test_the_tick_calls_follow_capacity_through_safe_and_it_reads_the_memory_itself(state, monkeypatch):
    """The tick's `_safe(follow_capacity, root, workers_n, slots)` takes positional arguments only: the free memory is read inside."""
    monkeypatch.setattr(queue, "LANES_MAX", [4])
    monkeypatch.setattr(queue, "LANES_MIN", [1])
    monkeypatch.setattr(queue, "WRITERS", [0])
    monkeypatch.setattr(queue.budget, "swap_mb", lambda: 0.0)
    monkeypatch.setattr(queue.budget, "free_mb", lambda: 100.0)
    (state / "harness.toml").write_text("[spend]\nday_usd = 100\n")
    assert queue._safe(queue.follow_capacity, state, 3, 4) == 2, "100 MB free under one 200 MB writer: down one, and no helper-error"
    assert not [r for r in journal.read() if r.get("state") == "helper-error"]


def test_session_rss_is_the_mean_of_the_claude_processes_else_the_default(monkeypatch):
    from fichero_builder import budget
    monkeypatch.undo()
    ps = "  1024 /usr/local/bin/claude --x\n  3072 claude\n 9999 /bin/zsh\n  500 /x/claude-helper\n"
    monkeypatch.setattr(budget, "_out", lambda a: ps)
    assert budget.session_rss_mb() == 2.0
    monkeypatch.setattr(budget, "_out", lambda a: " 9999 /bin/zsh\n")
    assert budget.session_rss_mb() == budget.RSS_DEFAULT_MB


def test_the_free_memory_is_one_sysctl_and_the_installed_memory_is_read_once(monkeypatch):
    from fichero_builder import budget
    monkeypatch.undo()
    calls = []

    def out(a):
        calls.append(a)
        return "17179869184\n" if "hw.memsize" in a else "25\n"
    monkeypatch.setattr(budget, "_out", out)
    monkeypatch.setattr(budget, "_MEMSIZE_MB", 0)
    assert budget.free_mb() == 4096.0 and budget.free_mb() == 4096.0
    assert [c[-1] for c in calls] == ["hw.memsize", "kern.memorystatus_level", "kern.memorystatus_level"], "no memory_pressure, no vm_stat"
    monkeypatch.setattr(budget, "_out", lambda a: "")
    with pytest.raises(OSError):
        budget.free_mb()
