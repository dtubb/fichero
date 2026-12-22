"""local.runner.reap-orphan-worker-builds (#8426): the builder reaps a worker's orphaned or idle swift-build / Xcode build / swift-frontend."""
from __future__ import annotations

import pytest

from fichero_builder import build_reap, jail, journal, queue

W = "jailed-user"  # never the account the tests run as: a jail whose user is the current one reaps nothing
#  pid ppid user etime %cpu command
PS = f"""\
  10     1 {W}    01:18:00  0.0 /usr/bin/swift-build --package-path /wr/wt-owner-bugs/fichero
  11    10 {W}    01:17:00  0.0 /usr/bin/swift-frontend -frontend -c a.swift
  12    10 {W}    01:17:00  0.0 /usr/bin/swift-frontend -frontend -c b.swift
  13    12 {W}    01:17:00  0.0 /usr/bin/clang -c x.c
  20   500 {W}    00:30:00  0.0 /usr/bin/swift-build --package-path /wr/wt-live/fichero
  21    20 {W}    00:30:00 95.0 /usr/bin/swift-frontend -frontend -c c.swift
  30   500 {W}    00:30:00  0.0 /usr/bin/swift-build --package-path /wr/wt-idle/fichero
  31    30 {W}    00:30:00  0.0 /usr/bin/swift-frontend -frontend -c d.swift
  40   500 {W}    00:03:00  0.0 /usr/bin/swift-build --package-path /wr/wt-young/fichero
  50     1 me         02:00:00  0.0 /usr/bin/swift-build --package-path /mine
  60     1 {W}    02:00:00  0.0 /opt/py/bin/python3 -m pytest tests
 500     1 {W}    09:00:00  0.0 claude --model x
"""


def test_an_orphaned_or_idle_worker_build_goes_with_its_children_and_a_live_or_young_or_foreign_one_stays():
    found = build_reap.find(PS, W)
    assert [(f["pid"], f["why"], sorted(f["tree"])) for f in found] == [(10, "orphaned", [10, 11, 12, 13]), (30, "idle", [30, 31])]
    assert found[0]["age_s"] == 4680


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(jail, "load", lambda root: jail.Jail(user=W, workroot="/wr"))
    monkeypatch.setattr(build_reap, "table", lambda: PS)
    monkeypatch.setattr(build_reap, "worktree_of", lambda j, pid: f"/wr/wt-{pid}")
    return tmp_path


def test_reap_terms_each_build_and_journals_pid_worktree_and_age(state, monkeypatch):
    sent = []
    monkeypatch.setattr(build_reap, "send", lambda j, sig, pids: sent.append((sig, sorted(pids))))
    monkeypatch.setattr(build_reap, "alive", lambda pids: [])
    assert build_reap.reap(str(state)) == 2
    assert sent == [("TERM", [10, 11, 12, 13]), ("TERM", [30, 31])], "nothing survived: no KILL"
    rows = [r for r in journal.read() if r["event"] == "build-reap"]
    assert [(r["pid"], r["worktree"], r["age_s"], r["why"]) for r in rows] == [(10, "/wr/wt-10", 4680, "orphaned"), (30, "/wr/wt-30", 1800, "idle")]


def test_a_process_that_outlives_the_term_is_killed_after_ten_seconds(state, monkeypatch):
    sent, slept = [], []
    monkeypatch.setattr(build_reap, "send", lambda j, sig, pids: sent.append((sig, sorted(pids))))
    monkeypatch.setattr(build_reap, "alive", lambda pids: [p for p in pids if p in (11, 12)])
    monkeypatch.setattr(build_reap, "sleep", slept.append)
    build_reap.reap(str(state))
    assert sent[:2] == [("TERM", [10, 11, 12, 13]), ("KILL", [11, 12])] and sum(slept) >= build_reap.TERM_WAIT_S == 10


def test_no_jail_reads_no_table(tmp_path, monkeypatch):
    monkeypatch.setattr(jail, "load", lambda root: None)
    monkeypatch.setattr(build_reap, "table", lambda: pytest.fail("no table without a jail"))
    assert build_reap.reap(str(tmp_path)) == 0


def test_the_loop_tick_reaps_worker_builds(state, monkeypatch):
    from test_queue_verb import Fake
    calls = []
    monkeypatch.setattr(build_reap, "reap", lambda root: calls.append(root) or 0)
    f = Fake()
    f.procs.root = str(state)
    queue.tick(f.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert calls == [str(state)]
