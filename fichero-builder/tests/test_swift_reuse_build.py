"""tool.check.swift-tests-reuse-the-build (manager 2026-12-04): the train's build rung builds the tests once (build-for-testing) and keeps the
.xctestrun; the Swift rung runs test-without-building from it on the same runner when the candidate sha matches, else builds as before."""
from __future__ import annotations

import subprocess
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal

GREEN = {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": "Executed 3 tests, with 0 failures", "stderr_tail": ""}]}
SWIFT = ("xcodebuild", "-project", "p", "-scheme", "Fichero (Dev Local)", "-destination", "platform=macOS", "-testPlan", "fichero")
CFG = check_tool.Config(swift_tests=SWIFT, swift_test_target="FicheroTests", build_remote="m4:~/g", build_remotes=("m4:~/g", "imac:~/g"))
XT = "/g/derived/Build/Products/Fichero_fichero_macosx.xctestrun"


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    r = tmp_path / "r"
    r.mkdir()
    for a in (["init", "-q"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"]):
        subprocess.run(["git", *a], cwd=r, check=True)
    return r, subprocess.run(["git", "rev-parse", "HEAD"], cwd=r, capture_output=True, text=True, check=True).stdout.strip()


def _calls(monkeypatch):
    seen = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda root, cfg, cmd=(), name="build", reuse=True, timeout_s=None: seen.append((cfg.build_remote, cmd)) or GREEN)
    return seen


def test_the_swift_rung_runs_the_xctestrun_of_the_build_rung_when_the_sha_matches(repo, monkeypatch):
    root, sha = repo
    check_tool._built_set("m4:~/g", {"sha": sha, "xctestrun": XT})
    seen = _calls(monkeypatch)
    assert check_tool.swift_tests(root, CFG, ["FicheroTests/A"])["ok"]
    assert seen == [("m4:~/g", ("xcodebuild", "-xctestrun", XT, "-destination", "platform=macOS", "-only-testing:FicheroTests/A", "test-without-building"))]
    assert [x for x in journal.read() if x.get("state") == "swift-tests"][-1]["build_reused"] is True


def test_another_sha_builds_as_before(repo, monkeypatch):
    root, _sha = repo
    check_tool._built_set("m4:~/g", {"sha": "0" * 40, "xctestrun": XT})
    seen = _calls(monkeypatch)
    assert check_tool.swift_tests(root, CFG)["ok"]
    assert [c[-1] for _h, c in seen] == ["build-for-testing", "test-without-building"] and all("-xctestrun" not in c for _h, c in seen)


def test_a_build_on_another_runner_is_not_used_and_the_runner_that_built_leads(repo, monkeypatch):
    root, sha = repo
    check_tool._built_set("imac:~/g", {"sha": sha, "xctestrun": XT})
    seen = _calls(monkeypatch)
    assert check_tool.swift_tests(root, CFG)["ok"]
    assert [h for h, _c in seen] == ["imac:~/g"] and seen[0][1][1] == "-xctestrun", "the imac built it: the tests go there, not to the first listed m4"
    seen.clear()
    assert check_tool.swift_tests(root, replace(CFG, build_remote="m4:~/g", build_remotes=("m4:~/g",)))["ok"]
    assert [c[-1] for _h, c in seen] == ["build-for-testing", "test-without-building"], "the one runner built nothing: today's two commands"


def test_the_trains_mac_build_is_build_for_testing_only_in_a_train(monkeypatch):
    monkeypatch.setattr(check_tool, "_KEY", ["train t1"])
    cmd = check_tool._mac_build_cmd(replace(CFG, build=("xcodebuild", "build")))
    assert cmd[-1] == "build-for-testing" and "-testPlan" in cmd and cmd[cmd.index("-derivedDataPath") + 1] == "derived"
    monkeypatch.setattr(check_tool, "_KEY", ["step 1"])
    assert check_tool._mac_build_cmd(replace(CFG, build=("xcodebuild", "build"))) == ("xcodebuild", "build")


def test_the_remote_build_keeps_the_xctestrun_and_a_later_build_drops_it(repo, monkeypatch):
    root, sha = repo
    monkeypatch.setattr(check_tool, "_stable_build_tree", lambda r, c: str(r))
    monkeypatch.setattr(check_tool, "_ssh", lambda h, s, *a, **k: type("P", (), {"returncode": 0, "stderr": b"", "stdout": XT.encode() if "xctestrun" in s else b"/g" if "pwd" in s else b""})())
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: {"ok": True, "exit_code": 0, "timed_out": False, "seconds": 1, "stdout_tail": "", "stderr_tail": ""})
    cfg = replace(CFG, build_remote="m4:~/g")
    r = check_tool._remote_build(root, cfg, (*SWIFT, "-derivedDataPath", "d", "build-for-testing"), "build", reuse=False)
    assert r["results"][0]["xctestrun"] == XT and check_tool.built_for_testing("m4:~/g", sha) == XT
    check_tool._remote_build(root, cfg, (*SWIFT, "-derivedDataPath", "d", "-only-testing:X", "test-without-building"), "test", reuse=False)
    assert check_tool.built_for_testing("m4:~/g", sha) == XT, "running the built tests leaves the products alone"
    check_tool._remote_build(root, cfg, ("xcodebuild", "-derivedDataPath", "d", "build"), "build", reuse=False)
    assert check_tool.built_for_testing("m4:~/g", sha) == ""


def test_a_trains_local_fallback_build_runs_the_plain_build_command(repo, monkeypatch):
    root, _sha = repo
    monkeypatch.setattr(check_tool, "_KEY", ["train t1"])
    cfg = replace(CFG, build=("xb", "-derivedDataPath", "/abs/derived", "-disableAutomaticPackageResolution", "build"), build_paths=("fichero/",), build_remotes=("m4:~/g",))
    ran = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: None)
    monkeypatch.setattr(check_tool, "_build_locked", lambda root, changed, cfg, cmd, name="build": ran.append(cmd) or {"ok": True, "results": []})
    assert check_tool.build(root, ["fichero/a.swift"], cfg)["ok"]
    assert ran == [cfg.build]


def test_the_warning_ratchet_skips_a_build_for_testing_run(repo, monkeypatch):
    root, _sha = repo
    monkeypatch.setattr(check_tool, "_stable_build_tree", lambda r, c: str(r))
    monkeypatch.setattr(check_tool, "_ssh", lambda h, s, *a, **k: type("P", (), {"returncode": 0, "stderr": b"", "stdout": b"/g" if "pwd" in s else b""})())
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: {"ok": True, "exit_code": 0, "timed_out": False, "seconds": 1, "stdout_tail": "", "stderr_tail": ""})
    seen = []
    monkeypatch.setattr(check_tool, "_warning_ratchet", lambda *a, **k: seen.append(a))
    cfg = replace(CFG, build_remote="m4:~/g")
    check_tool._remote_build(root, cfg, (*SWIFT, "-derivedDataPath", "d", "build-for-testing"), "build", reuse=False)
    assert seen == []
    check_tool._remote_build(root, cfg, ("xcodebuild", "-derivedDataPath", "d", "build"), "build", reuse=False)
    assert len(seen) == 1, "a plain app build still goes through the ratchet"
