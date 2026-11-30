"""The blind round is scored once (#6968, `hands.bench.blind-round-is-scored-once`). Offline: no engine, no model."""

from __future__ import annotations

import importlib.util
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("blind_hands_round", REPO_ROOT / "scripts" / "blind_hands" / "blind_round.py")
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)


def test_first_scoring_is_blind_and_carries_the_commit(tmp_path):
    ledger = tmp_path / "ledger.json"
    row = b.record(ledger, hand="h1", manifest_version=3, commit="abc123", figures={"page_error": 0.2})
    assert row["stamp"] == "blind"
    assert row["commit"] == "abc123"
    assert row["figures"] == {"page_error": 0.2}


def test_a_second_scoring_of_the_same_hand_and_version_is_not_blind(tmp_path):
    ledger = tmp_path / "ledger.json"
    b.record(ledger, hand="h1", manifest_version=3, commit="abc123", figures={})
    second = b.record(ledger, hand="h1", manifest_version=3, commit="def456", figures={})
    assert second["stamp"] == "not blind"
    assert b.record(ledger, hand="h1", manifest_version=3, commit="def456", figures={})["stamp"] == "not blind"


def test_another_hand_or_another_version_has_its_own_blind_round(tmp_path):
    ledger = tmp_path / "ledger.json"
    b.record(ledger, hand="h1", manifest_version=3, commit="a", figures={})
    assert b.record(ledger, hand="h2", manifest_version=3, commit="a", figures={})["stamp"] == "blind"
    assert b.record(ledger, hand="h1", manifest_version=4, commit="a", figures={})["stamp"] == "blind"


def test_the_stamp_survives_a_reload_and_only_blind_rows_are_published(tmp_path):
    ledger = tmp_path / "ledger.json"
    b.record(ledger, hand="h1", manifest_version=3, commit="a", figures={"page_error": 0.2})
    b.record(ledger, hand="h1", manifest_version=3, commit="b", figures={"page_error": 0.1})
    rows = b.load(ledger)
    assert [r["stamp"] for r in rows] == ["blind", "not blind"]
    assert [r["commit"] for r in b.published(rows)] == ["a"]
