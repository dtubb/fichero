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
    fake = Fake(moved=True)  # the loop-wide origin range is not empty: only the part's own range counts
    fake.procs.ahead_of_origin = lambda lane_: True
    monkeypatch.setattr(done_range, "ahead_of_base", lambda wt, base: False)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    assert queue.load()[0]["steps"][0]["state"] != "landed"
    assert queue.load()[0]["steps"][0]["state"] == "blocked"


def test_part_two_whose_issue_commits_are_on_origin_is_landed_not_blocked(state, monkeypatch):  # noqa: F811
    lane(state)
    _mark_part("p1head")
    fake = Fake(moved=True)
    monkeypatch.setattr(done_range, "ahead_of_base", lambda wt, base: False)
    fake.procs.origin_landing = lambda lane_, step: "abc123456789"
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    ln = queue.load()[0]
    assert ln["steps"][0]["state"] == "landed" and ln["cursor"] == 1
