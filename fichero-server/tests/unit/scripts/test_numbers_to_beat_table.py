"""The committed numbers to beat (#7357, `hands.claim.numbers-to-beat-are-committed`). Offline."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]


def _load(name):
    spec = importlib.util.spec_from_file_location(f"blind_hands_{name}", REPO_ROOT / "scripts" / "blind_hands" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


n = _load("numbers_to_beat")


def _row(**kw):
    row = {"id": "x", "benchmark": "b", "system": "s", "figure": 0.1, "metric": "CER", "grain": "whole page",
           "normalisation": "strict", "hand_seen": "unseen", "source": "arXiv 1", "read_on": "2026-12-09", "source_read": True}
    row.update(kw)
    return row


def test_the_committed_table_loads_and_every_row_has_source_date_and_read_flag():
    table = n.load()
    assert table["rows"]
    assert all(r["source"] and r["read_on"] and r["source_read"] is True for r in table["rows"])


def test_a_row_with_no_source_refuses():
    with pytest.raises(n.TableError, match="no source"):
        n.validate({"rows": [_row(source=" ")]})


def test_a_row_whose_source_page_was_not_read_refuses():
    with pytest.raises(n.TableError, match="not read"):
        n.validate({"rows": [_row(source_read=False)]})


def test_a_row_with_no_date_refuses():
    with pytest.raises(n.TableError, match="no date"):
        n.validate({"rows": [_row(read_on="")]})


def test_a_quoted_figure_is_never_in_a_mean():
    cols = n.side_by_side([{"id": "ours", "figure": 0.2}], {"rows": [_row()]})
    assert cols["field"][0]["quoted"] is True and cols["ours"] == [{"id": "ours", "figure": 0.2}]
    assert n.mean_of_ours(cols["ours"]) == pytest.approx(0.2)
    with pytest.raises(n.TableError, match="never in a mean"):
        n.mean_of_ours(cols["ours"] + cols["field"])
