"""local.train.stranded-steps-requeue: what an unattended night needs of the queue. Processes are fakes."""
from __future__ import annotations

import os
import types

import pytest

from fichero_builder import journal, queue, queue_withdraw, train
from test_train_queue import Clock


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    clock = Clock()
    monkeypatch.setattr(queue, "_now", clock)
    monkeypatch.setattr(queue, "TRAIN", [train.Cfg()])
    monkeypatch.setattr(queue, "RESUME", {})
    monkeypatch.setattr(queue, "TRAIN_THREAD", [None])
    monkeypatch.setattr(queue, "SECOND", {})
    return tmp_path, clock


def lane_with(tmp, n, **step):
    (tmp / f"b{n}").write_text("brief")
    queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lane = next(x for x in lanes if x["id"] == f"l{n}")
    lane["steps"][0].update(step)
    queue.save(lanes)


def first_step(n):
    return next(x for x in queue.load() if x["id"] == f"l{n}")["steps"][0]


def rows(state):
    return [r for r in journal.read() if r["event"] == "queue" and r.get("state") == state]


def test_a_train_step_naming_a_dead_train_is_requeued(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="train", train_id="t-dead", train_pos=2)
    assert queue.requeue_stranded_trains() == ["l1/1"]
    st = first_step("1")
    assert "train_id" not in st and "train_pos" not in st
    (row,) = rows("train-requeued")
    assert "t-dead" in row["detail"]


def test_a_step_waiting_on_a_dead_train_loses_its_marks(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="train", train_wait_land="t-dead", train_after=["t-dead"])
    queue.requeue_stranded_trains()
    assert first_step("1")["train_after"] == []


def test_a_train_with_a_young_record_or_a_live_thread_keeps_its_steps(world):
    tmp, clock = world
    lane_with(tmp, "1", state="train", train_id="t-young")
    lane_with(tmp, "2", state="train", train_id="t-resume")
    journal.STATE.mkdir(parents=True, exist_ok=True)
    queue.train_record("t-young").write_text("{}")
    os.utime(queue.train_record("t-young"), (clock.t - 60, clock.t - 60))
    queue.RESUME["t-resume"] = {}
    assert queue.requeue_stranded_trains() == []
    assert first_step("1")["train_id"] == "t-young" and first_step("2")["train_id"] == "t-resume"


def test_an_old_record_does_not_keep_a_train_alive(world):
    tmp, clock = world
    lane_with(tmp, "1", state="train", train_id="t-old")
    journal.STATE.mkdir(parents=True, exist_ok=True)
    queue.train_record("t-old").write_text("{}")
    old = clock.t - queue.TRAIN[0].max_run_min * 60 - 10
    os.utime(queue.train_record("t-old"), (old, old))
    assert queue.requeue_stranded_trains() == ["l1/1"]


def test_a_step_held_on_steps_still_in_the_queue_is_left_to_manage(world):
    tmp, _clock = world
    lane_with(tmp, "2", state="queued")
    lane_with(tmp, "1", state="train", train_wait_land="t-dead", train_after=["l2/2"])
    assert queue.requeue_stranded_trains() == []
    assert first_step("1")["train_after"] == ["l2/2"] and not rows("train-requeued")


def test_a_step_sent_back_is_not_requeued(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="train", train_id="t-dead", train_back="culprit")
    assert queue.requeue_stranded_trains() == []


def test_a_cursor_on_a_parked_step_goes_to_the_earliest_done_step(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="parked")
    lanes = queue.load()
    lane = lanes[0]
    lane["steps"] += [dict(lane["steps"][0], step="2", state="done"), dict(lane["steps"][0], step="3", state="done")]
    lane["cursor"] = 0
    queue.save(lanes)
    queue.snapshot(queue.load()[0])
    assert queue._cursor_to_stranded(queue.load()[0]) is True
    assert queue.load()[0]["cursor"] == 1
    (row,) = rows("cursor-advanced")
    assert row["step"] == "2"


def test_a_cursor_on_a_live_step_stays(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="queued")
    lanes = queue.load()
    lanes[0]["steps"].append(dict(lanes[0]["steps"][0], step="2", state="done"))
    queue.save(lanes)
    queue.snapshot(queue.load()[0])
    assert queue._cursor_to_stranded(queue.load()[0]) is False
    assert queue.load()[0]["cursor"] == 0 and not rows("cursor-advanced")


# local.run.no-orphan-workers: a `builder run` or a pane no lane's live session owns is reaped each tick
J = types.SimpleNamespace(user="w", sudo="sudo", workroot="/wr")


def run_line(pid, ppid, feed):
    return f"{pid} {ppid} PATH=/b /py -m fichero_builder run --worktree /w --feed {feed} --seq 1"


class Procs:
    def __init__(self, monkeypatch, lines, panes="", alive=()):
        self.killed, self.tmux = [], []
        self.lines, self.panes = lines, panes
        monkeypatch.setattr(queue, "run_table", lambda j: "\n".join(self.lines))
        monkeypatch.setattr(queue, "process_table", lambda: "\n".join(" ".join(x.split()[:2]) for x in self.lines))
        monkeypatch.setattr(queue, "kill_pids", lambda j, pids: self.killed.append(sorted(pids)))
        monkeypatch.setattr(queue, "pid_alive", lambda pid: pid in alive)
        monkeypatch.setattr(queue, "tmux_as_worker", self.tm)

    def tm(self, j, *args):
        self.tmux.append(args)
        return self.panes if args[0] == "list-panes" and "-a" in args else ""


def managed(lid, feed, session_pid=0, **kw):
    return {"id": lid, "feed": feed, "session_pid": session_pid, "steps": [], "cursor": 0, **kw}


def test_a_run_of_no_lane_is_reaped_with_its_tree(world, monkeypatch):
    p = Procs(monkeypatch, [run_line(50, 1, "/wr/inbox-gone-1"), "51 50 claude"])
    queue.reap_orphan_runs(J, [managed("l1", "/wr/inbox-l1-1")], set())
    assert p.killed == [[50, 51]]
    (row,) = rows("run-reaped")
    assert "/wr/inbox-gone-1" in row["detail"]


def test_a_run_under_the_lanes_live_session_stays_and_the_others_go(world, monkeypatch):
    p = Procs(monkeypatch, ["10 1 sudo", "11 10 sh -c x", run_line(12, 11, "/wr/inbox-l1-1"), run_line(40, 1, "/wr/inbox-l1-1")], alive={10})
    queue.reap_orphan_runs(J, [managed("l1", "/wr/inbox-l1-1", session_pid=10)], set())
    assert p.killed == [[40]] and len(rows("run-reaped")) == 1


def test_with_no_live_session_the_newest_run_is_the_adopted_watcher(world, monkeypatch):
    p = Procs(monkeypatch, [run_line(30, 1, "/wr/inbox-l1-1"), run_line(31, 1, "/wr/inbox-l1-1")])
    queue.reap_orphan_runs(J, [managed("l1", "/wr/inbox-l1-1", session_pid=9)], set())
    assert p.killed == [[30]]


def test_a_shell_wrapper_holding_the_feed_is_not_a_run(world, monkeypatch):
    p = Procs(monkeypatch, ["60 1 sh -c cd x && /py -m fichero_builder run --feed /wr/inbox-gone-1"])
    queue.reap_orphan_runs(J, [], set())
    assert p.killed == [] and not rows("run-reaped")


def test_an_external_lanes_feed_is_never_reaped(world, monkeypatch):
    p = Procs(monkeypatch, [run_line(70, 1, "/wr/inbox-ext-1")])
    queue.reap_orphan_runs(J, [managed("ext", "/wr/inbox-ext-1", kind="external")], set())
    assert p.killed == []


def test_an_extra_newer_pane_is_killed_and_the_sessions_older_pane_named_by_attach_stays(world, monkeypatch):
    # tmux starts each pane's process itself (a child of its server, pid 5); the run only names its pane with `--attach`
    p = Procs(monkeypatch, ["5 1 tmux", run_line(80, 1, "/wr/inbox-l1-1") + " --attach %3", "81 5 claude", "90 5 zsh"],
              panes="l1\t%3\t81\nl1\t%5\t90\nother\t%6\t99\n", alive={80})
    queue.reap_orphan_runs(J, [managed("l1", "/wr/inbox-l1-1", session_pid=80)], set())
    assert ("kill-pane", "-t", "%5") in p.tmux and ("kill-pane", "-t", "%3") not in p.tmux and ("kill-pane", "-t", "%6") not in p.tmux
    assert p.killed == [[90]]
    (row,) = rows("pane-reaped")
    assert "%5" in row["detail"]


def test_a_lane_outside_the_ticked_lanes_keeps_its_run_and_a_lane_starting_keeps_its_panes(world, monkeypatch):
    p = Procs(monkeypatch, [run_line(50, 1, "/wr/inbox-off-1"), run_line(51, 1, "/wr/inbox-off-1"), "90 5 zsh", "91 5 zsh"],
              panes="l1\t%3\t90\nl1\t%5\t91\n")
    queue.reap_orphan_runs(J, [managed("l1", "/wr/inbox-l1-1")], {"l1"}, [managed("l1", "/wr/inbox-l1-1"), managed("off", "/wr/inbox-off-1")])
    assert p.killed == [] and not rows("run-reaped") and not rows("pane-reaped")


def test_with_no_run_to_name_the_session_the_newest_pane_stays(world, monkeypatch):
    p = Procs(monkeypatch, ["90 1 zsh", "91 1 zsh"], panes="l1\t%3\t90\nl1\t%5\t91\n")
    queue.reap_orphan_runs(J, [managed("l1", "/wr/inbox-l1-1")], set())
    assert ("kill-pane", "-t", "%3") in p.tmux and ("kill-pane", "-t", "%5") not in p.tmux


# local.check.gate-run-sweep: a runner under the disk floor loses its own old `run-*` dirs
def test_a_runner_under_the_floor_sweeps_its_old_run_dirs_and_writes_one_row(world):
    from fichero_builder import check_tool
    seen = []

    def ssh(host, script, timeout_s, **kw):
        seen.append((host, script))
        return types.SimpleNamespace(returncode=0, stdout=b"12\n", stderr=b"")
    assert check_tool.sweep_gate_runs("m4:/gate", 8, ssh=ssh) == 12.0
    (host, script), = seen
    assert host == "m4" and "cd /gate" in script
    assert "-name 'run-*'" in script and "-mmin +480" in script, "older than run_keep_h hours"
    assert "pgrep -f" in script, "a dir a live check uses is skipped"
    (row,) = [r for r in journal.read() if r.get("state") == "gate-runs-swept"]
    assert row["runner"] == "m4:/gate" and row["freed_gb"] == 12.0


def test_a_failed_sweep_raises_and_writes_no_row(world):
    from fichero_builder import check_tool
    with pytest.raises(OSError):
        check_tool.sweep_gate_runs("m4:/gate", 8, ssh=lambda *a, **k: types.SimpleNamespace(returncode=1, stdout=b"", stderr=b"denied"))
    assert not [r for r in journal.read() if r.get("state") == "gate-runs-swept"]


def test_count_slots_sweeps_a_runner_under_the_disk_floor(world, monkeypatch):
    from fichero_builder import check_tool
    swept = []
    monkeypatch.setattr(check_tool, "sweep_gate_runs", lambda remote, keep_h, **k: swept.append((remote, keep_h)) or 3.0)
    monkeypatch.setattr(queue, "DISK_FLOOR_GB", [20.0])
    monkeypatch.setattr(queue, "PROBED_AT", [0.0])  # earlier tests leave the probe timer set
    monkeypatch.setattr(queue, "PROBING", [None])
    cfg = check_tool.Config(machines={}, run_keep_h=6)
    monkeypatch.setattr(check_tool, "load", lambda root: cfg)
    monkeypatch.setattr(check_tool, "pinned_root", lambda root: root)
    monkeypatch.setattr(check_tool, "_runners", lambda c: ["m4:/gate", "imac:/gate"])
    monkeypatch.setattr(check_tool, "sysdisk_watch", lambda *a, **k: None)
    free = {"m4:/gate": 5.0, "imac:/gate": 50.0}
    queue.count_slots("/r", probe=lambda n: {"reachable": True, "free_gb": free[n], "slots": 1})
    assert swept == [("m4:/gate", 6)]


def _ended(world, **step):
    tmp, _clock = world
    lane_with(tmp, "1", state="train", head="h1", train_id="t-red", train_pos=0, train_since=1.0, **step)
    return train.Result(id="t-red", steps=["l1/1"], result="red", back={"l1/1": {"kind": "red", "why": "swift-tests red"}})


def test_a_red_train_clears_the_train_id_of_the_step_it_sends_back(world):  # #8607
    res = _ended(world)
    queue.apply_train(res, [{"key": "l1/1", "head": "h1"}])
    st = first_step("1")
    assert st["train_back"]["why"] == "swift-tests red" and "train_id" not in st and "train_pos" not in st


def test_a_step_left_boarded_on_an_ended_train_is_repaired_by_the_next_tick(world):  # #8607
    _ended(world, train_back={"ok": False, "kind": "red", "why": "red"})
    assert queue_withdraw.release_ended_boardings() == ["l1/1"]
    st = first_step("1")
    assert "train_id" not in st and "train_back" in st, "the lane still takes its fix brief"
    assert rows("train-unboarded")


def test_park_and_send_back_work_on_a_step_whose_train_ended(world):  # #8607
    from fichero_builder import queue_withdraw

    def withdraw(action):
        lanes = queue.load()
        return queue_withdraw.withdraw(lanes, lanes[0], lanes[0]["steps"][0], action, "its train ended")
    for action in ("send-back", "park"):
        _ended(world)
        queue.RESUME["t-red"] = {}
        assert "has boarded t-red" in withdraw(action), "a live train still decides"
        queue.RESUME.clear()
        assert withdraw(action) == ""
        queue.save([])


def test_a_send_back_from_another_process_sees_the_loops_live_train(world):  # #8744
    from fichero_builder import check_tool
    _ended(world)

    def withdraw():
        lanes = queue.load()
        return queue_withdraw.withdraw(lanes, lanes[0], lanes[0]["steps"][0], "send-back", "the fix")
    queue.RESUME["t-red"] = {}  # the loop runs t-red in its own process
    queue_withdraw.publish_live(queue._live_train_ids(published=False))  # its tick writes what it runs
    queue.RESUME.clear()  # the CLI process holds no train thread of its own
    assert "has boarded t-red" in withdraw(), "the loop's live train still decides"
    check_tool._state_json_write(queue_withdraw.LIVE_FILE, {"ids": ["t-red"], "at": 0})  # the loop stopped writing long ago
    assert withdraw() == "", "a loop that stopped writing names no live train"


def test_a_train_that_ended_after_its_tick_published_it_is_not_live_inside_the_loop(world):  # #8744
    queue.RESUME["t-red"] = {}
    queue_withdraw.publish_live(queue._live_train_ids(published=False))  # the tick wrote t-red as live
    queue.RESUME.clear()  # the train ended after that publish; the file is still fresh
    assert "t-red" not in queue._live_train_ids(), "the loop reads its own threads, not its published file"
