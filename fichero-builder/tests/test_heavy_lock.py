"""dev-workflows.run.heavy-lock: one heavy job at a time per machine; quick things stay free."""
from __future__ import annotations

import os
import subprocess
import sys
import time

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import check_tool, journal, machines


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.delenv(journal.HEAVY_ENV, raising=False)
    return tmp_path / "s"


def test_a_second_heavy_job_waits_and_a_wait_over_the_limit_names_the_holder(state, monkeypatch, capsys):
    import threading
    monkeypatch.setattr(journal.Lock, "WARN_S", 0.1)
    order = []
    with journal.heavy("the first"):
        def second():
            with journal.heavy("the second"):
                order.append("second")
        t = threading.Thread(target=second)
        t.start()
        t.join(1.3)
        assert t.is_alive() and order == [], "the second waits while the first holds it"
        order.append("first-done")
    t.join(5)
    assert order == ["first-done", "second"]
    assert "waiting for the heavy lock, held by" in capsys.readouterr().err


def test_builder_heavy_runs_the_command_under_the_lock_and_its_children_pass_through(state, capfd):
    code = f"import os; print('held' if os.environ.get({journal.HEAVY_ENV!r}) else 'free')"
    assert cli.main(["heavy", "--state", str(state), "--", sys.executable, "-c", code]) == 0
    assert "held" in capfd.readouterr().out
    assert cli.main(["heavy", "--state", str(state), "--", sys.executable, "-c", "raise SystemExit(3)"]) == 3
    assert cli.main(["heavy", "--state", str(state)]) == 2, "no command is refused"
    with journal.heavy("a child of builder heavy"):  # the env var makes a nested job pass, never deadlock
        os.environ[journal.HEAVY_ENV] = "1"
        try:
            with journal.heavy("nested"):
                pass
        finally:
            del os.environ[journal.HEAVY_ENV]


def test_the_build_rung_and_a_local_full_suite_take_it_the_guards_and_a_remote_suite_do_not(state, monkeypatch, tmp_path):
    """speed batch 3 (manager 2026-11-03): the guards rung has its own `guards` lock, never the heavy one."""
    seen, own = [], []
    monkeypatch.setattr(journal, "heavy", lambda what: __import__("contextlib").nullcontext(seen.append(what)))
    real_lock = journal.Lock
    monkeypatch.setattr(journal, "Lock", lambda name="journal", **k: (own.append(name) if name == "guards" else None, real_lock(name, **k))[1])
    monkeypatch.setattr(check_tool, "_run", lambda *a, **k: {"ok": True, "exit_code": 0, "timed_out": False, "stdout_tail": "", "stderr_tail": "", "seconds": 0})
    monkeypatch.setattr(check_tool, "pytest_rung", lambda *a, **k: {"ok": True, "argv": [], "exit_code": 0, "seconds": 0, "stdout_tail": "", "stderr_tail": ""})
    check_tool.guards(tmp_path, check_tool.Config(guard_glob="ci/x_*.py", min_guards=0))
    check_tool.build(tmp_path, ["fichero/x"], check_tool.Config(build=("true",), build_paths=("fichero/",)))
    check_tool.green_runs(tmp_path, ["fichero-server/tests"], (), check_tool.Config(), 5)
    check_tool.green_runs(tmp_path, ["fichero-server/tests"], (), check_tool.Config(remote="imac:~/g"), 5)
    assert seen == ["xcodebuild (the build rung)", "the full engine suite"], "the guards and the remote suite took no heavy lock"
    assert own == ["guards"], "the guards rung took its own lock"


def test_the_dev_build_takes_the_lock(state, monkeypatch, tmp_path):
    held = []
    monkeypatch.setattr(journal, "heavy", lambda what, yields=False: __import__("contextlib").nullcontext(held.append(what)))
    root = tmp_path / "r"
    (root / "scripts").mkdir(parents=True)
    (root / "fichero" / "Configs").mkdir(parents=True)
    (root / "fichero" / "Configs" / "Version.xcconfig").write_text("MARKETING_VERSION = 1.2.3\n")
    script = root / "scripts" / "build-release-dmg.sh"
    script.write_text('#!/bin/sh\nmkdir -p "$(dirname "$FICHERO_DMG_PATH")" && echo x > "$FICHERO_DMG_PATH"\n')
    script.chmod(0o755)
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    assert cli.main(["build", "--dev", "--root", str(root), "--state", str(state)]) == 0
    assert held == ["the dev build"]


def test_the_remote_wrapper_holds_the_machines_lock_while_its_script_runs_and_passes_the_exit_code(tmp_path):
    """The iMac's own lock (owner 2026-11-02): the wrapper `_remote_run` puts round a remote script serialises two runs on the
    lock file and returns the script's exit code; run here with the local python standing in for the remote one."""
    import shlex
    import time
    lock = str(tmp_path / "heavy.lock")
    log = tmp_path / "log"
    one = check_tool._remote_heavy(sys.executable, lock, f"echo a-start >> {shlex.quote(str(log))}; sleep 1; echo a-end >> {shlex.quote(str(log))}; exit 7")
    two = check_tool._remote_heavy(sys.executable, lock, f"echo b-start >> {shlex.quote(str(log))}; echo b-end >> {shlex.quote(str(log))}")
    p1 = subprocess.Popen(["sh", "-c", one])
    t0 = time.monotonic()  # the first holds the lock once it has written a-start: a fixed 0.4 s lost the race at load 124 (2026-11-07)
    while not (log.exists() and "a-start" in log.read_text()) and time.monotonic() - t0 < 30:
        time.sleep(0.05)
    p2 = subprocess.Popen(["sh", "-c", two])
    assert p1.wait(10) == 7 and p2.wait(10) == 0
    assert log.read_text().split() == ["a-start", "a-end", "b-start", "b-end"], "the second waited for the first"
    assert shlex.split(one)[0] == sys.executable


def test_a_build_yields_to_a_waiting_check_and_a_check_outranks_it(state, monkeypatch):
    import threading
    monkeypatch.setattr(journal, "YIELD_POLL_S", 0.05)
    order = []
    with journal.heavy("a check running"):
        def check():
            with journal.heavy("the next check"):
                order.append("check")

        def build():
            with journal.heavy("the dev build", yields=True):
                order.append("build")
        tc = threading.Thread(target=check)
        tc.start()
        for _ in range(100):  # the check is waiting: its marker stands
            if journal.heavy_waiters():
                break
            threading.Event().wait(0.02)
        assert journal.heavy_waiters() == 1
        tb = threading.Thread(target=build)
        tb.start()
    tc.join(5), tb.join(5)
    assert order == ["check", "build"], "the lock fell free with a check waiting and a build waiting: the check goes first"
    assert not list(state.glob("heavy-wait.*")), "no marker is left behind"


def test_a_build_with_no_check_waiting_takes_the_lock_at_once_and_a_dead_pids_marker_is_dropped(state):
    state.mkdir()
    (state / "heavy-wait.999999999.1").write_text("dead")
    assert journal.heavy_waiters() == 0 and not list(state.glob("heavy-wait.*"))
    with journal.heavy("the dev build", yields=True):
        assert (state / "heavy.lock").read_text().endswith("the dev build")


def test_the_guards_rung_runs_while_a_dev_build_holds_the_heavy_lock(state, tmp_path):
    """speed batch 3: the guards waited 65 min behind a dev build on 2026-11-03; now they never wait on the heavy lock."""
    import threading
    (tmp_path / "ci").mkdir()
    (tmp_path / "ci" / "x_ok.py").write_text("pass\n")
    out = {}
    with journal.heavy("a dev build"):
        t = threading.Thread(target=lambda: out.update(r=check_tool.guards(tmp_path, check_tool.Config(guard_glob="ci/x_*.py", min_guards=1))))
        t.start()
        t.join(30)
        assert not t.is_alive(), "the guards rung waited on the heavy lock"
    assert out["r"]["ok"] and [x["name"] for x in out["r"]["results"]] == ["x_ok"]



def test_a_manual_hold_is_a_live_builder_heavy_holder_and_a_dead_one_is_none(tmp_path, monkeypatch):
    """Owner 2026-11-06: the loop asks whether the person holds the heavy lock (`builder heavy -- ...`); a check's own hold or a dead pid is not."""
    import os
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path)
    assert journal.manual_hold() == ""
    (tmp_path / "heavy.lock").write_text(f"{os.getpid()} heavy: sleep 86400")
    assert journal.manual_hold().endswith("heavy: sleep 86400")
    (tmp_path / "heavy.lock").write_text(f"{os.getpid()} xcodebuild (the build rung)")
    assert journal.manual_hold() == "", "a rung's own hold is not the person's"
    (tmp_path / "heavy.lock").write_text("999999 heavy: sleep 86400")
    assert journal.manual_hold() == "", "a dead holder is no hold"


def _fit(name, **kw):
    return {"runner": name, "reachable": True, "cores": 8, "load": 2.0, "free_ram_gb": 10.0, "free_gb": 50.0, "swap_mb": 0.0, "at": 1000.0, **kw}


def test_ladder_slots_are_the_sum_of_runners_under_the_load_and_memory_limits_and_parallel_is_a_ceiling():
    """local.flow.check-slots-from-runners: a fit runner gives slots_per_runner; parallel caps the sum; none fit is one ladder here."""
    from fichero_builder import check_tool
    cfg = check_tool.Config(remotes=("air:~/g", "imac:~/g", "imac:~/g2"), parallel=4, slots_per_runner=1)
    rows = {n: _fit(n) for n in cfg.remotes}
    assert check_tool.runner_slots(rows, cfg, 1010.0, 30)[0] == 3  # air and the iMac's two gate dirs: a slot each (#9189, was #8091's one a host)
    assert check_tool.runner_slots(rows, check_tool.Config(remotes=cfg.remotes, parallel=2), 1010.0, 30)[0] == 2, "parallel is a ceiling"
    assert check_tool.runner_slots(rows, check_tool.Config(remotes=cfg.remotes, parallel=9, slots_per_runner=2), 1010.0, 30)[0] == 6  # three gate dirs, two each (#9189)
    rows["imac:~/g"] = _fit("imac:~/g", free_ram_gb=1.0)
    n, why = check_tool.runner_slots(rows, cfg, 1010.0, 30)
    assert n == 2 and "free memory" in why["imac:~/g"]
    assert check_tool.runner_slots({}, cfg, 1010.0, 30)[0] == 1, "no runner counted: one ladder on the loop's machine"


def test_a_runner_over_its_load_or_with_a_stale_row_gives_no_slot_and_one_slots_row_says_why(tmp_path, monkeypatch):
    from fichero_builder import queue, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "RUNNERS", {})
    monkeypatch.setattr(queue, "PROBING", [None])
    monkeypatch.setattr(queue, "PROBED_AT", [0.0])  # the off-path call below stamps it; a later test's probe must not be throttled
    monkeypatch.setattr(queue, "SLOT_WHY", [None])
    monkeypatch.setattr(work, "SLOTS", [0])
    (tmp_path / "harness.toml").write_text('[check]\nslots_from_runners = true\nparallel = 4\nremote = ["air:~/g", "imac:~/g"]\n')
    probe = {"air:~/g": dict(_fit("air:~/g"), load=20.0), "imac:~/g": _fit("imac:~/g")}
    for name in probe:
        probe[name].pop("at")
    assert queue.count_slots(tmp_path, probe=lambda n: dict(probe[n])) == 1 and work.SLOTS[0] == 1
    assert queue.count_slots(tmp_path, probe=lambda n: dict(probe[n])) == 1
    rows = [r for r in journal.read() if r["event"] == "slots"]
    assert len(rows) == 1 and "load 20 on 8 cores" in rows[0]["runners"]["air:~/g"] and rows[0]["runners"]["imac:~/g"] == "counts 1"
    assert len([r for r in journal.read() if r["event"] == "runner"]) == 4, "one runner row a host a tick"
    import time
    n = queue.count_slots(tmp_path, probe=lambda n: dict(probe[n]), now=time.time() + 120)
    assert n == 1 and "no row in three ticks" in [r for r in journal.read() if r["event"] == "slots"][-1]["runners"]["imac:~/g"]
    (tmp_path / "harness.toml").write_text('[check]\nparallel = 4\n')
    assert queue.count_slots(tmp_path) == 0 and work.SLOTS[0] == 0, "off: [check].parallel, as before"


def test_each_gate_dir_of_a_host_keeps_its_own_python_ok(tmp_path, monkeypatch):
    """#8288: the host's one probe answers each gate dir's interpreter; the first dir's python_ok is never copied to the second."""
    from fichero_builder import queue, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "RUNNERS", {})
    monkeypatch.setattr(queue, "PROBING", [None])
    monkeypatch.setattr(queue, "PROBED_AT", [0.0])
    monkeypatch.setattr(queue, "SLOT_WHY", [None])
    monkeypatch.setattr(work, "SLOTS", [0])
    (tmp_path / "harness.toml").write_text('[check]\nslots_from_runners = true\nparallel = 4\nremote = ["m4:~/g1", "m4:~/g2"]\n')
    probed = []

    def probe(n):
        probed.append(n)
        r = _fit(n, python_ok=True, python_ok_of={"m4:~/g1": True, "m4:~/g2": False})
        r.pop("at")
        return r
    queue.count_slots(tmp_path, probe=probe)
    assert probed == ["m4:~/g1"], "one probe a host"
    assert queue.RUNNERS["m4:~/g1"]["python_ok"] is True and queue.RUNNERS["m4:~/g2"]["python_ok"] is False
    assert "python_ok_of" not in queue.RUNNERS["m4:~/g2"]


def test_a_runner_over_the_swap_bound_gives_no_slot_and_the_slots_row_says_swap(tmp_path, monkeypatch):
    from fichero_builder import budget, queue, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "RUNNERS", {})
    monkeypatch.setattr(queue, "PROBING", [None])
    monkeypatch.setattr(queue, "SLOT_WHY", [None])
    monkeypatch.setattr(work, "SLOTS", [0])
    (tmp_path / "harness.toml").write_text('[check]\nslots_from_runners = true\nparallel = 4\nremote = ["air:~/g", "imac:~/g"]\n')
    probe = {"air:~/g": dict(_fit("air:~/g"), swap_mb=budget.SWAP_MB_MAX + 1), "imac:~/g": _fit("imac:~/g")}
    for name in probe:
        probe[name].pop("at")
    assert queue.count_slots(tmp_path, probe=lambda n: dict(probe[n])) == 1 and work.SLOTS[0] == 1
    row = [r for r in journal.read() if r["event"] == "slots"][-1]
    assert "swap in use" in row["runners"]["air:~/g"] and row["runners"]["imac:~/g"] == "counts 1"


def test_a_train_waiting_for_the_build_lock_builds_before_a_lane_that_waited_longer(state, monkeypatch, tmp_path):
    """local.train.build-lock-first: the lane's build rung waits first, the train second; the train builds first."""
    import fcntl
    import threading
    import time
    monkeypatch.setattr(check_tool, "BUILD_YIELD_S", 0.05)
    monkeypatch.setattr(check_tool, "TRAIN_LINGER_S", 0.5)  # the train's linger (#8107) holds the next daily step a little longer
    monkeypatch.setattr(check_tool, "TRAIN_LINGER_S", 0.3)
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"))
    order = []
    holder = open(tmp_path / "build.lock", "a")
    fcntl.flock(holder, fcntl.LOCK_EX)

    def take(who, train):
        with check_tool.build_lock(cfg, train=train):
            order.append(who)
            time.sleep(0.1)
    lane = threading.Thread(target=take, args=("lane", False))
    lane.start()
    time.sleep(0.2)
    tr = threading.Thread(target=take, args=("train", True))
    tr.start()
    for _ in range(100):
        if list(tmp_path.glob("build.lock.train-*")):
            break
        time.sleep(0.02)
    holder.close()
    lane.join(5), tr.join(5)
    assert order == ["train", "lane"]
    assert [p.name.rsplit("-", 1)[1] for p in tmp_path.glob("build.lock.train-*")] == ["linger"], "the train's wait file goes with its turn"
    assert any(r.get("state") == "build-lock-yield" for r in journal.read())


def test_after_a_trains_rung_its_next_swift_rung_goes_before_a_checks_build_for_train_linger_s(state, monkeypatch, tmp_path):
    """#8107 (train 044159 spent about 50 of its 55 min on the build lock: between its Swift rungs a check's Swift run took it, 6-12 min
    each): for TRAIN_LINGER_S after a train's rung under the lock, a check's build yields; after that it builds as before."""
    import threading
    import time
    monkeypatch.setattr(check_tool, "BUILD_YIELD_S", 0.05)
    monkeypatch.setattr(check_tool, "TRAIN_LINGER_S", 0.5)  # the train's linger (#8107) holds the next daily step a little longer
    monkeypatch.setattr(check_tool, "TRAIN_LINGER_S", 0.6)
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"))
    with check_tool.build_lock(cfg, train=True):
        pass
    t0, got = time.time(), []
    th = threading.Thread(target=lambda: check_tool.build_lock(cfg, train=False).__enter__() and None or got.append(time.time() - t0))
    th.start()
    th.join(5)
    assert got and got[0] >= 0.5, f"the check waited out the train's linger: {got}"
    assert any(r.get("state") == "build-lock-yield" for r in journal.read())
    stale = time.time() - 10
    __import__("os").utime(next(tmp_path.glob("build.lock.train-*-linger")), (stale, stale))
    assert not check_tool._train_waiting(tmp_path / "build.lock"), "a linger older than TRAIN_LINGER_S holds nothing"


def test_a_second_train_sees_the_build_runner_busy_while_a_build_holds_the_lock(state, tmp_path):
    """local.train.build-lock-first: Procs.build_free is the build lock's real state."""
    import fcntl
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"))
    assert check_tool.build_lock_free(cfg)
    with check_tool.build_lock(cfg, train=False):
        assert not check_tool.build_lock_free(cfg)
    assert check_tool.build_lock_free(cfg)
    f = open(tmp_path / "build.lock", "a")
    fcntl.flock(f, fcntl.LOCK_EX)
    assert not check_tool.build_lock_free(cfg)
    f.close()
    assert check_tool.build_lock_free(check_tool.Config()), "no build lock: always free"


def test_a_hosted_macos_slot_is_free_while_fewer_than_train_macos_jobs_run(state):
    """local.runner.github-is-a-build-slot: a hosted swift.yml run is a free build runner while fewer than [ci].train_macos_jobs of its jobs run."""
    from fichero_builder import ci

    class Runs:
        def __init__(self, running):
            self.running = running

        def runs(self, workflow):
            assert workflow == "swift.yml"
            return [{"id": "1", "status": "in_progress"}, {"id": "2", "status": "completed"}]

        def jobs(self, run_id):
            return [{"status": "in_progress"}] * self.running + [{"status": "completed"}] if run_id == "1" else [{"status": "in_progress"}]
    assert ci.Cfg().train_macos_jobs == 3 == ci.load({}).train_macos_jobs
    assert ci.load({"ci": {"train_macos_jobs": 5}}).train_macos_jobs == 5
    assert ci.macos_slot_free(Runs(2), ci.Cfg()) and not ci.macos_slot_free(Runs(3), ci.Cfg()), "completed runs and jobs count for nothing"


def test_a_held_imac_lock_is_not_build_free_until_a_build_routes_to_github(state, tmp_path):
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"))
    with check_tool.build_lock(cfg, train=False):
        assert not check_tool.build_lock_free(cfg), "the queue reads only the iMac lock: no second train starts on a GitHub slot until a build is routed there"


def test_the_slot_count_reads_the_pinned_check_and_probes_a_host_with_two_gate_dirs_once(tmp_path, monkeypatch):
    from fichero_builder import land_tool, queue, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "RUNNERS", {})
    monkeypatch.setattr(queue, "PROBING", [None])
    monkeypatch.setattr(queue, "SLOT_WHY", [None])
    monkeypatch.setattr(work, "SLOTS", [0])
    monkeypatch.setattr(land_tool, "resolve_branch", lambda repo, branch: "abcdef0123")
    live = tmp_path / "live"
    pin = tmp_path / "pins" / "pinned-abcdef0"
    live.mkdir(), pin.mkdir(parents=True)
    (live / "harness.toml").write_text(f'[land]\nbranch = "integration"\npinned_dir = "{tmp_path / "pins"}"\n[check]\nengine_repo = "/r"\nparallel = 1\n')
    (pin / "harness.toml").write_text('[check]\nslots_from_runners = true\nparallel = 4\nremote = ["imac:~/g1", "imac:~/g2", "air:~/g"]\n')
    seen = []
    n = queue.count_slots(live, probe=lambda name: seen.append(name) or {k: v for k, v in _fit(name).items() if k != "at"})
    assert seen == ["imac:~/g1", "air:~/g"], "one probe a host"
    assert n == 3 and set(queue.RUNNERS) == {"imac:~/g1", "imac:~/g2", "air:~/g"}, "the pinned [check]: on, parallel 4; each gate dir counts (#9189, was #8091), the host is probed once"


def test_an_unreadable_rules_file_keeps_the_last_slot_count_with_one_row_and_never_raises(tmp_path, monkeypatch):
    from fichero_builder import queue, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "SLOT_WHY", [None])
    monkeypatch.setattr(work, "SLOTS", [3])
    (tmp_path / "harness.toml").write_text("[check\nbroken")
    assert queue.count_slots(tmp_path) == 3 and queue.count_slots(tmp_path) == 3 and work.SLOTS[0] == 3
    assert len([r for r in journal.read() if r.get("state") == "slots-cfg-refused"]) == 1


def test_a_green_run_with_nothing_to_run_is_green_not_a_crash(state, tmp_path):
    # 2026-11-30 train-20261130-094603: a bisect half with no changed test files and no whole dirs raised IndexError
    r = check_tool.green_runs(tmp_path, [], (), check_tool.Config(), 5)
    assert r["ok"] and r["runs"] == []


def test_a_runner_with_under_one_gib_of_tmp_gives_no_slot_and_the_probe_prints_five_values(monkeypatch):
    """#7193: the gate dir's disk and the runner's /tmp are measured apart; /tmp under 1 GiB gives no slot, and probe_runner reads the
    six values the real PROBE prints (cores, load, memory, gate dir, /tmp, and the `sysfree` line for the system disk that #7325 added:
    a third `df -g`, on /System/Volumes/Data)."""
    import subprocess
    from fichero_builder import check_tool
    cfg = check_tool.Config(remotes=("air:~/g",), parallel=4)
    n, why = check_tool.runner_slots({"air:~/g": _fit("air:~/g", free_tmp_gb=0.5)}, cfg, 1010.0, 30)
    assert n == 1 and "free in /tmp, under 1" in why["air:~/g"]
    n, why = check_tool.runner_slots({"air:~/g": _fit("air:~/g", free_tmp_gb=2.0)}, cfg, 1010.0, 30)
    assert n == 1 and why["air:~/g"] == "counts 1"
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, **_: subprocess.CompletedProcess([], 0, b"8\n0.5\n9.0\n60\n2\nsysfree 40\n", b""))
    r = check_tool.probe_runner("air:~/g")
    assert r["free_gb"] == 60.0 and r["free_tmp_gb"] == 2.0 and r["free_sys_gb"] == 40.0
    assert check_tool.PROBE.count("df -g") == 3 and "df -g /System/Volumes/Data" in check_tool.PROBE


def _row_of(load, cores=8, ram=8.0, up=True):
    return {"reachable": up, "load": load, "cores": cores, "free_ram_gb": ram, "free_gb": 1000, "swap_mb": 0, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}


def test_build_hosts_and_fallback_runners_go_idlest_first_and_a_down_or_short_of_memory_one_goes_last(monkeypatch):
    """Overnight 2026-12-01 the M4 Air sat at 0.25 load per core while the iMac ran 0.55 and the M1 Air 0.99: the order was fixed.
    A fake load table sends the build to the idlest host; "local" keeps its place; the heavy lock is untouched."""
    from fichero_builder import check_tool
    table = {"imac:~/g": _row_of(4.4), "m1:~/g": _row_of(7.9), "m4:~/g": _row_of(2.0)}
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: table)
    cfg = check_tool.Config(remotes=("imac:~/g", "m1:~/g", "m4:~/g"), build_remotes=("imac:~/g", "local", "m1:~/g", "m4:~/g"))
    assert check_tool._build_hosts(cfg) == ("m4:~/g", "local", "imac:~/g", "m1:~/g")
    table["m4:~/g"] = _row_of(2.0, ram=0.5)  # under runner_min_free_ram_gb: after the usable ones
    assert check_tool._build_hosts(cfg) == ("imac:~/g", "local", "m1:~/g", "m4:~/g")
    table["m4:~/g"] = _row_of(0, up=False)
    assert check_tool._build_hosts(cfg)[-1] == "m4:~/g"
    assert check_tool.other_runner(check_tool.Config(build_remotes=("imac:~/g", "m1:~/g", "m4:~/g"), build_remote="imac:~/g")) == "m1:~/g"
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {})
    assert check_tool._build_hosts(cfg) == ("imac:~/g", "local", "m1:~/g", "m4:~/g"), "no rows: the configured order"


def test_a_ladder_keeps_its_own_runner_first_while_it_is_idle_and_tries_the_idlest_next(monkeypatch):
    from fichero_builder import check_tool
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"imac:~/g": _row_of(1.0), "m1:~/g": _row_of(7.9), "m4:~/g": _row_of(0.5)})
    cfg = check_tool.Config(remotes=("imac:~/g", "m1:~/g", "m4:~/g"))
    monkeypatch.setattr(check_tool.SLOT, "v", [0])
    monkeypatch.setattr(check_tool, "_DEAD", {})
    assert check_tool._runners_for_slot(cfg) == ("imac:~/g", "m4:~/g", "m1:~/g")


# local.runners.spread-by-load (#8426)
def test_the_next_rung_goes_to_the_idle_pro_while_the_imac_is_busy(monkeypatch):
    cfg = check_tool.Config(remotes=("imac:~/g", "pro:~/g"))
    monkeypatch.setattr(check_tool.SLOT, "v", [0])
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"imac:~/g": _row_of(6.0), "pro:~/g": _row_of(0.4)})
    assert check_tool._runners_for_slot(cfg) == ("pro:~/g", "imac:~/g")


def test_with_both_runners_idle_the_order_is_the_slots_own(monkeypatch):
    cfg = check_tool.Config(remotes=("imac:~/g", "pro:~/g"))
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"imac:~/g": _row_of(0.8), "pro:~/g": _row_of(0.1)})
    for slot, want in ((0, ("imac:~/g", "pro:~/g")), (1, ("pro:~/g", "imac:~/g"))):
        monkeypatch.setattr(check_tool.SLOT, "v", [slot])
        assert check_tool._runners_for_slot(cfg) == want


def test_a_runner_with_no_fresh_row_is_not_picked_before_one_with_a_row(tmp_path, monkeypatch):
    """The Pro's last row is older than ROUTE_ROW_S (the freshness limit): it is read as no row, and the imac, busy but known, goes first."""
    import json
    cfg = check_tool.Config(remotes=("pro:~/g", "imac:~/g"))
    monkeypatch.setattr(check_tool.SLOT, "v", [0])
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(journal, "STATE", tmp_path)
    now = time.time()
    f = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))  # noqa: E731
    row = lambda r, age, load: {"event": "runner", "runner": r, "ts": f(now - age), "reachable": True, "load": load, "cores": 8, "free_ram_gb": 8.0}  # noqa: E731
    journal.path().write_text("".join(json.dumps(r) + "\n" for r in (row("pro:~/g", check_tool.ROUTE_ROW_S + 60, 0.0), row("imac:~/g", 10, 6.0))))
    assert check_tool._runners_for_slot(cfg) == ("imac:~/g", "pro:~/g")
    journal.path().write_text("".join(json.dumps(r) + "\n" for r in (row("pro:~/g", 10, 0.0), row("imac:~/g", 10, 6.0))))
    assert check_tool._runners_for_slot(cfg) == ("pro:~/g", "imac:~/g")


def test_runner_rows_reads_only_the_journals_tail_and_only_fresh_rows(tmp_path, monkeypatch):
    """The journal is 100+ MB and every ladder process asks for the rows: only the last ROW_TAIL_BYTES are read (a cut first line is
    dropped), the last row per runner wins, and a row older than ROUTE_ROW_S is not used."""
    import json
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(check_tool, "ROW_TAIL_BYTES", 400)
    now = time.time()
    f = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))  # noqa: E731
    old_beyond_tail = {"event": "runner", "runner": "far:~/g", "ts": f(now), "load": 1, "cores": 4}
    lines = [old_beyond_tail] + [{"event": "alert", "ts": f(now), "what": "x" * 80}] * 6 + [
        {"event": "runner", "runner": "a:~/g", "ts": f(now - 5), "load": 9, "cores": 4},
        {"event": "runner", "runner": "a:~/g", "ts": f(now - 1), "load": 2, "cores": 4},
        {"event": "runner", "runner": "stale:~/g", "ts": f(now - 3600), "load": 0, "cores": 4}]
    journal.path().write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in lines))
    rows = check_tool._runner_rows()
    assert set(rows) == {"a:~/g"} and rows["a:~/g"]["load"] == 2


def test_one_row_freshness_window_for_placement_and_load_ranking(tmp_path, monkeypatch):
    """Both the load-ranking rows and the machines' placement rows go stale at ROUTE_ROW_S; there is no third constant."""
    import json
    from fichero_builder import machines
    assert not hasattr(machines, "ROW_FRESH_S") and not hasattr(check_tool, "ROW_FRESH_S")
    m = machines.Machine(name="a", role="runner", cores=4, ram_gb=16, check_slots=1, build_slots=1, test_workers=1, min_free_gb=1.0,
                         work_root="/w", checks_beside_build=1, ssh="a")
    s = check_tool.ROUTE_ROW_S
    assert machines._row(m, {"a:~/g": {"at": 1000.0}}, 1000.0 + s - 1) is not None
    assert machines._row(m, {"a:~/g": {"at": 1000.0}}, 1000.0 + s) is None
    monkeypatch.setattr(journal, "STATE", tmp_path)
    now = time.time()
    f = lambda t: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))  # noqa: E731
    journal.path().write_text("".join(json.dumps({"event": "runner", "runner": r, "ts": f(now - age), "load": 1, "cores": 4}) + "\n"
                                      for r, age in (("fresh:~/g", s - 60), ("stale:~/g", s + 60))))
    assert set(check_tool._runner_rows()) == {"fresh:~/g"}


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def test_a_run_past_the_limit_is_killed_with_its_group_and_the_lock_frees(tmp_path):
    """A fake child (and a grandchild) that sleeps past the limit: both die, the wrapper exits LOCK_HELD_TOO_LONG, and the next run takes the lock."""
    import shlex
    lock, pids = str(tmp_path / "heavy.lock"), tmp_path / "pids"
    script = f"sleep 300 & echo $! > {shlex.quote(str(pids))}; echo $$ >> {shlex.quote(str(pids))}; sleep 300"
    r = subprocess.run(["sh", "-c", check_tool._remote_heavy(sys.executable, lock, script, limit_s=2)], capture_output=True, text=True, timeout=30)
    assert r.returncode == check_tool.LOCK_HELD_TOO_LONG
    assert "passed 2 s and was killed" in r.stderr
    time.sleep(0.3)
    assert not any(_alive(int(x)) for x in pids.read_text().split()), "the whole process group died"
    nxt = subprocess.run(["sh", "-c", check_tool._remote_heavy(sys.executable, lock, "echo ran", wait_s=2)], capture_output=True, text=True, timeout=30)
    assert (nxt.returncode, nxt.stdout.strip()) == (0, "ran"), "the lock was freed"


def test_a_waiter_past_its_deadline_gives_up_and_a_run_inside_the_limit_is_untouched(tmp_path):
    lock = str(tmp_path / "heavy.lock")
    holder = subprocess.Popen(["sh", "-c", check_tool._remote_heavy(sys.executable, lock, "sleep 6")])
    time.sleep(1)
    r = subprocess.run(["sh", "-c", check_tool._remote_heavy(sys.executable, lock, "echo ran", limit_s=2)], capture_output=True, text=True, timeout=30)
    assert r.returncode == check_tool.LOCK_BUSY and r.stdout == "", "the waiter gave up at its limit without running"
    holder.kill()
    holder.wait()
    ok = subprocess.run(["sh", "-c", check_tool._remote_heavy(sys.executable, lock, "echo ran; exit 3", limit_s=20)], capture_output=True, text=True, timeout=30)
    assert (ok.returncode, ok.stdout.strip()) == (3, "ran")


def test_remote_run_turns_a_killed_or_given_up_wrapper_into_a_not_run_infra_row(tmp_path, monkeypatch):
    monkeypatch.setattr(check_tool, "_ship", lambda *a, **k: str(tmp_path / "gate" / "tree"))
    monkeypatch.setattr(check_tool, "_remote_back", lambda r: None)
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    for code, text in ((check_tool.LOCK_HELD_TOO_LONG, "the run holding the heavy lock passed 100 s and was killed"),
                       (check_tool.LOCK_BUSY, "waited 100 s for the heavy lock on imac and gave up")):
        monkeypatch.setattr(check_tool, "run_command", lambda *a, _c=code, **k: {"exit_code": _c, "stderr_tail": "x", "ok": False, "seconds": 1})
        row = check_tool._remote_run("tests", ["pytest"], tmp_path, 100, check_tool.Config(remote="imac:~/g"), None, None, "imac:~/g")
        assert row["not_run"] and row["infra"] and not row["ok"]
        assert row["stdout_tail"] == f"NOT RUN: {text}"


def test_a_runner_row_is_fresh_for_three_measured_ticks_not_three_nominal_ones(tmp_path, monkeypatch):
    """#7760: ticks run 100-170 s; the loop passes its measured interval, and a row 120 s old after a 150 s tick counts."""
    from fichero_builder import check_tool, queue, work
    cfg = check_tool.Config(remotes=("air:~/g",), parallel=4, slots_per_runner=1)
    rows = {"air:~/g": _fit("air:~/g")}  # at = 1000
    assert check_tool.runner_slots(rows, cfg, 1120.0, 150)[0] == 1 and check_tool.runner_slots(rows, cfg, 1120.0, 150)[1]["air:~/g"] == "counts 1"
    assert check_tool.runner_slots(rows, cfg, 1120.0, 30)[1]["air:~/g"] == "no row in three ticks", "the nominal tick alone is the old rule"
    assert check_tool.runner_slots(rows, cfg, 1000.0 + 3 * 150, 150)[1]["air:~/g"] == "no row in three ticks", "several measured ticks old: stopped answering"
    assert check_tool.runner_slots(rows, cfg, 1000.0 + check_tool.ROUTE_ROW_S, 5000)[1]["air:~/g"] == "no row in three ticks", "never past ROUTE_ROW_S"
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(queue, "RUNNERS", {})
    monkeypatch.setattr(queue, "PROBING", [None])
    monkeypatch.setattr(queue, "SLOT_WHY", [None])
    monkeypatch.setattr(work, "SLOTS", [0])
    (tmp_path / "harness.toml").write_text('[check]\nslots_from_runners = true\nparallel = 4\nremote = ["air:~/g"]\n')
    import time
    probe = {k: v for k, v in _fit("air:~/g").items() if k != "at"}
    n = queue.count_slots(tmp_path, probe=lambda n: dict(probe), now=time.time() + 120, measured_s=150.0)
    assert [r for r in journal.read() if r["event"] == "slots"][-1]["runners"]["air:~/g"] == "counts 1" and n == 1


def test_a_heavy_rung_names_the_ladder_of_its_own_thread(state, monkeypatch):
    """#7816: two ladders run in two threads; each one's heavy wait label carries its own key."""
    import threading
    seen = {}

    class Rec:
        def __init__(self, what):
            seen[threading.current_thread().name] = what

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False
    monkeypatch.setattr(journal, "heavy", Rec)

    def run(key):
        check_tool._KEY[0] = key
        check_tool._heavy("a heavy rung")(lambda: None)()
    ts = [threading.Thread(target=run, args=(k,), name=k) for k in ("train a", "lane/1")]
    [t.start() for t in ts]
    [t.join(5) for t in ts]
    assert seen == {"train a": "a heavy rung for train a", "lane/1": "a heavy rung for lane/1"}


def test_a_train_waiting_on_the_build_lock_held_by_the_daily_builds_says_so(state, tmp_path):
    """#7816: the wait row names the holder and says the daily builds hold it."""
    import threading
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"))
    held, release = threading.Event(), threading.Event()

    def daily():
        check_tool._KEY[0] = "daily-builds"
        with check_tool.build_lock(cfg, train=False):
            held.set()
            release.wait(10)
    d = threading.Thread(target=daily)
    d.start()
    assert held.wait(5)

    def train():
        check_tool._KEY[0] = "train t7"
        with check_tool.build_lock(cfg):
            pass
    tr = threading.Thread(target=train)
    tr.start()
    for _ in range(100):
        if any(r.get("state") == "build-lock-wait" for r in journal.read()):
            break
        time.sleep(0.05)
    release.set()
    d.join(5), tr.join(5)
    (row,) = [r for r in journal.read() if r.get("state") == "build-lock-wait"]
    assert row["rung"] == "train t7" and "daily-builds" in row["holder"] and "the daily builds" in row["detail"]


def test_a_checks_timed_wait_never_jumps_a_waiting_train_and_the_train_says_how_long_it_waited(state, monkeypatch, tmp_path):
    """#8107: a check's Swift test rung takes the lock with `wait_s`; that branch took it from under a waiting train. Now it lets go and
    retries within its own wait, and the train's rung writes one build-lock-got row with the seconds it waited."""
    import time
    monkeypatch.setattr(check_tool, "TRAIN_LINGER_S", 0.0)
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"))
    (tmp_path / f"build.lock.train-{__import__('os').getpid()}-1").write_text("train t")  # a live train waits
    t0 = time.time()
    with pytest.raises(TimeoutError):
        with check_tool.build_lock(cfg, train=False, wait_s=0.4):
            pass
    assert time.time() - t0 >= 0.4, "the check waited its own wait out instead of taking the lock"
    (tmp_path / f"build.lock.train-{__import__('os').getpid()}-1").unlink()
    with check_tool.build_lock(cfg, train=False, wait_s=0.4):
        pass
    with check_tool.build_lock(cfg, train=True):
        pass
    got = [r for r in journal.read() if r.get("state") == "build-lock-got"]
    assert len(got) == 1 and got[0]["waited_s"] >= 0


def test_a_train_that_waits_during_a_daily_build_gets_the_lock_before_the_daily_builds_next_step(state, tmp_path, monkeypatch):
    """#8091 (12-18 13:23-13:32: train 132251's build waited 535 s on daily-builds): each daily build takes the build lock anew and
    yields to a waiting train, so the train builds between daily steps; the daily builds log a start and an end row."""
    import threading
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"), build_remote="air:fg", daily_builds={"sim": ("x",), "tests": ("y",)})
    order, first_in, let_first_go, train_in = [], threading.Event(), threading.Event(), threading.Event()
    wait_s = 30  # each wait ends the moment its event fires; the ceiling only outlasts a loaded machine (a 26 s run went red on a fixed 5 s count)
    monkeypatch.setattr(check_tool, "BUILD_YIELD_S", 0.05)
    monkeypatch.setattr(check_tool, "TRAIN_LINGER_S", 0.5)  # the train's linger (#8107) holds the next daily step a little longer

    def remote(root, cfg_, cmd, name, *a, **k):
        with check_tool.build_lock(cfg_, train=False):
            order.append(f"daily {name}")
            if name == "sim":
                first_in.set()
                let_first_go.wait(wait_s)
        if name == "sim":  # #8592 defers a daily step that starts while a train still WAITS: the next step starts once the train holds the lock, and queues behind it
            assert train_in.wait(wait_s)
        return {"state": "green"}
    monkeypatch.setattr(check_tool, "_remote_build", remote)
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, **k: subprocess.CompletedProcess([], 0, b"2048\n", b""))
    d = threading.Thread(target=check_tool.daily_builds, args=(str(tmp_path), cfg))
    d.start()
    assert first_in.wait(wait_s)

    def train():
        with check_tool.build_lock(cfg, train=True):
            order.append("train")
            train_in.set()
            time.sleep(0.3)  # the daily builds' next step must not slip in while the train builds
    tr = threading.Thread(target=train)
    tr.start()
    until = time.time() + wait_s
    while not list(tmp_path.glob("build.lock.train-*")) and time.time() < until:  # the train's want file is down before the first daily step lets go
        time.sleep(0.02)
    assert list(tmp_path.glob("build.lock.train-*")), "the train waits for the lock before the first daily step lets go"
    let_first_go.set()
    d.join(wait_s), tr.join(wait_s)
    assert order == ["daily sim", "train", "daily tests"]
    rows = [r for r in journal.read() if r.get("event") == "daily-builds"]
    assert [r["state"] for r in rows] == ["start", "end"] and rows[0]["builds"] == ["sim", "tests"] and rows[1]["took_s"] >= 0 and rows[1]["freed_mb"] == 2


def test_a_trains_linger_holds_the_build_lock_for_15_s_by_default(tmp_path):
    """#8279: the linger was 180 s and made every check wait 100-220 s between a train's rungs; its default is 15 s (the file's age is set, no sleep)."""
    import os
    import time
    assert check_tool.TRAIN_LINGER_S == 15.0
    lp = tmp_path / "build.lock"
    linger = tmp_path / f"build.lock.train-{os.getpid()}-linger"
    linger.touch()
    assert check_tool._train_waiting(lp), "a fresh linger holds the next build"
    old = time.time() - 16
    os.utime(linger, (old, old))
    assert not check_tool._train_waiting(lp), "a linger older than 15 s holds nothing"


def test_a_runner_row_without_load_an_unreachable_probe_or_a_sweep_row_sorts_last_and_does_not_raise(monkeypatch):
    """A failed probe writes {"reachable": False} and a gate sweep writes a runner row with no load or cores: neither may break the pick."""
    cfg = check_tool.Config(remotes=("imac:~/g", "pro:~/g", "m1:~/g"))
    monkeypatch.setattr(check_tool.SLOT, "v", [0])
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {"imac:~/g": {"reachable": False, "detail": "ssh"}, "pro:~/g": {"event": "runner"}, "m1:~/g": _row_of(0.4)})
    assert check_tool._runners_for_slot(cfg)[0] == "m1:~/g"
    assert check_tool.by_idleness(cfg.remotes, cfg)[0] == "m1:~/g"


# local.flow.placement-row (#8288)
def test_the_pytest_run_row_names_the_proposed_the_actual_the_refused_and_the_lock_wait_apart(state, monkeypatch):
    cfg = check_tool.Config(remotes=("m4:~/g", "imac:~/g", "pro:~/g"))
    now = time.time()
    rows = {"pro:~/g": {"reachable": False, "load": 0.1, "cores": 8, "free_ram_gb": 8.0, "free_gb": 50.0, "swap_mb": 0.0, "at": now}, "m4:~/g": {"reachable": True, "load": 0.1, "cores": 8, "free_ram_gb": 8.0, "free_gb": 50.0, "swap_mb": 0.0, "at": now}, "imac:~/g": {"reachable": True, "load": 0.2, "cores": 8, "free_ram_gb": 8.0, "free_gb": 50.0, "swap_mb": 0.0, "at": now}}
    monkeypatch.setattr(check_tool, "runner_rows", lambda: rows)
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: rows)
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(check_tool.SLOT, "v", [0])
    monkeypatch.setattr(check_tool, "route", lambda *a, **k: "m4:~/g")  # the router proposes the M4 ...
    ssh = []

    def fake_remote_run(name, argv, root, timeout_s, cfg, extra, cwd, rem):  # ... a fake ssh: the M4 does not answer, the iMac runs it after a 12 s lock wait
        ssh.append(rem)
        if rem.startswith("m4"):
            check_tool._DEAD[rem] = time.time()  # the real timeout marks the runner down
        return None if rem.startswith("m4") else {"ok": True, "exit_code": 0, "stdout_tail": "", "stderr_tail": "", "seconds": 5, "lock_wait_s": 12.0, "remote": True, "runner": rem}
    monkeypatch.setattr(check_tool, "_remote_run", fake_remote_run)
    res = check_tool._run("pytest", ["pytest", "x"], ".", 60, cfg, remote=True)
    assert ssh == ["m4:~/g", "imac:~/g"], ssh
    assert res["ok"], res
    row = next(r for r in journal.read() if r.get("state") == "pytest-run")
    assert (row["proposed"], row["host"], row["tried"], row["lock_wait_s"]) == ("m4:~/g", "imac", ["imac:~/g", "m4:~/g"], 12.0)
    assert list(row["refused"]) == ["pro:~/g"], "the unfit Pro is refused before dispatch; the M4 that timed out (and is now marked down) was tried, not refused"


# local.flow.atomic-reserve (#8288)
def test_three_simultaneous_heavy_requests_reserve_three_distinct_runners(state, monkeypatch):
    """The router picks the least loaded runner for each; with no reservation all three read the same rows and pick the same one."""
    import threading
    cfg = check_tool.Config(remotes=("m4:~/g", "imac:~/g", "pro:~/g"))
    row = {"reachable": True, "load": 0.1, "cores": 8, "free_ram_gb": 8.0, "free_gb": 50.0, "swap_mb": 0.0, "at": time.time()}
    rows = {r: dict(row) for r in cfg.remotes}
    monkeypatch.setattr(check_tool, "runner_rows", lambda: rows)
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: rows)
    monkeypatch.setattr(check_tool, "_DEAD", {})
    all_picked, ran, lock = threading.Barrier(3, timeout=20), [], threading.Lock()

    def fake_remote_run(name, argv, root, timeout_s, cfg, extra, cwd, rem):
        all_picked.wait()  # every request has picked its runner before any one finishes: three runs in flight at once
        with lock:
            ran.append(rem)
        return {"ok": True, "exit_code": 0, "stdout_tail": "", "stderr_tail": "", "seconds": 1, "remote": True, "runner": rem}
    monkeypatch.setattr(check_tool, "_remote_run", fake_remote_run)
    threads = [threading.Thread(target=check_tool._run, args=("pytest", ["pytest", "x"], ".", 60, cfg), kwargs={"remote": True}) for _ in range(3)]
    [t.start() for t in threads]
    [t.join(30) for t in threads]
    assert sorted(ran) == sorted(cfg.remotes), ran
    assert machines.reserve(lambda busy: "x") == "x" and not machines._RESERVED, "a reservation lives only as long as its run"


# local.flow.ring-interleave (#8288)
def test_the_first_ladder_slots_start_on_three_machines_not_on_the_imacs_three_directories():
    cfg = check_tool.Config(remotes=("imac:~/g", "imac:~/g2", "imac:~/g3", "pro:~/g", "m4:~/g", "m4:~/g2"))
    assert check_tool._ring(cfg) == ("imac:~/g", "pro:~/g", "m4:~/g", "imac:~/g2", "m4:~/g2", "imac:~/g3")
    assert [r.partition(":")[0] for r in check_tool._ring(cfg)[:3]] == ["imac", "pro", "m4"]
    assert machines.interleave(()) == () and machines.interleave(("a:~/x",)) == ("a:~/x",)


def test_two_gate_dirs_on_one_host_run_one_xcodebuild_at_a_time(tmp_path):
    """#8592 fix 4: each gate dir has its own heavy.lock, so only the host-wide lock beside the gate dirs keeps two runs apart."""
    host, log = str(tmp_path / "xcode-host.lock"), tmp_path / "log"
    for gate in ("g1", "g2"):
        (tmp_path / gate).mkdir()
    procs = [subprocess.Popen(["sh", "-c", check_tool._remote_heavy(sys.executable, str(tmp_path / gate / "heavy.lock"),
                                                                     f"echo {gate}-start >> {log}; sleep 1; echo {gate}-end >> {log}", host=host)])
             for gate in ("g1", "g2")]
    for p in procs:
        assert p.wait(timeout=30) == 0
    lines = log.read_text().split()
    first = lines[0].split("-")[0]
    assert lines == [f"{first}-start", f"{first}-end", f"{'g2' if first == 'g1' else 'g1'}-start", f"{'g2' if first == 'g1' else 'g1'}-end"], lines


def test_a_build_with_no_host_lock_runs_beside_one_holding_the_host_lock(tmp_path):
    """#8592 fix 4: the side-by-side iOS compile passes host="" and so is not held by the Mac build's xcode-host.lock."""
    host, log = str(tmp_path / "xcode-host.lock"), tmp_path / "log"
    mac = subprocess.Popen(["sh", "-c", check_tool._remote_heavy(sys.executable, str(tmp_path / "heavy.lock"),
                                                                  f"echo mac-start >> {log}; sleep 3; echo mac-end >> {log}", host=host)])
    for _ in range(100):
        if log.exists():
            break
        time.sleep(0.1)
    ios = subprocess.run(["sh", "-c", check_tool._remote_heavy(sys.executable, str(tmp_path / "heavy-ios.lock"), f"echo ios >> {log}",
                                                                wait_s=1, limit_s=30)], timeout=30)
    assert ios.returncode == 0 and mac.wait(timeout=30) == 0
    assert log.read_text().split() == ["mac-start", "ios", "mac-end"]


def test_a_default_build_lock_caller_gives_up_at_build_lock_wait_s_with_a_wait_expired_row(state, tmp_path):
    """local.reliable.build-lock-wait-is-bounded (#8728): a caller that passes no wait_s no longer blocks as long as the holder runs."""
    import fcntl
    lock = tmp_path / "build.lock"
    lock.write_text("4242 the holder")
    cfg = check_tool.Config(build_lock=str(lock), build_lock_wait_s=0.4)
    with open(lock, "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        t0 = time.time()
        with pytest.raises(TimeoutError), check_tool.build_lock(cfg, train=False):
            pass
    assert 0.4 <= time.time() - t0 < 10
    rows = [r for r in journal.read() if r.get("state") == "wait-expired"]
    assert len(rows) == 1 and "the holder" in rows[0]["holder"]


def test_a_lane_build_past_the_lock_wait_is_not_run(state, tmp_path, monkeypatch):
    """#8728 review: a lane check that waits out `build_lock_wait_s` is NOT RUN (lock_busy), not a crashed lane; the swift launcher and both builds are covered."""
    import fcntl
    lock = tmp_path / "build.lock"
    lock.write_text("4242 the holder")
    cfg = check_tool.Config(build_lock=str(lock), build_lock_wait_s=0.3, build_tree=str(tmp_path / "tree"), local_fallback=True, local_min_free_gb=0.0)
    with open(lock, "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        for row in (check_tool._build_locked(tmp_path, [], cfg, ("true",)), check_tool._build_both(tmp_path, [], cfg),
                    check_tool._swift_here(tmp_path, cfg, ("true",), 5)):
            assert row["not_run"] is True and row["lock_busy"] is True and "NOT RUN" in row["stdout_tail"] and "held for" in row["stdout_tail"]


def test_swift_tests_on_the_local_runner_past_the_lock_wait_is_not_run(state, tmp_path, monkeypatch):
    """#8728 review: `swift_tests` with the local runner and the build lock held returns NOT RUN (lock_busy), never an IndexError."""
    import fcntl
    lock = tmp_path / "build.lock"
    lock.write_text("4242 the holder")
    cfg = check_tool.Config(build_lock=str(lock), build_lock_wait_s=0.3, build_tree=str(tmp_path / "tree"), build_remotes=("local",), swift_tests=("true", "test"), local_fallback=True, local_min_free_gb=0.0)
    monkeypatch.setattr(check_tool, "swift_canary_unfit", lambda: {})
    with open(lock, "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        row = check_tool.swift_tests(tmp_path, cfg, (), 5)
        assert row["not_run"] is True and row["lock_busy"] is True and "NOT RUN" in row["stdout_tail"]


def test_a_runner_build_past_the_default_lock_wait_is_not_run_and_one_with_its_own_limit_still_raises(state, tmp_path, monkeypatch):
    """#8728 review: `_remote_build` with no limit of its own is NOT RUN (lock_busy) at `build_lock_wait_s`; a caller that passes `lock_wait_s` still gets the TimeoutError."""
    import fcntl
    import subprocess
    lock = tmp_path / "build.lock"
    lock.write_text("4242 the holder")
    cfg = check_tool.Config(build_lock=str(lock), build_lock_wait_s=0.3, build_remote="m:~/g", build_tree="")
    monkeypatch.setattr(check_tool.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=b"/home/g\n", stderr=b""))
    with open(lock, "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        row = check_tool._remote_build(tmp_path, cfg, ("true",), "test", reuse=False)
        assert row["not_run"] is True and row["lock_busy"] is True and "held for" in row["stdout_tail"]
        with pytest.raises(TimeoutError):
            check_tool._remote_build(tmp_path, cfg, ("true",), "test", reuse=False, lock_wait_s=0.3)


def test_a_rung_whose_runner_build_waits_out_the_lock_is_not_run_not_an_index_error(state, tmp_path, monkeypatch):
    """#8728 review: `_remote_build`'s lock_busy row (no results) is a NOT RUN for perf, ui and security, never an IndexError or a green."""
    import subprocess
    busy = {"ok": False, "skipped": False, "not_run": True, "lock_busy": True, "stdout_tail": "NOT RUN: held", "stderr_tail": "", "results": []}
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: busy)
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=b"", stderr=b""))
    cfg = check_tool.Config(build_remote="m:~/g", build=("true", "build"), perf={"swift_test": "S/t"}, ui_tests=("S/t",))
    assert check_tool._perf_swift(tmp_path, cfg)["not_run"] is True
    row = check_tool.ui(tmp_path, [check_tool.UI_VIEW_PATH + "/SegmentX.swift"], cfg)
    assert row.get("not_run") is True and "NOT RUN" in row["stdout_tail"]
    assert "_runner_refused" in check_tool._security_on(tmp_path, "a", "b", cfg, [], {}, False)
    monkeypatch.setattr(check_tool, "swift_packages", lambda tree: ["fichero/fichero-core"])
    monkeypatch.setattr(check_tool, "routed", lambda c, *a, **k: c)
    row = check_tool.swift_core(tmp_path, ["fichero/fichero-core/Sources/A.swift"], cfg)
    assert row.get("not_run") is True and "NOT RUN" in row["stdout_tail"]


def test_a_daily_build_whose_runner_build_waits_out_the_lock_could_not_run_there(state, tmp_path, monkeypatch, capsys):
    """#8728 review: `daily-builds` reads the decorator's real lock_busy row as "could not run there" (None), never an IndexError or a red."""
    from fichero_builder import daily_lock, daily_window
    from fichero_builder.__main__ import main

    def held(*a, **k):
        raise daily_lock.LockWaitExpired("the build lock stayed held for 1 s")
    monkeypatch.setattr(check_tool, "_remote_build", daily_lock.not_run_on_wait_expired(held))
    monkeypatch.setattr(daily_lock, "hosted", lambda *a: None)
    monkeypatch.setattr(daily_window, "deferred", lambda *a: False)
    monkeypatch.setattr(check_tool, "runner_rows", lambda: {})
    cfg = check_tool.Config(build_remote="m:~/g", daily_builds={"sim": ("true",)})
    assert check_tool.daily_builds(tmp_path, cfg) == [("sim", None)]
    monkeypatch.setattr(check_tool, "load", lambda root: cfg)
    assert main(["daily-builds", "--root", str(tmp_path)]) == 2 and "sim: COULD NOT RUN" in capsys.readouterr().out
