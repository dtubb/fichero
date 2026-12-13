"""The build rung's remote path (#6589): the runner's real directory (`pwd -P`), every use of it quoted for the remote shell, the
rsync told to protect its arguments, and one alert when the remote build env-reds three times in a row."""
import fcntl
import shlex
import threading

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
