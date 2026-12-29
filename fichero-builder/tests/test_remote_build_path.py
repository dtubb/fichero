"""The build rung's remote path (#6589): the runner's real directory (`pwd -P`), every use of it quoted for the remote shell, the
rsync told to protect its arguments, and one alert when the remote build env-reds three times in a row."""
import fcntl
import shlex
import threading
import time

import pytest

from fichero_builder import check_tool, journal

LOGICAL = "/Users/Shared/gate-link"
REAL = "/Volumes/Ext Disk/fichero gate"  # the symlink's target: a space in a volume name and in a folder name
BUILD = ("xcodebuild", "-scheme", "S", "-derivedDataPath", "x", "build")


@pytest.fixture(autouse=True)
def _lane_key(monkeypatch):
    """A train's key skips `build_ios`; another test file may have left one in this thread, so each test here starts as a lane."""
    monkeypatch.setattr(check_tool, "_KEY", check_tool._PerThread("lane x"))


def _cfg():
    return check_tool.Config(build=BUILD, build_remote=f"imac:{LOGICAL}")


class Fake:
    """A fake ssh and run_command that record what they were asked; `red` is the stderr of a build that exits 1 (None = green)."""

    def __init__(self, monkeypatch, tmp_path, red=None):
        self.ssh_scripts, self.argvs, self.red = [], [], red
        monkeypatch.setattr(journal, "STATE", tmp_path / "state")
        monkeypatch.setattr(check_tool, "_stable_build_tree", lambda root, cfg: str(root))
        monkeypatch.setattr(check_tool, "_ssh", self.ssh)
        monkeypatch.setattr(check_tool, "run_command", self.run)

    def ssh(self, host, script, *a, **k):
        self.ssh_scripts.append(script)
        return type("P", (), {"returncode": 0, "stdout": REAL.encode() if "pwd" in script else b"", "stderr": b""})()

    def run(self, name, argv, *a, **k):
        self.argvs.append((name, list(argv)))
        if name == "build-sync":
            return {"ok": True}
        return {"ok": self.red is None, "exit_code": 0 if self.red is None else 1, "timed_out": False, "seconds": 1,
                "stdout_tail": "", "stderr_tail": self.red or "", "errors": ""}


def test_the_real_path_with_a_space_survives_into_every_remote_command(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path)
    assert check_tool._remote_build(tmp_path, _cfg(), reuse=False)["ok"]
    assert "pwd -P" in fake.ssh_scripts[0]  # the probe asks for the physical path, so the tool sees one path, not two
    sync = dict(fake.argvs)["build-sync"]
    assert "--protect-args" not in sync and "-s" not in sync  # Apple's stock rsync (2.6.9) rejects the flag
    assert sync[-1] == f"imac:{shlex.quote(REAL + '/build-tree')}/"  # the remote shell re-splits the path, so it is quoted
    outer = shlex.split(dict(fake.argvs)["build"][-1])  # python -c <lock code> <lock file> <script>
    assert outer[0] == f"{REAL}/venv/bin/python" and outer[3] == f"{REAL}/heavy.lock"
    inner = shlex.split(outer[4])  # rm -rf <bundle> && mkdir -p <results> && cd <tree> && the build
    for part in (f"{REAL}/results/build.xcresult", f"{REAL}/results", f"{REAL}/build-tree", f"{REAL}/derived"):
        assert part in inner, part


def test_the_build_rung_compiles_ios_after_the_mac_and_not_after_a_red_mac(tmp_path, monkeypatch):
    """#7183: build_ios runs in the same rung, after the Mac build, on its own derived data; a red Mac build stops before it."""
    ios = ("xcodebuild", "-scheme", "I", "-derivedDataPath", "y", "build")
    cfg = check_tool.Config(build=BUILD, build_ios=ios, build_paths=("fichero/",), build_remote=f"imac:{LOGICAL}")
    fake = Fake(monkeypatch, tmp_path)
    out = check_tool.build(tmp_path, ["fichero/a.swift"], cfg)
    assert out["ok"] and len(out["results"]) == 2
    assert [n for n, _ in fake.argvs if n.startswith("build")] == ["build-sync", "build", "build-sync", "build-ios"]
    assert f"{REAL}/derived-build-ios" in shlex.split(shlex.split(dict(fake.argvs)["build-ios"][-1])[4])
    red = Fake(monkeypatch, tmp_path, red="error: x.swift:1:1: boom")
    check_tool.build(tmp_path, ["fichero/a.swift"], cfg)
    assert not [n for n, _ in red.argvs if n == "build-ios"]


def _par_cfg(**kw):
    ios = ("xcodebuild", "-scheme", "I", "-derivedDataPath", "y", "build")
    return check_tool.Config(build=BUILD, build_ios=ios, build_paths=("fichero/",), build_remote=f"imac:{LOGICAL}", **{"build_lock": "", "parallel_builds": True, **kw})


def test_side_by_side_builds_hold_the_build_lock_across_both_and_each_has_its_own_tree(tmp_path, monkeypatch):
    """Review of #7196: no other ladder may rewrite a tree while either build runs, and the two builds never share one."""
    fake = Fake(monkeypatch, tmp_path)
    monkeypatch.setattr(check_tool, "probe_runner", lambda remote: {"reachable": True, "swap_used_gb": 0.0})
    prepared, held = [], []
    monkeypatch.setattr(check_tool, "_stable_build_tree", lambda root, cfg: prepared.append(cfg.build_tree) or str(root))
    lock = tmp_path / "build.lock"
    inner = fake.run

    def run(name, argv, *a, **k):
        if name in ("build", "build-ios"):
            with open(lock, "a") as f:
                try:
                    fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    held.append(False)
                except OSError:
                    held.append(True)
        return inner(name, argv, *a, **k)

    monkeypatch.setattr(check_tool, "run_command", run)
    assert check_tool.build(tmp_path, ["fichero/a.swift"], _par_cfg(build_lock=str(lock), build_tree=str(tmp_path / "bt")))["ok"]
    assert held == [True, True]  # the one lock is held while each compile runs
    assert sorted(prepared[:2]) == [str(tmp_path / "bt"), str(tmp_path / "bt") + "-ios"]  # both trees made before the builds split
    syncs = sorted(a[-1] for n, a in fake.argvs if n == "build-sync")
    assert syncs == [f"imac:{shlex.quote(REAL + '/build-tree')}/", f"imac:{shlex.quote(REAL + '/build-tree-ios')}/"]


def test_the_mac_and_ios_builds_run_side_by_side_and_a_red_mac_still_returns_the_ios_result(tmp_path, monkeypatch):
    """local.speed.mac-and-ios-builds-side-by-side: the Mac build only finishes once the iOS build has started (serial would time out)."""
    fake = Fake(monkeypatch, tmp_path)
    ios_started, overlap = threading.Event(), []
    inner = fake.run

    def run(name, argv, *a, **k):
        if name == "build-ios":
            ios_started.set()
        if name == "build":
            overlap.append(ios_started.wait(5))
            return {**inner(name, argv, *a, **k), "ok": False, "exit_code": 1, "stderr_tail": "error: x.swift:1:1: boom", "errors": "x.swift:1:1: error: boom"}
        return inner(name, argv, *a, **k)

    monkeypatch.setattr(check_tool, "run_command", run)
    monkeypatch.setattr(check_tool, "probe_runner", lambda remote: {"reachable": True, "swap_used_gb": 0.0})
    out = check_tool.build(tmp_path, ["fichero/a.swift"], _par_cfg())
    assert overlap == [True]  # the iOS build was running while the Mac build ran
    assert not out["ok"] and len(out["results"]) == 2  # both results, the red Mac one first
    assert out["results"][0]["ok"] is False and out["results"][1]["ok"] is True
    locks = {n: shlex.split(a[-1])[3] for n, a in fake.argvs if n in ("build", "build-ios")}
    assert locks == {"build": f"{REAL}/heavy.lock", "build-ios": f"{REAL}/heavy-ios.lock"}
    hosts = {n: shlex.split(a[-1])[7] for n, a in fake.argvs if n in ("build", "build-ios")}
    assert hosts == {"build": "/Volumes/Ext Disk/xcode-host.lock", "build-ios": ""}  # #8592: the side-by-side iOS compile is not held by the host lock


def test_a_build_on_one_host_also_takes_the_host_wide_xcode_lock_beside_the_gate_dirs(tmp_path, monkeypatch):
    """#8592 fix 4: two gate dirs on one host each hold their own heavy.lock; the build also takes `xcode-host.lock` beside them."""
    fake = Fake(monkeypatch, tmp_path)
    assert check_tool._remote_build(tmp_path, _cfg(), reuse=False)["ok"]
    outer = shlex.split(dict(fake.argvs)["build"][-1])
    assert outer[3] == f"{REAL}/heavy.lock" and outer[7] == "/Volumes/Ext Disk/xcode-host.lock"  # after the wait and limit args


def test_swap_over_the_limit_or_the_knob_off_runs_the_builds_in_order(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path)
    monkeypatch.setattr(check_tool, "probe_runner", lambda remote: {"reachable": True, "swap_used_gb": 5.0})
    assert check_tool.build(tmp_path, ["fichero/a.swift"], _par_cfg())["ok"]
    assert [n for n, _ in fake.argvs if n.startswith("build")] == ["build-sync", "build", "build-sync", "build-ios"]  # in order
    assert {shlex.split(a[-1])[3] for n, a in fake.argvs if n in ("build", "build-ios")} == {f"{REAL}/heavy.lock"}  # one lock file
    assert any(r.get("state") == "build-in-order" for r in journal.read())
    fake.argvs.clear()

    def no_probe(remote):
        raise AssertionError("no probe with the knob off")

    monkeypatch.setattr(check_tool, "probe_runner", no_probe)
    assert check_tool.build(tmp_path, ["fichero/a.swift"], _par_cfg(parallel_builds=False))["ok"]
    assert [n for n, _ in fake.argvs if n.startswith("build")] == ["build-sync", "build", "build-sync", "build-ios"]


def test_the_probe_quotes_the_configured_base_with_a_space(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path)
    cfg = check_tool.Config(build=BUILD, build_remote="imac:/Volumes/My Disk/gate")
    check_tool._remote_build(tmp_path, cfg, reuse=False)
    assert shlex.split(fake.ssh_scripts[0])[:3] == ["mkdir", "-p", "/Volumes/My Disk/gate"]


def test_three_env_reds_in_a_row_raise_one_alert_naming_the_runner_and_the_last_error(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path)
    for n in (1, 2, 3, 4):
        fake.red = f"module '_Builtin_float' is defined in both ({n})"
        assert check_tool._remote_build_locked(tmp_path, _cfg(), "imac", REAL, (), "build", False)["remote_env_red"]
        alerts = [x for x in journal.read() if x.get("event") == "alert"]
        assert len(alerts) == (1 if n >= 3 else 0), n
    assert "imac" in alerts[0]["what"] and "defined in both (3)" in alerts[0]["what"]


def test_env_reds_of_earlier_ladders_count_because_the_count_is_read_from_the_journal(tmp_path, monkeypatch):
    """Each ladder is its own process: two env-reds journalled by earlier processes plus this one make three."""
    fake = Fake(monkeypatch, tmp_path, red="module defined in both")
    for _ in range(2):
        journal.append("check", state="build-remote-env-red", rung="build", runner="imac", detail="earlier process")
    check_tool._remote_build_locked(tmp_path, _cfg(), "imac", REAL, (), "build", False)
    alerts = [x for x in journal.read() if x.get("event") == "alert"]
    assert len(alerts) == 1 and "imac" in alerts[0]["what"] and "module defined in both" in alerts[0]["what"]
    assert fake.argvs  # nothing in this process held the count


def test_a_build_that_ran_over_there_resets_the_count_and_another_runner_does_not_count(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, red="boom")
    journal.append("check", state="build-remote-env-red", rung="build", runner="air", detail="another runner")
    journal.append("check", state="build-remote-env-red", rung="build", runner="imac", detail="old")
    journal.append("check", state="build-remote", rung="build", runner="imac", ok=True, seconds=1)  # it ran: the old red is forgotten
    for _ in range(2):
        check_tool._remote_build_locked(tmp_path, _cfg(), "imac", REAL, (), "build", False)
    assert [x for x in journal.read() if x.get("event") == "alert"] == []
    fake.red = None
    check_tool._remote_build_locked(tmp_path, _cfg(), "imac", REAL, (), "build", False)
    fake.red = "boom"
    check_tool._remote_build_locked(tmp_path, _cfg(), "imac", REAL, (), "build", False)
    assert [x for x in journal.read() if x.get("event") == "alert"] == []


def test_a_streak_already_longer_than_three_on_disk_alerts_once_and_not_again_in_the_same_streak(tmp_path, monkeypatch):
    Fake(monkeypatch, tmp_path, red="module defined in both")
    for _ in range(5):
        journal.append("check", state="build-remote-env-red", rung="build", runner="imac", detail="before this change")
    check_tool._remote_build_locked(tmp_path, _cfg(), "imac", REAL, (), "build", False)  # the 6th red
    assert len([x for x in journal.read() if x.get("event") == "alert"]) == 1
    check_tool._remote_build_locked(tmp_path, _cfg(), "imac", REAL, (), "build", False)  # the 7th: still one alert for the streak
    assert len([x for x in journal.read() if x.get("event") == "alert"]) == 1


DEFINED_IN_BOTH = ("error: Clang dependency scanning failure: module 'Darwin' is defined in both "
                   "'/Volumes/Fichero Development/fichero-gate/derived-tests/ModuleCache.noindex/X/Darwin.pcm' and "
                   "'/Users/dtubb/fichero-gate/derived-tests/ModuleCache.noindex/Y/Darwin.pcm'")


def test_a_module_defined_in_both_gate_paths_is_a_stale_cache_and_the_verb_names_it():
    """2026-11-28 09:34 and 09:58: the daily ios-sim and tests builds said "COULD NOT RUN" with a module cache that held PCMs from
    the symlinked ~/fichero-gate beside the real /Volumes path. It is a stale cache (cleared, built once more), and the verb says
    the remote's error, not that the remote is down."""
    assert check_tool.STALE_CACHE.search(DEFINED_IN_BOTH)
    why = check_tool.env_red_why({"stdout_tail": "** BUILD FAILED **\n" + DEFINED_IN_BOTH, "stderr_tail": ""})
    assert why.startswith("error: Clang dependency scanning failure: module 'Darwin' is defined in both"), why
    assert check_tool.env_red_why({"stderr_tail": "ssh: connect timed out\nbye"}) == "bye"


def test_a_jailed_rung_past_its_deadline_is_stopped_by_the_jail_user_when_the_managers_killpg_is_refused(monkeypatch):
    """2026-11-28 11:13: train-20261128-102821 ended "PermissionError: [Errno 1] Operation not permitted", with no path. A jailed
    rung runs under root's sudo, which leads its process group, so the manager's killpg at the deadline was refused. Now the jailed
    user kills the group's processes it owns. With no jail (2026-12-13, train-20261213-091544: macOS refuses killpg on a group of
    zombies) the manager's own child is killed directly, never raised."""
    import subprocess
    import types
    killed = []
    jail = types.SimpleNamespace(sudo="sudo", user="fichero-worker", is_self=lambda: False)
    monkeypatch.setattr(check_tool.os, "killpg", lambda pid, sig: (_ for _ in ()).throw(PermissionError(1, "Operation not permitted")))
    monkeypatch.setattr(check_tool.subprocess, "run", lambda argv, **k: killed.append(argv) or subprocess.CompletedProcess(argv, 0, "", ""))
    p = types.SimpleNamespace(pid=4321)
    check_tool._kill_group(p, jail)
    assert killed == [["sudo", "-n", "-u", "fichero-worker", "/bin/kill", "-KILL", "--", "-4321"]]
    own = types.SimpleNamespace(pid=4322, poll=lambda: None, kill=lambda: killed.append("kill"))
    check_tool._kill_group(own, None)
    assert killed[-1] == "kill", "no jail: our own child, killed directly"


def test_run_command_stops_a_group_past_its_deadline(tmp_path):
    import sys
    r = check_tool.run_command("sleepy", [sys.executable, "-c", "import time; time.sleep(30)"], tmp_path, 0.5, as_jail=False)
    assert r["timed_out"] and not r["ok"] and r["seconds"] < 20


def test_a_daily_build_runs_at_four_jobs_under_background_policy_and_a_lane_build_does_not(tmp_path, monkeypatch):
    """#8592 daily-yields-capped: the remote command of a daily build is `taskpolicy -b` with `-jobs 4`; a lane's build keeps its own command."""
    argv = ("xcodebuild", "-scheme", "S", "-jobs", "10", "build-for-testing")
    cfg = check_tool.Config(build=BUILD, build_remote=f"imac:{LOGICAL}", daily_builds={"tests": argv})
    fake = Fake(monkeypatch, tmp_path)
    assert check_tool._remote_build(tmp_path, cfg, argv, "tests", reuse=False)["ok"]
    inner = shlex.split(shlex.split(dict(fake.argvs)["tests"][-1])[4])
    i = inner.index("taskpolicy")
    assert inner[i:i + 2] == ["taskpolicy", "-b"] and inner[i + 2] == "xcodebuild"
    assert inner[inner.index("-jobs") + 1] == "4" and "10" not in inner
    assert inner[inner.index("-derivedDataPath") + 1] == f"{REAL}/derived-tests" or inner[inner.index("-derivedDataPath") + 1].startswith(REAL), "the #8039 derived dir is still set"
    assert "-resultBundlePath" in inner and f"{REAL}/results/tests.xcresult" in inner, "the result bundle is still asked for (the warnings check reads it)"
    fake.argvs.clear()
    assert check_tool._remote_build(tmp_path, cfg, argv, "build", reuse=False)["ok"]
    lane = shlex.split(shlex.split(dict(fake.argvs)["build"][-1])[4])
    assert "taskpolicy" not in lane and lane[lane.index("-jobs") + 1] == "10"


def test_a_train_builds_the_mac_only_and_the_daily_builds_carry_the_ios_compile(tmp_path, monkeypatch):
    """#7183, moved off the train: `build_ios` runs in a lane's build rung, never in a train's; the daily builds run it as `ios`."""
    ios = ("xcodebuild", "-scheme", "I", "-derivedDataPath", "y", "build")
    cfg = check_tool.Config(build=BUILD, build_ios=ios, build_paths=("fichero/",), build_remote=f"imac:{LOGICAL}")
    fake = Fake(monkeypatch, tmp_path)
    monkeypatch.setattr(check_tool, "_KEY", check_tool._PerThread("train abc"))
    assert check_tool.build(tmp_path, ["fichero/a.swift"], cfg)["ok"]
    assert "build-ios" not in [n for n, _ in fake.argvs]
    monkeypatch.setattr(check_tool, "_KEY", check_tool._PerThread("lane x"))
    seen = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, c, argv, name: seen.append((name, argv)) or {"ok": True})
    out = check_tool.daily_builds(tmp_path, cfg)
    assert [n for n, _ in out] == ["ios"] and seen == [("ios", ios)]


def _two(tmp_path, **kw):
    return check_tool.Config(build=BUILD, build_remote="imac:~/gate", build_remotes=("imac:~/gate", "imac:~/gate2"), build_lock=str(tmp_path / "build.lock"),
                             build_tree=str(tmp_path / "build-tree"), build_lock_per_runner=True, **kw)


def test_with_a_lock_per_build_runner_two_entries_build_at_once_and_one_entry_still_builds_one_at_a_time(tmp_path, monkeypatch):
    """local.speed.swift-runs-side-by-side (#7762): `[check].build_lock_per_runner` gives each build runner entry (and its Mac and iOS
    tree) its own build lock and its own stable tree, so a check's build runs on the second gate dir while a train holds the first;
    off, the one lock and the one tree stand as before."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {})
    cfg = _two(tmp_path)
    a, b = cfg, check_tool.replace(cfg, build_remote="imac:~/gate2")
    assert check_tool._build_tree_path(a) == f"{tmp_path}/build-tree-imac-gate" and check_tool._build_tree_path(b) == f"{tmp_path}/build-tree-imac-gate2"
    ios = check_tool.replace(a, build_tree=a.build_tree + "-ios")
    paths = {check_tool._build_lock_path(c).name for c in (a, b, ios)}
    assert paths == {"build.lock.build-tree-imac-gate", "build.lock.build-tree-imac-gate2", "build.lock.build-tree-ios-imac-gate"}
    off = check_tool.replace(a, build_lock_per_runner=False)
    assert check_tool._build_lock_path(off).name == "build.lock" and check_tool._build_tree_path(off) == a.build_tree
    assert check_tool._build_lock_path(check_tool.replace(a, build_remote="local")).name == "build.lock", "a build here keeps the plain lock and tree"
    assert check_tool._build_busy(cfg) == set() and check_tool.build_lock_free(cfg)
    with check_tool.build_lock(a):
        assert check_tool._build_busy(cfg) == {"imac:~/gate"}
        assert check_tool._build_hosts(cfg) == ("imac:~/gate2", "imac:~/gate"), "the entry with no build on it leads"
        assert check_tool.build_lock_free(cfg), "a second build runner entry is free"
        with check_tool.build_lock(b, wait_s=0.2):  # the second entry builds beside the first
            assert check_tool._build_busy(cfg) == {"imac:~/gate", "imac:~/gate2"} and not check_tool.build_lock_free(cfg)
        with pytest.raises(TimeoutError):
            with check_tool.build_lock(a, wait_s=0.2):  # the same entry: one build at a time
                pass
        with check_tool.build_lock(ios, wait_s=0.2):  # the iOS tree of the same entry has its own lock, as its own tree
            pass
    assert check_tool._build_hosts(cfg) == ("imac:~/gate", "imac:~/gate2")
    assert check_tool._build_busy(off) == set() and check_tool._build_hosts(off) == ("imac:~/gate", "imac:~/gate2")


def test_with_a_lock_per_build_runner_a_test_run_also_holds_the_accounts_test_host_lock_and_a_compile_does_not(tmp_path, monkeypatch):
    """#7762: the Swift tests are hosted by the app (one bundle id, one app-support folder, one GUI session per account), so two gate
    dirs of one account compile side by side and run their tests one at a time, under `test-host.lock` beside the gate dirs."""
    fake = Fake(monkeypatch, tmp_path)
    cfg = check_tool.replace(_two(tmp_path), build_remote=f"imac:{LOGICAL}", build_tree="")
    test = ("xcodebuild", "-scheme", "S", "-derivedDataPath", "derived", "test-without-building")
    assert check_tool._remote_build(tmp_path, cfg, test, "test", reuse=False)["ok"]
    outer = shlex.split(dict(fake.argvs)["test"][-1])
    assert outer[3] == f"{REAL}/heavy.lock", "the gate dir's own lock first"
    inner = shlex.split(outer[4])
    assert inner[0] == f"{REAL}/venv/bin/python" and inner[3] == "/Volumes/Ext Disk/test-host.lock", "then the account's test-host lock, beside its gate dirs"
    assert "test-without-building" in shlex.split(inner[4])
    fake.argvs.clear()
    assert check_tool._remote_build(tmp_path, cfg, (*test[:-1], "build-for-testing"), "test", reuse=False)["ok"]
    assert "test-host.lock" not in dict(fake.argvs)["test"][-1], "a compile takes only its gate dir's lock"
    fake.argvs.clear()
    assert check_tool._remote_build(tmp_path, check_tool.replace(cfg, build_lock_per_runner=False), test, "test", reuse=False)["ok"]
    assert "test-host.lock" not in dict(fake.argvs)["test"][-1], "off: as before"


def test_a_stale_runner_reaps_its_test_host_first_inside_the_locks_and_only_once(tmp_path, monkeypatch):
    """#8028: the reap is part of the locked test script (after the locks are taken, so no other gate dir's live run is there)."""
    fake = Fake(monkeypatch, tmp_path)
    cfg = check_tool.replace(_two(tmp_path), build_remote=f"imac:{LOGICAL}", build_tree="")
    test = ("xcb", "-scheme", "S", "-derivedDataPath", "derived", "test-without-building")
    check_tool.STALE_TEST_HOSTS.clear()
    check_tool.mark_test_host_stale(f"imac:{LOGICAL}", "a canary ran no case")
    assert check_tool._remote_build(tmp_path, cfg, test, "test", reuse=False)["ok"]
    outer = shlex.split(dict(fake.argvs)["test"][-1])
    innermost = shlex.split(outer[4])[4]
    assert innermost.startswith(check_tool.REAP_TEST_HOST), "the reap is the start of the script run under both locks"
    assert not check_tool.STALE_TEST_HOSTS
    assert all(check_tool.REAP_TEST_HOST not in x for x in fake.ssh_scripts), "never its own ssh"
    fake.argvs.clear()
    assert check_tool._remote_build(tmp_path, cfg, test, "test", reuse=False)["ok"]
    assert check_tool.REAP_TEST_HOST not in dict(fake.argvs)["test"][-1], "once"


@pytest.mark.parametrize("argv", [("xcodebuild", "-scheme", "S", "build"), ("xcodebuild", "-xctestrun", "x.xctestrun", "test-without-building"),
                                  ("xcodebuild", "-scheme", "S", "-derivedDataPath", "elsewhere", "build")])
def test_every_xcodebuild_run_uses_the_gates_one_derived_dir_so_no_new_derived_data_folder_appears(tmp_path, monkeypatch, argv):
    """#8039: an Xcode build without `-derivedDataPath` makes ~/Library/Developer/Xcode/DerivedData/<name>-<hash of the run-* dir>, one per run."""
    fake = Fake(monkeypatch, tmp_path)
    assert check_tool._remote_build(tmp_path, _cfg(), argv, "test", reuse=False)["ok"]
    inner = shlex.split(shlex.split(dict(fake.argvs)["test"][-1])[4])
    assert inner.count("-derivedDataPath") == 1 and inner[inner.index("-derivedDataPath") + 1] == f"{REAL}/derived"
    assert "elsewhere" not in inner


def test_with_a_lock_per_build_runner_the_mac_and_ios_builds_each_hold_their_own_trees_lock(tmp_path, monkeypatch):
    """#7762: side by side with `build_lock_per_runner`, no lock spans both builds; each compile runs under the lock of its own runner
    entry and tree, and the plain build lock stays free for nobody to wait on."""
    fake = Fake(monkeypatch, tmp_path)
    monkeypatch.setattr(check_tool, "probe_runner", lambda remote: {"reachable": True, "swap_used_gb": 0.0})
    monkeypatch.setattr(check_tool, "_runner_rows", lambda: {})
    cfg = _par_cfg(build_lock=str(tmp_path / "build.lock"), build_tree=str(tmp_path / "bt"), build_lock_per_runner=True)
    held, inner = {}, fake.run

    def run(name, argv, *a, **k):
        if name in ("build", "build-ios"):
            for c in (cfg, check_tool.replace(cfg, build_tree=cfg.build_tree + "-ios")):
                lp = check_tool._build_lock_path(c)
                with open(lp, "a") as f:
                    try:
                        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except OSError:
                        held.setdefault(name, set()).add(lp.name)
        return inner(name, argv, *a, **k)

    monkeypatch.setattr(check_tool, "run_command", run)
    out = check_tool.build(tmp_path, ["fichero/a.swift"], cfg)
    assert out["ok"] and len(out["results"]) == 2
    slug = check_tool._build_tree_path(cfg).rsplit("/", 1)[1]
    assert f"build.lock.{slug}" in held["build"] and f"build.lock.{slug.replace('bt-', 'bt-ios-')}" in held["build-ios"]
    assert not (tmp_path / "build.lock").exists(), "the one machine-wide lock is not taken"
    assert check_tool._build_busy(cfg) == set(), "both locks are free again"


def test_a_build_the_router_sends_to_a_second_gate_dir_of_a_build_runner_host_never_waits_for_a_build_on_the_first(tmp_path, monkeypatch):
    """#7762: `build_remotes` names one gate dir (the iMac's), the router picks among every `[check].remote` gate dir; a pick on that
    build runner's host (not a host build_remotes dropped) is kept, so a train's build lands on gate 2 under gate 2's own lock while a
    lane check's Swift-core holds gate 1's; two builds on gate 1 still serialise."""
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    now = time.time()
    for g, load in (("imac:~/gate", 0.1), ("imac:~/gate2", 5.0)):  # gate 1 looks idler, so only its busy lock sends the pick to gate 2
        journal.append("runner", runner=g, reachable=True, cores=8, load=load, free_ram_gb=10.0, free_gb=50.0, swap_mb=0.0, at=now)
    monkeypatch.setattr(check_tool, "runner_rows", lambda: {r["runner"]: r for r in journal.read() if r["event"] == "runner"})
    cfg = check_tool.replace(_two(tmp_path), build_remotes=("imac:~/gate",), remote="imac:~/gate", remotes=("imac:~/gate", "imac:~/gate2"))
    gate1 = check_tool.replace(cfg, build_remote="imac:~/gate")
    with check_tool.build_lock(gate1):  # the lane check's Swift-core on gate 1
        train = check_tool.routed(cfg, cfg.build, "build")
        assert train.build_remote == "imac:~/gate2"
        with check_tool.build_lock(train, wait_s=0.2):  # starts at once
            pass
        with pytest.raises(TimeoutError):
            with check_tool.build_lock(gate1, wait_s=0.2):  # a second build on gate 1 waits
                pass


def test_a_build_on_a_declared_build_slot_takes_no_host_wide_xcode_lock(tmp_path, monkeypatch):
    """#8592: a machine of build_slots > 1 keeps its own limit (dev-workflows.pool.one-heavy-per-machine): the slot's lock, no xcode-host.lock."""
    fake = Fake(monkeypatch, tmp_path)
    check_tool.BUILD_SLOT[0] = 1
    try:
        assert check_tool._remote_build(tmp_path, _cfg(), reuse=False)["ok"]
    finally:
        check_tool.BUILD_SLOT[0] = None
    outer = shlex.split(dict(fake.argvs)["build"][-1])
    assert outer[3] == f"{REAL}/build-slot-1.lock" and outer[7] == ""
