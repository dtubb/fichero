"""#9250: the loop reaps what it started: a worker wrapper whose lane holds no such feed, and a stray `status` / `waves plan`."""
from __future__ import annotations

import types

import pytest

from fichero_builder import build_reap, journal, queue, worker_reap

J = types.SimpleNamespace(user="w", sudo="sudo")
RUN = "/py -m fichero_builder run --worktree /w --feed {feed} --seq 1"
PS = f"""\
  10     1 w 1-06:00:00 sudo -n -u w sh -c cd /w && {RUN.format(feed="/wr/inbox-gone-1")}
  11    10 w 1-06:00:00 sh -c cd /w && {RUN.format(feed="/wr/inbox-gone-1")}
  20     1 w 1-06:00:00 sudo -n -u w sh -c cd /w && {RUN.format(feed="/wr/inbox-l1-1")}
  21    20 w 1-06:00:00 sh -c cd /w && {RUN.format(feed="/wr/inbox-l1-1")}
  30     1 w       01:00 sudo -n -u w sh -c cd /w && {RUN.format(feed="/wr/inbox-new-1")}
  40     1 w 1-18:00:00 /py -m fichero_builder status
  41     1 w 1-18:00:00 /py -m fichero_builder waves plan
  42     1 w       10:00 /py -m fichero_builder status
  43     1 other 1-18:00:00 /py -m fichero_builder status
  50     1 w 1-18:00:00 /py -m fichero_builder run --worktree /w --feed /wr/inbox-gone-1 --seq 1
"""
LANES = [{"id": "l1", "feed": "/wr/inbox-l1-1"}, {"id": "stopped", "feed": ""}]


def test_the_strays_are_the_outermost_old_wrappers_of_no_lane_and_old_status_runs():
    found = worker_reap.strays(PS, "w", LANES)
    assert [(f["pid"], f["why"]) for f in found] == [(10, "feed /wr/inbox-gone-1 is held by no lane"), (40, "status older than 60 min"),
                                                     (41, "waves plan older than 60 min"), (50, "feed /wr/inbox-gone-1 is held by no lane")]
    assert sorted(found[0]["tree"]) == [10, 11]  # a lane's own wrapper (20), a young one (30), a young status (42) and another user's (43) stay


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def test_the_loop_stops_them_term_then_kill_and_writes_one_row_each(state, monkeypatch):
    sent = []
    monkeypatch.setattr(worker_reap, "table", lambda: PS)
    monkeypatch.setattr(build_reap, "send", lambda j, sig, pids: sent.append((sig, sorted(pids))))
    monkeypatch.setattr(build_reap, "alive", lambda pids: [p for p in pids if p == 11])
    monkeypatch.setattr(build_reap, "sleep", lambda s: None)
    assert worker_reap.reap_strays(J, LANES) == 4
    assert sent[:2] == [("TERM", [10, 11]), ("KILL", [11])]
    rows = [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "stray-reaped"]
    assert len(rows) == 4 and "no lane" in rows[0]["detail"] and "10" in rows[0]["detail"]


def test_without_a_jail_user_nothing_is_read(state, monkeypatch):
    monkeypatch.setattr(worker_reap, "table", lambda: pytest.fail("no table without a jail user"))
    assert worker_reap.reap_strays(None, LANES) == 0 and worker_reap.reap_strays(types.SimpleNamespace(user=""), LANES) == 0


def test_the_tick_calls_it_after_the_run_and_pane_reaps():
    import inspect

    assert "worker_reap.reap_strays(jail.load(root), load())" in inspect.getsource(queue.real_procs)
