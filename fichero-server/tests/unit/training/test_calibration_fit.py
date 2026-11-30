"""`hands.calib.fitted-per-hand-and-shown` (#6971): character confidences pooled to the word and the line, a mapping to a
probability fitted on the fit half and measured on the report half."""
from __future__ import annotations

import copy
import math

from fichero_server.training import calibration, held_out

GOLDEN = (math.sqrt(5) - 1) / 2


def _over_confident(n: int, offset: int = 0) -> list[dict]:
    """n lines whose raw figure runs from 0.55 to 0.99 and whose chance of being right is the raw figure's logit
    divided by 2.5: the reader is sure of itself more often than it is right. Which lines are right is a low-discrepancy
    sequence, not a random draw."""
    lines = []
    for i in range(n):
        raw = 0.55 + 0.44 * ((i * 7919 + offset) % n) / n
        chance = 1 / (1 + math.exp(-math.log(raw / (1 - raw)) / 2.5))
        lines.append({"line": [raw, ((i + 1) * GOLDEN) % 1 < chance], "words": []})
    return lines


def test_a_word_is_the_mean_log_of_its_characters_and_a_line_the_mean_of_its_words():
    score, words = calibration.pooled("ab cde", [0.5, 0.5, 0.9, 0.9, 0.9, 0.9])
    assert words == [("ab", math.log(0.5)), ("cde", math.log(0.9))]
    assert math.isclose(score, (math.log(0.5) + math.log(0.9)) / 2)
    assert calibration.pooled("ab", [0.5]) is None  # not one confidence per character


def test_a_line_pairs_with_whether_it_was_read_as_the_reference_has_it():
    made = calibration.pairs_of_line("ab cd", [0.9] * 5, "ab xx")
    assert made["line"][1] is False and [ok for _, ok in made["words"]] == [True, False]
    assert calibration.pairs_of_line("ab cd", [0.9] * 5, "ab cd")["line"][1] is True
    assert calibration.pairs_of_line("ab cd", [0.9] * 5, "abcd")["words"] == []  # words are paired only when they count the same


def test_an_over_confident_reader_is_brought_within_three_points_on_the_report_half():
    fit, report = _over_confident(400), _over_confident(400, offset=173)
    before = calibration.reliability({"method": "temperature", "temperature": 1.0}, [x["line"] for x in report])["ece"]
    row = calibration.fit_row(fit, report)
    assert before > 0.1  # the raw figures are wrong by more than the bar
    assert row["method"] == "temperature" and row["line"]["mapping"]["temperature"] > 1.5
    assert row["line"]["report"]["ece"] <= 0.03
    assert len(row["line"]["report"]["table"]) == 10 and row["line"]["report"]["n"] == 400


def test_the_fit_never_reads_the_report_half():
    fit = _over_confident(300)
    a = calibration.fit_row(fit, _over_confident(300, 11))
    b = calibration.fit_row(fit, [{"line": [0.9, False], "words": []}] * 50)
    assert a["line"]["mapping"] == b["line"]["mapping"] and a["line"]["report"] != b["line"]["report"]


def test_isotonic_from_five_hundred_lines_and_temperature_below():
    assert calibration.fit_row(_over_confident(499), [])["method"] == "temperature"
    row = calibration.fit_row(_over_confident(500), _over_confident(500, 31))
    assert row["method"] == "isotonic" and row["line"]["report"]["ece"] <= 0.05
    ys = [y for _, y in row["line"]["mapping"]["knots"]]
    assert ys == sorted(ys)


def test_below_twenty_lines_no_fit_is_made_and_the_row_says_how_many_more():
    row = calibration.fit_row(_over_confident(12), [])
    assert row["fitted"] is False and row["lines_needed"] == 8 and "8 more" in row["why"] and "line" not in row


def test_twenty_to_a_hundred_lines_are_fitted_and_marked_a_small_sample_with_their_range():
    row = calibration.fit_row(_over_confident(20), [])
    assert row["fitted"] is True and row["small_sample"] is True
    lo, hi = row["line"]["fitted_range"]
    assert 0.55 <= lo < hi <= 0.99
    assert calibration.fit_row(_over_confident(99), [])["small_sample"] is True
    assert calibration.fit_row(_over_confident(100), [])["small_sample"] is False


def test_a_probability_is_computed_through_the_mapping_and_the_raw_figure_is_untouched():
    row = calibration.fit_row(_over_confident(300), [])
    mapping = row["line"]["mapping"]
    kept = copy.deepcopy(mapping)
    assert calibration.calibrated(mapping, 0.98) < 0.98
    assert mapping == kept


def test_a_page_is_in_one_half_the_same_one_every_time():
    pages = [f"page-{i}" for i in range(400)]
    halves = [held_out.half_of(p, "salt") for p in pages]
    assert halves == [held_out.half_of(p, "salt") for p in pages]
    assert 140 <= halves.count("fit") <= 260 and set(halves) == {"fit", "report"}
