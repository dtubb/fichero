from __future__ import annotations

from fichero_server.knowledge.cross_archive import UNMEASURED, cap_by_reading


def test_confidence_is_capped_by_the_weakest_word():
    out = cap_by_reading(0.97, (0.99, 0.82, 0.96))
    assert out == {"confidence": 0.82, "reading": "capped"}


def test_confidence_below_the_weakest_word_is_kept():
    assert cap_by_reading(0.5, (0.9, 0.95)) == {"confidence": 0.5, "reading": "capped"}


def test_a_word_not_read_caps_to_zero():
    assert cap_by_reading(0.9, (0.99, None))["confidence"] == 0.0


def test_a_hand_with_no_fit_keeps_the_figure_and_says_reading_not_yet_measured():
    out = cap_by_reading(0.9, None)
    assert out == {"confidence": 0.9, "reading": UNMEASURED}
    assert UNMEASURED == "reading not yet measured"


def test_no_words_is_not_measured():
    assert cap_by_reading(0.9, ())["reading"] == UNMEASURED
