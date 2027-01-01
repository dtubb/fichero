"""local.manager.scripted-watch, #9265: the watch runs as a script. It reads the loop's disk flag and the queue with no model and starts a model session only for an
urgent row, a bounded batch of waiting escalation cards, an owner message, or one daily plan."""
from __future__ import annotations

import pytest

from fichero_builder import escalations, journal, queue, watch

A = {"id": "al-1", "lane": "ln", "step": "1.1", "what": "odd", "actions": ["retry"]}


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")


def _run(**kw):
    return watch.run(now=1_800_000_000.0, **kw)


def test_a_quiet_watch_logs_a_line_and_starts_no_model():
    r = _run(daily_done=True)
    assert r["wake"] is None and "disk ok" in r["line"]
    assert [x for x in journal.read_cached(markers=(b'"event": "manager-watch"',)) if x["event"] == "manager-watch"]


def _disk_alert(held: bool):
    if held:
        (journal.STATE / queue.DISK_FLOOR_MARK).parent.mkdir(parents=True, exist_ok=True)
        (journal.STATE / queue.DISK_FLOOR_MARK).write_text("held\n")
    journal.append("alert", id="al-d", lane="-", step="disk-floor", what="3 GB free, under the floor", actions=[])


def test_the_loops_held_disk_floor_is_urgent_and_a_cleared_one_is_not():
    _disk_alert(held=False)
    assert _run(daily_done=True)["wake"] is None, "the alert that says lanes start again is not urgent"
    _disk_alert(held=True)
    assert _run(daily_done=True)["wake"].startswith("urgent: 3 GB free")


def test_a_worker_session_watch_row_does_not_hide_an_owner_message():
    journal.append("owner-message", who="o", chars=5)
    journal.append("watch", kind="nudge", lane="ln")
    assert _run(daily_done=True)["wake"] == "owner message"


def test_an_urgent_wake_also_names_the_owner_message():
    journal.append("owner-message", who="o", chars=5)
    journal.append("alert", id="al-9", lane="-", step="heartbeat", what="no loop tick", actions=[])
    assert _run(daily_done=True)["wake"] == "urgent: no loop tick + owner message"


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


def test_a_handed_out_card_carries_the_steps_diff_hunks_and_the_lanes_spend(tmp_path, monkeypatch):
    (tmp_path / "b").write_text("brief")
    queue.add("ln", str(tmp_path / "wt"), "1.1", str(tmp_path / "b"), [7])
    monkeypatch.setattr(watch.answer_session, "_diff", lambda lane, s: "diff --git a/x b/x\n@@ -1 +1 @@\n-a\n+b\n")
    journal.append("cost", task="ln", usd=1.5)
    journal.append("cost", task="other", usd=9)
    escalations.raise_item(A, "r")
    (card,) = _run(daily_done=True)["cards"]
    assert "@@ -1 +1 @@" in card and "spend: $1.50" in card
