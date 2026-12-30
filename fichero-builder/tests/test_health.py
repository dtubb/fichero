"""local.health.hourly-numbers (#8279): `builder health` on a fake clock, a hand-made journal and queue."""
from __future__ import annotations

import datetime as dt
import json
import types

from fichero_builder import health, journal, throughput

NOW = dt.datetime(2026, 12, 22, 12, 0, 0).timestamp()


def at(minutes_ago: float) -> str:
    return dt.datetime.fromtimestamp(NOW - minutes_ago * 60).isoformat(timespec="seconds")


def rows():
    q = lambda m, lane, step, state: {"event": "queue", "ts": at(m), "lane": lane, "step": step, "state": state}  # noqa: E731
    return [
        {"event": "train", "ts": at(50), "result": "green", "seconds": 600, "steps": ["a/1", "a/2"], "landed": ["a/1", "a/2"], "area": "docs", "extra_runs": 1},
        {"event": "train", "ts": at(20), "result": "red", "seconds": 1800, "steps": ["b/1"], "landed": [], "area": "app"},
        {"event": "train", "ts": at(10), "result": "green", "seconds": 1200, "steps": ["c/1"], "landed": ["c/1"], "area": "app"},
        q(49, "a", "1", "landed"), q(49, "a", "2", "landed"), q(9, "c", "1", "landed"),
        {"event": "check", "ts": at(30), "state": "heavy-lock-got", "waited_s": 40.0},
        {"event": "check", "ts": at(31), "state": "heavy-lock-got", "waited_s": 5.0},
        {"event": "activity", "ts": at(5), "kind": "build", "state": "start"},
        {"event": "test", "ts": at(4), "remote": "imac"},
        {"event": "runner", "ts": at(3), "runner": "imac", "reachable": False},
        {"event": "loop", "ts": at(2), "state": "restarted", "cut": ["x"]},
    ]


def lanes():
    return [{"id": "d", "steps": [{"state": "train", "entered_at": NOW - 45 * 60}, {"state": "done", "entered_at": NOW - 5 * 60}, {"state": "red"}]}]


def test_the_numbers_of_a_fake_hour():
    c = health.compute(rows(), lanes(), NOW)
    assert c["landed_h"] == 3 and c["landed_by_area"] == {"docs": 2, "app": 1, "other": 0}
    assert c["trains_h"] == 3 and c["steps_per_train"] == 1.33
    assert c["mix"] == {"green": 67, "red": 33} and c["green_pct"] == 67 and c["timeouts"] == 0
    assert (c["train50"], c["train90"]) == (20.0, 30.0) and c["lock90"] == 40.0
    assert c["backlog"] == {"train": 1, "done": 1} and c["oldest_wait"] == {"train": 45.0, "done": 5.0} and c["over_max_run"] == 1
    assert c["builds_h"] == 1 and c["remote_h"] == 1 and c["runners"] == {"imac": False}
    assert c["waste"] == 0.67, "(1 extra run + 1 cut check) / 3 landings"


def test_off_target_numbers_are_named_and_an_empty_hour_flags_nothing_it_cannot_know():
    f = health.compute(rows(), lanes(), NOW)["flags"]
    assert any("green 67%" in x for x in f) and any("p90 30.0 min" in x for x in f) and any("build.lock" in x for x in f)
    assert any("max_run_min" in x for x in f) and "runner imac down" in f and any("wasted-work" in x for x in f)
    e = health.compute([], [], NOW)
    assert e["steps_per_train"] is None and e["green_pct"] is None and e["waste"] is None and e["mix"] == {}
    assert all("steps per train" not in x and "green" not in x for x in e["flags"])


def test_main_reads_only_the_window_from_the_journal_and_prints_text_or_json(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    old = {"event": "queue", "ts": at(90), "lane": "z", "step": "1", "state": "landed"}
    (tmp_path / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in [old, *rows()]))
    assert health.main(types.SimpleNamespace(hours=1.0, json=True, strict=True), now=NOW) == 1
    assert json.loads(capsys.readouterr().out)["landed_h"] == 3, "the landing 90 minutes ago is outside the hour"
    assert health.main(types.SimpleNamespace(hours=1.0, json=False), now=NOW) == 0
    out = capsys.readouterr().out
    assert "landings/h   3" in out and "OFF TARGET:" in out


def test_the_train_numbers_are_throughputs_not_a_second_formula():
    rs = [{"event": "train", "ts": at(5), "result": "green", "seconds": 60, "steps": ["a/1"], "landed": ["a/1"], "again": ["a/2"], "back": {"a/3": "red"}},
          {"event": "loop", "ts": at(2), "state": "restarted"}, {"event": "queue", "ts": at(4), "lane": "a", "step": "1", "state": "landed"}]
    c = health.compute(rs, [], NOW)
    assert c["steps_per_train"] == 3 == throughput.window(at(10)[:10], "2026-12-23", rs=rs)["window"]["steps_per_train"]
    assert c["waste"] == 0, "a restart with no check open cuts none"


def test_a_timeout_train_is_counted_and_flagged_though_the_mix_files_it_under_infra():
    rs = [{"event": "train", "ts": at(5), "result": "timeout", "seconds": 60, "steps": ["a/1"], "landed": []}]
    c = health.compute(rs, [], NOW)
    assert c["timeouts"] == 1 and c["infra_pct"] == 100
    assert "1 train timeout(s)" in c["flags"]


def test_the_writers_line_counts_running_writers_against_lanes_with_a_queued_step():
    ls = [{"id": "a", "steps": [{"state": "sent"}, {"state": "queued"}]}, {"id": "b", "steps": [{"state": "fixing"}]},
          {"id": "c", "steps": [{"state": "queued"}]}, {"id": "d", "steps": [{"state": "landed"}]}]
    c = health.compute(rows(), ls, NOW)
    assert c["writers"] == {"running": 2, "queued_lanes": 2}
    assert "writers      2 running, 2 lane(s) with a queued step" in health.text(c)
