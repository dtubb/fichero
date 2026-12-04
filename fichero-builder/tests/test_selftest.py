"""builder.selftest (owner 2026-12-03: tests on the builder so we know it is working correctly): the landing machinery's rules,
each a bug seen on 2026-12-03. `builder selftest` runs this file."""
from __future__ import annotations

import subprocess
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal, queue, train
from test_train_queue import Trained, world  # noqa: F401 - the fixture

CFG = check_tool.Config(swift_tests=("xb", "test"), build_remote="imac:~/g", build_remotes=("local", "localhost:~/g", "imac:~/g"),
                        local_fallback=True, build_tree="/nonexistent/tree")


def _row(out: str, ok: bool = True, **kw) -> dict:
    return {"ok": ok, "skipped": False, "results": [{"name": "test", "ok": ok, "exit_code": 0 if ok else 65, "stdout_tail": out, "stderr_tail": "", **kw}]}


GREEN = _row("Executed 3 tests, with 0 failures")
ONE = replace(CFG, build_remotes=("imac:~/g",))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _remote(monkeypatch, up, tried: list):
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        tried.append(cfg.build_remote)
        return up(cfg.build_remote, cmd[-1]) if callable(up) else up.get(cfg.build_remote)
    monkeypatch.setattr(check_tool, "_remote_build", rb)


def test_a_swift_test_rung_runs_on_a_runner_never_on_this_mac_and_with_no_runner_is_not_run(state, monkeypatch):
    tried = []
    _remote(monkeypatch, {"imac:~/g": GREEN, "localhost:~/g": GREEN}, tried)
    r = check_tool.swift_tests(state, CFG)
    assert r["ok"] and tried == ["imac:~/g", "imac:~/g"], "neither `local` nor the localhost runner (the Pro) takes the Swift tests"
    tried.clear()
    r = check_tool.swift_tests(state, replace(CFG, build_remote="", build_remotes=("local",), local_fallback=False))
    assert r["not_run"] and not r["ok"] and tried == [], "no runner (and no [check].local_fallback): NOT RUN, never run here"


def test_the_probe_counts_a_fast_switched_background_session_of_the_ssh_user_as_usable(monkeypatch):
    out = {"text": b""}
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 1\n"
    row = check_tool.probe_runner("m4:~/g")
    assert row["gui"] is True and "background session" in row["gui_why"], "another user owns the console; the ssh user's own session is switched out"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 0\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is False, "no GUI session of the ssh user at all"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nowner owner 1 1\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is False, "the ssh user's own console session, locked"
    assert "launchctl print gui/" in check_tool.PROBE, "the probe reads the ssh user's GUI session"


@pytest.mark.parametrize("row", [GREEN | {"results": [{**GREEN["results"][0], "stdout_tail": "Executed 0 tests, with 0 failures"}]},
                                 _row("** TEST FAILED **\nExecuted 0 tests, with 0 failures", ok=False)])
def test_an_xcodebuild_run_that_executed_no_test_is_not_run_never_red_or_green(state, monkeypatch, row):
    _remote(monkeypatch, lambda h, action: GREEN if action == "build-for-testing" else row, [])
    r = check_tool.swift_tests(state, ONE)
    assert r["not_run"] and not r.get("failing") and "0 tests" in r["stdout_tail"]


@pytest.mark.parametrize("row", [_row("** TEST FAILED **\nExecuted 9 tests, with 1 failure", ok=False, timed_out=True),
                                 _row("** TEST FAILED **\nExecuted 9 tests, with 1 failure", ok=False, stderr_tail="error: No space left on device")])
def test_a_runner_timeout_or_full_disk_is_not_run_not_a_red(state, monkeypatch, row):
    _remote(monkeypatch, lambda h, action: GREEN if action == "build-for-testing" else row, [])
    assert check_tool.swift_tests(state, ONE)["not_run"]


def _repo(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    g = lambda *a: subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()  # noqa: E731
    (r / "harness.toml").write_text('[check]\nswift_tests = ["xb", "test"]\nbuild_remote = "imac:~/g"\n')
    (r / "a.swift").write_text("1\n")
    g("init", "-q", "-b", "integration"), g("add", "."), g("commit", "-qm", "base")
    base = g("rev-parse", "HEAD")
    (r / "a.swift").write_text("2\n")
    g("commit", "-qam", "step")
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(r), str(pinned)], check=True)
    return r, base, g("rev-parse", "HEAD"), pinned


@pytest.mark.parametrize("said", ["NOT RUN: xcodebuild executed 0 tests", "NOT RUN: every build runner is unreachable",
                                  "NOT RUN: the runner could not run the tests (not a test failure)"])
def test_a_not_run_swift_rung_holds_the_train_and_never_starts_a_bisect(state, monkeypatch, said):
    r, base, head, pinned = _repo(state)
    for name, fn in (("contract_types", lambda *a: None), ("swift_affected", lambda *a: ["S"]), ("routed", lambda cfg, *a, **k: cfg),
                     ("swift_tests", lambda *a, **k: {"ok": False, "skipped": False, "not_run": True, "stdout_tail": said, "results": []})):
        monkeypatch.setattr(check_tool, name, fn)
    _merge, rung, _for = train.real_runners(r, "integration", str(pinned), "t-1", base=base)
    cand, _bad = _merge([head])
    ok, _out = rung("swift-tests", cand)
    assert ok is None, "held: no verdict, so run_train cancels and every step waits again"
    res = train.run_train([{"key": "a/1", "head": head}, {"key": "b/1", "head": head}], merge=lambda heads: ("c", {}),
                          rung=lambda name, cand, only=(): (ok, said), rungs_for=lambda h: ["swift-tests"], tid="t1")
    assert res.result == "cancelled" and res.extra_runs == 0 and not res.back and not any("prefix" in b or "alone" in b for b in res.bisect)


def test_the_train_size_never_stays_at_one_while_four_green_steps_wait(world):  # noqa: F811
    t = Trained(*world, ["1", "2", "3", "4"], cfg=train.Cfg(min_steps=4))
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=100 + i)
    queue.save(lanes)
    queue.TRAIN_SIZE[0] = 1
    queue.train_when_due(t.fake.procs, None)
    assert len(t.trains[0]) > 1, t.trains


def test_a_paused_lane_still_lands_its_train_cleared_step(world):  # noqa: F811
    t = Trained(*world, ["1"])
    lands = []
    t.fake.procs.land_cleared = lambda lane, head, push, tid, key: lands.append(key) or (0, f"landed {head}")
    lanes = queue.load()
    lanes[0]["paused"] = True
    lanes[0]["steps"][0].update(state="done", head="h1", train_cleared="train-1", train_pos=0)
    queue.save(lanes)
    queue.tick(t.fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert lands == ["l1/1"] and queue.load()[0]["steps"][0]["state"] == "landed"
