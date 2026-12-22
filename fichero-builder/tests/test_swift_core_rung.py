"""code-org.core.rung: `swift test` on the local Swift packages, chosen by the diff, placed on a runner that answers (no screen
session needed), with one kept build folder per runner outside the checked tree."""
from __future__ import annotations

from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal

CFG = check_tool.Config(build_remote="imac:~/g", build_remotes=("imac:~/g", "m4:~/g"), build_timeout_s=60)
API, CORE = "fichero/fichero-api-client", "fichero/fichero-core"
GREEN = {"ok": True, "skipped": False, "results": [{"name": "swift-core", "ok": True, "exit_code": 0, "stdout_tail": "Executed 132 tests", "stderr_tail": ""}]}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    for p in (API, CORE):
        (tmp_path / p).mkdir(parents=True)
        (tmp_path / p / "Package.swift").write_text("// swift-tools-version:6.2\n")
    return tmp_path


def _row(name, **kw):
    return {"runner": name, "reachable": True, "cores": 10, "load": 1.0, "free_ram_gb": 10.0, "free_gb": 50.0, "swap_mb": 0.0, **kw}


def test_a_diff_under_either_package_chooses_the_rung_and_a_view_diff_does_not(tree):
    pk = check_tool.swift_packages(tree)
    assert pk == [API, CORE]
    assert check_tool.swift_core_required([f"{API}/Tests/FicheroAPIClientTests/ErrorCancellationTests.swift"], pk)
    assert check_tool.swift_core_required([f"{CORE}/Sources/FicheroCore/Foo.swift"], pk)
    assert check_tool.swift_core_required([check_tool.SWIFT_CORE_RESOLVED], pk)
    assert not check_tool.swift_core_required(["fichero/fichero/Views/Preview/PreviewView.swift", f"{API}-notes.md"], pk)


def test_the_command_has_no_xcode_build_tool_destination_or_test_host_and_keeps_its_folder_outside_the_tree():
    argv = check_tool.swift_core_argv(API)
    text = " ".join(argv)
    assert argv[:2] == ("swift", "test")
    assert "xcodebuild" not in text and "-destination" not in text and "TEST_HOST" not in text
    assert "--force-resolved-versions" in argv
    assert argv[argv.index("--build-path") + 1] == f"{check_tool.GATE}/swift-build/fichero-api-client"
    assert not any(a in argv for a in ("clean", "--scratch-path", "rm"))


def test_the_rung_runs_both_packages_on_a_runner_that_reports_no_screen_session(tree, monkeypatch):
    for n in ("imac:~/g", "m4:~/g"):
        journal.append("runner", **_row(n, gui=False, gui_why="the screen is locked"))
    runs = []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        runs.append((cfg.build_remote, cmd[cmd.index("--package-path") + 1], name, reuse))
        return GREEN
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    out = check_tool.swift_core(tree, [f"{CORE}/Package.swift"], CFG)
    assert out["ok"] and not out.get("not_run")
    assert [(p, n, r) for _h, p, n, r in runs] == [(CORE, "swift-core", False)], "#8260: the changed package only"
    assert {h for h, *_ in runs} <= {"imac:~/g", "m4:~/g"}


def test_a_view_only_diff_runs_nothing(tree, monkeypatch):
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: pytest.fail("no run for a view diff"))
    out = check_tool.swift_core(tree, ["fichero/fichero/Views/Preview/PreviewView.swift"], CFG)
    assert out["ok"] and out["skipped"]


def test_no_runner_that_answers_is_not_run_never_green_or_red_here(tree, monkeypatch):
    for n in ("imac:~/g", "m4:~/g"):
        journal.append("runner", **_row(n, reachable=False))
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: pytest.fail("never placed"))
    out = check_tool.swift_core(tree, [f"{API}/Package.swift"], replace(CFG, local_fallback=True))
    assert out["not_run"] and out["ok"] and "no build runner answers" in out["stdout_tail"]


def test_a_failing_package_is_red_and_stops_the_next(tree, monkeypatch):
    journal.append("runner", **_row("imac:~/g"))
    runs = []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        runs.append(cmd[cmd.index("--package-path") + 1])
        return {"ok": False, "skipped": False, "results": [{"name": "swift-core", "ok": False, "exit_code": 1, "stdout_tail": "Test Case 'X' failed", "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    out = check_tool.swift_core(tree, [f"{API}/Package.swift"], CFG)
    assert not out["ok"] and runs == [API]


def test_the_rung_is_on_the_ladder_after_the_build():
    r = check_tool.RUNGS
    assert r.index("swift-core") == r.index("build") + 1


def test_the_kept_folder_is_built_once_then_reused_by_the_same_command(tree, monkeypatch):
    """The folder is the runner's, named by the argv alone: two runs pass the same build path, and neither passes a clean."""
    journal.append("runner", **_row("imac:~/g"))
    argvs = []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        argvs.append(tuple(cmd))
        return GREEN
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    for _ in range(2):
        assert check_tool.swift_core(tree, [f"{CORE}/Package.swift"], CFG)["ok"]
    core = [a for a in argvs if CORE in a]
    assert len(core) == 2 and core[0] == core[1] and "--build-path" in core[0]
    assert not any(x in a for a in argvs for x in ("clean", "rm", "-rf"))


@pytest.mark.parametrize("own, expect", [(0, 60), (900, 900)])
def test_the_rung_has_its_own_time_budget_and_falls_back_to_the_build_one(tree, monkeypatch, own, expect):
    journal.append("runner", **_row("imac:~/g"))
    seen = []

    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        seen.append(timeout_s)
        return GREEN
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    check_tool.swift_core(tree, [f"{CORE}/Package.swift"], replace(CFG, swift_core_timeout_s=own))
    assert seen and set(seen) == {expect}
    assert check_tool.Config().swift_core_timeout_s == 2400


def _remote(monkeypatch, tmp_path, stdout, exit_code=1, stderr=""):
    """`_remote_build_locked` over a fake run_command: the remote `swift test` exits `exit_code` printing `stdout`."""
    r = {"ok": exit_code == 0, "exit_code": exit_code, "timed_out": False, "seconds": 1, "stdout_tail": stdout, "stderr_tail": stderr, "errors": ""}
    monkeypatch.setattr(check_tool, "run_command", lambda n, *a, **k: {"ok": True} if n == "build-sync" else dict(r))
    monkeypatch.setattr(check_tool, "_stable_build_tree", lambda root, cfg: str(root))
    return check_tool._remote_build_locked(tmp_path, CFG, "m4", "/gate", check_tool.swift_core_argv(API), "swift-core", False)


@pytest.mark.parametrize("tail", ["Test Case '-[FicheroAPIClientTests.X testY]' failed (0.1 seconds).", "✘ Test run with 3 tests in 1 suite failed after 0.2 seconds."])
def test_a_failing_swift_test_case_through_the_remote_build_is_red_not_not_run(tree, monkeypatch, tail):
    row = _remote(monkeypatch, tree, tail)
    assert not row["ok"] and not row.get("remote_env_red")
    journal.append("runner", **_row("imac:~/g"))
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: row)
    out = check_tool.swift_core(tree, [f"{API}/Package.swift"], CFG)
    assert not out["ok"] and not out.get("not_run")


def test_a_swift_test_exit_naming_no_failed_case_is_the_runners_not_the_codes(tree, monkeypatch):
    assert _remote(monkeypatch, tree, "error: could not fetch swift-nio")["remote_env_red"]


WARNINGS = "warning: 'fichero-core': found 2 file(s) which are unhandled; explicitly declare them as resources or exclude from the target\nBuild complete! (221.03 secs)\nExecuted 132 tests, with 0 failures"


def test_a_green_run_with_warning_lines_is_green_not_env_red(tree, monkeypatch):
    row = _remote(monkeypatch, tree, WARNINGS, exit_code=0)
    assert row["ok"] and not row.get("remote_env_red")


def test_an_env_red_swift_core_row_carries_what_the_test_run_printed_after_its_build_not_the_build(tree, monkeypatch):
    row = _remote(monkeypatch, tree, "Compiling Foo.swift", stderr="Build complete! (221.03 secs)\nerror: no tests found; create a target in the 'Tests' directory")
    assert row["remote_env_red"]
    assert "no tests found" in row["results"][0]["stderr_tail"] and "Build complete" not in row["results"][0]["stderr_tail"]
    journal.append("runner", **_row("imac:~/g"))
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: row)
    check_tool.swift_core(tree, [f"{API}/Package.swift"], CFG)
    assert any(r.get("state") == "not-run" and "no tests found" in r.get("detail", "") for r in journal.read())


def test_each_package_run_journals_its_timing_as_cold_then_no_change_then_one_file_edit_then_warm(tree, monkeypatch):
    for n in ("imac:~/g", "m4:~/g"):
        journal.append("runner", **_row(n, gui=False, gui_why="the screen is locked"))
    green = {**GREEN, "results": [{**GREEN["results"][0], "seconds": 12.34}]}
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: green)
    a, b = f"{CORE}/Sources/FicheroCore/A.swift", f"{CORE}/Sources/FicheroCore/B.swift"
    for changed in ([a, b], [a, b], [a], [a, b]):
        check_tool.swift_core(tree, changed, replace(CFG, build_remotes=("imac:~/g",)))
    rows = [r for r in journal.read() if r["event"] == "swift-core-time" and r["package"] == CORE]
    assert [r["timing"] for r in rows] == ["cold", "no-change", "one-file-edit", "warm"]
    assert all(r["seconds"] == 12.3 and r["ok"] for r in rows) and rows[2]["files"] == [a]
