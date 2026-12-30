"""velocity-fix tip-full-swift-nightly: the nightly's tip run of every Swift plan and the whole server suite. Fake runner, fake clock."""
from __future__ import annotations

import json

import pytest

from fichero_builder import journal, nightly, queue, tip_full

SWIFT_RED = "Test Case '-[FooTests testA]' failed (0.1 seconds).\nExecuted 12 tests, with 1 failures\n"
SWIFT_GREEN = "Executed 30 tests, with 0 failures\n"
PYTEST_RED = "FAILED tests/unit/test_x.py::test_a - assert 0\n1 failed, 99 passed in 5.00s\n"


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    added = []
    monkeypatch.setattr(queue, "add", lambda *a, **k: added.append(a))
    return added


def _clock():
    t = iter(range(0, 10000, 7))
    return lambda: next(t)


def test_each_plan_runs_once_on_the_tip_and_has_one_journal_row(state):
    seen = []

    def runner(plan, sha, night):
        seen.append((plan, sha))
        return 0, SWIFT_GREEN if plan != tip_full.SERVER else "100 passed in 5.00s\n"
    rows = tip_full.run(runner, "abc1234567", "2026-12-10", "/wt", _clock())
    assert [p for p, _ in seen] == ["mac-unit", "mac-ui", "ios-unit", "ios-ui", "server"] and {s for _, s in seen} == {"abc1234567"}
    assert rows["mac-unit"]["tests"] == 30 and rows["server"]["tests"] == 100 and rows["mac-ui"]["seconds"] == 7
    assert [r["plan"] for r in journal.read() if r["event"] == "tip-full"] == list(tip_full.PLANS) and not state
    assert tip_full.line(rows["mac-unit"]).endswith("30 tests, 0 failed, 7 s")


def test_a_new_red_case_is_kept_with_plan_and_sha_and_one_step_per_suite_is_queued(state):
    def runner(plan, sha, night):
        return {"mac-ui": (1, SWIFT_RED), "server": (1, PYTEST_RED)}.get(plan, (0, SWIFT_GREEN))
    rows = tip_full.run(runner, "abc1234567", "2026-12-10", "/wt", _clock())
    reds = json.loads((journal.STATE / "base-reds.json").read_text())
    assert reds["-[FooTests testA]"]["plan"] == "mac-ui" and reds["-[FooTests testA]"]["base"] == "abc1234567"
    srv = json.loads((journal.STATE / "pytest-base-reds.json").read_text())
    assert srv["tests/unit/test_x.py::test_a"]["plan"] == "server"
    assert [a[0] for a in state] == ["base-reds-now", "base-reds-now"] and rows["mac-ui"]["failed"] == 1 and len(rows["mac-ui"]["steps"]) == 1
    brief = next(journal.STATE.joinpath("base-reds-now").glob("*mac-ui*")).read_text()
    assert "mac-ui" in brief and "abc123456" in brief and "-[FooTests testA]" in brief


def test_a_case_already_on_the_list_queues_nothing_and_one_suite_is_one_step(state):
    def runner(plan, sha, night):
        two = "Test Case '-[FooTests testA]' failed (1 s).\nTest Case '-[FooTests testB]' failed (1 s).\n"
        return (1, two) if plan == "ios-unit" else (0, SWIFT_GREEN)
    tip_full.run(runner, "aaa", "n1", "/wt", _clock())
    assert len(state) == 1 and "testA" in open(next(journal.STATE.joinpath("base-reds-now").glob("*"))).read()
    state.clear()
    tip_full.run(runner, "bbb", "n2", "/wt", _clock())
    assert state == []


def test_a_runner_that_cannot_run_is_a_red_row_never_a_skipped_plan(state):
    def runner(plan, sha, night):
        raise OSError("ssh down")
    rows = tip_full.run(runner, "aaa", "n1", "/wt", _clock())
    assert set(rows) == set(tip_full.PLANS) and all(r["failed"] == 1 and r["rc"] == 1 for r in rows.values())


def test_the_nightly_runs_the_tip_beside_its_parts_and_a_red_tip_does_not_make_the_night_red(state):
    cfg = nightly.Cfg((22, 0), (0, 0), "m4", "local", "local", "dev", 14336)
    ok = lambda s: (0, "ok")  # noqa: E731
    r = nightly.Runners(head=lambda: "s", check=ok, dmg=ok, smoke=ok, publish=ok, text=lambda m: None, test_list=lambda s: "t",
                        tip=lambda p, s, n: (1, SWIFT_RED), tree="/wt")
    assert nightly.run_night(cfg, r, "abc1234567", "2026-12-10", lambda m: pytest.fail(m)) is True
    assert len([x for x in journal.read() if x["event"] == "tip-full"]) == 5
    assert any("tip-full mac-unit" in ln for ln in nightly.status(journal.read()))


def test_a_tip_runner_that_blocks_never_holds_the_publish(state):
    import threading
    cfg = nightly.Cfg((22, 0), (0, 0), "m4", "local", "local", "dev", 14336)
    gate, published = threading.Event(), []
    ok = lambda s: (0, "ok")  # noqa: E731

    def publish(s):
        published.append(1)
        gate.set()  # the tip runner is released only once the publish has run
        return 0, "ok"

    def tip(plan, s, n):
        assert gate.wait(10), "the publish never ran while the tip runner was blocked"
        return 0, SWIFT_GREEN
    r = nightly.Runners(head=lambda: "s", check=ok, dmg=ok, smoke=ok, publish=publish, text=lambda m: None, test_list=lambda s: "t", tip=tip, tree="/wt")
    assert nightly.run_night(cfg, r, "abc1234567", "2026-12-10", lambda m: pytest.fail(m)) is True and published == [1]
    assert len([x for x in journal.read() if x["event"] == "tip-full"]) == 5, "the night's process waits for the tip run at its very end"


def test_the_nightly_whole_swift_runs_on_github_and_files_a_step_on_red(state):
    seen = []
    red = "Test Case '-[BarTests testZ]' failed (0.1 seconds).\nExecuted 40 tests, with 1 failures\n"

    def hosted(sha, night):
        seen.append((sha, night))
        return "red", "77", red
    row = tip_full.run_hosted(hosted, "abc1234567", "2026-12-10", "/wt", _clock())
    assert seen == [("abc1234567", "2026-12-10")] and row["plan"] == tip_full.GITHUB and row["failed"] == 1 and row["run"] == "77"
    assert [a[0] for a in state] == ["base-reds-now"] and len(row["steps"]) == 1
    assert "-[BarTests testZ]" in next(journal.STATE.joinpath("base-reds-now").glob("*github*")).read_text()
    assert json.loads((journal.STATE / "base-reds.json").read_text())["-[BarTests testZ]"]["plan"] == tip_full.GITHUB
    state.clear()
    green = tip_full.run_hosted(lambda s, n: ("green", "78", ""), "def", "2026-12-11", "/wt", _clock())
    assert green["failed"] == 0 and state == []
    none = tip_full.run_hosted(lambda s, n: ("none", "", "Actions not usable"), "ghi", "2026-12-12", "/wt", _clock())
    assert none["failed"] == 1 and none["rc"] == 1 and state == [], "GitHub not answering is a red row, not a test to fix"
    assert [r["plan"] for r in journal.read() if r["event"] == "tip-full"] == [tip_full.GITHUB] * 3


def test_github_failing_mid_fetch_is_one_failed_row_and_no_step(state):
    import subprocess
    from fichero_builder import ci

    for exc in (ci.Down("gh api down"), subprocess.TimeoutExpired("gh run view", 120)):
        def hosted(sha, night, exc=exc):
            raise exc
        row = tip_full.run_hosted(hosted, "abc1234567", "2026-12-10", "/wt", _clock())
        assert row["plan"] == tip_full.GITHUB and row["failed"] == 1 and row["rc"] == 1 and row["steps"] == [] and state == []


def test_a_red_run_whose_failed_log_is_empty_is_one_failed_row_and_no_step(state):
    row = tip_full.run_hosted(lambda sha, night: ("red", "9", ""), "abc1234567", "2026-12-10", "/wt", _clock())
    assert row["plan"] == tip_full.GITHUB and row["failed"] == 1 and row["steps"] == [] and state == []
    assert "failed log not had" in row["detail"]


def test_the_hosted_swift_runs_beside_the_parts_and_never_makes_the_night_red(state):
    cfg = nightly.Cfg((22, 0), (0, 0), "m4", "local", "local", "dev", 14336)
    ok = lambda s: (0, "ok")  # noqa: E731
    r = nightly.Runners(head=lambda: "s", check=ok, dmg=ok, smoke=ok, publish=ok, text=lambda m: None, test_list=lambda s: "t",
                        hosted_swift=lambda s, n: ("red", "5", SWIFT_RED), tree="/wt")
    assert nightly.run_night(cfg, r, "abc1234567", "2026-12-10", lambda m: pytest.fail(m)) is True
    assert [x["plan"] for x in journal.read() if x["event"] == "tip-full"] == [tip_full.GITHUB]


def test_the_nightly_runs_every_swift_plan_whole_with_no_selection_by_reach():
    """#8600 swift-by-reach: a train runs the suites its diff reaches; the nightly's plans run whole, every suite of every plan."""
    for plan, test_plan, _dest in tip_full.SWIFT_PLANS:
        line = tip_full.shell(plan, "/t", "/r.xcresult")
        assert f"-testPlan {test_plan}" in line and line.rstrip().endswith("test 2>&1")
        assert "-only-testing" not in line and "-skip-testing" not in line
