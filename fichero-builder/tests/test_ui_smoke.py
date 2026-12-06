"""#7205, the harness check spec's train rungs: a ui-smoke rung runs a named UI smoke set on a runner whose ssh user's console is
unlocked (check_tool.routed gui=True); no such runner is NOT RUN (held, never green); one retry for a flaky launch."""
from __future__ import annotations

import subprocess
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal, train

SMOKE = ("FicheroUITests/SidebarRenameUITests", "FicheroUITests/SearchWithInspectorClosedUITests")
CFG = check_tool.Config(build=("xb", "-scheme", "S", "build"), ui_smoke=SMOKE, build_remote="imac:~/g", build_remotes=("imac:~/g", "m4:~/g"),
                        remote="imac:~/g", remotes=("imac:~/g", "m4:~/g"))
GREEN = "Executed 5 tests, with 0 failures (0 unexpected)\n** TEST SUCCEEDED **"
COULD_NOT = "Could not launch Fichero: Launchd job spawn failed\n** TEST EXECUTE FAILED **"


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _row(name, **kw):
    return {"runner": name, "reachable": True, "cores": 10, "load": 1.0, "free_ram_gb": 10.0, "free_gb": 50.0, "swap_mb": 0.0, **kw}


def _fake(monkeypatch, outs: list, runs: list):
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        runs.append((cfg.build_remote, cmd, name, timeout_s))
        ok, tail = outs.pop(0)
        return {"ok": ok, "skipped": False, "results": [{"name": "ui", "ok": ok, "exit_code": 0 if ok else 65, "stdout_tail": tail, "stderr_tail": ""}]}
    monkeypatch.setattr(check_tool, "_remote_build", rb)
    monkeypatch.setattr(check_tool, "routed", lambda cfg, argv, kind, gui=False: replace(cfg, build_remote="imac:~/g", build_remotes=("imac:~/g",)))


def test_the_smoke_set_runs_as_only_testing_on_the_routed_gui_runner_within_the_budget(state, monkeypatch):
    runs = []
    _fake(monkeypatch, [(True, GREEN)], runs)
    out = check_tool.ui_smoke(state, CFG, 900)
    assert out["ok"] and not out.get("not_run") and "5 tests" in out["stdout_tail"]
    (host, cmd, name, limit), = runs
    assert host == "imac:~/g" and cmd[-1] == "test" and name == "ui"
    assert [a for a in cmd if a.startswith("-only-testing:")] == [f"-only-testing:{t}" for t in SMOKE]
    assert limit <= CFG.ui_smoke_budget_s == 600


def test_no_runner_with_an_unlocked_console_is_not_run_and_runs_nothing(state, monkeypatch):
    for n in ("imac:~/g", "m4:~/g"):
        journal.append("runner", **_row(n, gui=False, gui_why="the screen is locked"))
    ran = []
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: ran.append(a))
    out = check_tool.ui_smoke(state, CFG, 900)
    assert out["not_run"] and not out["ok"] and out.get("held") and "no build runner fits" in out["stdout_tail"] and ran == []
    assert any(x.get("state") == "not-run" and x.get("rung") == "ui-smoke" for x in journal.read())


def test_a_flaky_launch_is_retried_once_and_two_are_not_run(state, monkeypatch):
    runs = []
    _fake(monkeypatch, [(False, COULD_NOT), (True, GREEN)], runs)
    assert check_tool.ui_smoke(state, CFG, 900)["ok"] and len(runs) == 2
    runs.clear()
    _fake(monkeypatch, [(False, COULD_NOT), (False, COULD_NOT)], runs)
    out = check_tool.ui_smoke(state, CFG, 900)
    assert out["not_run"] and not out["ok"] and len(runs) == 2 and "Could not launch" in out["stdout_tail"]


def test_a_real_red_is_red_without_a_retry_and_a_zero_test_green_is_not_run(state, monkeypatch):
    runs = []
    _fake(monkeypatch, [(False, "Test Case '-[UI.A testB]' failed (1.0 seconds).\nExecuted 3 tests, with 1 failure (0 unexpected)\n** TEST FAILED **")], runs)
    out = check_tool.ui_smoke(state, CFG, 900)
    assert not out["ok"] and not out.get("not_run") and "UI.A testB" in out["stdout_tail"] and len(runs) == 1
    _fake(monkeypatch, [(True, "** TEST SUCCEEDED **"), (True, "** TEST SUCCEEDED **")], runs)
    out = check_tool.ui_smoke(state, CFG, 900)
    assert out["not_run"] and not out["ok"]


def test_no_smoke_set_skips_and_the_key_loads(tmp_path):
    assert check_tool.ui_smoke(tmp_path, replace(CFG, ui_smoke=()), 900)["skipped"]
    (tmp_path / "harness.toml").write_text('[check]\nui_smoke = ["A/B"]\nui_smoke_budget_s = 300\n')
    c = check_tool.load(tmp_path)
    assert c.ui_smoke == ("A/B",) and c.ui_smoke_budget_s == 300


def test_the_train_runs_ui_smoke_with_swift_when_configured_and_holds_on_not_run(tmp_path, monkeypatch):
    assert "ui-smoke" in train.names_for(["fichero/x.swift"], ("fichero/",), lambda f: False, ui_smoke=True)
    assert "ui-smoke" not in train.names_for(["fichero/x.swift"], ("fichero/",), lambda f: False)
    assert "ui-smoke" not in train.names_for(["a.py"], ("fichero/",), lambda f: False, ui_smoke=True)
    assert "ui-smoke" in train.SWIFT_CHAIN
    res = train.run_train([{"key": "a", "head": "h1"}], merge=lambda heads: ("c", {}),
                          rung=lambda name, cand, only=(): (None, "NOT RUN: x") if name == "ui-smoke" else (True, "ok"),
                          rungs_for=lambda h: ["unit", "ui-smoke"], tid="t1")
    assert res.result == "swift-held" and res.again == ["a"] and not res.back


def test_a_ui_smoke_red_searches_the_swift_steps_alone_never_by_prefix_and_none_alone_sends_none_back():
    seen = []

    def run(bad):
        def rung(name, cand, only=()):
            seen.append((name, cand))
            return (not (name == "ui-smoke" and bad(cand)), "RED: ui-smoke: 3 tests, 1 failed" if name == "ui-smoke" and bad(cand) else "ok")
        return train.run_train([{"key": f"l/{h}", "head": h} for h in "abc"], merge=lambda heads: ("+".join(heads), {}), rung=rung,
                               rungs_for=lambda heads: ["unit", "ui-smoke"], tid="t", touches_swift=lambda h: h in {"b", "c"})
    r = run(lambda cand: cand == "c" or cand == "a+b+c")  # c fails alone
    assert set(r.back) == {"l/c"} and "a" not in [c for n, c in seen if n == "ui-smoke"] and not any("prefix" in b for b in r.bisect), "no prefix run"
    seen.clear()
    r = run(lambda cand: cand == "a+b+c")  # only together
    assert not r.back and r.result == "unresolved" and not any("prefix" in b for b in r.bisect) and "a" not in [c for n, c in seen if n == "ui-smoke"]


def _train_rung(tmp_path, monkeypatch, calls, base_failing, cand_failing=("UI.A/testB",)):
    """The real train rung over a fake ui_smoke: red on the candidate, and on the base with `base_failing`."""
    r = tmp_path / "r"
    r.mkdir(parents=True)

    def g(*a):
        return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
    (r / "harness.toml").write_text('[check]\nui_smoke = ["FicheroUITests/A"]\nbuild_remote = "imac:~/g"\n')
    g("init", "-q", "-b", "integration")
    g("add", ".")
    g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(r), str(pinned)], check=True)
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")

    def smoke(tree, cfg, timeout_s=None, only=()):
        calls.append(tuple(only))
        failing = list(cand_failing if len(calls) == 1 else base_failing)
        return {"ok": not failing, "skipped": False, "stdout_tail": "RED: ui-smoke", "stderr_tail": "", "results": [], "failing": failing}
    monkeypatch.setattr(check_tool, "ui_smoke", smoke)
    return train.real_runners(r, "integration", str(pinned), "t-1", base=base)[1], base


def test_a_ui_smoke_case_red_on_the_base_too_holds_the_train_and_a_green_base_leaves_the_red(tmp_path, monkeypatch):
    calls = []
    rung, base = _train_rung(tmp_path, monkeypatch, calls, ["UI.A/testB", "UI.C/testD"])
    ok, said = rung("ui-smoke", base)
    assert ok is None and "red on the base" in said and "no step is sent back" in said and len(calls) == 2
    assert rung.facts.last.get("base_red") is True, "the train reads it as a BaseRed"
    calls.clear()
    rung, base = _train_rung(tmp_path / "2", monkeypatch, calls, [])
    assert rung("ui-smoke", base)[0] is False and len(calls) == 2
    calls.clear()
    rung, base = _train_rung(tmp_path / "3", monkeypatch, calls, ["UI.Z/testZ"])
    assert rung("ui-smoke", base)[0] is False, "the base's red is another case: the candidate's red stands"


def test_a_search_run_of_ui_smoke_covers_only_the_suites_of_the_failing_cases(state, monkeypatch):
    runs = []
    _fake(monkeypatch, [(True, GREEN)], runs)
    check_tool.ui_smoke(state, CFG, 900, ["FicheroUITests.SidebarRenameUITests/testX"])
    assert [a for a in runs[0][1] if a.startswith("-only-testing:")] == ["-only-testing:FicheroUITests/SidebarRenameUITests"]


def test_the_ui_smoke_base_run_is_kept_per_base_sha_so_a_second_red_probe_does_not_run_it_again(tmp_path, monkeypatch):
    calls = []
    rung, base = _train_rung(tmp_path, monkeypatch, calls, ["UI.A/testB"])
    assert rung("ui-smoke", base)[0] is None and len(calls) == 2  # the candidate, then the base
    assert rung("ui-smoke", base)[0] is None and len(calls) == 3, "the second probe runs the candidate only: the base's cases are kept"
    assert list((tmp_path / "s").glob("ui-smoke-base-*.json")), "kept beside the swift-tests record"
