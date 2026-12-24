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


def test_the_reap_script_ends_only_the_ssh_users_own_testmanagerd_and_xctest_by_exact_name(tmp_path):
    """#8028: run the real script against a fake process list (fake pgrep and kill on PATH): a pid is killed only when pgrep -u <uid> -x <name> lists it."""
    bin_ = tmp_path / "bin"
    bin_.mkdir()
    procs = {("501", "testmanagerd"): "11", ("501", "xctest"): "12", ("502", "testmanagerd"): "99", ("501", "xctestrun-helper"): "98"}
    (bin_ / "pgrep").write_text("#!/bin/sh\n[ \"$1\" = -u ] && [ \"$3\" = -x ] || exit 2\n" + "".join(
        f"[ \"$2 $4\" = \"{u} {n}\" ] && echo {p}\n" for (u, n), p in procs.items()) + "exit 0\n")
    (bin_ / "id").write_text("#!/bin/sh\necho 501\n")
    (bin_ / "kill").write_text(f"#!/bin/sh\necho \"$@\" >> {tmp_path}/killed\n")
    for f in bin_.iterdir():
        f.chmod(0o755)
    r = subprocess.run(["/bin/sh", "-c", check_tool.REAP_TEST_HOST], env={"PATH": f"{bin_}:/usr/bin:/bin"}, capture_output=True)
    assert r.returncode == 0
    killed = {p for ln in (tmp_path / "killed").read_text().splitlines() for p in ln.replace("-9", "").split()}
    assert killed == {"11", "12"}, "the other user's testmanagerd and a longer name are left alone"


def test_a_killed_stalled_run_marks_the_runner_stale_and_sends_no_ssh_of_its_own_reap(state, monkeypatch):
    monkeypatch.setattr(check_tool, "IDLE_POLL_S", 0.01)
    monkeypatch.setattr(check_tool, "IDLE_KILL_S", 0.02)
    check_tool.STALE_TEST_HOSTS.clear()
    sent = []

    def ssh(host, script, timeout_s, stdin=None, probe=False):
        sent.append(script)
        return subprocess.CompletedProcess([], 0, b"7 0.0 xcb -derivedDataPath /g/derived\n" if script.startswith("ps") else b"", b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    stop, hit = threading.Event(), {}
    t = threading.Thread(target=check_tool._watch_idle, args=("imac", "/g/derived", stop, hit))
    t.start()
    t.join(1)
    stop.set()
    t.join(5)
    assert "killed" in hit["why"] and check_tool.STALE_TEST_HOSTS == {"imac"}
    assert check_tool.REAP_TEST_HOST not in sent, "a reap after the lock is free could kill another gate dir's live test host"
    assert any(r.get("state") == "swift-test-host-stale" for r in journal.read())


def test_a_stalled_runs_kill_records_the_top_process_and_a_short_sample_in_the_reason(state, monkeypatch):
    """local.train.stall-says-what-it-waits-on (#8552: 19:56 a stall after heavy-lock-waited 168 s, swap fine, said nothing of why)."""
    monkeypatch.setattr(check_tool, "IDLE_POLL_S", 0.01)
    monkeypatch.setattr(check_tool, "IDLE_KILL_S", 0.02)
    sent = []
    ps = b"7 0.0 xcb -derivedDataPath /g/derived\n9 0.4 ld -derivedDataPath /g/derived\n"
    st = b"7 Ss 0.0 xcb -derivedDataPath /g/derived\n9 U 0.4 ld -derivedDataPath /g/derived\n"
    graph = b"Call graph:\n    2000 Thread_1 main\n      2000 flock\n        2000 __semwait_signal\n"

    def ssh(host, script, timeout_s, stdin=None, probe=False):
        sent.append(script)
        out = graph if script.startswith("sample") else st if script.startswith("ps -o") else ps if script.startswith("ps") else b""
        return subprocess.CompletedProcess([], 0, out, b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    stop, hit = threading.Event(), {}
    t = threading.Thread(target=check_tool._watch_idle, args=("imac", "/g/derived", stop, hit))
    t.start()
    t.join(1)
    stop.set()
    t.join(5)
    assert "killed" in hit["why"] and "waits on: pid 9 U 0.4% ld" in hit["why"] and "__semwait_signal" in hit["why"], hit
    assert any(x.startswith("sample 9 1") for x in sent) and sent.index(next(x for x in sent if x.startswith("sample"))) < sent.index(next(x for x in sent if x.startswith("kill"))), "sampled before the kill"


def test_one_stall_on_the_only_swift_runner_benches_nothing(state, monkeypatch):
    """local.train.stall-says-what-it-waits-on (#8552): one stall with no other runner to retry on is NOT RUN, never a runner fault."""
    runs = []
    _stuck_with_log(state, monkeypatch, "CompileSwift normal arm64 /x/A.swift\n", runs)
    out = check_tool.swift_tests(state, replace(CFG, build_remotes=("imac:~/g",)))
    assert out["not_run"] and out["stuck"] == "idle"
    assert not [r for r in journal.read() if r.get("event") == "check" and r.get("runner_fault")] and check_tool.swift_benched() == {}
    runs.clear()
    out = check_tool.swift_tests(state, CFG)
    assert [r.get("runner") for r in journal.read() if r.get("event") == "check" and r.get("runner_fault")] == ["imac:~/g", "m4:~/g"], "with another runner to retry on, both stalls stay faults"


def _stuck_with_log(state, monkeypatch, log_text, runs):
    log = state / "run.log"
    log.write_text(log_text)

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        runs.append((cfg.build_remote, cmd[-1]))
        return BUILT if cmd[-1] == "build-for-testing" else {"ok": False, "skipped": False, "stuck": "idle", "remote": cfg.build_remote, "results": [{"log": str(log)}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "by_idleness", lambda hosts, cfg: tuple(hosts))


def test_a_killed_run_names_the_last_started_unfinished_test_and_is_red_not_a_runner_fault(state, monkeypatch):
    """local.reliable.hung-test-named-and-bounded (#8422)."""
    runs = []
    _stuck_with_log(state, monkeypatch, "◇ Test fine() started.\n✔ Test fine() passed after 0.1 seconds.\n◇ Test hangs() started.\n"
                    "Test Case '-[A b]' started.\nTest Case '-[A b]' passed (0.1 seconds).\nTest Case '-[Suite stuck]' started.\n", runs)
    out = check_tool.swift_tests(state, CFG)
    assert not out["ok"] and not out.get("not_run") and out["failing"] == ["-[Suite stuck]"] and "-[Suite stuck]" in out["stdout_tail"]
    assert [r[0] for r in runs if r[1] == "test-without-building"] == ["imac:~/g"], "a hung test is the code's: no retry on another runner"
    assert not [r for r in journal.read() if r.get("event") == "check" and r.get("runner_fault")]


def test_a_killed_run_with_no_test_started_stays_a_runner_fault(state, monkeypatch):
    runs = []
    _stuck_with_log(state, monkeypatch, "◇ Test fine() started.\n✔ Test fine() passed after 0.1 seconds.\n", runs)
    out = check_tool.swift_tests(state, CFG)
    assert out["not_run"] and out["stuck"] == "idle" and len([r for r in runs if r[1] == "test-without-building"]) == 2


def test_the_swift_test_plan_enables_test_timeouts():
    import json
    from pathlib import Path
    opts = json.loads((Path(__file__).resolve().parents[2] / "fichero/Tests/plans/fichero.xctestplan").read_text())["defaultOptions"]
    assert (opts["testTimeoutsEnabled"], opts["defaultTestExecutionTimeAllowance"], opts["maximumTestExecutionTimeAllowance"]) == (True, 60, 120)


def test_a_swift_run_stuck_twice_ends_the_train_infra_and_records_swift_down(state, monkeypatch, tmp_path):
    """local.train.swift-down-holds-app-steps (#8422): the infra exit of an exhausted stuck retry still sets the down fact, so the next
    train takes no step with a Swift path (it would hang the same way) and the others board."""
    from test_train import _real_rung
    stuck = {"ok": False, "not_run": True, "stuck": "idle", "stdout_tail": "NOT RUN: the Swift tests stopped: idle", "results": []}
    rung, head, _ = _real_rung(monkeypatch, tmp_path, [dict(stuck), dict(stuck)], real_kw={"infra": True})
    ok, out = rung("swift-tests", head)
    assert ok is False and "stopped" in out, "the infra verdict stays"
    down = check_tool.swift_down()
    assert down and down["down"] is True and "stopped" in down["reason"], "Swift is down: app steps are held until it recovers"


# local.reliable.stuck-run-says-why (#8422)
def _out(*tail: str, noise: int = 60) -> str:
    return "\n".join([f"noise line {i}" for i in range(noise)] + list(tail)) + "\n"


def test_a_stuck_run_row_carries_the_last_40_lines_the_processes_and_a_resolve_phase(state):
    from fichero_builder import stuck_why
    log = state / "run.log"
    log.write_text(_out("Computing version for https://github.com/x/y", "Fetching from https://github.com/x/y"))
    procs = ["101 S+ /usr/bin/xcodebuild test -derivedDataPath /g/derived", "102 U /usr/bin/git fetch"]
    ev = stuck_why.evidence({"log": str(log)}, procs)
    assert ev["phase"] == "resolve" and ev["procs"] == procs
    assert len(ev["last_lines"]) == 40 and ev["last_lines"][-1] == "Fetching from https://github.com/x/y"
    assert "phase resolve" in ev["why"] and "Fetching from" in ev["why"]


def test_a_stuck_run_ending_in_a_test_case_start_has_the_test_phase_and_the_case_name(state):
    from fichero_builder import stuck_why
    log = state / "run.log"
    log.write_text(_out("Test Case '-[FicheroTests.SegmentToolTests testSplit]' started."))
    ev = stuck_why.evidence({"log": str(log)}, [])
    assert ev["phase"] == "test" and ev["case"] == "-[FicheroTests.SegmentToolTests testSplit]" and "testSplit" in ev["why"]


def test_the_build_and_sign_phases_are_read_from_the_last_matching_line_and_no_log_falls_back_to_the_row_tail(state):
    from fichero_builder import stuck_why
    assert stuck_why.evidence({"stdout_tail": "CompileSwift normal arm64 /x/A.swift\n"}, [])["phase"] == "build"
    assert stuck_why.evidence({"stdout_tail": "CompileSwift normal arm64 /x/A.swift\nCodeSign /d/App.app\n"}, [])["phase"] == "sign"
    assert stuck_why.evidence({"stdout_tail": "hello\n"}, [])["phase"] == "unknown"


def test_the_idle_watch_records_each_killed_process_with_its_state_and_command(state, monkeypatch):
    monkeypatch.setattr(check_tool, "IDLE_POLL_S", 0.01)
    monkeypatch.setattr(check_tool, "IDLE_KILL_S", 0.02)

    def ssh(host, script, timeout_s, stdin=None, probe=False):
        if script.startswith("kill"):
            return subprocess.CompletedProcess([], 0, b"", b"")
        if "stat=" in script:
            return subprocess.CompletedProcess([], 0, b"  101 S+   /usr/bin/xcodebuild -derivedDataPath /g/derived\n  999 R /other\n", b"")
        return subprocess.CompletedProcess([], 0, b"  101   0.0 /usr/bin/xcodebuild -derivedDataPath /g/derived\n", b"")
    monkeypatch.setattr(check_tool, "_ssh", ssh)
    stop, hit = threading.Event(), {}
    t = threading.Thread(target=check_tool._watch_idle, args=("imac", "/g/derived", stop, hit))
    t.start()
    t.join(0.6)
    stop.set()
    t.join(5)
    assert hit["procs"] == ["101 S+ /usr/bin/xcodebuild -derivedDataPath /g/derived"]


def _scripted_watch(monkeypatch, trees):
    """#8490: _watch_idle over a fake clock, one poll a minute; `trees` is what each look at the runner's process tree sees."""
    clock, kills, left = [0.0], [], list(trees)
    monkeypatch.setattr(check_tool, "IDLE_POLL_S", 60.0)
    monkeypatch.setattr(check_tool, "IDLE_KILL_S", 600.0)
    monkeypatch.setattr(check_tool, "time", type("T", (), {"time": staticmethod(lambda: clock[0])}))
    monkeypatch.setattr(check_tool, "tree_cpu", lambda host, derived: left.pop(0))
    monkeypatch.setattr(check_tool.stuck_why, "kill", lambda ssh, host, pids: (kills.append(pids) or True, [{"pid": p} for p in pids], "waits on: pid 4242"))
    monkeypatch.setattr(check_tool, "mark_test_host_stale", lambda host, why: None)

    class Stop:
        def wait(self, s):
            clock[0] += s
            return not left
    hit = {}
    check_tool._watch_idle("imac", "/g/derived", Stop(), hit)
    return hit, kills


def test_a_lock_wait_then_a_few_quiet_minutes_of_real_work_is_never_killed(monkeypatch):
    hit, kills = _scripted_watch(monkeypatch, [(0.0, [])] * 8 + [(1.0, [4242])] * 5)  # 480 s waiting on the lock, then 5 quiet polls
    assert hit == {} and kills == [], "the idle clock starts when the tree has a process, not when the lock wait began"


def test_a_tree_idle_for_the_full_ten_minutes_after_a_lock_wait_is_still_killed(monkeypatch):
    hit, kills = _scripted_watch(monkeypatch, [(0.0, [])] * 8 + [(1.0, [4242])] * 12)
    assert kills == [[4242]] and "under 5% CPU" in hit["why"]


def test_the_lock_wrapper_says_heavy_lock_got_before_its_command_starts_after_a_wait(tmp_path):
    import fcntl
    held = open(tmp_path / "heavy.lock", "a")
    fcntl.flock(held, fcntl.LOCK_EX)  # another job holds the lock for about 1.5 s
    threading.Timer(1.5, lambda: (fcntl.flock(held, fcntl.LOCK_UN), held.close())).start()
    r = subprocess.run(["python3", "-c", check_tool._LOCK_CODE, str(tmp_path / "heavy.lock"), "echo the-command-ran >&2", "", ""],
                       capture_output=True, text=True, timeout=30)
    lines = r.stderr.splitlines()
    assert r.returncode == 0 and lines[0].startswith("heavy-lock-got ") and lines[1] == "the-command-ran", r.stderr
    assert lines[-1].startswith("heavy-lock-waited "), "the wait line the build row reads is unchanged"
