from __future__ import annotations

from fichero_server.knowledge.implied_gaps import RULE_SERIES_NUMBER_ABSENT, implied_series_gaps


def _series(name, numbers):
    return [(f"{name}{n}", name, n) for n in numbers]


def test_series_one_to_ten_without_seven_lists_seven_once_with_nine_claims():
    got = implied_series_gaps(_series("s", [1, 2, 3, 4, 5, 6, 8, 9, 10]) + _series("s", [3]))
    assert len(got) == 1
    gap = got[0]
    assert (gap["missing"], gap["rule"], gap["kind"]) == (7, RULE_SERIES_NUMBER_ABSENT, "inference")
    assert gap["rests_on"] == sorted(f"s{n}" for n in (1, 2, 3, 4, 5, 6, 8, 9, 10))


def test_complete_series_and_other_series_do_not_mix():
    got = implied_series_gaps(_series("a", [1, 2, 3]) + _series("b", [1, 3]))
    assert [(g["series"], g["missing"]) for g in got] == [("b", 2)]
    assert got[0]["rests_on"] == ["b1", "b3"]
