"""#9265: the watch runs as a script. It reads the numbers, the disk and the queue with no model and starts a model session only for an
urgent row, a bounded batch of waiting escalation cards, an owner message, or one daily plan."""
from __future__ import annotations

import pytest

from fichero_builder import escalations, journal, watch

A = {"id": "al-1", "lane": "ln", "step": "1.1", "what": "odd", "actions": ["retry"]}


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")


def _run(**kw):
    kw.setdefault("free_gb", 100.0)
    kw.setdefault("floor_gb", 10.0)
    return watch.run(now=1_800_000_000.0, **kw)


def test_a_quiet_watch_logs_a_line_and_starts_no_model():
    r = _run(daily_done=True)
    assert r["wake"] is None and "free 100 GB" in r["line"]
    assert [x for x in journal.read_cached(markers=(b'"event": "watch"',)) if x["event"] == "watch"]


def test_the_disk_under_its_floor_is_urgent():
    assert _run(free_gb=3.0)["wake"] == "urgent: disk 3 GB free, under the floor of 10 GB"


def test_an_open_urgent_alert_wakes_a_session():
    journal.append("alert", id="al-9", lane="-", step="heartbeat", what="no loop tick for 900 s", actions=[])
    assert _run(daily_done=True)["wake"].startswith("urgent: no loop tick")


def test_waiting_cards_are_a_bounded_batch_and_are_acknowledged_once():
    for i in range(7):
        escalations.raise_item({**A, "id": f"al-{i}"}, "r")
    r = _run(daily_done=True, batch=5)
    assert r["wake"] == "cards" and len(r["cards"]) == 5
    r2 = _run(daily_done=True, batch=5)
    assert len(r2["cards"]) == 2 and not set(r["cards"]) & set(r2["cards"]), "the rest follow; an acknowledged card is not sent again"
    assert len(escalations.items(open_only=True)) == 7, "an acknowledged item stays open"
    assert _run(daily_done=True, batch=5)["wake"] is None


def test_an_owner_message_wakes_a_session_once():
    journal.append("owner-message", who="o", chars=5)
    assert _run(daily_done=True)["wake"] == "owner message"
    assert _run(daily_done=True)["wake"] is None


def test_one_daily_plan_a_day():
    assert _run()["wake"] == "daily plan"
    assert _run()["wake"] is None
