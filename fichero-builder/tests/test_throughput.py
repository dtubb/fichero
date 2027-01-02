"""local.throughput.before-after-report and local.throughput.a-train-row-says-why (#7762): the report on a fixture journal cut from
the builder Mac's journal, 2026-12-10 to 2026-12-14 21:27 (the rows the report reads, slimmed to the fields it reads)."""
from __future__ import annotations

import gzip
import json
import types
from pathlib import Path

import pytest

from fichero_builder import journal, throughput, train

FIX = Path(__file__).parent / "fixtures" / "throughput-20261210-14.jsonl.gz"


@pytest.fixture
def state(tmp_path, monkeypatch):
    st = tmp_path / "s"
    st.mkdir()
    monkeypatch.setattr(journal, "STATE", st)
    with gzip.open(FIX, "rt") as f:
        rows = [json.loads(x) for x in f]
    # one rotated day (local.lean.journal-is-small) and the rest in journal.jsonl: the report reads both
    (st / "journal-2026-12-10.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if r["ts"].startswith("2026-12-10")))
    (st / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if not r["ts"].startswith("2026-12-10")))
    return st


def test_the_fixture_prints_the_baseline_column(state):
    c = throughput.window("2026-12-10", "2026-12-15")
    w = c["window"]
    assert w["landed"] == 26.8 and w["trains"] == 46.0 and w["green_pct"] == 44
    assert w["steps_per_train"] == 1.41, "164 of 230 carried one (the plan's 1.37 is a slip: the mean of its own formula is 1.41)"
    assert round(w["sends"], 1) == 3.4 and round(w["checks"], 1) == 2.6
    assert (w["restarts"], w["cut_checks"], w["drain_min"]) == (24, 9, 130), "the plan's restart cost"
    assert [c["days"][d]["landed"] for d in sorted(c["days"])] == [34, 21, 20, 36, 23]
    assert sum(c["results"].values()) == 230 and c["results"]["green"] == 102
    out = throughput.text(c)
    assert "window" in out and "26.8" in out and "arithmetic: 46.0 trains a day" in out


def test_against_prints_two_windows_and_the_change(state, capsys):
    a = types.SimpleNamespace(since="2026-12-10", until="2026-12-12", against=["2026-12-12", "2026-12-15"], json=False, issues=False)
    assert throughput.main(a) == 0
    out = capsys.readouterr().out
    assert "landed" in out and "change" in out
    a.json = True
    throughput.main(a)
    d = json.loads(capsys.readouterr().out)
    assert d["first"]["window"]["landed"] == 27.5 and set(d) == {"first", "second"}


def test_the_daily_row_carries_the_days_numbers(state):
    r = throughput.daily_row("2026-12-13")
    assert r["event"] == "throughput" and r["day"] == "2026-12-13" and r["landed"] == 36


def test_the_daily_row_carries_the_swift_and_python_cache_hit_rates(tmp_path, monkeypatch):
    """#9315: the day's throughput row (the midnight summary) names the Swift and Python cache hit rates of that day, and only that day."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    def ci(ts, state, **kw):
        return {"ts": f"2026-12-13T{ts}", "event": "ci", "state": state, **kw}
    rows = [ci("09:00:00", "hosted-swift", cache_hit=True, seconds=100.0), ci("10:00:00", "hosted-swift", cache_hit=False, seconds=600.0),
            ci("11:00:00", "lock-venv", cache="hit", seconds=1.0), ci("12:00:00", "lock-venv", cache="miss", seconds=90.0),
            {"ts": "2026-12-14T09:00:00", "event": "ci", "state": "lock-venv", "cache": "hit", "seconds": 1.0}]
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    r = throughput.daily_row("2026-12-13", tmp_path)
    assert r["cache"] == {"swift": {"hit": 1, "miss": 1, "hit_rate": 0.5, "median_build_s": 600.0},
                          "python": {"hit": 1, "miss": 1, "hit_rate": 0.5, "median_build_s": 90.0}}


@pytest.mark.parametrize("result,detail,want", [
    ("green", "", "green"), ("red", "", "new-red"), ("red", "flaky on a rerun", "flaky"), ("unresolved", "", "base-red"),
    ("cancelled", "no whole-tests dir or tree path holds test_security_rung.py", "base-red"), ("cancelled", "", "infra"),
    ("swift-held", "", "infra"), ("error", "", "infra"), ("conflict", "", "conflict"), ("timeout", "", "timeout"),
    ("interrupted", "", "restart"),
])
def test_a_train_row_says_why(result, detail, want):
    assert train.cause(result, detail) == want and want in train.CAUSES


def test_the_reds_that_reached_a_check_twice_with_no_autofix_are_listed_and_cap_parks_counted():
    rs = [{"ts": "2026-12-14T10:00:0%d" % i, "event": "queue", "lane": "a", "step": "1", "state": "red", "detail": "the check is red at abc (failed: guards); ladder in x"} for i in range(2)]
    rs += [{"ts": "2026-12-14T10:01:0%d" % i, "event": "queue", "lane": "b", "step": "1", "state": "red", "detail": "the check is red at abc (failed: guards)"} for i in range(2)]
    rs += [{"ts": "2026-12-14T10:02:00", "event": "autofix", "lane": "b", "step": "1"}]
    rs += [{"ts": "2026-12-14T10:03:00", "event": "auto", "rule": "fix-rounds-spent-parks", "lane": "a", "step": "1"}]
    c = throughput.window("2026-12-14", "2026-12-15", rs=rs)
    assert c["repeat_reds"] == [("rung guards", 1)], "b had an autofix: not on the list"
    assert c["window"]["parked_by_cap"] == 1


def test_a_window_counts_the_in_window_share_of_work_that_straddles_its_edge(tmp_path, monkeypatch):
    """local.report.window-carries-open-work and local.report.cost-per-landing-by-step: a check, a train and a session that cross
    the window's edge count only their minutes inside it; cost per landing and per hour come from the sessions' in-window share."""
    st = tmp_path / "s"
    st.mkdir()
    monkeypatch.setattr(journal, "STATE", st)
    chk = lambda ts, state, key: {"event": "activity", "kind": "check", "key": key, "state": state, "ts": ts}  # noqa: E731
    rows = [
        chk("2026-12-11T23:50:00", "start", "a"), chk("2026-12-12T00:10:00", "end", "a"),  # 10 of its 20 minutes are in the window
        chk("2026-12-12T23:55:00", "start", "b"), chk("2026-12-13T00:05:00", "end", "b"),  # 5 of 10
        {"event": "train", "result": "green", "seconds": 1800, "steps": ["x/1"], "landed": ["x/1"], "ts": "2026-12-13T00:20:00"},  # 10 of 30 min
        {"event": "cost", "task": "w", "usd": 4.0, "seconds": 7200, "ts": "2026-12-12T01:00:00"},  # 1 h in the window of 2 h: half of 4 USD
        {"event": "queue", "lane": "l", "step": "s", "state": "landed", "ts": "2026-12-12T12:00:00"},
    ]
    (st / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    w = throughput.window("2026-12-12", "2026-12-13")["window"]
    assert (w["check50"], w["check90"]) == (10.0, 10.0) and w["check50"] != 20.0
    assert w["train50"] == 10.0 and w["trains"] == 0.0, "the train ended after the window: its minutes count, not the train"
    assert (w["session_h"], w["usd"], w["usd_per_landing"], w["usd_per_hour"]) == (1.0, 2.0, 2.0, 0.08)


def test_a_loop_restart_before_the_window_drops_the_checks_it_cut(tmp_path, monkeypatch):
    """local.report.window-carries-open-work: a check cut by a restart on the margin day never ran into the window, so it adds nothing to check50/check90."""
    st = tmp_path / "s"
    st.mkdir()
    monkeypatch.setattr(journal, "STATE", st)
    chk = lambda ts, state, key: {"event": "activity", "kind": "check", "key": key, "state": state, "ts": ts}  # noqa: E731
    rows = [
        chk("2026-12-11T22:00:00", "start", "cut"),  # never ends: the restart below cut it
        {"event": "loop", "state": "restarted", "ts": "2026-12-11T22:30:00"},
        chk("2026-12-11T23:50:00", "start", "a"), chk("2026-12-12T00:10:00", "end", "a"),  # 10 minutes inside the window
        {"event": "queue", "lane": "l", "step": "s", "state": "landed", "ts": "2026-12-12T12:00:00"},
    ]
    (st / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    w = throughput.window("2026-12-12", "2026-12-13")["window"]
    assert (w["check50"], w["check90"]) == (10.0, 10.0), "the cut check must not count as running the whole window"
