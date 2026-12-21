"""A public-track hand is scored twice (#7357, `hands.claim.public-protocol-beside-the-whole-page`). Offline."""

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
HAND = {"id": "read", "track": "public", "benchmark": "READ-2016", "split": "test"}


def test_a_public_hand_has_the_protocol_figure_and_the_whole_page_in_separate_columns():
    row = n.public_row(HAND, {"grain": "given lines", "figure": 0.04}, {"grain": "whole page", "figure": 0.12})
    assert row["benchmark_protocol"]["figure"] == 0.04 and row["whole_page"]["figure"] == 0.12
    assert row["benchmark"] == "READ-2016" and row["split"] == "test"


def test_a_hand_outside_the_public_track_has_no_protocol_column():
    with pytest.raises(n.TableError, match="not in the public track"):
        n.public_row(dict(HAND, track="open_blind"), {"grain": "given lines"}, {"grain": "whole page"})


def test_a_whole_page_figure_is_never_compared_with_a_published_given_lines_figure():
    published = {"grain": "given lines", "figure": 0.039}
    assert n.compare({"grain": "given lines", "figure": 0.05}, published) == pytest.approx(0.011)
    with pytest.raises(n.TableError, match="never compared"):
        n.compare({"grain": "whole page", "figure": 0.12}, published)
