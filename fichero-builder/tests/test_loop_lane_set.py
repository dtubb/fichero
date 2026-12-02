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
    assert queue._working(_waiting_lanes(state, ["sent", "red", "fixing", "blocked"], pre="x", queued=False)) == 4, "writers keep their slot"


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
    set_lane(head="hp2", paused_by="person")  # a person's pause: told, never lifted by the rule
    for _ in range(3):
        queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert len(alerts()) == 1 and "a person paused it" in alerts()[0]["what"] and not [r for r in journal.read() if r.get("event") == "alert-answer"]
    assert next(x for x in queue.load() if x["id"] == "p")["paused"] is True, "a person's pause stays"
    set_lane(head="hp3", paused_by="loop", paused_done_told="")  # a pause the loop made: the rule lifts it
    for _ in range(3):
        queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    assert len(calls) == 3
    assert len(alerts()) == 2 and "resume" in alerts()[1]["actions"]
    (ans,) = [r for r in journal.read() if r.get("event") == "alert-answer" and r.get("rule")]
    assert ans["id"] == alerts()[1]["id"] and ans["action"] == "resume" and ans["rule"] == "paused-done-head", "the rule resumed it, and the journal says so"
    assert next(x for x in queue.load() if x["id"] == "p")["paused"] is False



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
