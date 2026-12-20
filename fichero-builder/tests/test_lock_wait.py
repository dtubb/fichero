"""swift-incremental (#8256): the compile rung has its own remote tree, the heavy lock's wait is reported apart from the build's seconds,
and the shipped Xcode commands turn on the compilation cache."""
import subprocess
import sys
import tomllib
from pathlib import Path

from fichero_builder import check_tool, journal, lock_wait

BUILD = ("xcode" + "build", "-project", "p.xcodeproj", "-scheme", "S", "-derivedDataPath", "x", "build")


def _fake(monkeypatch, tmp_path, stderr=""):
    calls = []
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setattr(check_tool, "_stable_build_tree", lambda root, cfg: str(root))
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, *a, **k: type("P", (), {"returncode": 0, "stdout": b"/g" if "pwd" in script else b"", "stderr": b""})())

    def run(name, argv, *a, **k):
        calls.append(argv)
        return {"ok": True, "exit_code": 0, "timed_out": False, "seconds": 100.0, "stdout_tail": "", "stderr_tail": stderr, "errors": ""}
    monkeypatch.setattr(check_tool, "run_command", run)
    return calls


def _build(tmp_path, name):
    return check_tool._remote_build(tmp_path, check_tool.Config(build=BUILD, build_remote="m4:/g"), name=name, reuse=False)["results"][0]


def test_the_compile_rung_syncs_to_its_own_remote_tree(tmp_path, monkeypatch):
    calls = _fake(monkeypatch, tmp_path)
    _build(tmp_path, "compile")
    _build(tmp_path, "build")
    synced = [a[-1] for a in calls if a[0] == "rsync"]
    assert synced == ["m4:/g/build-tree-compile/", "m4:/g/build-tree/"]


def test_the_lock_wait_is_taken_out_of_the_seconds_and_journaled(tmp_path, monkeypatch):
    _fake(monkeypatch, tmp_path, stderr="heavy-lock-waited 30.0\nheavy-lock-waited 12.5\n")
    r = _build(tmp_path, "build")
    assert r["lock_wait_s"] == 42.5 and r["seconds"] == 57.5
    assert [x["waited_s"] for x in journal.read() if x.get("state") == "heavy-lock-got"] == [42.5]


def test_no_wait_leaves_the_seconds_and_writes_no_row(tmp_path, monkeypatch):
    _fake(monkeypatch, tmp_path, stderr="heavy-lock-waited 0.0\n")
    r = _build(tmp_path, "build")
    assert "lock_wait_s" not in r and r["seconds"] == 100.0
    assert not [x for x in journal.read() if x.get("state") == "heavy-lock-got"]


def test_the_lock_wrapper_prints_its_wait_after_the_command_and_keeps_the_exit_code(tmp_path):
    cmd = check_tool._remote_heavy(sys.executable, str(tmp_path / "l.lock"), "echo ran; exit 3", limit_s=60)
    p = subprocess.run(["/bin/sh", "-c", cmd], capture_output=True, text=True)
    assert p.returncode == 3 and p.stdout == "ran\n"
    assert lock_wait.WAITED.fullmatch(p.stderr.strip())


def test_a_remote_xcode_run_keeps_its_swiftpm_checkouts_outside_derived_data(tmp_path, monkeypatch):
    calls = _fake(monkeypatch, tmp_path)
    _build(tmp_path, "build")
    assert "-clonedSourcePackagesDirPath /g/SourcePackages" in calls[-1][-1]


def test_the_shipped_xcode_commands_turn_the_compilation_cache_on():
    cfg = tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text())["check"]
    assert "COMPILATION_CACHE_ENABLE_CACHING=YES" in cfg["build"] and "COMPILATION_CACHE_ENABLE_CACHING=YES" in cfg["swift_tests"]
