"""local.reliable.stuck-run (#7315, builder-reliability: every wait has a deadline): a Swift run whose runner stops answering goes to the next
runner in the same tick; a run whose process tree sits idle is killed; a train that only waits for its runner never holds a re-exec."""
from __future__ import annotations

import subprocess
import threading
import time
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal, queue

CFG = check_tool.Config(swift_tests=("xb", "test"), build_remote="imac:~/g", build_remotes=("imac:~/g", "m4:~/g"),
                        remote="imac:~/g", remotes=("imac:~/g", "m4:~/g"))
GREEN = {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": "Test run with 3 tests in 1 suites passed after 1.0 seconds", "stderr_tail": ""}]}
BUILT = {"ok": True, "skipped": False, "results": []}


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(check_tool, "built_for_testing", lambda h, sha: "")
    return tmp_path


def test_an_unreachable_runner_mid_run_goes_to_the_next_runner_in_the_same_call(state, monkeypatch):
    runs = []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        runs.append((cfg.build_remote, cmd[-1]))
        if cmd[-1] == "build-for-testing":
            return BUILT
        return None if cfg.build_remote.startswith("imac") else GREEN
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "by_idleness", lambda hosts, cfg: tuple(hosts))
    out = check_tool.swift_tests(state, CFG)
    assert out["ok"], out
    assert runs == [("imac:~/g", "build-for-testing"), ("imac:~/g", "test-without-building"), ("m4:~/g", "build-for-testing"), ("m4:~/g", "test-without-building")]
    assert any(r.get("runner") == "imac:~/g" and r.get("runner_fault") for r in journal.read() if r.get("event") == "check"), "the fault is on record"


def test_a_stuck_run_is_a_runner_fault_row_naming_the_reason(state, monkeypatch):
    why = "its process tree on imac stayed under 5% CPU for 10 min (3 process(es) killed)"
    monkeypatch.setattr(check_tool, "_remote_build",
                        lambda root, cfg, cmd=(), name="build", **k: BUILT if cmd[-1] == "build-for-testing" else {"ok": False, "skipped": False, "stuck": why, "remote": cfg.build_remote, "results": [{}]})
    out = check_tool.swift_tests(state, CFG)
    assert out["not_run"] and not out["ok"] and out["stuck"] == why and why in out["stdout_tail"]
    row = [r for r in journal.read() if r.get("event") == "check" and r.get("state") == "not-run"][-1]
    assert row["runner_fault"] and why in row["reason"]


def _watch(monkeypatch, ps_lines, kill_after: float):
    monkeypatch.setattr(check_tool, "IDLE_POLL_S", 0.01)
    monkeypatch.setattr(check_tool, "IDLE_KILL_S", kill_after)
    sent = []

    def ssh(host, script, timeout_s, stdin=None, probe=False):
        if script.startswith("kill"):
            sent.append(script)
            return subprocess.CompletedProcess([], 0, b"", b"")
        return subprocess.CompletedProcess([], 0, "\n".join(ps_lines).encode(), b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    stop, hit = threading.Event(), {}
    t = threading.Thread(target=check_tool._watch_idle, args=("imac", "/g/derived", stop, hit))
    t.start()
    t.join(0.6)  # it returns by itself once it has killed
    stop.set()
    t.join(5)
    return hit, sent


def test_a_stuck_run_is_retried_once_on_another_runner_and_a_second_one_ends_the_train_infra(state, monkeypatch):
    why = "its process tree stayed under 5% CPU for 10 min"
    runs = []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        runs.append((cfg.build_remote, cmd[-1]))
        return BUILT if cmd[-1] == "build-for-testing" else {"ok": False, "skipped": False, "stuck": why, "remote": cfg.build_remote, "results": [{}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "by_idleness", lambda hosts, cfg: tuple(hosts))
    three = replace(CFG, build_remotes=("imac:~/g", "m4:~/g", "pro:~/g"))
    out = check_tool.swift_tests(state, three, ["Suite"])
    assert out["stuck"] == why and [r[0] for r in runs if r[1] == "test-without-building"] == ["imac:~/g", "m4:~/g"], "one retry, never a third runner"
    assert out["not_run"] and not out["ok"]


def test_a_stuck_run_then_a_green_one_is_green(state, monkeypatch):
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        if cmd[-1] == "build-for-testing":
            return BUILT
        return GREEN if cfg.build_remote.startswith("m4") else {"ok": False, "skipped": False, "stuck": "idle", "remote": cfg.build_remote, "results": [{}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "by_idleness", lambda hosts, cfg: tuple(hosts))
    assert check_tool.swift_tests(state, CFG)["ok"]


def test_a_swift_rung_marked_infra_final_ends_the_train_infra_with_no_second_retry():
    from fichero_builder import train
    calls = []

    def rung(name, cand, only=(), retry=False):
        calls.append(retry)
        rung.last = {"infra": "stuck twice", "infra_final": True, "runner": "m4:~/g"}
        return False, "stuck twice"
    res = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), rung=rung, rungs_for=lambda hs: ["swift-tests"], tid="t", infra=True)
    assert res.result == "infra" and res.runner == "m4:~/g" and calls == [False] and not res.back


def test_an_idle_process_tree_is_killed(state, monkeypatch):
    hit, sent = _watch(monkeypatch, ["  101   0.3 /usr/bin/xcodebuild test -derivedDataPath /g/derived", "  102   1.0 /x/swift-frontend -c -o /g/derived/x.o",
                                     "  103   0.0 /g/derived/Build/Products/App.app/Host", "  104   0.0 python -c xcodebuild /g/derived",
                                     "  105   0.0 /usr/libexec/testmanagerd", "  106   0.0 /x/clang -o /g/derived-build-ios/y.o", "  107   0.0 /usr/bin/ld -o /other/z"], 0.05)
    assert "under 5% CPU" in hit["why"] and sent == ["kill -9 101 102 103"], "the wrapper python is not part of the tree"


def test_a_busy_build_is_never_killed(state, monkeypatch):
    hit, sent = _watch(monkeypatch, ["  101  310.0 /usr/bin/xcodebuild test -derivedDataPath /g/derived", "  102  250.5 /x/swift-frontend -c /g/derived/a", "  103   0.0 /x/clang /g/derived/b"], 0.02)
    assert hit == {} and sent == []


def test_a_lock_wait_with_no_process_is_waiting_but_never_killed(state, monkeypatch):
    hit, sent = _watch(monkeypatch, [], 0.02)
    assert hit == {} and sent == []


def test_an_idle_testmanagerd_and_another_jobs_tools_during_a_lock_wait_are_never_killed(state, monkeypatch):
    hit, sent = _watch(monkeypatch, ["  201   0.0 /usr/libexec/testmanagerd", "  202   0.0 /usr/bin/ld -o /other/z", "  203   0.0 /x/clang -c /g/derived-test/q.o"], 0.02)
    assert hit == {} and sent == []


def test_a_kill_that_failed_is_not_a_stuck_report(state, monkeypatch):
    monkeypatch.setattr(check_tool, "IDLE_POLL_S", 0.01)
    monkeypatch.setattr(check_tool, "IDLE_KILL_S", 0.02)
    ps = b"  101   0.0 /usr/bin/xcodebuild -derivedDataPath /g/derived"

    def ssh(host, script, timeout_s, stdin=None, probe=False):
        return subprocess.CompletedProcess([], 1 if script.startswith("kill") else 0, ps, b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    stop, hit = threading.Event(), {}
    t = threading.Thread(target=check_tool._watch_idle, args=("imac", "/g/derived", stop, hit))
    t.start()
    t.join(0.3)
    stop.set()
    t.join(5)
    assert hit == {}


def test_a_train_that_only_waits_for_its_runner_does_not_block_the_reexec(state, monkeypatch):
    (state / "pkg").mkdir()
    mark = queue.code_mark(state)
    monkeypatch.setattr(queue, "code_mark", lambda root: ("new",))
    monkeypatch.setattr(queue, "train_running", lambda: True)
    check_tool.RUNNER_IDLE.clear()
    assert not queue.restart_due(mark, state, None), "a train mid-build still holds it"
    check_tool.RUNNER_IDLE[1] = time.time() - check_tool.RUNNER_WAIT_S - 1
    try:
        assert queue.restart_due(mark, state, None)
    finally:
        check_tool.RUNNER_IDLE.clear()
