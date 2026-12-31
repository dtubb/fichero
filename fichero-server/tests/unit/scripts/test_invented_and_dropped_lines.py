"""Invented and dropped lines (#7357, `hands.metric.invented-and-dropped-lines-counted`). Offline."""

from __future__ import annotations

import importlib.util
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[4]


def _load(name):
    spec = importlib.util.spec_from_file_location(f"blind_hands_{name}", REPO_ROOT / "scripts" / "blind_hands" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mt = _load("metrics")

REF = ["la primera linea del registro", "la segunda linea del registro", "la tercera linea del registro"]


def test_a_reading_with_one_made_up_line_and_one_missing_line_counts_one_of_each():
    reads = [REF[0], "una linea que no esta en la pagina", REF[2]]  # the second line is missing, one is made up
    faults = mt.line_faults(REF, reads)
    assert (faults["invented"], faults["dropped"], faults["repeated_runs"]) == (1, 1, 0)


def test_character_error_is_reported_apart_from_the_line_counts():
    reads = [REF[0], "una linea que no esta en la pagina", REF[2]]
    assert "cer" not in mt.line_faults(REF, reads)
    assert mt.page_figures(REF, reads)["headline"]["cer"] > 0


def test_a_perfect_reading_has_none():
    assert mt.line_faults(REF, list(REF)) == {"invented": 0, "dropped": 0, "repeated_runs": 0}


def test_a_looping_an_unreadable_and_a_too_short_answer_are_failures_not_readings():
    assert "looping" in mt.line_faults(REF, [REF[0]] * 4 + REF[1:])["failure"]
    assert "unreadable" in mt.line_faults(REF, ["", " "])["failure"]
    assert "too short" in mt.line_faults(REF, ["la"])["failure"]


def test_part_two_holds_on_faults_only_where_the_local_reader_has_no_more():
    assert mt.no_more_than({"invented": 1, "dropped": 1}, {"invented": 1, "dropped": 2})
    assert not mt.no_more_than({"invented": 2, "dropped": 0}, {"invented": 1, "dropped": 5})


def test_totals_report_median_and_worst_page():
    pages = [{"distance": 2, "reference_chars": 100} for _ in range(9)] + [{"distance": 60, "reference_chars": 100}]
    got = mt.totals(pages)
    assert got["pooled_cer"] == 78 / 1000
    assert got["median_cer"] == 0.02
    assert got["worst_page_cer"] == 0.6
    assert (got["repetitions"], got["failure_rate"], got["pages_read"]) == (0, 0.0, 10)


def test_totals_count_a_repeated_run_once_and_a_not_read_page_as_a_failure():
    pages = [{"distance": 2, "reference_chars": 100, "repeated_runs": 1},
             {"distance": 4, "reference_chars": 100},
             {"failure": "looping: a line repeated 3 times or more in a row"}]
    got = mt.totals(pages)
    assert got["repetitions"] == 1
    assert got["failure_rate"] == 1 / 3
    assert got["pages_read"] == 2
    assert got["pooled_cer"] == 6 / 200
    assert mt.totals([{"failure": "unreadable"}])["pooled_cer"] is None
