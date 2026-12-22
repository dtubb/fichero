"""#6589: the security rung and the engine perf rung wait on the iMac's Swift build lock (224-263 s a rung). With `remote` in their
table each takes its own runner entry, gate dir and build lock, and overlaps the Swift build; one rung's two runs still exclude each other."""
from __future__ import annotations

import subprocess
import threading
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal, push_gate


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, b"/r/gate\n", b""))
    monkeypatch.setattr(check_tool, "_security_push", lambda *a: True)
    return check_tool.Config(build_remote="imac:~/g", remotes=("imac:~/g", "m4:~/g"), build_lock=str(tmp_path / "build.lock"),
                             security={"remote": "m4:~/g", "dirs": ("src",), "pins": {}}, perf={"remote": "m4:~/g"})


def _run_all(monkeypatch, jobs, parties):
    """Each job is (name, cfg): runs `_remote_build` with a fake locked body that waits for `parties` jobs inside at once."""
    barrier, inside, peak, lock = threading.Barrier(parties, timeout=5), [0], [0], threading.Lock()

    def body(root, cfg, host, rbase, cmd, name, *a):
        with lock:
            inside[0] += 1
            peak[0] = max(peak[0], inside[0])
        try:
            barrier.wait()
        finally:
            with lock:
                inside[0] -= 1
        return {"results": [{}]}
    monkeypatch.setattr(check_tool, "_remote_build_locked", body)
    errs = []

    def go(name, c):
        try:
            check_tool._remote_build("/r", c, ("true",), name, reuse=False)
        except threading.BrokenBarrierError as e:
            errs.append(e)
    ts = [threading.Thread(target=go, args=j) for j in jobs]
    [t.start() for t in ts]
    [t.join() for t in ts]
    return errs, peak[0]


def test_security_perf_and_the_swift_build_run_at_once_each_on_its_own_lock(cfg, monkeypatch):
    sec = push_gate.rung_runner(cfg, cfg.security, "security")
    perf = push_gate.rung_runner(cfg, cfg.perf, "perf")
    assert (sec.build_remote, perf.build_remote) == ("m4:~/g/security-rung", "m4:~/g/perf-rung")
    assert len({cfg.build_lock, sec.build_lock, perf.build_lock}) == 3
    errs, peak = _run_all(monkeypatch, [("build", cfg), ("security", sec), ("perf", perf)], 3)
    assert not errs and peak == 3, "one shared lock would let one in at a time and break the barrier"


def test_the_same_rung_twice_still_excludes_itself(cfg, monkeypatch):
    sec = push_gate.rung_runner(cfg, cfg.security, "security")
    errs, peak = _run_all(monkeypatch, [("security", sec), ("security", sec)], 2)
    assert errs and peak == 1, "two runs on one tree never overlap"


def test_without_remote_the_rungs_keep_the_build_runner_and_its_lock(cfg):
    plain = replace(cfg, security={"dirs": ("src",)}, perf={})
    assert push_gate.rung_runner(plain, plain.perf, "perf") is plain
    assert push_gate.rung_runner(plain, plain.security, "security", "air:~/g").build_remote == "air:~/g"


def test_the_security_rung_scans_on_its_own_runner_entry_first(cfg, monkeypatch):
    monkeypatch.setattr(check_tool, "security_lints", lambda *a, **k: [])
    seen = []
    monkeypatch.setattr(check_tool, "_security_on", lambda root, since, head, c, *a: seen.append((c.build_remote, c.build_lock)) or {"ok": True, "results": []})
    check_tool.security("/r", "a", "b", ["src/x.py"], cfg)
    assert seen == [("m4:~/g/security-rung", cfg.build_lock + ".security-rung")]


def test_a_rung_never_touches_the_shared_build_tree_the_swift_build_holds(cfg, monkeypatch):
    stable = []
    monkeypatch.setattr(check_tool, "_stable_build_tree", lambda root, c: stable.append(c.build_tree) or "/stable")
    seen = []
    monkeypatch.setattr(check_tool, "_remote_build_synced", lambda root, c, host, rbase, cmd, name, reuse, src, *a, **k: seen.append(src) or {"ok": True})
    cfg = replace(cfg, build_tree="/shared/tree")
    perf = push_gate.rung_runner(cfg, cfg.perf, "perf")
    check_tool._remote_build_locked("/r", perf, "m4", "~/g/perf-rung", ("true",), "perf", False)
    assert stable == [] and seen == ["/r"], "the perf rung's own lock does not guard the shared tree"


def test_a_trains_build_and_its_report_only_perf_take_different_locks_and_the_build_never_waits_for_perf(cfg, monkeypatch, tmp_path):
    """local.speed.perf-own-lock-on-pro: perf and the build of one train hold different build locks; a running perf never blocks the build."""
    cfg = replace(cfg, perf={"remote": "pro-tester:~/g"})
    perf = push_gate.rung_runner(cfg, cfg.perf, "perf")
    assert perf.build_remote == "pro-tester:~/g/perf-rung" and perf.build_lock != cfg.build_lock
    assert check_tool._build_lock_path(perf) != check_tool._build_lock_path(cfg)
    monkeypatch.setattr(check_tool, "_KEY", check_tool._PerThread("train t1"))
    got, release = threading.Event(), threading.Event()

    def hold():
        with check_tool.build_lock(perf, wait_s=5):
            got.set()
            release.wait(10)
    t = threading.Thread(target=hold)
    t.start()
    assert got.wait(5)
    try:
        with check_tool.build_lock(cfg, wait_s=1):  # raises TimeoutError if perf's hold blocked the build
            pass
    finally:
        release.set()
        t.join()


def test_with_the_pro_unreachable_perf_is_a_not_run_row_that_never_took_the_build_lock(cfg, monkeypatch):
    cfg = replace(cfg, perf={"remote": "pro-tester:~/g"})
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 255, b"", b"down"))
    taken = []
    real = check_tool.build_lock
    monkeypatch.setattr(check_tool, "build_lock", lambda c, *a, **k: taken.append(c.build_lock) or real(c, *a, **k))
    r = check_tool._perf_engine("/r", "a", ["fichero-server/src/x.py"], cfg)
    assert "runner down" in (r.get("stdout_tail") or "") or r.get("not_run")
    assert cfg.build_lock not in taken
