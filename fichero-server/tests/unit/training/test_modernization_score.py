"""`measure.error.per-step-hand-project`, `training.eval.policies-named` (#8125): candidates are scored by character
error rate on the same held-out pairs, pooled, under a named policy."""
from __future__ import annotations

import pytest

from fichero_server.training.modernization_score import score_candidates


def _pair(pid, text, split="held_out"):
    return {"id": pid, "text": text, "split": split}


def test_known_edits_are_pooled_over_the_reference_characters():
    pairs = [_pair("a", "dicha cosa"), _pair("b", "casa")]
    got = score_candidates(pairs, {"exact": {"a": "dicha cosa", "b": "casa"},
                                   "off": {"a": "dicha cosa", "b": "caza"}})
    assert got["candidates"]["exact"]["cer"] == 0
    assert got["candidates"]["off"] == {"cer": 1 / 14, "distance": 1, "reference_chars": 14}
    assert got["pairs"] == 2 and got["policy"]


def test_an_empty_reference_is_left_out_and_counted():
    pairs = [_pair("a", "casa"), _pair("b", "   ")]
    got = score_candidates(pairs, {"m": {"a": "casa", "b": "x"}})
    assert got["pairs"] == 1 and got["left_out"]["empty_reference"] == 1
    with pytest.raises(ValueError):
        score_candidates([_pair("b", "")], {"m": {"b": "x"}})


def test_both_candidates_are_scored_on_the_same_pages():
    pairs = [_pair("a", "uno"), _pair("b", "dos"), _pair("c", "tres", split="train")]
    got = score_candidates(pairs, {"one": {"a": "uno", "b": "dos", "c": "x"}, "two": {"a": "uno", "c": "x"}})
    assert got["pairs"] == 1 and got["left_out"] == {"other_split": 1, "unanswered": 1, "empty_reference": 0}
    assert got["candidates"]["one"]["reference_chars"] == got["candidates"]["two"]["reference_chars"] == 3
