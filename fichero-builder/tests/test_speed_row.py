"""#9179: the daily and rolling `speed` row from a fixture journal of one day (2026-12-26: 75 landed, 53 green of 68 trains) and the four
velocity rules, each fired once on rows that cross its line."""
from __future__ import annotations

import json
from pathlib import Path


from fichero_builder import journal, throughput, watchdog

FIX = Path(__file__).parent / "fixtures" / "journal-day.jsonl"
DAY = "2026-12-26"


def _rows():
    return [json.loads(x) for x in FIX.read_text().splitlines()]


def _at(ts: str) -> float:
    return watchdog._ts(ts)


def test_the_day_row_has_the_known_numbers_of_the_fixture_day():
    r = throughput.window(DAY, "2026-12-27", rs=_rows())["window"]
    assert r["landed"] == 75
    assert r["trains_by_area"] == {"app": 30, "docs": 10, "other": 28} and sum(r["trains_by_area"].values()) == 68
    assert r["green_by_area"] == {"app": 18, "docs": 9, "other": 26} and sum(r["green_by_area"].values()) == 53
    assert r["green_min50_by_area"] == {"app": 30.0, "docs": 5.0, "other": 10.0}
    assert r["loop_gap_h"] == 2.5, "02:00-03:30 and 14:00-15:00 with no tick"
    assert r["app_busy_h"] == 15.0, "30 app trains of 30 min, a minute apart: the union of their spans"
    assert r["steps_per_green"] == 1.42 and r["first_pass"] == 0.48 and r["checks"] == 1.52
    assert (r["session_h"], r["zero_landing_session_h"]) == (40.0, 12.0)


def test_the_rolling_row_is_the_24_hours_before_now():
    r = watchdog.rolling_speed(_rows(), _at("2026-12-27T00:00:00"))
    assert r["landed"] == 75 and r["trains_by_area"]["app"] == 30


def test_the_midnight_throughput_row_carries_the_speed_measures_once(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "journal.jsonl").write_text(FIX.read_text())
    throughput.daily_row(DAY)
    (row,) = [r for r in journal.read() if r.get("event") == "throughput"]
    assert row["day"] == DAY and row["landed"] == 75 and row["loop_gap_h"] == 2.5 and row["zero_landing_session_h"] == 12.0


def test_the_fixture_days_loop_gap_is_named_while_it_is_in_the_hour_and_not_after():
    rows = _rows()
    assert "loop-gap" in [h["metric"] for h in watchdog.speed_rules(rows, _at("2026-12-26T15:10:00"))]
    assert "loop-gap" not in [h["metric"] for h in watchdog.speed_rules(rows, _at("2026-12-26T18:00:00"))]


def _t(n):  # n minutes after midnight
    return f"2026-12-26T{n // 60:02d}:{n % 60:02d}:00"


def test_a_loop_gap_over_ten_minutes_fires_once():
    rows = [{"ts": _t(m), "event": "loop", "state": "tick"} for m in (0, 5, 10)]
    assert watchdog.speed_rules(rows, _at(_t(10))) == []
    rows.append({"ts": _t(21), "event": "loop", "state": "tick"})
    (h,) = watchdog.speed_rules(rows, _at(_t(21)))
    assert (h["metric"], h["number"]) == ("loop-gap", 11)


def test_app_green_under_half_over_ten_trains_fires_once():
    def trains(green):
        return [{"ts": _t(i), "event": "train", "id": f"t{i}", "area": "app", "result": "green" if i < green else "red"} for i in range(10)]
    assert watchdog.speed_rules(trains(5), _at(_t(11))) == []
    (h,) = watchdog.speed_rules(trains(4), _at(_t(11)))
    assert (h["metric"], h["number"]) == ("app-green", 0.4)
    assert watchdog.speed_rules(trains(4)[:9], _at(_t(11))) == [], "under 10 trains: no judgement"


def test_first_pass_under_forty_percent_over_twenty_landings_fires_once():
    def landings(first):
        out = []
        for i in range(20):
            for c in range(1 if i < first else 2):
                out.append({"ts": _t(i * 3 + c), "event": "queue", "lane": "L", "step": f"s{i}", "state": "checking"})
            out.append({"ts": _t(i * 3 + 2), "event": "queue", "lane": "L", "step": f"s{i}", "state": "landed"})
        return out
    assert watchdog.speed_rules(landings(8), _at(_t(62))) == []
    (h,) = watchdog.speed_rules(landings(7), _at(_t(62)))
    assert (h["metric"], h["number"]) == ("first-pass", 0.35)


def test_zero_landing_writer_hours_over_thirty_percent_fire_once():
    def day(zero_h):
        return [{"ts": _t(600), "event": "queue", "lane": "A", "step": "s", "state": "landed"},
                {"ts": _t(601), "event": "cost", "task": "A", "seconds": 7 * 3600},
                {"ts": _t(602), "event": "cost", "task": "B", "seconds": int(zero_h * 3600)}]
    assert watchdog.speed_rules(day(3), _at(_t(700))) == [], "3 of 10 h is the line, not over it"
    (h,) = watchdog.speed_rules(day(3.5), _at(_t(700)))
    assert h["metric"] == "zero-landing-writers" and h["number"] == 0.33


def test_the_velocity_check_carries_the_speed_rules_and_writes_the_hourly_row(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(watchdog.check_tool, "swift_down", lambda: False)
    rows = [{"ts": _t(m), "event": "loop", "state": "tick"} for m in (0, 5, 30)]
    now = _at(_t(30))
    told = []
    hits = watchdog.velocity_check([], rows, 3, now, alert=lambda why: told.append(why) or "id")
    assert [h["metric"] for h in hits] == ["loop-gap"] and told and "loop-gap" in told[0]
    assert [r["kind"] for r in journal.read() if r.get("event") == "speed"] == ["rolling"]
    rows += [r for r in journal.read() if r.get("event") == "speed"]
    watchdog.velocity_check([], rows, 3, now + 60, alert=lambda why: told.append(why) or "id")
    assert len([r for r in journal.read() if r.get("event") == "speed"]) == 1, "one rolling row an hour"


def test_the_live_velocity_reader_feeds_the_loop_gap_cost_and_speed_rows(tmp_path, monkeypatch):
    """The production path: rows come from `journal.velocity_rows()` of a written journal, not from a list built by the test."""
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(watchdog.check_tool, "swift_down", lambda: False)
    lines = [{"ts": _t(m), "event": "loop", "state": "tick"} for m in (0, 5, 30)]
    lines += [{"ts": _t(31), "event": "queue", "lane": "A", "step": "s", "state": "landed"},
              {"ts": _t(32), "event": "cost", "task": "B", "seconds": 3600}]
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in lines))
    now = _at(_t(33))
    told = []
    rows = journal.velocity_rows()
    assert {r["event"] for r in rows} >= {"loop", "cost", "queue"}
    hits = watchdog.velocity_check([], rows, 3, now, alert=lambda why: told.append(why) or "id")
    assert {h["metric"] for h in hits} == {"loop-gap", "zero-landing-writers"}
    roll = [r for r in journal.read() if r.get("event") == "speed"]
    assert len(roll) == 1 and roll[0]["loop_gap_h"] == 0.42 and roll[0]["session_h"] == 1.0
    watchdog.velocity_check([], journal.velocity_rows(), 3, now + 600, alert=lambda why: told.append(why) or "id")
    assert len([r for r in journal.read() if r.get("event") == "speed"]) == 1, "the next pass, ten minutes on, finds the row and writes none"


def test_the_workers_shared_cost_rows_count_and_a_ticks_call_does_not_cut_the_tick_history(tmp_path, monkeypatch):
    own, shared = tmp_path / "own", tmp_path / "shared"
    own.mkdir(), shared.mkdir()
    monkeypatch.setattr(journal, "STATE", own)
    ticks = [{"ts": _t(m), "event": "loop", "state": "tick"} for m in range(0, 60, 5)]
    (own / "journal.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in ticks))
    (shared / "journal.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in (
        {"ts": _t(61), "event": "cost", "task": "B", "seconds": 3600}, {"ts": _t(62), "event": "check", "state": "green"})))
    assert len(journal.ticks(5)) == 5  # the heartbeat's small reader ran first
    rows = journal.velocity_rows(shared / "journal.jsonl")
    assert sum(r.get("state") == "tick" for r in rows) == 12, "ticks(5) did not cut the velocity reader's list"
    assert [r["event"] for r in rows if r["event"] != "loop"] == ["cost"], "only the worker's cost rows come from the shared file"


def test_a_row_with_no_or_a_bad_stamp_does_not_stop_the_velocity_pass(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(watchdog.check_tool, "swift_down", lambda: False)
    rows = [{"ts": _t(m), "event": "loop", "state": "tick"} for m in (0, 5, 30)]
    rows += [{"event": "train", "area": "app", "result": "red"}, {"ts": "garbage", "event": "cost", "task": "A", "seconds": 60}]
    hits = watchdog.velocity_check([], rows, 3, _at(_t(30)), alert=lambda why: "id")
    assert [h["metric"] for h in hits] == ["loop-gap"]
    assert [r["kind"] for r in journal.read() if r.get("event") == "speed"] == ["rolling"]


def test_one_velocity_pass_computes_the_24_hour_speed_once_and_skips_a_bad_stamp(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(watchdog.check_tool, "swift_down", lambda: False)
    calls = []
    real = throughput.window
    monkeypatch.setattr(throughput, "window", lambda *a, **k: calls.append(1) or real(*a, **k))
    rows = [{"ts": "not a stamp", "event": "queue", "state": "landed", "lane": "A", "step": "x"}] + _rows()
    watchdog.velocity_check([], rows, 3, _at("2026-12-27T00:00:00"), alert=lambda why: "id")
    assert len(calls) == 1, "the zero-landing rule and the hourly row share one compute"


def test_a_day_with_only_loop_gaps_or_session_time_still_has_its_day_row():
    rows = [{"ts": "2026-12-26T01:00:00", "event": "loop", "state": "tick"}, {"ts": "2026-12-26T03:00:00", "event": "loop", "state": "tick"}]
    assert throughput.window("2026-12-26", "2026-12-27", rs=rows)["window"]["loop_gap_h"] == 2.0


def test_a_bad_cost_row_in_the_workers_file_is_left_out_and_the_velocity_row_is_still_written(tmp_path, monkeypatch):
    own, shared = tmp_path / "own", tmp_path / "shared"
    own.mkdir(), shared.mkdir()
    monkeypatch.setattr(journal, "STATE", own)
    monkeypatch.setattr(watchdog.check_tool, "swift_down", lambda: False)
    (own / "journal.jsonl").write_text("".join(json.dumps({"ts": _t(m), "event": "loop", "state": "tick"}) + "\n" for m in (0, 5)))
    bad = [{"ts": _t(6), "event": "cost", "task": "B", "seconds": "lots"}, {"ts": _t(6), "event": "cost", "task": "B", "seconds": 60, "usd": "x"},
           {"ts": _t(6) + "+00:00", "event": "cost", "task": "B", "seconds": 60}, {"ts": _t(6), "event": "cost", "task": "B", "seconds": 999999}]
    good = {"ts": _t(7), "event": "cost", "task": "B", "seconds": 60, "usd": 0.5}
    (shared / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in bad + [good]))
    rows = journal.velocity_rows(shared / "journal.jsonl")
    assert [r["event"] for r in rows if r["event"] == "cost"] == ["cost"], "only the good cost row is kept"
    watchdog.velocity_check([], rows, 3, _at(_t(8)), alert=lambda why: "id")
    assert [r["event"] for r in journal.read() if r.get("event") == "velocity"] == ["velocity"]
