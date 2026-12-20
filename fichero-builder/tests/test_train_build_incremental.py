"""velocity-fix train-build-incremental: the train's build keeps one derived dir per runner across trains, cleaned only when the land base's
project file changed (or by the canary); the row says the build's seconds and whether it was incremental; a crashed base Swift run rebuilds
clean once; cases already on base-reds.json are base reds without a base run."""
import json
import subprocess

from fichero_builder import check_tool, journal, train

BUILD = ("xcode" + "build", "-project", "p.xcodeproj", "-scheme", "S", "-derivedDataPath", "x", "build")


class Fake:
    def __init__(self, monkeypatch, tmp_path, warm=True):
        self.scripts, self.warm = [], warm
        monkeypatch.setattr(journal, "STATE", tmp_path / "state")
        monkeypatch.setattr(check_tool, "_stable_build_tree", lambda root, cfg: str(root))
        monkeypatch.setattr(check_tool, "_ssh", self.ssh)
        monkeypatch.setattr(check_tool, "run_command", self.run)

    def ssh(self, host, script, *a, **k):
        out = b"/g" if "pwd" in script else b"warm" if script.startswith("test -d") and self.warm else b""
        return type("P", (), {"returncode": 0, "stdout": out, "stderr": b""})()

    def run(self, name, argv, *a, **k):
        if name == "build":
            self.scripts.append(argv[-1])
        return {"ok": True, "exit_code": 0, "timed_out": False, "seconds": 7.5, "stdout_tail": "", "stderr_tail": "", "errors": ""}


def _build(tmp_path):
    return check_tool._remote_build(tmp_path, check_tool.Config(build=BUILD, build_remote="m4:/g"), reuse=False)["results"][0]


def test_the_build_row_records_its_seconds_and_whether_it_reused_the_kept_products(tmp_path, monkeypatch):
    Fake(monkeypatch, tmp_path, warm=True)
    row = _build(tmp_path)
    assert row["incremental"] is True and row["build_s"] == 7.5
    Fake(monkeypatch, tmp_path, warm=False)
    assert _build(tmp_path)["incremental"] is False


def test_the_derived_dir_is_cleaned_only_when_the_land_bases_project_file_changed(tmp_path, monkeypatch):
    fake = Fake(monkeypatch, tmp_path)
    blob = ["a" * 40]
    monkeypatch.setattr(check_tool, "_project_blob", lambda src, cmd: blob[0])
    _build(tmp_path)
    assert "derived/*" not in fake.scripts[-1], "the first build there has nothing to compare"
    _build(tmp_path)
    assert "derived/*" not in fake.scripts[-1], "the same project file: the kept products are reused"
    blob[0] = "b" * 40
    r = _build(tmp_path)
    assert "derived/Build/Intermediates.noindex" in fake.scripts[-1] and "derived/*" not in fake.scripts[-1] and r["incremental"] is False
    assert "-clonedSourcePackagesDirPath /g/SourcePackages" in fake.scripts[-1]
    assert [x for x in journal.read() if x.get("state") == "derived-cleaned"]
    _build(tmp_path)
    assert "derived/*" not in fake.scripts[-1], "the new project file is the one kept"


def test_the_project_blob_is_the_base_trains_file(tmp_path):
    def g(*a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q")
    (tmp_path / "p.xcodeproj").mkdir()
    (tmp_path / "p.xcodeproj/project.pbxproj").write_text("v1")
    g("add", ".")
    g("commit", "-q", "-m", "x")
    check_tool.TRAIN_LIMIT.base = g("rev-parse", "HEAD")
    try:
        assert check_tool._project_blob(str(tmp_path), list(BUILD)) == g("rev-parse", "HEAD:p.xcodeproj/project.pbxproj")
    finally:
        check_tool.TRAIN_LIMIT.base = ""
    assert check_tool._project_blob(str(tmp_path), list(BUILD)) == ""


def test_a_base_run_that_crashed_the_test_host_rebuilds_clean_once_and_runs_again():
    calls, said = [], []
    assert train.swift_base_run(lambda c: calls.append(c) or ({"ok": True} if c else {"ok": False, "not_run": True, "crashed": True}),
                                lambda: said.append(1)) == {"ok": True}
    assert calls == [False, True] and said == [1]
    calls.clear()
    assert train.swift_base_run(lambda c: calls.append(c) or {"ok": False, "crashed": True}, lambda: None)["crashed"] and calls == [False, True], "once, never a third run"
    calls.clear()
    train.swift_base_run(lambda c: calls.append(c) or {"ok": False, "failing": ["A.b()"], "crashed": True}, lambda: None)
    assert calls == [False], "a run that judged cases is not retried"


def test_swift_tests_clean_builds_again_even_when_the_kept_build_matches_and_marks_a_crash(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "x"], cwd=tmp_path, check=True)
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=tmp_path, capture_output=True, text=True).stdout.strip()
    cfg = check_tool.Config(swift_tests=(BUILD[0], "-scheme", "S"), swift_test_target="T", build_remote="m4:~/g", build_remotes=("m4:~/g",))
    check_tool._built_set("m4:~/g", {"sha": sha, "xctestrun": "/g/x.xctestrun"})
    seen = []

    def rb(root, c, cmd=(), name="build", reuse=True, timeout_s=None, clean=False):
        seen.append((cmd[-1], clean))
        run = cmd[-1] == "test-without-building"
        return {"ok": not run, "results": [{"name": "t", "ok": not run, "stdout_tail": "Test crashed with signal ill.\n" if run else "", "stderr_tail": "", "exit_code": 0}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    r = check_tool.swift_tests(tmp_path, cfg, clean=True)
    assert seen[0] == ("build-for-testing", True) and r.get("crashed") is True and not r["ok"]


def test_a_symbol_not_found_in_the_derived_tree_rebuilds_clean_once_then_is_a_runner_fault(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    cfg = check_tool.Config(swift_tests=(BUILD[0], "-scheme", "S"), swift_test_target="T", build_remote="m4:~/g", build_remotes=("m4:~/g",))
    bad = "dyld: Symbol not found: _x\n  Referenced from: FicheroTests\n  Expected in: <UUID> /g/derived/Build/Products/Debug/Fichero.app/Contents/MacOS/Fichero.debug.dylib\n"
    seen = []

    def rb(root, c, cmd=(), name="build", reuse=True, timeout_s=None, clean=False):
        seen.append((cmd[-1], clean))
        run = cmd[-1] == "test-without-building"
        return {"ok": not run, "results": [{"name": "t", "ok": not run, "stdout_tail": bad if run else "", "stderr_tail": "", "exit_code": 1 if run else 0}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    r = check_tool.swift_tests(tmp_path, cfg)
    assert r["not_run"] and not r["ok"]
    assert [c for a, c in seen if a == "build-for-testing"] == [False, True], "one clean rebuild, then the runner fault stands"


def test_cases_already_on_base_reds_are_base_reds_without_a_base_run(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "base-reds.json").write_text(json.dumps({"A.one()": {"first_seen": 1, "line": "", "base": "c" * 40}, "B.two()": {"first_seen": 1, "plan": "ios-ui"}}))
    runs = []
    ok, out = train.against_base(["A.one()"], "RED", "c" * 40, lambda: runs.append(1) or {"ok": True})
    assert ok and not runs and "known reds" in out
    ok, out = train.against_base(["B.two()"], "RED", "d" * 40, lambda: runs.append(1) or {"ok": True})
    assert runs == [1] and not ok, "an entry of another test plan is not a base red here"
    runs.clear()
    ok, out = train.against_base(["A.one()"], "RED", "e" * 40, lambda: runs.append(1) or {"ok": True})
    assert runs == [1] and not ok, "an entry recorded on an older base is stale: the base runs, finds the case passing, and the red stands"
    assert "A.one()" not in json.loads((tmp_path / "base-reds.json").read_text()), "that base run cleared the fixed case"
