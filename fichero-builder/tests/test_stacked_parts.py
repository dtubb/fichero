"""#9181: a stacked part keeps its own range (from the head of the part before it) and, when that range is empty, lands if origin holds its issue commits."""
from __future__ import annotations

import subprocess

from fichero_builder import done_range, queue
from test_loop import state  # noqa: F401  (fixture)
from test_queue_verb import Fake, lane


def _mark_part(base):
    ls = queue.load()
    ls[0]["steps"][0]["part_base"] = base
    queue.save(ls)


def test_a_part_range_is_counted_from_the_head_of_the_part_before_it(tmp_path):
    def g(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q", "-b", "integration")
    for n in ("a", "b"):
        (tmp_path / n).write_text(n), g("add", "."), g("commit", "-qm", n)
    part1 = g("rev-parse", "HEAD")
    assert done_range.ahead_of_base(str(tmp_path), "HEAD~1") and not done_range.ahead_of_base(str(tmp_path), part1)
    assert not done_range.ahead_of_base(str(tmp_path / "nowhere"), part1), "git cannot say"


def test_part_two_with_no_commit_past_part_one_and_nothing_on_origin_is_told_back(state, monkeypatch):  # noqa: F811
    lane(state)
    _mark_part("p1head")
    fake = Fake(moved=False)  # the loop-wide origin range is not empty: only the part's own range counts
    fake.procs.ahead_of_origin = lambda lane_: True
    monkeypatch.setattr(done_range, "ahead_of_base", lambda wt, base: False)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    assert queue.load()[0]["steps"][0]["state"] != "landed"
    assert queue.load()[0]["steps"][0]["state"] == "blocked"


def test_part_two_whose_issue_commits_are_on_origin_is_landed_not_blocked(state, monkeypatch):  # noqa: F811
    lane(state)
    _mark_part("p1head")
    fake = Fake(moved=False)
    monkeypatch.setattr(done_range, "ahead_of_base", lambda wt, base: False)
    fake.procs.origin_landing = lambda lane_, step: "abc123456789"
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    ln = queue.load()[0]
    assert ln["steps"][0]["state"] == "landed" and ln["cursor"] == 1


def test_a_stack_of_depth_three_boards_one_train_together(tmp_path, monkeypatch):
    """#9181: [loop].stack_depth = 2: step 2 stacks on 1, step 3 on 2, and the three board one train, each right behind the one under it."""
    from test_work_tree import _stacked_world, _st
    fake, tick, _h = _stacked_world(tmp_path, monkeypatch)
    monkeypatch.setattr(queue, "STACK_DEPTH", [2])
    tick(8)
    lane, st = _st()
    assert st["2"]["stacked_on"] == "1" and st["3"]["stacked_on"] == "2" and st["3"]["stack_base"] == "h2"
    assert [s["step"] for s in queue.live_steps(lane)] == ["1", "2", "3"] and lane["cursor"] == 2
    assert [s["step"] for _x, s in queue._waiting_for_train()] == ["1", "2", "3"]


def test_a_bottom_step_sent_back_unwinds_a_depth_three_stack_one_level_per_tick(tmp_path, monkeypatch):
    """#9181: 1 is sent back while 2 (on 1) and 3 (on 2) still wait: 3 is set aside, then 2, and the cursor ends on 1."""
    from test_work_tree import _stacked_world, _st
    fake, tick, _h = _stacked_world(tmp_path, monkeypatch)
    monkeypatch.setattr(queue, "STACK_DEPTH", [2])
    tick(8)
    assert _st()[0]["cursor"] == 2
    lanes = queue.load()
    lanes[0]["steps"][0]["train_back"] = {"ok": False, "kind": "red", "why": "the train is red", "findings": "f"}
    queue.save(lanes)
    tick()
    lane, st = _st()
    assert lane["cursor"] == 1 and st["3"]["stack_held"]["under_head"] == "h2" and "stacked_on" not in st["3"]
    tick()
    lane, st = _st()
    assert lane["cursor"] == 0 and st["2"]["stack_held"]["under_head"] == "h1" and "stacked_on" not in st["2"]


def test_a_part_with_commits_only_from_origin_moving_past_its_base_is_not_ahead(state, monkeypatch):  # noqa: F811
    """#9181: past part_base but not past origin (a rebase onto other lanes' commits): told back, not checked."""
    lane(state)
    _mark_part("p1head")
    fake = Fake(moved=False)
    fake.procs.ahead_of_origin = lambda lane_: False
    monkeypatch.setattr(done_range, "ahead_of_base", lambda wt, base: True)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    assert queue.load()[0]["steps"][0]["state"] == "blocked"


def test_after_the_unwind_the_top_of_a_depth_three_stack_goes_back_on_the_green_step_under_it(tmp_path, monkeypatch):
    """#9181: 1 sent back, 3 and 2 set aside; 1 green again resumes 2 on its head, and 2 green again resumes 3 on 2's head."""
    from test_work_tree import _stacked_world, _st
    fake, tick, _h = _stacked_world(tmp_path, monkeypatch)
    monkeypatch.setattr(queue, "STACK_DEPTH", [2])
    tick(8)
    lanes = queue.load()
    lanes[0]["steps"][0]["train_back"] = {"ok": False, "kind": "red", "why": "red", "findings": "f"}
    queue.save(lanes)
    tick(2)
    fake.heads["1"], fake.heads["2"] = "h1b", "h2b"
    tick(8)
    lane, st = _st()
    assert ("2", "h1") in fake.resumes and ("3", "h2") in fake.resumes
    assert st["2"]["stacked_on"] == "1" and st["3"]["stacked_on"] == "2" and "stack_held" not in st["3"]
