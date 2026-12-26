"""#8550: the loop and the status page held 4.7 GB after 36 h: `read_cached` kept every row of every key for the life of the process."""
from __future__ import annotations

import json
import time

import pytest

from fichero_builder import console, journal, queue, run, watchdog


def _fixture(tmp_path, n: int) -> None:
    now = time.strftime("%Y-%m-%dT%H:%M:%S")
    kinds = ({"event": "runner", "runner": "a", "load": 1, "cores": 4, "reachable": True}, {"event": "slots", "n": 1}, {"event": "loop", "state": "tick"},
             {"event": "check", "state": "x"}, {"event": "cost", "usd": 0.01, "provider": "p"}, {"event": "queue", "lane": "l", "state": "q"})
    with journal.path().open("w") as f:
        for i in range(n):
            f.write(json.dumps({"ts": now, **kinds[i % len(kinds)], "i": i}, sort_keys=True) + "\n")


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(journal, "TAIL_ROWS", 500)
    monkeypatch.setattr(journal, "ROWS_CAP", 800)
    monkeypatch.setattr(journal, "KEY_CAP", 800)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    journal._CACHED.clear()
    yield tmp_path
    journal._CACHED.clear()


def test_cached_rows_stay_under_the_cap_over_many_ticks_and_renders(state):
    _fixture(state, 6000)
    for tick in range(40):  # ticks' worth of reads, then renders, while the journal grows
        journal.append("check", state=f"t{tick}")
        journal.rows()
        queue.heartbeat_check(30, 3)
        console.rows_of(state)
        journal.status_rows()
    assert journal.cached_rows() > 0
    per_key = {k: len(c[2]) for k, c in journal._CACHED.items()}
    assert max(per_key.values()) <= 800, per_key
    assert len(journal.status_rows()) <= journal.TAIL_ROWS
    assert not any(r.get("event") in ("runner", "slots") for r in journal.rows()), "noise is skipped at parse time"
    assert journal.rows()[-1]["state"] == "t39", "the newest rows are the ones kept"


def test_a_cap_keeps_the_newest_rows_and_new_bytes_still_parse(state):
    _fixture(state, 100)
    assert [r["i"] for r in journal.read_cached(cap=10)] == list(range(90, 100))
    journal.append("check", state="new")
    got = journal.read_cached(cap=10)
    assert len(got) == 10 and got[-1]["state"] == "new"
    assert len(journal.read_cached(cap=10, limit=3)) == 3


def test_the_rendered_rows_are_in_time_order(state, monkeypatch):
    _fixture(state, 50)
    journal.append("loop", state="tick")
    got = console.rows_of(state)
    assert [r["ts"] for r in got] == sorted(r["ts"] for r in got)
    assert any(r.get("event") == "loop" and r.get("state") == "tick" for r in got), "the heartbeat's tick rows are still there"


def test_the_tick_path_readers_never_read_the_whole_file(state, monkeypatch):
    _fixture(state, 600)

    def boom(*a, **k):
        raise AssertionError("journal.read() parses the whole file; a tick-path reader must use the cached filtered reader")

    monkeypatch.setattr(journal, "read", boom)
    queue.heartbeat_check(30, 3)
    monkeypatch.setattr(queue, "load", lambda *a, **k: [])
    monkeypatch.setattr(queue, "VELOCITY_AT", [0.0])
    monkeypatch.setattr(watchdog.check_tool, "swift_down", lambda: False)
    queue.velocity_when_due()
    assert not any(r.get("state") == "velocity-error" for r in journal.rows() + journal.read_cached(markers=(b'"velocity-error"',)))
    assert run._spent_today("n") >= 0.0
    assert run._spent_week("p") >= 0.0


def test_the_roadmap_keeps_a_90_day_old_landing_past_the_row_cap(state):
    day = lambda n: time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - n * 86400))  # noqa: E731
    with journal.path().open("w") as f:
        for ts, ev in ((day(89), {"event": "queue", "lane": "l", "state": "landed"}), (day(120), {"event": "queue", "lane": "l", "state": "landed"}),
                       (day(60), {"event": "eta", "p50": {}})):
            f.write(json.dumps({"ts": ts, **ev}, sort_keys=True) + "\n")
        for i in range(2000):  # more recent rows than ROWS_CAP: rows() drops the 89-day-old landing
            f.write(json.dumps({"ts": day(1), "event": "check", "i": i}, sort_keys=True) + "\n")
    assert not any(r.get("state") == "landed" for r in journal.rows()), "the row cap cuts it"
    got = journal.roadmap_rows()
    assert [r["ts"] for r in got if r["event"] == "queue"] == [day(89)]
    assert any(r["event"] == "eta" for r in got) and all(r["ts"] >= day(91) for r in got), "inside 90 days, nothing older"


def test_a_new_alert_id_is_never_one_used_before_even_when_old_alerts_age_out_of_the_cap(state, monkeypatch):
    """#8550: the alert's number was a count of `rows()`; with the row cap in force old alerts aged out, the count fell back and a new
    alert reused an old id (and was read as already answered)."""
    monkeypatch.setattr(journal, "ROWS_CAP", 50)
    monkeypatch.setattr(journal, "KEY_CAP", 50)
    old = [queue.alert("l", "s", f"old {i}", "e", ["retry"]) for i in range(5)]
    for i in range(200):  # pushes every old alert beyond the cap of `rows()`
        journal.append("check", state=f"x{i}")
    assert not [r for r in journal.rows() if r.get("event") == "alert"], "the old alerts are past the cap"
    new = [queue.alert("l", "s", f"new {i}", "e", ["retry"]) for i in range(3)]
    ids = old + new
    assert len(set(ids)) == len(ids), ids


def test_the_other_alert_raisers_number_past_the_cap_too(state, monkeypatch):
    """#8550: `stray_alert` and the check rungs' `_rung_alert` numbered by counting capped rows as well."""
    from fichero_builder import check_tool
    monkeypatch.setattr(journal, "ROWS_CAP", 50)
    monkeypatch.setattr(journal, "KEY_CAP", 50)
    for i in range(4):
        queue.alert("l", "s", f"old {i}", "e", ["retry"])
    for i in range(200):
        journal.append("check", state=f"x{i}")
    queue.stray_alert("l", "s2", ["a"])
    check_tool._rung_alert("perf", "perf would be red")
    queue.stray_alert("l", "s3", ["b"])
    all_ids = [r["id"] for r in journal.alert_rows() if r["event"] == "alert"]
    assert [i.rsplit("-", 1)[1] for i in all_ids] == ["1", "2", "3", "4", "5", "6", "7"], all_ids  # the exact numbers: a count of capped rows repeats 1


def test_an_unanswered_alert_older_than_the_caps_is_listed_open_and_answerable(state, monkeypatch):
    """#8550: the capped rows() and status_rows() hid an old open alert from the console, and queue.answer refused it."""
    monkeypatch.setattr(journal, "ROWS_CAP", 50)
    monkeypatch.setattr(journal, "KEY_CAP", 50)
    monkeypatch.setattr(journal, "TAIL_ROWS", 50)
    (state / "harness.toml").write_text("")
    old = queue.alert("l", "s", "old open", "e", ["dismiss"])
    done = queue.alert("l", "s2", "old answered", "e", ["dismiss"])
    journal.append("alert-answer", id=done, action="dismiss", ok=True, detail="x")
    for i in range(150):
        journal.append("check", state=f"x{i}")
    assert not [r for r in journal.rows() if r.get("event") == "alert"], "the alerts are past the caps"
    opened = console.open_alerts(console.rows_of(state))
    assert [a["id"] for a in opened] == [old], opened
    assert queue.answer(old, "dismiss") == (0, f"{old}: dismissed")
    assert console.open_alerts(console.rows_of(state)) == []


def test_every_alert_reader_sees_an_old_open_alert_past_the_caps(state, monkeypatch):
    """#8550: close_alerts, auto_retry_mechanical, save_ruling and the duplicate checks of _rung_alert, stray_alert and plan read alerts by
    marker, uncapped, as the console and queue.answer do."""
    from fichero_builder import check_tool, waiting
    monkeypatch.setattr(journal, "ROWS_CAP", 50)
    monkeypatch.setattr(journal, "KEY_CAP", 50)
    monkeypatch.setattr(journal, "TAIL_ROWS", 50)
    ask = queue.alert("l1", "ask", "WAITING: which one?", "e", ["retry"])
    mech = queue.alert("l2", "mech", "said DONE with no commit", "e", ["retry"])
    stale = queue.alert("l3", "stale", "old head", "e", ["retry"])
    rung = queue.alert("harness", "rung-perf", "perf would be red", "e", ["dismiss"])
    journal.append("alert", id="x-stray-9", lane="l4", step="s", what="a tree outside the step's own moved: a", evidence="e", actions=[], moves=["a"])
    for i in range(300):
        journal.append("check", state=f"x{i}")
    assert not [r for r in journal.rows() if r.get("event") == "alert"], "every alert is past the caps"
    assert queue.close_alerts("l3", "stale", "landed") == [stale]
    sent = []
    monkeypatch.setattr(queue, "answer", lambda aid, act, **k: sent.append((aid, act)) or (0, "ok"))
    assert queue.auto_retry_mechanical() == [mech] and sent == [(mech, "retry")]
    assert waiting.save_ruling(ask, "the first one").endswith("rulings-lane-l1.md")
    n = len(journal.alert_rows())
    check_tool._rung_alert("perf", "perf would be red")
    assert queue.stray_alert("l5", "s", ["a"]) == "x-stray-9"
    assert len(journal.alert_rows()) == n, "neither added a duplicate alert"
    assert rung in [r["id"] for r in journal.alert_rows()]
