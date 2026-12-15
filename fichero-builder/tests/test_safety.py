"""Phase 0 of the builder throughput plan (#7762): local.safe.known-good-sha and local.safe.canary-reverts, on fixture journals."""
from __future__ import annotations

import json
import time

import pytest

from fichero_builder import journal, safety

T0 = time.mktime(time.strptime("2026-12-14T12:00:00", "%Y-%m-%dT%H:%M:%S"))


def ts(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    return tmp_path / "s"


def row(t, event, **f):
    with (journal.STATE / "journal.jsonl").open("a") as fh:
        fh.write(json.dumps({"ts": ts(t), "event": event, **f}, sort_keys=True) + "\n")


def alerts():
    out = []
    return out, (lambda lane, step, what, ev, acts: out.append(what))


def test_a_good_sha_is_recorded_only_after_the_minutes_and_a_landing(state):
    w = safety.Watch("/r", now=T0, sha="new1234567")
    assert w.tick(1, False, now=T0 + 61 * 60) == [] and not safety.good(), "no landing yet"
    row(T0 + 10, "queue", lane="a", step="1", state="landed")
    assert w.tick(1, False, now=T0 + 30 * 60) == [] and not safety.good(), "landed, but under good_after_min"
    w.tick(1, False, now=T0 + 61 * 60)
    g = safety.good()
    assert g["sha"] == "new1234567" and g["landings"] == 1
    assert [r["state"] for r in journal.read() if r["event"] == "loop"] == ["known-good"]


def test_each_condition_trips_once_and_the_known_good_sha_never_trips_the_first_three(state):
    safety._write(safety.GOOD_FILE, {"sha": "good000000"})
    said, alert = alerts()
    w = safety.Watch("/r", now=T0, sha="new1234567")
    row(T0 + 5, "loop", state="lane-error", lane="x")
    row(T0 + 6, "slots", state="slots-cfg-refused", detail="[check] does not read")
    assert sorted(w.tick(1, False, now=T0 + 60, mode="alert", alert=alert)) == ["lane-error", "slots-cfg-refused"]
    w.tick(61, False, now=T0 + 90, mode="alert", alert=alert)
    w.tick(61, False, now=T0 + 120, mode="alert", alert=alert)
    assert w.tick(61, False, now=T0 + 150, mode="alert", alert=alert) == ["slow-ticks"]
    assert w.tick(61, False, now=T0 + 180, mode="alert", alert=alert) == [], "each once"
    assert len(said) == 3
    assert w.tick(1, True, now=T0 + 200, mode="alert", alert=alert) == []
    assert w.tick(1, True, now=T0 + 200 + 91 * 60, mode="alert", alert=alert) == ["no-landing"]
    assert safety.good()["sha"] == "good000000", "a tripped sha is never the known-good one"
    g = safety.Watch("/r", now=T0, sha="good000000")  # the known-good sha itself
    assert g.tick(61, False, now=T0 + 60, mode="alert", alert=alert) == []
    g.tick(61, False, now=T0 + 70, mode="alert", alert=alert)
    assert g.tick(61, False, now=T0 + 80, mode="alert", alert=alert) == [], "lane-error, refused, slow ticks: not on the good sha"


def test_off_does_nothing_and_past_canary_min_a_deploy_condition_is_not_watched(state):
    safety._write(safety.GOOD_FILE, {"sha": "good000000"})
    said, alert = alerts()
    w = safety.Watch("/r", now=T0, sha="new1234567")
    row(T0 + 31 * 60, "loop", state="lane-error", lane="x")
    assert w.tick(1, False, now=T0 + 31 * 60 + 5, mode="alert", alert=alert) == [], "past canary_min (30)"
    w2 = safety.Watch("/r", now=T0 + 31 * 60, sha="new1234567")
    assert w2.tick(1, False, now=T0 + 31 * 60 + 10, alert=alert) == ["lane-error"] and not said, "mode unset: nothing said or done"


def test_revert_writes_the_pin_once_and_a_second_trip_inside_6_h_only_alerts(state):
    safety._write(safety.GOOD_FILE, {"sha": "good000000"})
    said, alert = alerts()
    w = safety.Watch("", now=T0, sha="new1234567")
    row(T0 + 5, "loop", state="lane-error", lane="x")
    w.tick(1, False, now=T0 + 60, mode="revert", alert=alert)
    assert safety.pin()["sha"] == "good000000" and "rolled back" in said[0]
    (journal.STATE / safety.PIN_FILE).unlink()  # released by hand; the same bad code runs again
    w2 = safety.Watch("", now=T0 + 3600, sha="new1234567")
    row(T0 + 3605, "loop", state="lane-error", lane="x")
    w2.tick(1, False, now=T0 + 3660, mode="revert", alert=alert)
    assert not safety.pinned() and "at most one in 6 h" in said[-1]


def test_rollback_with_nothing_known_good_refuses_and_release_without_a_pin_says_so(state):
    rc, msg = safety.rollback("")
    assert rc == 1 and "no known-good sha" in msg
    assert safety.rollback("", release=True) == (0, "no rollback pin: the loop follows the tip")
