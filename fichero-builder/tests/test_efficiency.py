"""#8671 (Step 25.7): one row per step with times, tokens, USD by tier and bounces; rollups; the hourly line; the worker count."""
import json
import pathlib
import subprocess
import sys

from fichero_builder import efficiency as ef


def q(ts, step, state, lane="L", **kw):
    return {"ts": f"2026-12-28T{ts}", "event": "queue", "lane": lane, "step": step, "state": state, **kw}


def cost(ts, model, usd, tokens, task="L"):
    return {"ts": f"2026-12-28T{ts}", "event": "cost", "task": task, "model": model, "usd": usd, "tokens": tokens}


def stepr(ts, model, usd, lane="L"):
    return {"ts": f"2026-12-28T{ts}", "event": "step", "task": lane, "model": model, "usd": usd}


ROWS = [
    q("10:00:00", "1.1", "queued", issues=[7, 8]), q("10:10:00", "1.1", "sent"), cost("10:30:00", "claude-sonnet-5-5", 9.9, 1000), stepr("10:34:00", "claude-sonnet-5-5", 0.5),
    q("10:35:00", "1.1", "done"), q("10:45:00", "1.1", "checking"), q("10:50:00", "1.1", "red"),
    q("10:55:00", "1.1", "sent"), cost("11:10:00", "claude-opus-5-5", 9.9, 4000), stepr("11:14:00", "claude-opus-5-5", 2.0), q("11:15:00", "1.1", "done"),
    q("11:20:00", "1.1", "checking"), q("11:25:00", "1.1", "train"), q("11:40:00", "1.1", "landed"),
    q("10:00:00", "2.1", "queued", lane="M"), q("10:05:00", "2.1", "sent", lane="M"),
]


def one(rows=ROWS, step="1.1"):
    return next(s for s in ef.steps(rows) if s["step"] == step)


def test_a_step_row_has_times_tokens_cost_and_bounces():
    s = one()
    assert (s["queued"], s["sent"], s["done"], s["first_check"], s["boarded"], s["landed"]) == tuple(
        f"2026-12-28T{t}" for t in ("10:00:00", "10:10:00", "10:35:00", "10:45:00", "11:25:00", "11:40:00"))
    assert s["tokens"] == {"small": 1000, "frontier": 4000} and s["usd"] == {"small": 0.5, "frontier": 2.0}
    assert (s["send_backs"], s["red_checks"], s["bounces"], s["outcome"], s["issues"]) == (1, 1, 2, "landed", [7, 8])
    assert one(step="2.1")["outcome"] == "open"


def test_a_red_train_that_sent_the_step_back_is_a_bounce():
    s = one(ROWS + [{"ts": "2026-12-28T11:50:00", "event": "train", "result": "red", "back": {"L/1.1": "red", "M/1.1": "red"}}])
    assert s["red_trains"] == 1 and s["bounces"] == 3


def test_rollups_per_wave_track_and_milestone():
    rows = ef.steps(ROWS)
    meta = {"L/1.1": {"track": "harness", "milestone": "ms-a"}, "M/2.1": {"track": "app", "milestone": "ms-a"}}
    assert ef.rollup(rows, "wave")[1]["usd"] == {"small": 0.5, "frontier": 2.0} and ef.rollup(rows, "wave")[2]["landed"] == 0
    assert ef.rollup(rows, "track", meta)["harness"]["bounces"] == 2
    assert ef.rollup(rows, "milestone", meta)["ms-a"]["steps"] == 2 and ef.rollup(rows, "milestone")["L"]["landed"] == 1


def test_the_hourly_line_matches_the_journal():
    h = ef.hourly(ROWS, 1.0, "2026-12-28T11:00:00")
    assert (h["landed"], h["closed"], h["landings_per_h"], h["closed_per_h"]) == (1, 2, 1.0, 2.0)
    assert h["usd_per_landing"] == {"small": 0.5, "frontier": 2.0} and h["usd_per_closed"] == {"small": 0.25, "frontier": 1.0}
    assert h["median_queued_to_landed_min"] == 100.0 and h["busiest_wait"] == "first_check>landed"
    assert ef.hourly(ROWS, 1.0, "2026-12-28T12:00:00")["landed"] == 0
    assert "landings 1.0/h, closed 2.0/h" in ef.line(h)


def test_the_hourly_line_counts_the_swift_and_python_cache_hit_rates():
    """#9315: the hourly line names the Swift (hosted-swift cache_hit) and Python (lock-venv cache) hit rates and the median build seconds."""
    def ci(ts, state, **kw):
        return {"ts": f"2026-12-28T{ts}", "event": "ci", "state": state, **kw}
    rs = ROWS + [ci("11:05:00", "hosted-swift", cache_hit=True, seconds=100.0), ci("11:06:00", "hosted-swift", cache_hit=False, seconds=600.0),
                 ci("11:07:00", "lock-venv", cache="hit", seconds=1.0), ci("11:08:00", "lock-venv", cache="miss", seconds=90.0)]
    h = ef.hourly(rs, 1.0, "2026-12-28T11:00:00")
    assert h["cache"] == {"swift": {"hit": 1, "miss": 1, "hit_rate": 0.5, "median_build_s": 600.0},
                          "python": {"hit": 1, "miss": 1, "hit_rate": 0.5, "median_build_s": 90.0}}
    assert "cache swift 0.5 (build 600 s), python 0.5 (build 90 s)" in ef.line(h)
    assert ef.hourly(rs, 1.0, "2026-12-28T12:00:00")["cache"]["swift"]["hit_rate"] is None


def test_the_metrics_verb_prints_the_line_from_a_state_dir(tmp_path):
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in ROWS))
    out = subprocess.run([sys.executable, "-m", "fichero_builder", "metrics", "--hours", "100000", "--state", str(tmp_path)],
                         capture_output=True, text=True, cwd=pathlib.Path(__file__).resolve().parents[1])
    assert out.returncode == 0 and out.stdout.startswith("last 100000h: landings"), out.stderr[-300:]


def test_worker_count_steps_up_and_down_and_names_the_limit():
    ok = {"wait_pct": 5.0, "pace": 1.0, "bounces": 0.3, "swap_pct": 40.0}
    assert ef.advise(ok, 3) == (4, "every limit holds")
    assert ef.advise(ok, 12)[0] == 12
    for key, bad in (("wait_pct", 50.0), ("pace", 0.6), ("bounces", 2.5), ("swap_pct", 80.0)):
        n, why = ef.advise({**ok, key: bad}, 3)
        assert n == 2 and why.startswith(key)
    assert ef.advise({**ok, "swap_pct": None}, 3)[0] == 4 and ef.advise({**ok, "pace": 0.1}, 1)[0] == 1
    m = ef.measures(ROWS)
    assert m["pace"] == 1.0 and m["bounces"] == 1.0
    held = ROWS[:-2] + [q("10:00:00", "2.1", "queued"), q("10:05:00", "2.1", "sent"), q("10:20:00", "2.1", "done")]
    assert ef.measures(held)["pace"] == 0.5  # two steps written, one landed


def test_usd_comes_from_the_step_rows_not_the_session_cost_rows():
    assert one()["usd"] == {"small": 0.5, "frontier": 2.0}  # the cost rows say 9.9 each and are not read for USD


def test_a_red_train_counts_only_the_lane_that_was_sent_back():
    assert one(ROWS + [{"ts": "2026-12-28T11:50:00", "event": "train", "result": "red", "back": {"M/1.1": "red"}}])["red_trains"] == 0


def test_tokens_and_usd_per_day_per_role():
    """plan.efficiency.hourly-line (#9268): the rollup under the hourly line's rows, per day and per role. The printed line does not carry it yet."""
    rows = [
        {"ts": "2026-12-28T10:00:00", "event": "cost", "task": "L", "model": "claude-opus-5-5", "usd": 1.5, "tokens": 100, "role": "manager"},
        {"ts": "2026-12-28T11:00:00", "event": "cost", "task": "M", "model": "claude-sonnet-5-5", "usd": 0.5, "tokens": 40, "role": "manager"},
        {"ts": "2026-12-28T12:00:00", "event": "cost", "task": "N", "model": "claude-sonnet-5-5", "usd": 0.25, "tokens": 10},
        {"ts": "2026-12-29T09:00:00", "event": "cost", "task": "M", "model": "claude-opus-5-5", "usd": 2.0, "tokens": 7, "role": "reviewer"},
    ]
    assert ef.daily_by_role(rows) == {
        "2026-12-28": {"manager": {"tokens": 140, "usd": 2.0, "sessions": 2}, "-": {"tokens": 10, "usd": 0.25, "sessions": 1}},
        "2026-12-29": {"reviewer": {"tokens": 7, "usd": 2.0, "sessions": 1}},
    }


def test_the_daily_role_lines_print_the_split_only_when_a_row_has_it():
    """#9268: `daily_lines` prints one line per day and role; the cache and output split is shown only where the rows carry it."""
    rows = [
        {"ts": "2026-12-28T10:00:00", "event": "cost", "task": "L", "usd": 1.0, "tokens": 965, "role": "manager",
         "input": 10, "cache_write": 50, "cache_read": 900, "output": 5},
        {"ts": "2026-12-28T12:00:00", "event": "cost", "task": "N", "usd": 0.25, "tokens": 10},
    ]
    assert ef.daily_lines(rows) == [
        "2026-12-28 -: 1 sessions, 10 tokens, 0.25 USD",
        "2026-12-28 manager: 1 sessions, 965 tokens, 1.0 USD (input 10, cache-write 50, cache-read 900, output 5)",
    ]


def test_the_metrics_verb_prints_the_daily_role_lines_with_by_role(tmp_path):
    (tmp_path / "journal.jsonl").write_text(json.dumps({"ts": "2026-12-28T10:00:00", "event": "cost", "task": "L", "usd": 1.0, "tokens": 9, "role": "manager"}) + "\n")
    out = subprocess.run([sys.executable, "-m", "fichero_builder", "metrics", "--hours", "100000", "--by-role", "--state", str(tmp_path)],
                         capture_output=True, text=True, cwd=pathlib.Path(__file__).resolve().parents[1])
    assert out.returncode == 0 and "2026-12-28 manager: 1 sessions, 9 tokens, 1.0 USD" in out.stdout, out.stderr[-300:]


def test_a_day_counts_its_landings_escalations_and_usd_per_landing():
    """#9268: per day, the steps that landed, the escalations raised (an item's first raise, seen == 1; a repeat is not counted), the
    cost rows' USD and the USD per landing."""
    rows = [
        q("09:00:00", "1.1", "sent"), q("10:00:00", "1.1", "landed"), q("10:30:00", "1.2", "landed"),
        {"ts": "2026-12-28T11:00:00", "event": "cost", "task": "L", "usd": 3.0, "tokens": 1, "role": "manager"},
        {"ts": "2026-12-28T12:00:00", "event": "escalation", "key": "a", "seen": 1},
        {"ts": "2026-12-28T12:05:00", "event": "escalation", "key": "a", "seen": 2},
    ]
    assert ef.daily_landings(rows) == {"2026-12-28": {"landings": 2, "escalations": 1, "usd": 3.0, "usd_per_landing": 1.5,
                                                      "by_role": {"manager": 3.0}, "by_role_per_landing": {"manager": 1.5}}}


def test_the_daily_landing_lines_print_n_a_for_a_day_with_no_landing():
    """#9268: one line per day with its landings, escalations, USD and USD per landing per role; a day with no landing prints n/a."""
    rows = [
        q("10:00:00", "1.1", "landed"),
        {"ts": "2026-12-28T11:00:00", "event": "cost", "task": "L", "usd": 3.0, "tokens": 1, "role": "manager"},
        {"ts": "2026-12-29T11:00:00", "event": "cost", "task": "L", "usd": 2.0, "tokens": 1, "role": "reviewer"},
    ]
    assert ef.daily_landing_lines(rows) == [
        "2026-12-28 landings 1, escalations 0, 3.0 USD, 3.0 USD per landing (manager 3.0)",
        "2026-12-29 landings 0, escalations 0, 2.0 USD, n/a per landing (reviewer n/a)",
    ]


def test_a_day_with_no_landing_gives_no_cost_per_landing():
    """#9268: a day that landed nothing has no USD per landing (None, shown as n/a) and never divides by zero."""
    rows = [{"ts": "2026-12-28T11:00:00", "event": "cost", "task": "L", "usd": 2.0, "tokens": 1, "role": "reviewer"}]
    day = ef.daily_landings(rows)["2026-12-28"]
    assert day["landings"] == 0 and day["usd_per_landing"] is None and day["by_role_per_landing"] == {"reviewer": None}


def test_a_cost_row_with_the_split_sums_each_part_per_day_and_role():
    """#9268: the split parts are summed per day and role; a row without them gives no split keys (the totals above stay as they are)."""
    rows = [
        {"ts": "2026-12-28T10:00:00", "event": "cost", "task": "L", "usd": 1.0, "tokens": 965, "role": "manager",
         "input": 10, "cache_write": 50, "cache_read": 900, "output": 5},
        {"ts": "2026-12-28T11:00:00", "event": "cost", "task": "M", "usd": 0.5, "tokens": 40, "role": "manager",
         "input": 5, "cache_write": 0, "cache_read": 30, "output": 5},
    ]
    assert ef.daily_by_role(rows) == {"2026-12-28": {"manager": {"tokens": 1005, "usd": 1.5, "sessions": 2,
                                                                  "input": 15, "cache_write": 50, "cache_read": 930, "output": 10}}}
