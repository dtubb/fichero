"""#7762: a queued step that waits on a pane that does not exist, or on a start far ahead, is said once instead of sitting unseen."""
from __future__ import annotations

import pytest

from fichero_builder import fleet, journal, queue


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "b1").write_text("brief")
    return tmp_path


def _ext(state, tree="/w/ext"):
    queue.add("ext", tree, "1.1", str(state / "b1"), [7], kind="external")
    return queue.load()[0]["steps"][0]["entered_at"]


def _alerts():
    return [r for r in journal.read() if r["event"] == "alert"]


def test_an_external_lane_queued_over_30_min_with_no_pane_is_one_alert_with_make_worker_and_park(state):
    t0 = _ext(state)
    assert queue.external_pane_alert(t0 + 29 * 60) == [] and not _alerts(), "under 30 min: nothing"
    assert queue.external_pane_alert(t0 + 31 * 60) == ["ext"]
    assert queue.external_pane_alert(t0 + 90 * 60) == []
    (a,) = _alerts()
    assert a["lane"] == "ext" and a["step"] == "1.1" and a["actions"] == ["make-worker", "park"] and "no session is registered" in a["what"]


def test_a_lane_with_a_pane_or_a_worker_lane_raises_nothing(state):
    t0 = _ext(state)
    queue.add("w", "/w/w", "1.1", str(state / "b1"), [8])
    lanes = queue.load()
    next(x for x in lanes if x["id"] == "ext")["pane"] = "%5"
    queue.save(lanes)
    assert queue.external_pane_alert(t0 + 3600) == [] and not _alerts()


def test_make_worker_sets_kind_worker_under_the_worker_root_and_refuses_elsewhere(state):
    work = state / "work"
    (state / "harness.toml").write_text(f'[jail]\nworkroot = "{work}"\n')
    t0 = _ext(state, str(work / "wt-ext"))
    queue.external_pane_alert(t0 + 3600)
    (a,) = _alerts()
    assert queue.answer(a["id"], "make-worker", cwd=str(state))[0] == 0
    x = queue.load()[0]
    assert x["kind"] == "worker" and "pane" not in x
    # a tree outside the worker root is refused and stays external
    queue.add("out", "/elsewhere/out", "1.1", str(state / "b1"), [9], kind="external")
    queue.external_pane_alert(t0 + 7200)
    (b,) = [r for r in _alerts() if r["lane"] == "out"]
    rc, msg = queue.answer(b["id"], "make-worker", cwd=str(state))
    assert rc == 1 and "not under the worker root" in msg
    assert next(y for y in queue.load() if y["id"] == "out")["kind"] == "external"


def test_a_start_after_more_than_2_h_ahead_is_shown_in_why_waiting_with_the_time(state):
    queue.add("w", "/w/w", "1.1", str(state / "b1"), [8])
    lanes = queue.load()
    lanes[0]["steps"][0]["start_after"] = queue._now() + 16.6 * 3600
    queue.save(lanes)
    (row,) = fleet.why_waiting(queue.load())
    assert "starts after " in row["why"]
    lanes[0]["steps"][0]["start_after"] = queue._now() + 3600
    queue.save(lanes)
    (row,) = fleet.why_waiting(queue.load())
    assert "starts after" not in row["why"], "an hour ahead is a normal backoff"


def test_the_late_starts_are_one_alert_a_day(state):
    for n in (1, 2):
        queue.add(f"w{n}", f"/w/w{n}", "1.1", str(state / "b1"), [n])
    lanes = queue.load()
    for x in lanes:
        x["steps"][0]["start_after"] = queue._now() + 16.6 * 3600
    queue.save(lanes)
    assert len(queue.late_start_alert("2026-12-15")) == 2
    assert queue.late_start_alert("2026-12-15") == []
    assert len(queue.late_start_alert("2026-12-16")) == 2
    first, second = _alerts()
    assert "2 step(s)" in first["what"] and "w1/1.1" in first["what"] and "w2/1.1" in first["what"]


def test_the_loop_tick_runs_both_alerts(state, monkeypatch):
    """#7762: the two alerts are called by the loop's tick, not only by a test."""
    from test_queue_verb import Fake
    called = []
    monkeypatch.setattr(queue, "external_pane_alert", lambda *a, **k: called.append("external_pane_alert"))
    monkeypatch.setattr(queue, "late_start_alert", lambda *a, **k: called.append("late_start_alert"))
    for h in ("tip_tick", "idle_alert", "park_alert", "held_alert", "disk_floor_alerts", "train_when_due", "daily_when_due", "nightly_when_due",
              "reconcile_when_due", "train_overdue", "uv_prune_when_due", "worker_cli_when_due", "deps_when_due", "gh_watch_when_due", "verify_when_idle"):
        monkeypatch.setattr(queue, h, lambda *a, **k: None)
    queue.tick(Fake().procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert called == ["external_pane_alert", "late_start_alert"]
