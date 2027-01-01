"""local.manager.escalation-queue, #9264: escalations are rows in the builder state keyed by alert id, step, head and reason; one per item, acknowledged, expiring, closed
only by a successful answer; each renders a short card."""
from __future__ import annotations

import pytest

from fichero_builder import auto_rule, escalations, journal

A = {"id": "al-1", "lane": "ln", "step": "1.1", "what": "something new went wrong", "actions": ["retry", "park"]}


@pytest.fixture(autouse=True)
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _inbox() -> list[str]:
    f = journal.STATE / "manager" / "auto" / "inbox.txt"
    return f.read_text().splitlines() if f.exists() else []


def test_a_repeated_check_in_updates_one_row_and_writes_one_inbox_line():
    for _ in range(3):
        auto_rule.escalate(A, "no rule covers it")
    (item,) = escalations.items()
    assert item["seen"] == 3 and item["key"] == "al-1|1.1||no rule covers it"
    assert len(_inbox()) == 1


def test_a_different_head_or_reason_is_another_item():
    escalations.raise_item(A, "r1", head="a")
    escalations.raise_item(A, "r1", head="b")
    escalations.raise_item(A, "r2", head="a")
    assert len(escalations.items()) == 3


def test_an_acknowledged_item_stays_open_but_is_marked():
    escalations.raise_item(A, "r")
    escalations.ack("al-1|1.1||r")
    (item,) = escalations.items()
    assert item["acked"] and not item["closed"]


def test_only_a_successful_answer_closes_an_item():
    escalations.raise_item(A, "r")
    journal.append("answer", id="al-1", action="retry", ok=False)
    journal.append("alert-answer", id="al-1", action="retry", ok=False)
    assert not escalations.items()[0]["closed"]
    journal.append("alert-answer", id="al-1", action="retry", ok=True)
    assert escalations.items()[0]["closed"]
    assert escalations.items(open_only=True) == []


def test_an_item_expires_and_a_new_raise_after_expiry_is_a_new_line(monkeypatch):
    escalations.raise_item(A, "r")
    real = escalations.time.time()
    monkeypatch.setattr(escalations, "time", type("T", (), {"time": staticmethod(lambda: real + escalations.TTL_S + 5)}))
    assert escalations.items(open_only=True) == []
    escalations.raise_item(A, "r")
    assert len(_inbox()) == 2


def test_the_card_names_alert_actions_hunks_findings_retries_and_spend():
    s = {"attempts": 3, "fix_findings": ["old", "the test x failed"]}
    diff = "diff --git a/x b/x\n@@ -1 +1 @@\n-a\n+b\n"
    card = escalations.card(A, s, diff=diff, spend=1.234)
    for part in ("al-1", "something new went wrong", "retry, park", "@@ -1 +1 @@", "the test x failed", "retries: 3", "$1.23"):
        assert part in card
    assert "old" not in card and len(card) < 2000
