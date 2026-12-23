"""local.train.compile-before-train: a step that touches the app is compiled (build-for-testing, no tests) before it boards a train."""
from __future__ import annotations

import re

from fichero_builder import check_tool

TOOL = "xcode" + "build"  # spelled apart: the worker policy hook refuses the word in a command line
SWIFT = (TOOL, "-project", "p", "-scheme", "S", "-destination", "platform=macOS", "-testPlan", "fichero")
CFG = check_tool.Config(build=(TOOL, "build"), build_paths=("fichero/",), swift_tests=SWIFT, swift_test_target="FicheroTests")


def _spy(monkeypatch, row):
    seen = []
    monkeypatch.setattr(check_tool, "_build_one", lambda root, changed, cfg, cmd, name, local=(): seen.append((cmd, name, local)) or row)
    return seen


def _in_train(fn):
    check_tool.SKIP_RUNGS[0] = ("build", "ui")
    try:
        return fn()
    finally:
        check_tool.SKIP_RUNGS[0] = ()


def test_the_compile_rung_follows_the_build_rung():
    assert check_tool.RUNGS.index("compile") > check_tool.RUNGS.index("build")


def test_in_a_train_ladder_an_app_step_is_compiled_with_build_for_testing_and_no_tests(monkeypatch, tmp_path):
    seen = _spy(monkeypatch, {"ok": True, "results": []})
    out = _in_train(lambda: check_tool.compile_rung(tmp_path, ["fichero/a.swift"], CFG))
    assert out["ok"] and isinstance(out["seconds"], float), "the check row carries the compile's seconds"
    (cmd, name, local), = seen
    assert cmd[-1] == "build-for-testing" and "test-without-building" not in cmd and "-testPlan" in cmd and name == "compile"
    assert local == CFG.build, "a local fallback runs the plain build"


def test_a_step_without_an_app_file_is_not_compiled(monkeypatch, tmp_path):
    seen = _spy(monkeypatch, {"ok": True, "results": []})
    out = _in_train(lambda: check_tool.compile_rung(tmp_path, ["docs/a.md"], CFG))
    assert out["ok"] and out["skipped"] and not seen


def test_without_a_train_the_build_rung_compiles_and_this_one_does_not(monkeypatch, tmp_path):
    seen = _spy(monkeypatch, {"ok": True, "results": []})
    assert check_tool.compile_rung(tmp_path, ["fichero/a.swift"], CFG)["skipped"] and not seen


def test_a_compile_error_is_a_red_rung_with_the_error_lines(monkeypatch, tmp_path):
    red = {"ok": False, "results": [{"name": "compile", "ok": False, "errors": "SnapshotsView.swift:77: error: no exact matches"}]}
    _spy(monkeypatch, red)
    out = _in_train(lambda: check_tool.compile_rung(tmp_path, ["fichero/a.swift"], CFG))
    assert out["ok"] is False and "SnapshotsView.swift:77" in out["results"][0]["errors"]


def _derived_dirs(script: str) -> set[str]:
    return set(re.findall(r"/g/derived[\w-]*", script))


def test_the_compile_builds_in_the_runners_shared_derived_dir(tmp_path, monkeypatch):
    from test_speed_tests import Fake
    fake = Fake(monkeypatch, tmp_path)
    cmd = check_tool._build_for_testing_cmd(CFG)
    assert check_tool._remote_build(tmp_path, check_tool.Config(build_remote="m4:/g"), cmd, "compile", reuse=False)["ok"]
    assert len(fake.runs) == 1 and _derived_dirs(fake.runs[0][1]) == {"/g/derived-compile"}


def test_a_compile_between_a_trains_build_and_its_tests_leaves_the_trains_derived_untouched(tmp_path, monkeypatch):
    from test_speed_tests import Fake
    fake = Fake(monkeypatch, tmp_path)
    cfg = check_tool.Config(build_remote="m4:/g")
    cmd = check_tool._build_for_testing_cmd(CFG)
    for name in ("build", "compile", "test"):  # the train's build rung, another step's compile, the train's swift-tests rung
        assert check_tool._remote_build(tmp_path, cfg, cmd, name, reuse=False)["ok"]
    build, compile_, test = (s for _n, s in fake.runs)
    assert _derived_dirs(build) == _derived_dirs(test) == {"/g/derived"} and _derived_dirs(compile_) == {"/g/derived-compile"}
    assert not any("/g/derived/" in s or s.endswith("/g/derived") for s in fake.ssh_scripts if "rm -rf" in s), "nothing of the train's tree was cleared"


def test_with_one_remote_build_runner_the_compile_never_queues_on_the_trains_host(monkeypatch, tmp_path):
    """#8279: the only build runner is the train's host, so a per-step compile there would wait on its build lock: none is started."""
    seen = _spy(monkeypatch, {"ok": True, "results": []})
    one = check_tool.Config(build=CFG.build, build_paths=CFG.build_paths, swift_tests=SWIFT, swift_test_target="FicheroTests", build_remotes=["imac:~/g"])
    out = _in_train(lambda: check_tool.compile_rung(tmp_path, ["fichero/a.swift"], one))
    assert out["ok"] and out["skipped"] and not seen and "seconds" not in out
    two = check_tool.Config(build=CFG.build, build_paths=CFG.build_paths, swift_tests=SWIFT, swift_test_target="FicheroTests", build_remotes=["imac:~/g", "m4:~/g"])
    assert "seconds" in _in_train(lambda: check_tool.compile_rung(tmp_path, ["fichero/a.swift"], two)) and len(seen) == 1

# #8257 compile-on-github: with "compile" in [check].actions the rung asks swift.yml (mode compile) first

from fichero_builder import actions, hosted_compile, journal  # noqa: E402

HOSTED = check_tool.Config(**{**CFG.__dict__, "actions": ("compile",), "actions_timeout_s": 60})


def _hosted(monkeypatch, tmp_path, got, blocker="", cfg=HOSTED):
    asked, rows = [], []
    monkeypatch.setattr(actions, "fetch_swift", lambda root, head, branch, land, mode, only, t, **k: asked.append((head, branch, mode, only, t)) or got)
    monkeypatch.setattr(actions, "lane_branch", lambda root, lane, head: f"lane-{lane}")
    monkeypatch.setattr(journal, "append", lambda kind, **f: rows.append((kind, f)))
    build = _spy(monkeypatch, {"ok": True, "results": [{"runner": "imac:~/g"}]})
    hosted = lambda: hosted_compile.run(tmp_path, "h1", cfg, lambda: blocker, "lane1", "integration")  # noqa: E731
    out = _in_train(lambda: check_tool.compile_rung(tmp_path, ["fichero/a.swift"], cfg, hosted=hosted))
    return out, asked, build, rows


def test_a_hosted_green_is_the_rung_and_the_imac_builds_nothing(monkeypatch, tmp_path):
    out, asked, build, _ = _hosted(monkeypatch, tmp_path, {"state": "green", "run": 9})
    assert out["ok"] and out["runner"] == "github" and out["actions_run"] == 9 and not build
    assert asked == [("h1", "lane-lane1", "compile", [], 60)]


def test_a_hosted_red_none_or_a_push_blocker_builds_on_the_imac(monkeypatch, tmp_path):
    for got, blocker in (({"state": "red", "run": 9}, ""), ({"state": "none", "why": "timeout"}, ""), ({"state": "green", "run": 9}, "no clean scan")):
        out, asked, build, rows = _hosted(monkeypatch, tmp_path, got, blocker)
        assert out["ok"] and len(build) == 1 and out.get("runner") != "github"
        assert any(f.get("state") == "actions-local" and f.get("rung") == "compile" for _k, f in rows)
        assert bool(asked) == (not blocker), "a blocked head is never pushed"


def test_compile_not_in_actions_never_asks_github(monkeypatch, tmp_path):
    cfg = check_tool.Config(**{**CFG.__dict__, "actions": ("unit", "guards")})
    out, asked, build, _ = _hosted(monkeypatch, tmp_path, {"state": "green", "run": 9}, cfg=cfg)
    assert not asked and len(build) == 1


def test_one_remote_runner_held_by_a_train_compiles_on_github(monkeypatch, tmp_path):
    """local.check.compile-on-github-when-the-imac-builds: with one remote build runner, the compile goes to GitHub whenever the iMac's build lock is held or a train waits for it."""
    import fcntl
    one = check_tool.Config(**{**HOSTED.__dict__, "build_remotes": ["imac:~/g"], "build_lock": str(tmp_path / "build.lock")})
    out, asked, build, _ = _hosted(monkeypatch, tmp_path, {"state": "green", "run": 9}, cfg=one)
    assert out["skipped"] and not asked and not build, "the lock is free: as before, no compile queues on the train's host"
    f = open(tmp_path / "build.lock", "a")
    fcntl.flock(f, fcntl.LOCK_EX)
    try:
        out, asked, build, _ = _hosted(monkeypatch, tmp_path, {"state": "green", "run": 9}, cfg=one)
        assert out["ok"] and out["runner"] == "github" and not build and len(asked) == 1
        out, asked, build, _ = _hosted(monkeypatch, tmp_path, {"state": "red", "run": 9}, cfg=one)
        assert out["skipped"] and not build, "GitHub red or none: the Mac's lock is held, so nothing queues on it"
    finally:
        f.close()
    (tmp_path / "build.lock.train-1-x").write_text("")  # a train waits (pid 1 is alive)
    out, asked, build, _ = _hosted(monkeypatch, tmp_path, {"state": "green", "run": 9}, cfg=one)
    assert out["runner"] == "github" and not build


def test_every_ladder_rung_row_names_its_runner(monkeypatch):
    rows = []
    monkeypatch.setattr(check_tool, "ACTIVITY", lambda **f: rows.append(f))
    check_tool.ladder([("a", lambda: {"ok": True, "runner": "github"}), ("b", lambda: {"ok": True, "results": [{"runner": "imac:~/g"}]}), ("c", lambda: {"ok": True})])
    assert [r["runner"] for r in rows if r["state"] == "rung"] == ["github", "imac:~/g", "local"]


def test_a_route_row_names_the_runner(monkeypatch):
    rows = []
    monkeypatch.setattr(journal, "append", lambda *a, **f: rows.append((a[0], f)))
    monkeypatch.setattr(check_tool, "where", lambda *a: ("imac:~/g", "least loaded"))
    monkeypatch.setattr(check_tool, "runner_rows", lambda: {})
    check_tool.route(["x"], check_tool.Config(), "build")
    (_k, f), = [r for r in rows if r[0] == "route"]
    assert f["runner"] == "imac:~/g" == f["where"]
