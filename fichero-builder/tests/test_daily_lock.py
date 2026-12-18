"""#8091 (12-18 13:16-14:25): the daily builds sat 67 min in flock() while checks kept taking the build lock, and that wait held every
loop re-exec. They now wait in line (after trains, before checks once FIRST_S old), and a re-exec cuts a daily build that only waits."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time

import pytest

from fichero_builder import check_tool, daily_lock, journal


@pytest.fixture
def lock(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    monkeypatch.setattr(check_tool, "BUILD_YIELD_S", 0.05)
    monkeypatch.setattr(check_tool, "TRAIN_LINGER_S", 0.2)
    monkeypatch.setattr(daily_lock, "POLL_S", 0.02)
    monkeypatch.setattr(daily_lock, "_SINCE", {})
    return check_tool.Config(build_lock=str(tmp_path / "build.lock"))


def _hold(cfg, key, order, held=None, go=None, train=None):
    def run():
        check_tool._KEY[0] = key
        with check_tool.build_lock(cfg, train=train):
            order.append(key)
            if held:
                held.set()
                go.wait(5)
            time.sleep(0.1)
    t = threading.Thread(target=run, name=key)
    t.start()
    return t


def _until(cond):
    for _ in range(250):
        if cond():
            return True
        time.sleep(0.02)
    return False


def test_daily_builds_waiting_first_s_get_the_lock_before_a_new_check_build_but_after_a_train(lock, tmp_path, monkeypatch):
    monkeypatch.setattr(daily_lock, "FIRST_S", 0.0)  # waited long enough already
    order, held, go = [], threading.Event(), threading.Event()
    ts = [_hold(lock, "lane/a check", order, held, go, train=False)]
    assert held.wait(5)
    ts.append(_hold(lock, "daily-builds", order))
    assert _until(lambda: list(tmp_path.glob("build.lock.daily-*")) and (journal.STATE / "daily-builds.waiting").exists())
    ts.append(_hold(lock, "lane/b check", order, train=False))
    ts.append(_hold(lock, "train t1", order, train=True))
    assert _until(lambda: list(tmp_path.glob("build.lock.train-*")))
    go.set()
    [t.join(10) for t in ts]
    assert order == ["lane/a check", "train t1", "daily-builds", "lane/b check"]
    assert not list(tmp_path.glob("build.lock.daily-*")) and not (journal.STATE / "daily-builds.waiting").exists()


def test_a_daily_build_waiting_less_than_first_s_keeps_its_place_behind_checks(lock, monkeypatch):
    monkeypatch.setattr(daily_lock, "FIRST_S", 3600.0)
    order, held, go = [], threading.Event(), threading.Event()
    ts = [_hold(lock, "lane/a check", order, held, go, train=False), None]
    assert held.wait(5)
    ts[1] = _hold(lock, "daily-builds", order)
    assert _until(lambda: (journal.STATE / "daily-builds.waiting").exists())
    assert not daily_lock.due(check_tool._build_lock_path(lock))
    go.set()
    [t.join(10) for t in ts]
    assert order == ["lane/a check", "daily-builds"]


def test_a_reexec_does_not_wait_on_a_daily_build_that_only_waits_for_the_lock_and_cuts_it(lock, tmp_path, monkeypatch):
    verb = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        mark = journal.STATE / "daily-builds.last"
        mark.write_text("1\n")
        t = threading.Thread(target=time.sleep, args=(2,), name="daily-builds")
        t.start()
        assert daily_lock.holds(t), "a daily build that is building (no waiting file) holds the re-exec"
        (journal.STATE / "daily-builds.waiting").write_text(f"{verb.pid}\n")
        assert not daily_lock.holds(t)
        execs = []
        monkeypatch.setattr(os, "execv", lambda *a: execs.append(a))
        daily_lock.exec_self(["py", "-m", "fichero_builder"], mark)
        assert verb.wait(5) == -15 and not mark.exists() and execs == [("py", ["py", "-m", "fichero_builder"])]
        assert [r["state"] for r in journal.read() if r.get("event") == "daily-builds"] == ["cut"]
    finally:
        verb.kill()


def test_after_the_daily_builds_their_intermediates_and_index_go_and_the_products_stay(monkeypatch):
    """12-18 16:23: ~7 GB of iOS DerivedData a day on the builder's volume, the disk under its floor."""
    seen = []
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, **k: seen.append((host, script)) or subprocess.CompletedProcess([], 0, b"7340032\n", b""))
    cfg = check_tool.Config(build_remote="imac:~/fichero-gate")
    assert daily_lock.drop_derived(cfg, ["ios", "ios-sim", "test"]) == 7168
    host, script = seen[0]
    assert host == "imac" and "rm -rf" in script and "'derived-ios/Build/Intermediates.noindex'" in script and "'derived-ios-sim/Index.noindex'" in script
    assert "Products" not in script and "SourcePackages" not in script and "derived-test/" not in script, "the shared derived of checks is never touched"
    assert daily_lock.drop_derived(check_tool.Config(build_remote=""), ["ios"]) == 0
