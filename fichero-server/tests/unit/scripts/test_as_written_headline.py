"""The as-written headline (#7357, `hands.metric.as-written-is-the-headline`). Offline; the one scorer is the engine's."""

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


mt = _load("metrics")

REFERENCE = ["Item. Ꝑ la ꝑte del dicho", "Dixo q̄ le dio"]


def test_a_reader_that_expands_every_abbreviation_scores_worse_as_written_than_leniently():
    reads = ["item. per la parte del dicho", "dixo que le dio"]  # expanded, lowercased: modernised
    fig = mt.page_figures(REFERENCE, reads)
    assert fig["headline"]["policy"] == "diplomatic"
    assert fig["headline"]["cer"] > fig["beside"]["lenient"]
    assert fig["normalisation_rate"] == pytest.approx(fig["headline"]["cer"] - fig["beside"]["lenient"])
    assert set(fig["beside"]) == {"layout-insensitive", "lenient"}


def test_a_reader_that_writes_what_is_there_has_no_gap():
    fig = mt.page_figures(REFERENCE, list(REFERENCE))
    assert fig["headline"]["cer"] == 0 and fig["normalisation_rate"] == 0
