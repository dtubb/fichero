"""local.flow.idle-sessions-close (#6887): behind [loop].close_idle_sessions, a worker session with no step being written (its step in a
train, cleared and waiting, parked, or blocked over 30 min) is closed once its handoff is newer than its last write, and the step's next
session starts from that handoff. With no such handoff the session stays open and one row says why. Processes are fakes."""
from __future__ import annotations

import getpass
import os
import types
from pathlib import Path

import pytest

from fichero_builder import journal, queue, waiting
from test_queue_verb import Fake


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "CLOSE_IDLE", [True])
    return tmp_path


def make(tmp, names, state="train", **extra):
    for n in names:
        (tmp / f"b{n}").write_text(f"brief {n}")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    for x in lanes:
        if x["id"] in {f"l{n}" for n in names}:
            x["steps"][0].update(state=state, head="h" + x["steps"][0]["step"], train_since=1.0, **extra)
            x["feed"] = f"/feed/{x['id']}"
    queue.save(lanes)


def with_handoffs(tmp, fake, lanes):
    hand = {}
    for lid in lanes:
        (f := tmp / f"HANDOFF-{lid}.md").write_text(f"HANDOFF of {lid}: item 2 is next\n")
        hand[lid] = str(f)
    fake.procs.handoff_of = lambda lane: Path(hand[lane["id"]]).read_text() if lane["id"] in hand else ""
    return hand


def tick_all(fake, handles):
    for x in queue.load():
        queue.tick_lane(x, fake.procs, handles, workers_n=8, push=False, out=lambda s: None)


def rows(state):
    return [r for r in journal.read() if r.get("event") == "queue" and r.get("state") == state]


def test_eight_lanes_with_five_steps_in_a_train_leave_at_most_three_sessions(world):
    make(world, ["1", "2", "3", "4", "5"])
    make(world, ["6", "7", "8"], state="sent")
    fake = Fake()
    with_handoffs(world, fake, [f"l{n}" for n in range(1, 9)])
    handles = {f"l{n}": f"proc-{n}" for n in range(1, 9)}
    tick_all(fake, handles)
    assert len(handles) <= 3 and sorted(handles) == ["l6", "l7", "l8"], handles
    assert sorted(fake.stops) == ["l1", "l2", "l3", "l4", "l5"]
    assert len(rows("idle-window-closed")) == 5


def test_a_reopened_step_s_first_prompt_holds_its_handoff(world):
    make(world, ["1"])
    fake = Fake()
    with_handoffs(world, fake, ["l1"])
    first = []
    fake.procs.start = lambda lane, step: (first.append(Path(queue.brief_of(step)).read_text()), "proc-new")[1]
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    assert handles == {} and fake.stops == ["l1"]
    lanes = queue.load()
    lanes[0]["steps"][0]["train_back"] = {"ok": False, "kind": "red", "why": "the train is red", "findings": "pytest: test_x failed"}
    queue.save(lanes)
    for _ in range(3):
        tick_all(fake, handles)
        if first:
            break
    assert len(first) == 1, "the step sent again starts one new session"
    assert "brief 1" in first[0] and "HANDOFF of l1: item 2 is next" in first[0] and "pytest: test_x failed" in first[0]


def test_a_session_with_no_handoff_is_not_closed_and_one_row_says_why(world):
    make(world, ["1"], state="blocked")
    lanes = queue.load()
    lanes[0]["steps"][0]["blocked_at"] = queue._now() - 31 * 60
    queue.save(lanes)
    fake = Fake()
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    tick_all(fake, handles)
    assert handles == {"l1": "proc-1"} and fake.stops == []
    kept = rows("idle-kept")
    assert len(kept) == 1 and "handoff" in kept[0]["detail"]


def test_a_step_in_a_train_has_no_session_even_with_no_handoff(world):
    make(world, ["1"])
    fake = Fake()
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    assert handles == {} and fake.stops == ["l1"]


def test_a_step_sent_back_from_the_train_starts_a_session_with_the_findings_and_the_head(world):
    make(world, ["1"])
    fake = Fake()
    first = []
    fake.procs.start = lambda lane, step: (first.append(Path(queue.brief_of(step)).read_text()), "proc-new")[1]
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    assert handles == {} and fake.stops == ["l1"]
    lanes = queue.load()
    lanes[0]["steps"][0]["train_back"] = {"ok": False, "kind": "red", "why": "the train is red", "findings": "pytest: test_x failed"}
    queue.save(lanes)
    for _ in range(3):
        tick_all(fake, handles)
        if first:
            break
    assert len(first) == 1 and "brief 1" in first[0] and "pytest: test_x failed" in first[0] and "h1" in first[0]


def test_a_step_blocked_over_30_minutes_closes_its_session_and_a_younger_one_does_not(world, monkeypatch):
    make(world, ["1", "2"], state="blocked")
    lanes = queue.load()
    now = queue._now()
    lanes[0]["steps"][0]["blocked_at"] = now - 31 * 60
    lanes[1]["steps"][0]["blocked_at"] = now - 29 * 60
    queue.save(lanes)
    fake = Fake()
    with_handoffs(world, fake, ["l1", "l2"])
    handles = {"l1": "proc-1", "l2": "proc-2"}
    tick_all(fake, handles)
    assert handles == {"l2": "proc-2"} and fake.stops == ["l1"]


def test_with_the_flag_off_nothing_changes(world, monkeypatch):
    monkeypatch.setattr(queue, "CLOSE_IDLE", [False])
    make(world, ["1"], state="done", train_cleared=True)
    fake = Fake()
    with_handoffs(world, fake, ["l1"])
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    assert handles == {"l1": "proc-1"} and fake.stops == []


def test_the_flag_reads_from_loop_rules(monkeypatch):
    monkeypatch.setattr(queue, "CLOSE_IDLE", [False])
    queue.apply_loop_cfg({"close_idle_sessions": True})
    assert queue.CLOSE_IDLE[0] is True
    queue.apply_loop_cfg({})
    assert queue.CLOSE_IDLE[0] is False, "absent from the rules: off"


def test_the_tick_row_counts_live_sessions_and_the_console_shows_them():
    from fichero_builder import console
    st = console.api_status([{"event": "loop", "state": "tick", "ts": "2026-12-04T10:00:00", "lanes": [], "busy": True, "sessions": 3}], [])
    assert st["live_sessions"] == 3 and "3 live session(s)" in st["lanes_note"]


def test_a_step_blocked_with_no_handoff_writes_one_idle_kept_row_as_the_minutes_pass(world, monkeypatch):
    make(world, ["1"], state="blocked")
    lanes = queue.load()
    now = queue._now()
    lanes[0]["steps"][0]["blocked_at"] = now - 31 * 60
    queue.save(lanes)
    fake = Fake()
    handles = {"l1": "proc-1"}
    for later in (0, 60, 120, 600):
        monkeypatch.setattr(queue, "_now", lambda later=later: now + later)
        tick_all(fake, handles)
    assert handles == {"l1": "proc-1"} and fake.stops == []
    assert len(rows("idle-kept")) == 1


def _tree(tmp):
    (tree := tmp / "wt").mkdir()
    (work := tmp / "work").mkdir()
    (work / "run-l1.log").write_text("x")
    os.utime(work / "run-l1.log", (1, 1))
    j = types.SimpleNamespace(user=getpass.getuser(), workroot=str(work), enabled=True)
    return tree, j, {"id": "l1", "worktree": str(tree)}


def test_the_handoff_read_is_the_tree_s_own_regular_file(tmp_path):
    tree, j, lane = _tree(tmp_path)
    (tree / "HANDOFF.md").write_text("item 2 is next\n")
    assert queue.handoff_newer(j, lane) == "item 2 is next\n"


def test_a_handoff_symlinked_out_of_the_tree_is_not_read(tmp_path):
    tree, j, lane = _tree(tmp_path)
    (secret := tmp_path / "owner-secret").write_text("token\n")
    (tree / "HANDOFF.md").symlink_to(secret)
    assert queue.handoff_newer(j, lane) == ""


def test_a_handoff_not_owned_by_the_jail_user_is_not_read(tmp_path):
    tree, j, lane = _tree(tmp_path)
    (tree / "HANDOFF.md").write_text("item 2 is next\n")
    j.user = "root"  # the file is this test's user's, not the jail user's: a hard link to another user's file looks like this
    assert queue.handoff_newer(j, lane) == ""


def _waiting(world, state, age_s, **extra):
    """local.queue.waiting-keeps-session (#8491): one lane whose step is blocked or parked on a question `age_s` ago."""
    make(world, ["1"], state=state, waiting="which baseline does the size guard read?", why="WAITING: which baseline does the size guard read?", **extra)
    lanes = queue.load()
    lanes[0]["steps"][0].update(blocked_at=queue._now() - age_s, entered_at=queue._now() - age_s)
    queue.save(lanes)
    fake = Fake()
    with_handoffs(world, fake, ["l1"])
    return fake, {"l1": "proc-1"}


@pytest.mark.parametrize("state", ["blocked", "parked"])
def test_a_step_waiting_on_a_question_keeps_its_session_past_30_minutes(world, state):
    fake, handles = _waiting(world, state, 31 * 60)
    tick_all(fake, handles)
    assert handles == {"l1": "proc-1"} and fake.stops == []
    assert rows("idle-window-closed") == []


@pytest.mark.parametrize("state", ["blocked", "parked"])
def test_a_waiting_step_s_session_closes_past_keep_waiting_hours(world, state, monkeypatch):
    monkeypatch.setattr(queue, "BLOCKED_H", [99.0])  # the watchdog's retry is not what closes it here
    fake, handles = _waiting(world, state, 6 * 3600 + 60)
    tick_all(fake, handles)
    assert handles == {} and fake.stops == ["l1"]


def test_a_step_in_fix_rounds_keeps_its_session_when_it_blocks(world):
    make(world, ["1"], state="blocked", fix_rounds=1)
    lanes = queue.load()
    lanes[0]["steps"][0]["blocked_at"] = queue._now() - 31 * 60
    queue.save(lanes)
    fake = Fake()
    with_handoffs(world, fake, ["l1"])
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    assert handles == {"l1": "proc-1"} and fake.stops == []


def test_the_watchdog_retry_of_a_waiting_step_is_typed_into_its_live_session(world):
    fake, handles = _waiting(world, "blocked", 4 * 3600 + 60)
    for _ in range(3):
        if fake.sent:
            break
        tick_all(fake, handles)
    assert fake.stops == [] and fake.starts == [], "the retry reaches the session that asked, not a fresh one"
    assert any("which baseline does the size guard read?" in t for t in fake.sent)


def test_the_answer_to_a_waiting_step_is_typed_into_the_same_session(world):
    fake, handles = _waiting(world, "blocked", 45 * 60)
    tick_all(fake, handles)
    aid = queue.alert("l1", "1", "WAITING: which baseline does the size guard read?", "q", ["send-back", "retry", "park"])
    rc, out = queue.answer(aid, "send-back", text="the one on the land branch")
    assert rc == 0, out
    for _ in range(3):
        if fake.sent:
            break
        tick_all(fake, handles)
    assert fake.stops == [] and fake.starts == [], "no fresh session for the answer"
    assert any("Answer: the one on the land branch" in t for t in fake.sent)


def test_keep_waiting_hours_reads_from_loop_rules(monkeypatch):
    monkeypatch.setattr(waiting, "KEEP_H", [6.0])
    queue.apply_loop_cfg({"keep_waiting_hours": 2})
    assert waiting.KEEP_H[0] == 2.0
    queue.apply_loop_cfg({})
    assert waiting.KEEP_H[0] == 6.0, "absent from the rules: the committed default"


def test_a_turn_end_row_records_the_writer_s_session_on_the_step(world):
    make(world, ["1"], state="sent")
    fake = Fake()
    sid = "0b3f6c1e-5d2a-4c8e-9f71-2a6d4e8b9c10"
    fake.procs.row = lambda lane: {"moved": False, "waiting": "which baseline?", "session": sid}
    tick_all(fake, {"l1": "proc-1"})
    assert queue.load()[0]["steps"][0]["claude_session"] == sid


def test_a_session_id_that_is_not_one_is_not_recorded(world):
    make(world, ["1"], state="sent")
    fake = Fake()
    fake.procs.row = lambda lane: {"moved": False, "waiting": "which baseline?", "session": "x; rm -rf ~"}
    tick_all(fake, {"l1": "proc-1"})
    assert "claude_session" not in queue.load()[0]["steps"][0]


@pytest.mark.parametrize("hostile", ["--dangerously-skip-permissions", "-0b3f6c1e-5d2a-4c8e-9f71-2a6d4e8b9c10", "0b3f6c1e5d2a4c8e9f712a6d4e8b9c10"])
def test_a_session_id_shaped_as_a_flag_is_not_recorded(world, hostile):
    """The session file's name is the worker's: only a uuid is kept, so nothing reaches claude's argv as an option."""
    make(world, ["1"], state="sent")
    fake = Fake()
    fake.procs.row = lambda lane: {"moved": False, "waiting": "which baseline?", "session": hostile}
    tick_all(fake, {"l1": "proc-1"})
    assert "claude_session" not in queue.load()[0]["steps"][0]


def test_a_step_in_fix_rounds_keeps_its_window_in_a_train_and_the_trains_red_reaches_that_live_session(world):
    make(world, ["1"], fix_rounds=1, entered_at=queue._now())
    fake = Fake()
    fake.procs.alive = lambda h: True
    with_handoffs(world, fake, ["l1"])
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    assert handles == {"l1": "proc-1"} and fake.stops == [] and rows("idle-window-closed") == []
    lanes = queue.load()
    lanes[0]["steps"][0]["train_back"] = {"ok": False, "kind": "red", "why": "the train is red", "findings": "pytest: test_x failed"}
    queue.save(lanes)
    for _ in range(3):
        if fake.sent:
            break
        tick_all(fake, handles)
    assert fake.starts == [] and any("pytest: test_x failed" in t for t in fake.sent), "the fix goes into the session that wrote the step"


def test_the_owner_stop_drops_the_recorded_session_so_resume_starts_fresh(world):
    make(world, ["1"], state="sent", claude_session="sess-0001-abcd")
    lanes = queue.load()
    lanes[0]["stop_at"] = 1  # the owner's grace is over
    queue.save(lanes)
    fake = Fake()
    handles = {"l1": "proc-1"}
    tick_all(fake, handles)
    s = queue.load()[0]["steps"][0]
    assert s["state"] == "queued" and "claude_session" not in s, "a stop is a fresh session from the tree, never the stopped one resumed"


def test_the_watchdog_retry_past_the_keep_window_is_a_fresh_session_not_a_resume(world):
    fake, handles = _waiting(world, "blocked", 6 * 3600 + 60, claude_session="sess-0001-abcd")
    tick_all(fake, handles)
    s = queue.load()[0]["steps"][0]
    assert s.get("block_retries") == 1 and "claude_session" not in s
    assert handles == {} and fake.stops == ["l1"]


def test_the_watchdog_retry_inside_the_keep_window_keeps_the_session_and_its_id(world):
    fake, handles = _waiting(world, "blocked", 4 * 3600 + 60, claude_session="sess-0001-abcd")
    tick_all(fake, handles)
    s = queue.load()[0]["steps"][0]
    assert s.get("block_retries") == 1 and s["claude_session"] == "sess-0001-abcd" and fake.stops == []


def test_a_tool_retry_is_a_fresh_session_not_a_resume(world):
    s = {"step": "1", "claude_session": "sess-0001-abcd", "waiting": "tool: builder-try gave no verdict"}
    assert waiting.tool_retry({"waiting": "tool: builder-try gave no verdict"}, s, "l1")
    assert "claude_session" not in s
