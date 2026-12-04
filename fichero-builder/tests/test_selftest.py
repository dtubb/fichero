"""builder.selftest (owner 2026-12-03: tests on the builder so we know it is working correctly): the landing machinery's rules,
each a bug seen on 2026-12-03. `builder selftest` runs this file."""
from __future__ import annotations

import subprocess
from dataclasses import replace

import pytest

from fichero_builder import check_tool, console, journal, queue, train, watchdog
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


NOW = 1_800_000_000.0


def _at(ago: float, event: str, **kw) -> dict:
    from datetime import datetime
    return {"ts": datetime.fromtimestamp(NOW - ago).isoformat(timespec="seconds"), "event": event, **kw}


def _lanes(*states, feed="", **kw) -> list:
    return [{"id": f"l{i}", "cursor": 0, "feed": feed, "steps": [{"step": "1", "state": st, **kw}]} for i, st in enumerate(states)]


def _hits(rows, lanes=(), size=0) -> dict:
    return {h["metric"]: h["number"] for h in watchdog.velocity(rows, list(lanes), size, NOW)}


@pytest.mark.parametrize("row", [_at(600, "check", state="swift-tests", rung="swift-tests", runner="local", tests=3, ok=True),
                                 _at(600, "check", state="build-remote", rung="build", runner="localhost:~/g", ok=True),
                                 _at(600, "route", kind="swift-tests", where="local")])
def test_velocity_names_a_swift_build_or_test_on_this_mac_in_the_last_hour(row):
    assert _hits([row])["swift-on-this-mac"] == 1
    assert "swift-on-this-mac" not in _hits([{**row, "runner": "imac:~/g", "where": "imac:~/g"}])
    assert "swift-on-this-mac" not in _hits([{**row, "ts": _at(3700, "-")["ts"]}])


@pytest.mark.parametrize("row", [_at(600, "check", state="not-run", rung="swift-tests", reason=check_tool.ZERO_TESTS),
                                 _at(600, "check", state="swift-tests", rung="swift-tests", runner="imac:~/g", tests=0, ok=True)])
def test_velocity_names_a_swift_run_that_executed_no_test(row):
    assert _hits([row])["swift-zero-tests"] == 1
    assert "swift-zero-tests" not in _hits([_at(600, "check", state="swift-tests", rung="swift-tests", runner="imac:~/g", tests=3, ok=True)])


def test_velocity_names_steps_waiting_to_land_with_no_train_for_20_min():
    waiting = _lanes("train", train_since=NOW - 7200)
    assert _hits([_at(1800, "train", id="t1", result="green")], waiting)["train-stalled"] == 30
    assert "train-stalled" not in _hits([_at(600, "train", id="t1", result="green")], waiting)
    assert "train-stalled" not in _hits([_at(1800, "train", id="t1", result="green")], _lanes("train", train_since=NOW - 300))
    assert "train-stalled" not in _hits([_at(1800, "train", id="t1", result="green")], _lanes("train", train_id="t2"))  # a train runs


def test_velocity_names_a_train_size_of_one_with_four_steps_waiting():
    assert _hits([], _lanes("train", "train", "train", "train"), size=1)["train-size-one"] == 4
    assert "train-size-one" not in _hits([], _lanes("train", "train", "train", "train"), size=2)
    assert "train-size-one" not in _hits([], _lanes("train", "train", "train"), size=1)


def test_velocity_names_an_imac_or_m4_runner_idle_while_five_steps_wait():
    idle = [_at(a, "runner", runner=r, reachable=True, cores=10, load=0.5) for a in (3000, 600) for r in ("imac:~/g", "m4:~/g", "local")]
    five = _lanes("done", "done", "train", "train", "train", train_since=NOW)
    assert _hits(idle, five) == {"runner-idle:imac:~/g": 0.05, "runner-idle:m4:~/g": 0.05}
    assert _hits(idle, five[1:]) == {}
    assert _hits([{**r, "load": 8.0} for r in idle], five) == {}


def test_velocity_names_a_landed_rate_below_half_the_day_before():
    landed = lambda ago: _at(ago, "queue", lane="l", step="1", state="landed")  # noqa: E731
    before = [landed(6 * 3600 + 3600 * i + 60) for i in range(24)]  # 1 an hour over the 24 h before the last 6
    assert _hits(before + [landed(600), landed(7200)])["landed-rate"] == 0.33
    assert "landed-rate" not in _hits(before + [landed(600 + 3000 * i) for i in range(6)])


def test_velocity_names_more_than_three_open_sessions_writing_no_step():
    assert _hits([], _lanes("done", "done", "blocked", "queued", feed="pane"))["idle-sessions"] == 4
    assert "idle-sessions" not in _hits([], _lanes("done", "done", "blocked", "sent", feed="pane"))
    assert "idle-sessions" not in _hits([], _lanes("done", "done", "blocked", "queued"))


def test_the_velocity_check_writes_a_row_each_run_and_alerts_once_per_new_set_of_rules(state):
    alerts = []
    say = lambda why: alerts.append(why) or f"a{len(alerts)}"  # noqa: E731
    on_mac = [_at(600, "route", kind="swift-tests", where="local")]
    for _ in range(2):
        watchdog.velocity_check([], on_mac + journal.read(), 0, NOW, alert=say)
    assert len(alerts) == 1 and "swift-on-this-mac 1" in alerts[0] and watchdog.RULES["swift-on-this-mac"] in alerts[0]
    zero = [_at(600, "check", state="not-run", rung="swift-tests", reason=check_tool.ZERO_TESTS)]
    watchdog.velocity_check([], on_mac + zero + journal.read(), 0, NOW, alert=say)
    assert len(alerts) == 2 and "swift-zero-tests 1" in alerts[1]
    watchdog.velocity_check([], journal.read(), 0, NOW, alert=say)
    assert len(alerts) == 2
    assert [sorted(h["metric"] for h in r["hits"]) for r in journal.read() if r["event"] == "velocity"] == \
        [["swift-on-this-mac"], ["swift-on-this-mac"], ["swift-on-this-mac", "swift-zero-tests"], []]


def test_the_loop_runs_the_velocity_check_once_every_ten_minutes(world, monkeypatch):  # noqa: F811
    t = Trained(*world, ["1"])
    clock = world[1]
    monkeypatch.setattr(queue, "VELOCITY_AT", [0.0])
    t.fake.procs.watchdog = lambda lanes: []
    for dt in (0, 60, 600):
        clock.t += dt
        queue.tick(t.fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert sum(1 for r in journal.read() if r["event"] == "velocity") == 2


def test_the_console_shows_the_velocity_checks_last_run(tmp_path):
    hit = {"metric": "train-size-one", "number": 4, "rule": watchdog.RULES["train-size-one"]}
    rows = [_at(1200, "velocity", hits=[]), _at(60, "velocity", hits=[hit])]
    st = console.api_status(rows, [], now=NOW, commit=lambda wt: ("", 0))
    assert st["velocity"] == {"ts": rows[-1]["ts"], "hits": [hit]}
    assert console.api_status([], [], now=NOW, commit=lambda wt: ("", 0))["velocity"] is None


@pytest.mark.parametrize("rc, rows, want", [(0, [], 0), (1, [], 1), (0, "on-mac", 1)])
def test_builder_selftest_runs_this_file_and_a_dry_velocity_pass_exit_one_on_a_red_or_a_hit(state, monkeypatch, capsys, rc, rows, want):
    from fichero_builder import __main__ as cli

    monkeypatch.setattr(queue, "MEMORY_READ", [True])
    monkeypatch.setattr(queue, "TRAIN_SIZE", [0])
    if rows:
        journal.append("route", kind="swift-tests", where="local")
    ran = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: ran.append(argv) or subprocess.CompletedProcess(argv, rc))
    assert cli.main(["selftest", "--state", str(journal.STATE)]) == want
    assert ran and ran[0][1:3] == ["-m", "pytest"] and ran[0][3].endswith("tests/test_selftest.py")
    assert not [r for r in journal.read() if r["event"] in ("velocity", "alert")], "a dry pass writes nothing"
    out = capsys.readouterr().out
    assert ("swift-on-this-mac 1" in out) == bool(rows)
