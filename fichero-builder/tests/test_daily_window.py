"""#8592: the clock check and the train-waiting check of the daily builds, in fichero_builder.daily_window (a new module, so
queue.py stays at its size baseline)."""
from __future__ import annotations

import time
import types

import pytest

from fichero_builder import daily_window, queue


def at(hour: int, minute: int = 0) -> float:
    """Epoch seconds of 2026-12-29 at `hour`:`minute` local time."""
    return time.mktime((2026, 12, 29, hour, minute, 0, 0, 0, -1))


def test_inside_the_default_window_01_to_05_starts_and_outside_does_not(tmp_path):
    m = tmp_path / "daily-builds.last"
    hours = daily_window.daily_hours_of([1, 5])
    assert daily_window.in_daily_window(at(1), hours, m) and daily_window.in_daily_window(at(4, 59), hours, m)
    assert not daily_window.in_daily_window(at(0, 59), hours, m)
    assert not daily_window.in_daily_window(at(5), hours, m), "to is exclusive"
    assert not daily_window.in_daily_window(at(15, 57), hours, m), "the working day, where #8592's build started"


def test_a_window_that_wraps_midnight_and_a_window_of_all_day(tmp_path):
    m = tmp_path / "daily-builds.last"
    wrap = daily_window.daily_hours_of([22, 7])
    assert daily_window.in_daily_window(at(23), wrap, m) and daily_window.in_daily_window(at(0), wrap, m) and daily_window.in_daily_window(at(6), wrap, m)
    assert not daily_window.in_daily_window(at(7), wrap, m) and not daily_window.in_daily_window(at(12), wrap, m)
    allday = daily_window.daily_hours_of([3, 3])
    assert all(daily_window.in_daily_window(at(h), allday, m) for h in (0, 12, 23))


@pytest.mark.parametrize("bad", [[25, 5], [1, 25], [-1, 5], [1], [1, 2, 3], "01-05", None])
def test_a_bad_daily_hours_is_a_value_error_never_a_default(bad):
    with pytest.raises(ValueError, match=r"\[loop\]\.daily_hours"):
        daily_window.daily_hours_of(bad)


def test_a_waiting_train_step_holds_the_daily_builds_and_a_running_one_does_not(tmp_path):
    m = tmp_path / "daily-builds.last"
    cannot = queue._cannot_move
    waiting = [{"id": "m1", "steps": [{"step": "1.1", "state": "train"}]}]
    assert daily_window.train_waiting(waiting, cannot, m) is True
    running = [{"id": "m1", "steps": [{"step": "1.1", "state": "train", "train_id": "t1"}]}]
    assert daily_window.train_waiting(running, cannot, m) is False, "a step a running train carries is not waiting for one"
    done = [{"id": "m1", "steps": [{"step": "1.1", "state": "done"}]}]
    assert daily_window.train_waiting(done, cannot, m) is False


def test_a_step_held_by_a_paused_lane_does_not_hold_the_daily_builds(tmp_path):
    m = tmp_path / "daily-builds.last"
    cannot = queue._cannot_move
    paused = [{"id": "m1", "paused": True, "steps": [{"step": "1.1", "state": "train"}]}]
    assert daily_window.train_waiting(paused, cannot, m) is False
    live = [{"id": "m1", "paused": False, "steps": [{"step": "1.1", "state": "train"}]}]
    assert daily_window.train_waiting(live, cannot, m) is True


def test_a_pending_retry_opens_the_window_and_never_waits_for_a_train(tmp_path):
    m = tmp_path / "daily-builds.last"
    hours = daily_window.daily_hours_of([1, 5])
    waiting = [{"id": "m1", "steps": [{"step": "1.1", "state": "train"}]}]
    assert not daily_window.in_daily_window(at(15), hours, m) and daily_window.train_waiting(waiting, queue._cannot_move, m)
    daily_window.retry_now(m)
    assert daily_window.in_daily_window(at(15), hours, m) and daily_window.train_waiting(waiting, queue._cannot_move, m) is False


def test_the_other_daily_jobs_leave_a_pending_retry_alone(tmp_path, monkeypatch):
    """The retry file is spent only by the daily builds' own start: reconcile, uv-prune and gh-watch run and leave it."""
    monkeypatch.setattr(queue.journal, "STATE", tmp_path)
    marker = tmp_path / queue.DAILY
    daily_window.retry_now(marker)
    ran = []
    procs = types.SimpleNamespace(reconcile_nightly=lambda: (ran.append("reconcile"), (0, ""))[1], uv_prune=lambda: (ran.append("uv"), (0, ""))[1],
                                  gh_watch=lambda: ran.append("gh"), gh_watch_s=60)
    for fn in (queue.reconcile_when_due, queue.uv_prune_when_due, queue.gh_watch_when_due):
        fn(procs, None)
    assert ran == ["reconcile", "uv", "gh"] and daily_window.retry_file(marker).exists()
    daily_window.started(marker, 5.0)
    assert not daily_window.retry_file(marker).exists(), "the daily builds' start spends it"


def test_a_daily_build_runs_at_four_jobs_under_background_policy():
    """#8592 daily-yields-capped: the daily builds take at most 4 cores, at background priority, so a train's build keeps the cores."""
    assert daily_window.capped(["xcodebuild", "-scheme", "x", "-jobs", "10", "build"]) == ["xcodebuild", "-scheme", "x", "-jobs", "4", "build"]
    assert daily_window.capped(["xcodebuild", "-jobs", "2", "build"])[-3:] == ["-jobs", "2", "build"], "a build already under the cap keeps its count"
    assert daily_window.capped(["xcodebuild", "-jobs", "max", "build"])[-3:] == ["-jobs", "4", "build"], "a count that is no number is capped, never an error"
    assert daily_window.capped(["xcodebuild", "build"]) == ["xcodebuild", "build"], "no -jobs flag: unchanged"
    cfg = type("C", (), {"daily_builds": {"tests": ()}})()
    assert daily_window.under_policy("tests", cfg, ["xcodebuild", "build"]) == ["taskpolicy", "-b", "xcodebuild", "build"]
    assert daily_window.under_policy("build", cfg, ["xcodebuild", "build"]) == ["xcodebuild", "build"], "a lane's build is not a daily build"


def test_a_daily_build_yields_to_a_waiting_train_or_an_over_loaded_host():
    assert daily_window.yield_why(True, {"load": 0, "cores": 10}, 1.0) == "a train waits for the build lock"
    assert daily_window.yield_why(False, {"load": 25.0, "cores": 10}, 1.0) == "load 25 on 10 cores is over 1 a core"
    assert daily_window.yield_why(False, {"load": 2.0, "cores": 10}, 1.0) == ""
    assert daily_window.yield_why(False, None, 1.0) == "", "no row for the host: nothing is known to be over load"


def _daily_cfg(tmp_path, monkeypatch):
    from fichero_builder import check_tool, daily_lock, journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(daily_lock, "drop_derived", lambda cfg, names: 0)
    return check_tool.Config(build_remote="imac:~/g", build_lock=str(tmp_path / "build.lock"),
                             daily_builds={"ios-sim": ("xcodebuild", "-jobs", "10", "build"), "tests": ("xcodebuild", "-jobs", "10", "build-for-testing")})


def test_the_daily_builds_defer_before_each_build_when_a_train_waits(tmp_path, monkeypatch):
    from fichero_builder import check_tool
    cfg = _daily_cfg(tmp_path, monkeypatch)
    sent, calls = [], []
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, c, cmd, name, **k: sent.append((name, cmd)) or {"ok": True, "results": []})
    monkeypatch.setattr(check_tool, "runner_rows", lambda: {})
    monkeypatch.setattr(check_tool, "_train_waiting", lambda lp: calls.append(lp) or len(calls) > 1)  # a train starts waiting after the first build
    out = dict(check_tool.daily_builds(str(tmp_path), cfg))
    assert [n for n, _ in sent] == ["ios-sim"], "the first build ran"
    assert out["tests"] is None, "the second is deferred: it could not run today, so it is not green"


def test_the_daily_builds_defer_when_the_host_is_over_its_load_and_run_under_it(tmp_path, monkeypatch):
    from fichero_builder import check_tool
    cfg = _daily_cfg(tmp_path, monkeypatch)
    sent = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, c, cmd, name, **k: sent.append((name, cmd)) or {"ok": True, "results": []})
    monkeypatch.setattr(check_tool, "_train_waiting", lambda lp: False)
    monkeypatch.setattr(check_tool, "runner_rows", lambda: {"imac:~/g": {"reachable": True, "load": 25.0, "cores": 10}})
    out = dict(check_tool.daily_builds(str(tmp_path), cfg))
    assert sent == [] and out == {"ios-sim": None, "tests": None}, "a host at load 2.5 a core takes no daily build"
    monkeypatch.setattr(check_tool, "runner_rows", lambda: {"imac:~/g": {"reachable": True, "load": 2.0, "cores": 10}})
    out = dict(check_tool.daily_builds(str(tmp_path), cfg))
    assert [n for n, _ in sent] == ["ios-sim", "tests"], "under the load the builds run, in order"
