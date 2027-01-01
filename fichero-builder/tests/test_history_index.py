"""Owner 2026-11-28: the builder's history over all time, from an incremental DuckDB index of the journals; nothing is dropped."""
from __future__ import annotations

import json
import time

import pytest

pytest.importorskip("duckdb")

from fichero_builder import history, journal  # noqa: E402


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(history, "_CONN", {})
    yield tmp_path
    for c in history._CONN.values():
        c.close()


def put(p, *rows):
    with p.open("a") as f:
        for r in rows:
            f.write((r if isinstance(r, str) else json.dumps(r)) + "\n")


def count(sql="SELECT count(*) n FROM rows"):
    return history.query(sql)[0]["n"]


def test_a_pass_adds_exactly_the_new_rows_and_a_half_written_line_waits(state):
    put(journal.path(), {"ts": "2026-10-01T10:00:00", "event": "landed", "lane": "a", "step": "done", "sha": "x"},
        {"ts": "2026-10-01T11:00:00", "event": "check", "ok": True, "seconds": 12.5}, "not json", '["a list"]')
    assert history.update() == 2 and count() == 2, "a line that does not parse, or is not an object, is skipped"
    assert history.update() == 0, "nothing new"
    with journal.path().open("a") as f:
        f.write('{"ts": "2026-11-28T09:00:00", "event": "alert", "id": "a-1", "lane": "l"')
    assert history.update() == 0, "a line being written waits"
    with journal.path().open("a") as f:
        f.write("}\n")
    assert history.update() == 1
    r = history.query("SELECT lane, step, sha, day::VARCHAR d FROM landed")[0]
    assert r == {"lane": "a", "step": "done", "sha": "x", "d": "2026-10-01"}
    assert history.query("SELECT seconds FROM checks")[0]["seconds"] == 12.5
    assert json.loads(history.query("SELECT raw FROM alerts")[0]["raw"])["id"] == "a-1", "the whole row is kept"


def test_a_file_rewritten_or_replaced_is_indexed_again_from_the_start(state):
    put(journal.path(), {"ts": "2026-11-01T00:00:00", "event": "check", "state": "a"}, {"ts": "2026-11-01T00:00:01", "event": "check", "state": "b"})
    history.update()
    journal.path().write_text(json.dumps({"ts": "2026-11-02T00:00:00", "event": "check", "state": "c"}) + "\n")
    history.update()
    assert [r["state"] for r in history.query("SELECT state FROM rows ORDER BY ts")] == ["c"]


def test_the_workers_journal_gives_only_its_run_rows_and_names_the_lane(state):
    wr = state / "wr"
    (wr / "state").mkdir(parents=True)
    (state / "root").mkdir()
    (state / "root" / "harness.toml").write_text(f'[jail]\nworkroot = "{wr}"\n')
    put(wr / "state" / "journal.jsonl", {"ts": "2026-11-28T08:00:00", "event": "cost", "task": "seg", "usd": 1.25, "model": "sonnet"},
        {"ts": "2026-11-28T08:00:01", "event": "landed", "lane": "forged"})
    history.update(state / "root")
    assert history.query("SELECT lane, usd, model, source FROM rows") == [{"lane": "seg", "usd": 1.25, "model": "sonnet", "source": "worker"}]


def test_an_index_of_the_archive_months_and_the_hot_file_equals_one_of_the_single_file(state, tmp_path, monkeypatch):
    rows = [{"ts": f"2026-{m:02d}-{d:02d}T10:00:00", "event": "landed", "lane": "l", "step": "done", "n": m * 100 + d}
            for m in (9, 10, 11) for d in (1, 15)]
    put(journal.path(), *rows)
    history.update()
    whole = history.query("SELECT raw FROM rows ORDER BY ts")
    for c in history._CONN.values():
        c.close()
    monkeypatch.setattr(history, "_CONN", {})
    monkeypatch.setattr(journal, "STATE", tmp_path / "split")
    (tmp_path / "split" / "archive").mkdir(parents=True)
    put(tmp_path / "split" / "archive" / "journal-2026-09.jsonl", *rows[:2])
    put(tmp_path / "split" / "archive" / "journal-2026-10.jsonl", *rows[2:4])
    put(journal.path(), *rows[4:])
    history.update()
    assert history.query("SELECT raw FROM rows ORDER BY ts") == whole


def _calibration_seconds() -> float:
    """What a fixed loop of work costs here now (best of three): the bounds below are multiples of it, so a loaded runner stretches the
    bound with the work (train-20261203-231432 and -235524 failed on fixed seconds under xdist)."""
    best = float("inf")
    for _ in range(3):
        t = time.perf_counter()
        sum(i * i for i in range(200_000))
        best = min(best, time.perf_counter() - t)
    return best


def test_two_hundred_thousand_rows_index_once_then_a_pass_and_a_history_query_are_quick(state):
    with journal.path().open("w") as f:
        for i in range(200_000):
            day = 1 + i % 28
            f.write(json.dumps({"ts": f"2026-{10 + i % 2}-{day:02d}T10:{i % 60:02d}:00", "event": ("landed", "check", "alert", "cost")[i % 4],
                                "lane": f"l{i % 9}", "step": "done", "ok": True, "seconds": i % 300, "usd": 0.5, "detail": "x" * 200}) + "\n")
    t = time.time()
    assert history.update() == 200_000
    first = time.time() - t
    unit = _calibration_seconds()  # timed after the build, under the load the build ran under
    put(journal.path(), {"ts": "2026-11-28T12:00:00", "event": "check", "ok": False})
    t = time.time()
    assert history.update() == 1
    assert time.time() - t < 0.2 + 50 * unit, "a pass reads only the new bytes"
    t = time.time()
    per_day = history.query("SELECT day, count(*) n FROM landed WHERE step = 'done' GROUP BY day ORDER BY day")
    assert time.time() - t < 0.2 + 30 * unit and sum(r["n"] for r in per_day) == 50_000
    assert first < max(60, 6000 * unit), f"the first build took {first:.1f} s ({unit * 1000:.0f} ms a unit)"  # 6000 units: 60 s at 10 ms


def _seventy_days(state):
    import datetime
    rows = []
    start = datetime.date(2026, 9, 20)
    for i in range(70):
        d = (start + datetime.timedelta(days=i)).isoformat()
        rows += [{"ts": f"{d}T10:00:00", "event": "landed", "step": "done", "sha": f"s{i}"},
                 {"ts": f"{d}T10:00:01", "event": "queue", "lane": "seg", "step": f"s{i}", "state": "landed"},
                 {"ts": f"{d}T10:05:00", "event": "check", "ok": i % 5 != 0},
                 {"ts": f"{d}T10:06:00", "event": "activity", "state": "rung", "rung": "unit", "seconds": 60 + i, "ok": True},
                 {"ts": f"{d}T10:07:00", "event": "alert", "id": f"a-{i}", "lane": "seg", "what": f"sent {i} h ago with no word; more"}]
    put(journal.path(), *rows)
    wr = state / "wr"
    (wr / "state").mkdir(parents=True)
    (state / "root").mkdir()
    (state / "root" / "harness.toml").write_text(f'[jail]\nworkroot = "{wr}"\n')
    put(wr / "state" / "journal.jsonl", *({"ts": f"{(start + datetime.timedelta(days=i)).isoformat()}T11:00:00", "event": "cost", "task": "seg",
                                            "model": "sonnet" if i % 2 else "opus", "usd": 2.0} for i in range(70)))
    history.update(state / "root")
    return (start + datetime.timedelta(days=69)).isoformat()


def test_the_history_views_cover_30_days_90_days_and_all_time(state):
    """builder-console.history.all-time-index: landings, cost by model, checks, alerts by kind, rungs and lanes over each range."""
    today = _seventy_days(state)
    v30, v90, va = (history.views(r, today) for r in ("30", "90", "all"))
    assert len(v30["buckets"]) == 30 and v30["buckets"][-1] == today and sum(v30["landings"]) == 30
    assert len(v90["buckets"]) == 70 and sum(v90["landings"]) == 70, "90 days holds every one of the 70"
    assert va["unit"] == "week" and sum(va["landings"]) == 70 and len(va["buckets"]) == 11, "All, a week a bucket"
    assert sum(v90["cost"]["sonnet"]) + sum(v90["cost"]["opus"]) == 140.0, "the worker's cost rows, by model"
    assert sum(v90["checks"]["red"]) == 14 and sum(v90["checks"]["green"]) == 56
    assert list(v90["alerts"]) == ["sent N h ago with no word"] and sum(v90["alerts"]["sent N h ago with no word"]) == 70
    (r,) = v90["rungs"]
    assert r["rung"] == "unit" and r["n"] == 70 and r["red_pct"] == 0
    (lane,) = va["lanes"]
    assert lane == {"lane": "seg", "landings": 70, "usd": 140.0, "reds": 0}


def test_the_history_endpoint_answers_each_range_and_the_page_offers_them(state, monkeypatch):
    import threading
    import urllib.request

    from fichero_builder import console
    _seventy_days(state)
    monkeypatch.setattr(console, "ROOT", state / "root")
    srv = console.server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/api/history"
        for rng, unit in (("30", "day"), ("90", "day"), ("all", "week"), ("nonsense", "day")):
            t = time.time()
            got = json.loads(urllib.request.urlopen(f"{url}?range={rng}", timeout=10).read())
            assert got["unit"] == unit and time.time() - t < 1.0
    finally:
        srv.shutdown()
    page = console.PAGE.read_text()
    assert '["history", "History"]' in page and '[["30", "30 days"], ["90", "90 days"], ["all", "All"]]' in page and 'useState("30")' in page


def test_the_history_view_counts_the_trains_swift_verdicts_agreed_disagreed_and_not_compared(state):
    """local.ci.train-swift-compared-in-report: the hosted Swift verdict beside the local one, per train row in the range."""
    rows = [{"ts": "2026-11-20T10:00:00", "event": "train", "id": f"t{i}", "result": "green",
             "ci": {"mode": "report", "swift": {"hosted": h, "local": "green", "agreed": a, "minutes": 30}}}
            for i, (h, a) in enumerate([("green", True), ("green", True), ("red", False), ("not-run", None)])]
    rows.append({"ts": "2026-11-21T10:00:00", "event": "train", "id": "old", "result": "green"})  # a train before the comparison
    rows.append({"ts": "2026-08-01T10:00:00", "event": "train", "id": "t-old", "ci": {"swift": {"agreed": False}}})
    put(journal.path(), *rows)
    history.update()
    assert history.views("30", "2026-11-28")["ci_swift"] == {"agreed": 2, "disagreed": 1, "not_compared": 1}
    assert history.views("all", "2026-11-28")["ci_swift"]["disagreed"] == 2


def test_the_github_panel_reads_acquire_wait_builds_verdicts_winners_and_minutes_from_the_journal(state):
    """#9193: the console's GitHub panel from fixture rows: acquire rate per hour, median queue wait, cold/warm swift builds with shards,
    both verdict families and whether GitHub decides, which runner answered each train first, and the day's minutes against the allowance."""
    d = "2026-12-29T"
    rows = [{"ts": d + "09:10:00", "event": "ci", "state": "job", "job": 1, "name": "build", "minutes": 20, "os": "macos-15", "queued_s": 30},
            {"ts": d + "09:20:00", "event": "ci", "state": "job", "job": 2, "name": "build", "minutes": 10, "os": "macos-15", "queued_s": 90},
            {"ts": d + "10:05:00", "event": "ci", "state": "job", "job": 3, "name": "py", "minutes": 4, "os": "ubuntu-24.04", "queued_s": 5},
            {"ts": "2026-12-28T10:05:00", "event": "ci", "state": "job", "job": 4, "name": "old", "minutes": 99, "os": "macos-15", "queued_s": 1},
            {"ts": d + "09:30:00", "event": "alert", "id": "a-1", "what": "swift job 'x' at abc: GitHub capacity, not our code (the job was not acquired by a hosted runner)"},
            {"ts": d + "09:40:00", "event": "alert", "id": "a-2", "what": "something else"},
            {"ts": d + "09:11:00", "event": "ci", "state": "hosted-swift", "train": "t1", "mode": "report", "result": "green", "seconds": 600, "agreed": True, "cache_hit": False, "shards": 4},
            {"ts": d + "09:50:00", "event": "ci", "state": "hosted-swift", "train": "t2", "mode": "report", "result": "red", "seconds": 120, "agreed": False, "cache_hit": True, "shards": 0},
            {"ts": d + "10:10:00", "event": "ci", "state": "hosted-swift", "train": "t3", "mode": "report", "result": "not-run", "seconds": 0, "agreed": None},
            {"ts": d + "09:12:00", "event": "ci", "state": "train-python-report", "train": "t1", "agree": True},
            {"ts": d + "10:12:00", "event": "ci", "state": "train-python-report", "train": "t2", "agree": None},
            {"ts": d + "09:13:00", "event": "ci", "state": "train-python-rung", "train": "t1", "winner": "github"},
            {"ts": d + "09:55:00", "event": "ci", "state": "train-python-rung", "train": "t2", "winner": "imac"},
            {"ts": d + "10:13:00", "event": "ci", "state": "train-python-rung", "train": "t3", "winner": "pro"}]
    put(journal.path(), *rows)
    history.update()
    g = history.github_panel("2026-12-29", allowance=3000)
    assert g["acquire"] == [{"hour": "09", "acquired": 2, "not_acquired": 1}, {"hour": "10", "acquired": 1, "not_acquired": 0}]
    assert g["queue_wait_median_s"] == 30
    assert g["builds"] == [{"train": "t1", "seconds": 600, "cache": "cold", "shards": 4}, {"train": "t2", "seconds": 120, "cache": "warm", "shards": 0}]
    assert g["swift"] == {"agreed": 1, "disagreed": 1, "not_compared": 1, "decides": False}
    assert g["python"] == {"agreed": 1, "disagreed": 0, "not_compared": 1, "decides": False}
    assert g["first"] == {"t1": "github", "t2": "imac", "t3": "pro"}
    assert g["minutes"] == {"used": 34, "allowance": 3000}


def test_github_decides_only_when_the_last_ten_compared_rows_all_agree(state):
    """#9193: ten agreeing rows decide; a disagreement after them (a JSON false) ends it."""
    d = "2026-12-29T"
    rows = [{"ts": d + f"09:{i:02d}:00", "event": "ci", "state": "hosted-swift", "train": f"t{i}", "mode": "report", "agreed": True} for i in range(10)]
    put(journal.path(), *rows)
    history.update()
    assert history.github_panel("2026-12-29")["swift"]["decides"] is True
    put(journal.path(), {"ts": d + "10:00:00", "event": "ci", "state": "hosted-swift", "train": "t10", "mode": "report", "agreed": False})
    history.update()
    assert history.github_panel("2026-12-29")["swift"]["decides"] is False


def test_a_jobs_queue_wait_is_created_to_started_and_none_when_it_never_started():
    """#9193: `queued_s` feeds the console's median queue wait; a job no runner took has none, not 0."""
    js = [{"id": 1, "name": "a", "status": "completed", "conclusion": "success", "labels": ["macos-15"], "created_at": "2026-12-29T09:00:00Z",
           "started_at": "2026-12-29T09:01:30Z", "completed_at": "2026-12-29T09:05:00Z"},
          {"id": 2, "name": "b", "status": "completed", "conclusion": "cancelled", "labels": ["macos-15"], "created_at": "2026-12-29T09:00:00Z", "started_at": None}]
    from fichero_builder import ci
    h = ci.Hosted(ci.Cfg(repo="o/r"), ".", run=lambda argv: (0, ""))
    h.run = lambda argv: (0, json.dumps({"jobs": js}))
    assert [j["queued_s"] for j in h.jobs("77")] == [90.0, None]


def test_github_today_reads_the_allowance_from_the_roots_harness_toml(state):
    """#9193: the route's data is today's panel with `[ci].actions_minutes_month` as the allowance."""
    (state / "root").mkdir()
    (state / "root" / "harness.toml").write_text("[ci]\nactions_minutes_month = 2000\n")
    got = history.github_today(state / "root")
    assert got["minutes"] == {"used": 0, "allowance": 2000.0} and got["acquire"] == []


def test_the_github_panel_counts_the_python_lock_venv_hit_rate_and_the_median_build_time(state):
    """#9315: the Python side of the cache: hits and misses of the remote lock venvs, the hit rate, and the median seconds of the misses (the builds)."""
    d = "2026-12-29T"
    rows = [{"ts": d + "09:10:00", "event": "ci", "state": "lock-venv", "train": "t1", "host": "m4", "cache": "hit", "seconds": 1.0},
            {"ts": d + "09:20:00", "event": "ci", "state": "lock-venv", "train": "t2", "host": "m4", "cache": "miss", "seconds": 60.0},
            {"ts": d + "09:30:00", "event": "ci", "state": "lock-venv", "train": "t3", "host": "m4", "cache": "miss", "seconds": 120.0},
            {"ts": d + "09:40:00", "event": "ci", "state": "lock-venv", "train": "t4", "host": "m4", "cache": "hit", "seconds": 2.0}]
    put(journal.path(), *rows)
    history.update()
    assert history.github_panel("2026-12-29")["lock_venv"] == {"hit": 2, "miss": 2, "hit_rate": 0.5, "median_build_s": 90.0}
