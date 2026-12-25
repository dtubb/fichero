"""speed-tests-1: the unit rung's affected-test selection, the warm DerivedData and its stale-cache retry, the ui rung, and the
Swift tests command. No Mac: a fake runner records what it was asked."""
import hashlib
import json
import subprocess

from fichero_builder import affected, check_tool, journal

GLOBS = ("test_*.py",)
PP = ("pkg/src",)


def _tree(tmp_path, files):
    for name, text in files.items():
        f = tmp_path / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    return sorted(files)


def _blobs(root, files):
    return {f: hashlib.sha1((root / f).read_bytes(), usedforsecurity=False).hexdigest() for f in files if f.endswith(".py")}


def _select(tmp_path, files, changed, always=()):
    all_py = _tree(tmp_path, files)
    return affected.select(tmp_path, changed, _blobs(tmp_path, all_py), GLOBS, PP, always, tmp_path / "cache")


BASE = {
    "pkg/src/pkg/__init__.py": "",
    "pkg/src/pkg/a.py": "x = 1\n",
    "pkg/src/pkg/b.py": "from pkg import a\n",
    "pkg/src/pkg/c.py": "y = 2\n",
    "pkg/tests/test_a.py": "from pkg.a import x\n",
    "pkg/tests/test_b.py": "import pkg.b\n",
    "pkg/tests/test_c.py": "from pkg import c\n",
    "pkg/tests/test_smoke.py": "def test_x(): pass\n",
}


def test_a_one_file_change_runs_its_importers_direct_and_through_another_module_only(tmp_path):
    sel = _select(tmp_path, BASE, ["pkg/src/pkg/a.py"], always=("pkg/tests/test_smoke.py",))
    assert sel["whole"] == ""
    assert sel["tests"] == ["pkg/tests/test_a.py", "pkg/tests/test_b.py", "pkg/tests/test_smoke.py"]  # b imports a; c and nothing else is left out


def test_a_changed_test_is_in_the_selection_and_a_doc_places_to_no_test(tmp_path):
    sel = _select(tmp_path, BASE, ["pkg/tests/test_c.py", "docs/x.md"])
    assert sel["tests"] == ["pkg/tests/test_c.py"] and sel["changed_tests"] == ["pkg/tests/test_c.py"]


def test_a_deleted_module_still_selects_the_tests_that_import_it(tmp_path):
    files = {k: v for k, v in BASE.items() if k != "pkg/src/pkg/c.py"}
    assert _select(tmp_path, files, ["pkg/src/pkg/c.py"])["tests"] == ["pkg/tests/test_c.py"]


def test_a_conftest_a_fixture_a_config_or_a_data_file_runs_the_whole_suite(tmp_path):
    for changed in ("pkg/tests/conftest.py", "pkg/tests/fixtures/x.json", "pyproject.toml", "pkg/src/pkg/data.json", "pkg/tests/data.csv"):
        assert _select(tmp_path, BASE, [changed])["whole"], changed


def test_a_changed_file_that_does_not_parse_runs_the_whole_suite(tmp_path):
    files = {**BASE, "pkg/src/pkg/a.py": "def (:\n"}
    assert "does not parse" in _select(tmp_path, files, ["pkg/src/pkg/a.py"])["whole"]


def test_only_a_changed_blob_is_parsed_again(tmp_path, monkeypatch):
    files = _tree(tmp_path, BASE)
    cache = tmp_path / "c"
    m1 = affected.cached_map(tmp_path, _blobs(tmp_path, files), cache)
    parsed = []
    real = affected._imports
    monkeypatch.setattr(affected, "_imports", lambda src, path: parsed.append(path) or real(src, path))
    assert affected.cached_map(tmp_path, _blobs(tmp_path, files), cache) == m1 and parsed == [], "same blobs: nothing parsed"
    (tmp_path / "pkg/src/pkg/b.py").write_text("import os\n")
    m2 = affected.cached_map(tmp_path, _blobs(tmp_path, files), cache)
    assert parsed == ["pkg/src/pkg/b.py"] and m2 != m1, "one changed blob: one file parsed"
    gone = {k: v for k, v in _blobs(tmp_path, files).items() if k != "pkg/src/pkg/b.py"}
    affected.cached_map(tmp_path, gone, cache)
    assert "pkg/src/pkg/b.py" not in json.loads((cache / "affected-edges.json").read_text()), "a removed file drops out"


def _git(root, *a):
    subprocess.run(["git", "-C", str(root), "-c", "user.email=a@b", "-c", "user.name=n", *a], check=True, capture_output=True)


def test_the_unit_rung_runs_the_selected_files_and_journals_why(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    repo = tmp_path / "r"
    _tree(repo, BASE)
    _git(repo, "init", "-q")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "x")
    ran = []
    monkeypatch.setattr(check_tool, "green_runs", lambda tree, files, whole, cfg, t: (ran.append((list(files), whole)),
                        {"ok": True, "stdout_tail": "", "runs": [{"stdout_tail": "3 passed in 1s"}]})[1])
    cfg = check_tool.Config(always_tests=("pkg/tests/test_smoke.py",), python_path=PP, test_globs=GLOBS)
    r = check_tool.unit(repo, ["pkg/src/pkg/a.py"], cfg)
    assert ran == [(["pkg/tests/test_a.py", "pkg/tests/test_b.py", "pkg/tests/test_smoke.py"], ())]
    assert "ran 3 test files, 3 tests passed" in r["stdout_tail"]
    row = [x for x in journal.read() if x.get("state") == "unit-selection"][-1]
    assert row["files"] == 3 and "affected test files" in row["why"]
    ran.clear()
    check_tool.unit(repo, ["pkg/tests/conftest.py"], cfg)
    assert ran[0][0] == ["pkg/tests"] and "whole suite" in [x for x in journal.read() if x.get("state") == "unit-selection"][-1]["why"]


def test_every_test_of_a_touched_engine_directory_runs_though_it_imports_nothing_changed(tmp_path, monkeypatch):
    """#8091: a fixture branch that breaks a test under tests/unit/DIR by touching src/NAME/DIR is selected at the check."""
    files = {
        "srv/src/srv/__init__.py": "",
        "srv/src/srv/db/__init__.py": "",
        "srv/src/srv/db/store.py": "x = 1\n",
        "srv/src/srv/media/m.py": "y = 1\n",
        "srv/tests/unit/db/test_fold.py": "def test_f(): pass\n",
        "srv/tests/unit/db/sub/test_deep.py": "def test_d(): pass\n",
        "srv/tests/unit/media/test_m.py": "def test_m(): pass\n",
    }
    all_py = _tree(tmp_path, files)
    args = (tmp_path, ["srv/src/srv/db/store.py"], _blobs(tmp_path, all_py), GLOBS, ("srv/src",), (), tmp_path / "cache")
    assert affected.select(*args)["tests"] == ["srv/tests/unit/db/sub/test_deep.py", "srv/tests/unit/db/test_fold.py"]
    monkeypatch.setattr(affected, "touched_dir_tests", lambda *a: [])
    assert affected.select(*args)["tests"] == [], "without the directory rule the scan reaches neither test"


def test_the_unit_rung_is_off_without_always_tests(tmp_path):
    assert check_tool.unit(tmp_path, ["a.py"], check_tool.Config())["skipped"]


def test_the_trains_unit_tier_says_no_full_suite_when_it_ran_nothing(tmp_path):
    r = check_tool.unit(tmp_path, ["a.py"], check_tool.Config(), everything=True)
    assert r["ok"] and r["skipped"] and r["stdout_tail"].startswith("no full suite")


# ---- the runner

REAL = "/g"
BUILD = ("xcodebuild", "-scheme", "S", "-derivedDataPath", "x", "build")


class Fake:
    """A fake ssh and run_command. `script` maps a call's number to (exit_code, stdout) for build runs; the default is green."""

    def __init__(self, monkeypatch, tmp_path, outcomes=None, gui=0):
        self.ssh_scripts, self.runs, self.outcomes, self.gui = [], [], list(outcomes or []), gui
        monkeypatch.setattr(journal, "STATE", tmp_path / "state")
        monkeypatch.setattr(check_tool, "_stable_build_tree", lambda root, cfg: str(root))
        monkeypatch.setattr(check_tool, "_ssh", self.ssh)
        monkeypatch.setattr(check_tool, "run_command", self.run)

    def ssh(self, host, script, *a, **k):
        self.ssh_scripts.append(script)
        rc = self.gui if "launchctl" in script else 0
        return type("P", (), {"returncode": rc, "stdout": REAL.encode() if "pwd" in script else b"", "stderr": b""})()

    def run(self, name, argv, *a, **k):
        if name == "build-sync":
            return {"ok": True}
        self.runs.append((name, argv[-1]))
        code, out = self.outcomes.pop(0) if self.outcomes else (0, "")
        return {"ok": code == 0, "exit_code": code, "timed_out": False, "seconds": 1, "stdout_tail": out, "stderr_tail": "", "errors": out if code else ""}


def _cfg(**kw):
    return check_tool.Config(build=BUILD, build_remote="m4:/g", **kw)


def test_a_second_build_reuses_the_same_derived_dir_and_never_a_fresh_one(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path)
    for _ in range(2):
        assert check_tool._remote_build(tmp_path, _cfg(), reuse=False)["ok"]
    assert len(fake.runs) == 2 and all("/g/derived" in s and "derived-" not in s for _n, s in fake.runs)
    assert not any("rm -rf /g/derived" in s for s in fake.ssh_scripts)  # nothing cleared on a green build


def test_a_stale_cache_signature_clears_the_derived_dir_and_retries_once_saying_so(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(65, "/x/A.swift:3:8: error: No such module 'Foo'"), (0, "BUILD SUCCEEDED")])
    r = check_tool._remote_build(tmp_path, _cfg(), reuse=False)
    assert r["ok"] and len(fake.runs) == 2
    assert any(s.startswith("rm -rf /g/derived/*") for s in fake.ssh_scripts)
    assert r["results"][0]["retried"] == "clean" and "retried once with /g/derived cleared" in r["results"][0]["stdout_tail"]
    assert any(x.get("state") == "retry" and "stale-cache" in x["detail"] for x in journal.read())


def test_a_stale_cache_that_fails_again_is_red_after_one_retry_only(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(65, "PCM mismatch"), (65, "/x/A.swift:3:8: error: PCM mismatch")])
    assert not check_tool._remote_build(tmp_path, _cfg(), reuse=False)["ok"]
    assert len(fake.runs) == 2


def test_a_remote_build_that_held_the_heavy_lock_past_its_limit_is_not_run_and_a_runner_fault(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(check_tool.LOCK_HELD_TOO_LONG, "")])
    run = fake.run
    monkeypatch.setattr(check_tool, "run_command", lambda *a, **k: {**run(*a, **k), "stderr_tail": "the run holding the heavy lock passed 100 s and was killed"})
    r = check_tool._remote_build(tmp_path, _cfg(), reuse=False)
    assert r["remote_env_red"] and not r["ok"]
    assert r["results"][0]["stderr_tail"] == "NOT RUN: the run holding the heavy lock passed 100 s and was killed"
    assert any(x.get("state") == "heavy-lock-limit" for x in journal.read())


def test_the_daily_builds_clear_and_retry_the_same_way(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(65, "module 'Foo' not found"), (0, "")])
    r = check_tool._remote_build(tmp_path, _cfg(), BUILD, "ios-sim", reuse=False)
    assert r["ok"] and any(s.startswith("rm -rf /g/derived-ios-sim/*") for s in fake.ssh_scripts)


# ---- the ui rung

def test_the_ui_rung_is_required_only_for_the_segment_editor_swift():
    assert check_tool.ui_required(["fichero/fichero/Views/Preview/X.swift"])
    assert check_tool.ui_required(["fichero/fichero/Models/SegmentStore.swift"])
    assert not check_tool.ui_required(["fichero/fichero/Views/Library/X.swift", "fichero/fichero/Views/Preview/notes.md"])


def test_a_runner_with_no_gui_session_is_not_run_with_its_reason_never_red(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, gui=113)
    r = check_tool.ui(tmp_path, ["fichero/fichero/Views/Preview/X.swift"], _cfg(ui_tests=("FicheroUITests/SegmentEditorUITests",), ui={"enforce": True}))
    assert r["ok"] and r["not_run"] and "no logged-in GUI session" in r["stdout_tail"] and not fake.runs


def test_the_ui_rung_runs_the_filtered_tests_report_only_and_counts_greens(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(0, ""), (0, ""), (65, "Test Case 'SegmentEditorUITests.testSplit' failed")])
    cfg = _cfg(ui_tests=("FicheroUITests/SegmentEditorUITests",))
    ch = ["fichero/fichero/Views/Preview/X.swift"]
    assert "(1/3 green" in check_tool.ui(tmp_path, ch, cfg)["stdout_tail"]
    assert "(2/3 green" in check_tool.ui(tmp_path, ch, cfg)["stdout_tail"]
    assert "-only-testing:FicheroUITests/SegmentEditorUITests" in fake.runs[0][1] and " test'" in fake.runs[0][1] + "'"
    red = check_tool.ui(tmp_path, ch, cfg)
    assert red["ok"] and "RED SegmentEditorUITests.testSplit" in red["stdout_tail"]  # report-only: green row, alert journalled
    assert check_tool._ui_greens() == 0  # a red resets the count
    assert check_tool.ui(tmp_path, ["docs/a.md"], cfg)["skipped"]


def test_an_enforcing_ui_rung_is_red_on_a_failed_test(tmp_path, monkeypatch):
    Fake(monkeypatch, tmp_path, [(65, "Test Case 'X.y' failed")])
    assert not check_tool.ui(tmp_path, ["fichero/fichero/Views/Preview/X.swift"], _cfg(ui_tests=("T",), ui={"enforce": True}))["ok"]


# ---- the Swift unit tests command

SWIFT = ("xcodebuild", "-project", "p", "-scheme", "S", "-testPlan", "fichero")


def test_the_swift_tests_build_for_testing_then_test_without_building_in_the_kept_derived_dir(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(0, ""), (0, "Executed 42 tests, with 0 failures (0 unexpected) in 3.0")])
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT))
    assert r["ok"] and "42 tests, 0 failed" in r["stdout_tail"]
    assert all("/g/derived" in s and "derived-" not in s for _n, s in fake.runs)
    assert "build-for-testing" in fake.runs[0][1] and "test-without-building" in fake.runs[1][1] and "-testPlan fichero" in fake.runs[1][1]
    assert any(x.get("state") == "swift-tests" and x["tests"] == 42 for x in journal.read())


def test_a_test_target_that_does_not_compile_is_red_with_the_compiler_errors(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path, [(65, "/t/AppTests.swift:9:5: error: missing argument for parameter 'x'")])
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT))
    assert not r["ok"] and not r.get("not_run") and "does not compile" in r["stdout_tail"] and "AppTests.swift:9:5" in r["stdout_tail"]
    assert len(fake.runs) == 1  # the tests never ran


def test_failing_swift_tests_are_red_naming_them(tmp_path, monkeypatch):
    Fake(monkeypatch, tmp_path, [(0, ""), (65, "Test Case '-[AppTests testA]' failed (0.1 seconds).\nExecuted 5 tests, with 1 failure (0 unexpected)\n** TEST FAILED **")])
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT))
    assert not r["ok"] and not r.get("not_run") and "-[AppTests testA]" in r["stdout_tail"] and "5 tests, 1 failed" in r["stdout_tail"]


# 2026-11-26 13:06, test-20261126-130639-imac.log (cut): Swift Testing's run, then xcodebuild's list and its last line
EXECUTE_FAILED = ("\u2718 Test \"Continue saves; Start saves, then starts\" failed after 15.205 seconds with 2 issues.\n"
                  "\u2718 Test run with 5074 tests in 910 suites failed after 210.176 seconds with 14 issues.\n\n"
                  "Failing tests:\n\tPairingAddressTryTests.aHangingAddressIsCutAtTheBudgetNotWaitedOn()\n"
                  "\tSetupFourStepsTests.continueSavesAndStartSavesFirst()\n\tSetupFourStepsTests.continueSavesAndStartSavesFirst()\n"
                  "\tModelsWindowLayoutTests.inspectorLines()\n\n** TEST EXECUTE FAILED **\n")


def test_test_execute_failed_with_failing_cases_is_a_test_failure_naming_them_never_not_run(tmp_path, monkeypatch):
    """2026-11-26, train-20261126-120639: 14 failing cases ending in "** TEST EXECUTE FAILED **" were labelled "NOT RUN: the runner
    could not run the tests (not a test failure)", and sent back to a step as its findings."""
    Fake(monkeypatch, tmp_path, [(0, ""), (65, EXECUTE_FAILED)])
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT))
    assert not r["ok"] and not r.get("not_run") and "NOT RUN" not in r["stdout_tail"]
    assert r["failing"] == ["ModelsWindowLayoutTests.inspectorLines()", "PairingAddressTryTests.aHangingAddressIsCutAtTheBudgetNotWaitedOn()",
                            "SetupFourStepsTests.continueSavesAndStartSavesFirst()"]
    assert "5074 tests, 3 failed" in r["stdout_tail"]


def test_the_failing_cases_come_from_the_whole_log_and_a_selection_runs_only_those_suites(tmp_path, monkeypatch):
    """2026-11-26 14:16: the row's tail cut the top of a 40-name `Failing tests:` list, no name was read, so the base judge could not
    run and the train bisected every prefix over the whole suite. The names come from the whole log; `only` is -only-testing."""
    fake = Fake(monkeypatch, tmp_path, [(0, ""), (65, "\tB.two()\n\n** TEST EXECUTE FAILED **\n")])
    log = tmp_path / "test.log"
    log.write_text("Failing tests:\n\tA.one()\n\tB.two()\n\n** TEST EXECUTE FAILED **\n")
    real = fake.run
    monkeypatch.setattr(check_tool, "run_command", lambda *a, **k: {**real(*a, **k), "log": str(log)})
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT), only=["T/ASuite", "T/BSuite"])
    assert r["failing"] == ["A.one()", "B.two()"] and not r.get("not_run")
    assert "-only-testing:T/ASuite -only-testing:T/BSuite" in fake.runs[1][1] and "test-without-building" in fake.runs[1][1]
    assert "-only-testing" not in fake.runs[0][1], "build-for-testing builds the whole target"


def test_swift_affected_picks_the_suites_a_changed_type_can_reach_and_falls_back_to_everything(tmp_path):
    """Like affected.select for Python (owner 2026-11-26: only what changed; the whole suite in the nightly)."""
    t = tmp_path / "fichero" / "Tests" / "Unit" / "general"
    t.mkdir(parents=True)
    (t / "SegmentToolTests.swift").write_text("import Testing\n@testable import Fichero\n\nstruct SegmentToolTests {\n}\nstruct Helper {}\n")
    (t / "CanvasTests.swift").write_text("import XCTest\nfinal class CanvasBoardTests: XCTestCase {\n  let x = SegmentTool()\n}\n")
    (t / "OtherTests.swift").write_text("@Suite(\"other\")\nstruct Elsewhere {\n}\n")
    cfg = check_tool.Config(build_paths=("fichero/",), swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit")
    pick = check_tool.swift_affected(tmp_path, ["fichero/fichero/Views/SegmentTool.swift", "fichero/fichero.xcodeproj/project.pbxproj"], cfg)
    assert pick == ["FicheroTests/CanvasBoardTests", "FicheroTests/SegmentToolTests"]
    assert check_tool.swift_affected(tmp_path, ["fichero/Tests/Unit/general/OtherTests.swift"], cfg) == ["FicheroTests/Elsewhere"]
    assert check_tool.swift_affected(tmp_path, ["fichero/fichero/Views/Nowhere.swift"], cfg) == []
    assert check_tool.swift_affected(tmp_path, ["fichero/fichero/Assets.xcassets/Contents.json"], cfg) is None, "a resource: everything"
    assert check_tool.swift_affected(tmp_path, ["fichero/fichero/Views/SegmentTool.swift"], check_tool.Config()) is None, "no target: everything"


def test_a_changed_fixture_selects_only_the_suites_that_name_it(tmp_path):
    """Swift ran the whole plan in 4 of 12 runs because a file under Tests/Fixtures changed: a fixture maps to the suites naming it."""
    t = tmp_path / "fichero" / "Tests" / "Unit" / "general"
    t.mkdir(parents=True)
    (tmp_path / "fichero" / "Tests" / "Fixtures" / "pages").mkdir(parents=True)
    (t / "PageTests.swift").write_text('struct PageTests {\n  let u = fixture("sample-page", "json")\n}\n')
    (t / "OtherTests.swift").write_text("struct OtherTests {\n}\n")
    cfg = check_tool.Config(build_paths=("fichero/",), swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit")
    fx = ["fichero/Tests/Fixtures/pages/sample-page.json"]
    assert check_tool.swift_whole_why(fx, cfg) == ""
    assert check_tool.swift_affected(tmp_path, fx, cfg) == ["FicheroTests/PageTests"]
    assert check_tool.swift_affected(tmp_path, ["fichero/Tests/Fixtures/unused.json"], cfg) == []
    assert check_tool.swift_affected(tmp_path, ["fichero/fichero/Assets.xcassets/Contents.json"], cfg) is None, "a resource outside Fixtures: everything"


def test_the_swift_tests_never_run_without_a_build_remote(tmp_path, monkeypatch):
    Fake(monkeypatch, tmp_path)
    r = check_tool.swift_tests(tmp_path, check_tool.Config(swift_tests=SWIFT))
    assert r["not_run"] and not r["ok"]


def test_the_config_reads_the_new_keys(tmp_path):
    (tmp_path / "harness.toml").write_text('[check]\nalways_tests = ["a.py"]\nui_tests = ["T"]\nui_runner = "m:/g"\nswift_tests = ["xcodebuild"]\n[check.ui]\nenforce = false\n')
    c = check_tool.load(tmp_path)
    assert (c.always_tests, c.ui_tests, c.ui_runner, c.swift_tests, c.ui) == (("a.py",), ("T",), "m:/g", ("xcodebuild",), {"enforce": False})


def test_a_test_plan_the_unit_run_does_not_use_keeps_the_selection_and_the_whole_run_says_why(tmp_path):
    """2026-11-26 train-20261126-152959: the iOS UI plan in the candidate's diff made swift-tests run all 5077 tests (1080 s); with the
    target unset the row could not say why. A plan other than `-testPlan <name>` is not a unit build input; the reason is a string."""
    t = tmp_path / "fichero" / "Tests" / "Unit"
    t.mkdir(parents=True)
    (t / "SegmentToolTests.swift").write_text("struct SegmentToolTests {\n}\n")
    cfg = check_tool.Config(build_paths=("fichero/",), swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit",
                            swift_tests=("xcodebuild", "-testPlan", "fichero"))
    ui_plan = ["fichero/fichero/SegmentTool.swift", "fichero/Tests/plans/fichero-ui-ios.xctestplan"]
    assert check_tool.swift_affected(tmp_path, ui_plan, cfg) == ["FicheroTests/SegmentToolTests"]
    assert check_tool.swift_whole_why(ui_plan, cfg) == ""
    own = ["fichero/fichero/SegmentTool.swift", "fichero/Tests/plans/fichero.xctestplan"]
    assert check_tool.swift_affected(tmp_path, own, cfg) is None and "fichero.xctestplan" in check_tool.swift_whole_why(own, cfg)
    assert "no [check].swift_test_target" in check_tool.swift_whole_why(own, check_tool.Config())


def test_every_only_testing_value_is_target_slash_suite_even_from_case_names(tmp_path, monkeypatch):
    """train-20261126-210725: `CanvasBoardProfileTests.dragCountsMoves()` went to -only-testing raw and xcodebuild refused it on the
    iMac and the Air. The names of the 192626 tail plus that one become `FicheroTests/<Suite>`, never a case name."""
    import pathlib
    import re as _re
    tail = (pathlib.Path(__file__).parent / "fixtures" / "swift-train-20261126-192626-tail.log").read_text()
    names = [*check_tool.failing_cases(tail), "CanvasBoardProfileTests.dragCountsMoves()"]
    fake = Fake(monkeypatch, tmp_path, [(0, ""), (0, "Executed 3 tests, with 0 failures (0 unexpected) in 1.0")])
    check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT, swift_test_target="FicheroTests"), only=names)
    sel = _re.findall(r"-only-testing:(\S+)", fake.runs[1][1])
    assert "FicheroTests/CanvasBoardProfileTests" in sel and "FicheroTests/PaneMenuEntriesShapeTests" in sel
    assert all(_re.fullmatch(r"FicheroTests/\w+", s) for s in sel) and len(sel) == len(set(sel)), "the suite, once, never a case"
    assert check_tool.swift_selectors(["FicheroTests/A", "FicheroTests/A/b()", "-[FicheroTests.B c]", "C/d()", "X.D.e()"], "FicheroTests") == [
        "FicheroTests/A", "FicheroTests/B", "FicheroTests/C", "FicheroTests/D"]
    fake2 = Fake(monkeypatch, tmp_path, [(0, "")])
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT, swift_test_target="FicheroTests"), only=["a failure with no name"])
    assert r.get("not_run") and not fake2.runs and "no -only-testing selector" in r["stdout_tail"], "never the whole plan instead"


def test_a_selector_the_test_plan_lacks_is_one_builder_error_alert_and_never_a_runner_retry(tmp_path, monkeypatch):
    refusal = ("xcodebuild: error: Failed to build project fichero with scheme Fichero (Dev Local).: Tests in the target “X.y()” can’t be run "
               "because “X.y()” isn’t a member of the specified test plan or scheme.")
    Fake(monkeypatch, tmp_path, [(0, ""), (70, refusal)])
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT, swift_test_target="FicheroTests"), only=["FicheroTests/X"])
    assert r.get("builder_error") and not r.get("not_run") and "could not run the tests" not in r["stdout_tail"]
    alerts = [x for x in journal.read() if x.get("event") == "alert" and x.get("rung") == "swift-tests"]
    assert len(alerts) == 1 and "builder error" in alerts[0]["what"]


def cut_214318(issued=60, names=475, suites=81, tests=603, issues=167):
    """The shape of train-20261203-214318's swift-tests log: `issued` cases ran and failed, Swift Testing's run line says `tests` tests in
    `suites` suites ended at 94 s with `issues` issues, and xcodebuild's `Failing tests:` list names `names` cases."""
    ran = "".join(f"✘ Test \"case {i} works\" failed after 0.1 seconds with 2 issues.\n" for i in range(issued))
    listed = "".join(f"\tcase {i} works\n" for i in range(names))
    return (f"{ran}✘ Test run with {tests} tests in {suites} suites failed after 94.0 seconds with {issues} issues.\n\n"
            f"Failing tests:\n{listed}\n** TEST EXECUTE FAILED **\n")


SEL_214318 = [f"FicheroTests/S{i}Tests" for i in range(126)]


def test_a_swift_run_cut_early_counts_only_the_cases_that_ran_and_says_selected_ran_and_cut_at(tmp_path, monkeypatch):
    """train-20261203-214318: 126 suites selected, the run line says 81 suites ran and ended at 94 s with 167 issues, and the 475 names of
    the `Failing tests:` list were all counted as failures. Only the 60 cases that ran and failed count; the other 415 never ran."""
    cfg = _cfg(swift_tests=SWIFT, swift_test_target="FicheroTests")
    Fake(monkeypatch, tmp_path, [(0, ""), (65, cut_214318())])
    r = check_tool.swift_tests(tmp_path, cfg, only=SEL_214318)
    assert not r["ok"] and not r.get("not_run") and r["early"]
    assert (r["failures"], r["selected"], r["ran"], r["cut_at_s"], r["never_ran"]) == (60, 126, 81, 94.0, 415)
    assert len(r["failing"]) == 475 and "603 tests, 60 failed, 415 never ran" in r["stdout_tail"]
    assert r["ran_failing"] == sorted(f"case {i} works" for i in range(60)), "the base judge compares only the cases that ran and failed"
    assert [x for x in journal.read() if x.get("state") == "swift-tests"][-1]["failures"] == 60
    Fake(monkeypatch, tmp_path, [(0, ""), (65, cut_214318(issued=5, tests=200, issues=10))])
    r = check_tool.swift_tests(tmp_path, cfg, only=SEL_214318)
    assert r.get("not_run") and "470 of the named cases never ran" in r["stdout_tail"], "more never ran than ran: NOT RUN"
    Fake(monkeypatch, tmp_path, [(0, ""), (65, EXECUTE_FAILED)])
    r = check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT))
    assert "early" not in r and "never_ran" not in r, "a run not cut early is unchanged"


def test_the_swift_tests_check_row_names_its_runner(tmp_path, monkeypatch):
    """Test-minutes per Mac are counted from the swift-tests rows; they had no `runner` (the route row had it)."""
    Fake(monkeypatch, tmp_path, [(0, ""), (0, "Executed 4 tests, with 0 failures (0 unexpected) in 1.0")])
    assert check_tool.swift_tests(tmp_path, _cfg(swift_tests=SWIFT))["ok"]
    assert [x for x in journal.read() if x.get("state") == "swift-tests"][-1]["runner"] == "m4:/g"


def test_a_failed_run_with_the_xcode_27_symbol_and_the_list_on_stderr_is_a_test_red_not_the_runners():
    """2026-12-06 train 211808: `􀢄 Test run with 5245 tests in 947 suites failed` on stdout and `Failing tests:` on stderr read as
    "the runner could not run the tests"; a failing test is the code's red."""
    from fichero_builder import check_tool
    out = "\U00100884 Test run with 5245 tests in 947 suites failed after 236.901 seconds with 3 issues.\n"
    err = "Failing tests:\n\tLogExportTests.testTheExportedFileHoldsALineTheAppJustLogged()\n** TEST EXECUTE FAILED **\n"
    assert check_tool.TEST_FAILED.search(out)
    assert check_tool.TEST_FAILED.search(out + "\n" + err)
    assert not check_tool.TEST_FAILED.search("Test run with 5245 tests in 947 suites passed after 236.9 seconds.\n")


def test_a_mixed_xctest_and_swift_testing_red_is_not_a_run_cut_early(tmp_path, monkeypatch):
    """train-20261207-111304 (test-20261207-114528-imac.log, cut to the lines read): 111 suites selected, Swift Testing's run line counts
    56 suites and 3 issues, XCTest fails 4 more cases. Every listed case ran: the run was not cut, and each name reads as a suite. The
    base's log (115231): Swift Testing passed 54 suites, one XCTest case failed: not cut either."""
    from pathlib import Path

    from fichero_builder import train
    fx = Path(__file__).parent / "fixtures"
    cfg = _cfg(swift_tests=SWIFT, swift_test_target="FicheroTests")
    sel = [f"FicheroTests/S{i}Tests" for i in range(111)]
    Fake(monkeypatch, tmp_path, [(0, ""), (65, (fx / "swift-test-20261207-114528-imac.log").read_text())])
    r = check_tool.swift_tests(tmp_path, cfg, only=sel)
    assert not r["ok"] and not r.get("not_run") and "early" not in r and "never_ran" not in r and "ran_failing" not in r
    assert "ReadingOrderStoreTests.aDeletedSegmentLeavesTheList()" in r["failing"]
    assert train.suites_of(r["failing"], "FicheroTests") == [f"FicheroTests/{x}" for x in (
        "ActivityWindowSelectionStateTests", "EnvironmentOptionalObservableGuardrailTests", "KnowledgeGraphInspectorSectionTests",
        "ReadingOrderStoreTests", "SegmentStoreTests")]
    Fake(monkeypatch, tmp_path, [(0, ""), (65, (fx / "swift-test-20261207-115231-imac.log").read_text())])
    b = check_tool.swift_tests(tmp_path, cfg, only=sel)
    assert not b["ok"] and "early" not in b and set(b["failing"]) < set(r["failing"]), "the base's one red is one of the candidate's"


def _swift_tree(tmp_path):
    t = tmp_path / "fichero" / "Tests" / "Unit" / "general"
    t.mkdir(parents=True)
    (t / "ClientTests.swift").write_text("import FicheroAPIClient\nstruct ClientTests {}\n")
    (t / "ViewTests.swift").write_text("struct ViewTests {}\n")
    (t / "MoreTests.swift").write_text("struct MoreTests {}\n")
    (t / "TestFixtures.swift").write_text("enum TestFixtures {}\n")
    return check_tool.Config(build_paths=("fichero/",), swift_test_target="FicheroTests", swift_test_dir="fichero/Tests/Unit",
                             swift_client_dir="fichero/fichero-api-client/Sources/FicheroAPIClient")


def test_a_diff_of_only_the_generated_client_runs_the_suites_that_use_the_client(tmp_path):
    """local.train.swift-by-reach (#8600)."""
    cfg = _swift_tree(tmp_path)
    assert check_tool.swift_affected(tmp_path, ["fichero/fichero-api-client/Sources/FicheroAPIClient/Types.generated.swift"], cfg) == ["FicheroTests/ClientTests"]


def test_a_changed_shared_test_support_file_runs_the_whole_plan_and_the_row_says_why(tmp_path):
    cfg = _swift_tree(tmp_path)
    files = ["fichero/Tests/Unit/general/TestFixtures.swift"]
    assert check_tool.swift_affected(tmp_path, files, cfg) is None
    assert "shared test support changed" in check_tool.swift_whole_why(files, cfg)
    assert check_tool.swift_affected(tmp_path, ["fichero/Tests/Unit/general/ViewTests.swift"], cfg) == ["FicheroTests/ViewTests"]


def test_the_row_says_how_many_suites_ran_and_how_many_were_left_out(tmp_path):
    from fichero_builder import swift_reach
    cfg = _swift_tree(tmp_path)
    assert swift_reach.counts(["FicheroTests/ViewTests"], tmp_path, cfg) == {"suites_ran": 1, "suites_left_out": 2}
    assert swift_reach.counts(None, tmp_path, cfg) == {}
