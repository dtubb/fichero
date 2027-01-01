"""#8550: the loop reports its own resident memory in each tick row, and the watchdog restarts a loop that
has grown past LOOP_RSS_MAX_MB between trains (never during one), so growth shows in the journal and is bounded."""
from __future__ import annotations

import json
import os
import time
import types

import pytest

from fichero_builder import journal, queue, watchdog
from test_queue_verb import Fake, lane, run


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    journal.STATE.mkdir(parents=True)
    return tmp_path


def test_own_rss_mb_reads_this_process_in_megabytes():
    rss = journal.own_rss_mb()
    assert rss is not None and 1 < rss < 1_000_000, rss


def test_each_tick_row_carries_the_loop_rss(state, monkeypatch):
    lane(state)
    monkeypatch.setattr(journal, "own_rss_mb", lambda: 1234.5)
    run(Fake(), heartbeat=True)  # the tick row is written only by a heartbeat loop
    ticks = [r for r in journal.read() if r.get("event") == "loop" and r.get("state") == "tick"]
    assert ticks and all(r["rss_mb"] == 1234.5 for r in ticks), ticks


def _world(state, monkeypatch, rss_mb, tick_ago=60, started_ago=5000, train=False):
    """One tick row at `tick_ago` seconds ago carrying `rss_mb`, a live loop started `started_ago` seconds ago."""
    def row(ago, st, **kw):
        journal.append("loop", state=st, **kw)
        rows = journal.read()
        rows[-1]["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(1_000_000 - ago))
        journal.path().write_text("".join(json.dumps(r) + "\n" for r in rows))

    row(tick_ago, "tick", rss_mb=rss_mb)
    (journal.STATE / "loop.pid").write_text("999999\n")
    os.utime(journal.STATE / "loop.pid", (1_000_000 - started_ago,) * 2)
    monkeypatch.setattr(queue, "other_loop", lambda: 999999)
    monkeypatch.setattr(queue, "train_running", lambda: train)
    ev = types.SimpleNamespace(starts=[], pushes=[], dumps=[])
    monkeypatch.setattr(queue, "restart_loop", lambda root, t: ev.starts.append(root) or 777)
    return ev, dict(now=1_000_000.0, push=ev.pushes.append, dump=lambda pid, to: ev.dumps.append(pid))


def test_the_watchdog_restarts_a_loop_over_the_rss_limit_between_trains(state, monkeypatch):
    ev, kw = _world(state, monkeypatch, rss_mb=watchdog.LOOP_RSS_MAX_MB + 1)
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "restarted"
    assert ev.starts == ["/r"] and len(ev.pushes) == 1
    (r,) = [r for r in journal.read() if r.get("state") == "restarted-by-watchdog"]
    assert "RSS" in r["detail"] and str(watchdog.LOOP_RSS_MAX_MB) in r["detail"]


def test_the_watchdog_does_not_restart_over_the_rss_limit_during_a_train(state, monkeypatch):
    ev, kw = _world(state, monkeypatch, rss_mb=watchdog.LOOP_RSS_MAX_MB + 1, train=True)
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "ok" and not ev.starts


def test_the_watchdog_leaves_a_loop_under_the_rss_limit_alone(state, monkeypatch):
    ev, kw = _world(state, monkeypatch, rss_mb=watchdog.LOOP_RSS_MAX_MB - 1)
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "ok" and not ev.starts


def test_a_tick_from_before_this_loop_started_is_not_read_for_its_rss(state, monkeypatch):
    """The old loop's over-limit tick (10 min before this loop's start) must not restart the new loop (#8550 review)."""
    ev, kw = _world(state, monkeypatch, rss_mb=watchdog.LOOP_RSS_MAX_MB + 1, tick_ago=6000, started_ago=30)
    assert watchdog.watchdog_restart("/r", 30.0, **kw) == "ok" and not ev.starts and not ev.pushes
