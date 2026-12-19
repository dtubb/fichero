"""#8184 items 9-11: a term keeps its marks and signs, its historical letters, and a word of a script written without
spaces is found inside the run it stands in. Synthetic lines only, across Latin (with MUFI), RTL, an abugida and the
no-space scripts."""
from __future__ import annotations

import pytest

from fichero_server.search import terms

pytestmark = pytest.mark.source_model


def _lines(*texts: str) -> list[terms.Line]:
    return [terms.Line(segment_id=f"s{i}", document_id="d", page_id="p", text=t, order=i) for i, t in enumerate(texts)]


def _counts(*texts: str) -> dict[str, int]:
    return {row["term"]: row["count"] for row in terms.vocabulary(_lines(*texts))["terms"]}


# --- item 9: marks and signs are not punctuation -------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("क कि की ⁊ ", ["क", "कि", "की", "⁊", ""]),  # the review's trigger: Devanagari vowel signs, Tironian et, MUFI PUA
    ("ก กิ", ["ก", "กิ"]),  # Thai vowel sign above
    ("كتبَ كتب", ["كتبَ", "كتب"]),  # Arabic: a final haraka as written
    ("dn̄ dn", ["dn̄", "dn"]),  # Latin: a combining macron of abbreviation
])
def test_marks_and_signs_stay_in_the_term(text, expected):
    counts = _counts(text)
    assert sorted(counts) == sorted(expected), counts
    assert all(c == 1 for c in counts.values())
    lines = _lines(text)
    for term in expected:
        rows = terms.concordance(lines, term)["rows"]
        assert [r["term"] for r in rows] == [term], term


@pytest.mark.parametrize("text, expected", [
    ("(कि), «⁊»", ["कि", "⁊"]),
    ("كتب، كتب؟", ["كتب"]),
    ("東京。", ["東京"]),
    ("viuda. — dixo:", ["viuda", "dixo"]),
])
def test_punctuation_round_a_word_still_comes_off(text, expected):
    assert sorted(_counts(text)) == sorted(expected)


# --- item 10: historical letters are their own terms, and a form is shown as written ------------------------------

@pytest.mark.parametrize("text, distinct", [
    ("ſ s ﬀ ff İ i ā a ß ss", 10),  # long s, ligature, dotted capital I, macron, sharp s
    ("é é", 1),  # canonically equal spellings are one term (NFC), not a historical distinction
    ("שּׁ שּׁ", 1),  # Hebrew points in either order: one term
    ("क़ क़", 1),  # Devanagari nukta letter, precomposed or not
])
def test_historical_letters_stay_distinct_and_equal_spellings_join(text, distinct):
    assert len(_counts(text)) == distinct, _counts(text)


@pytest.mark.parametrize("written", ["é", "क़", "豈", "שּׁ"])
def test_a_form_is_returned_as_written(written):
    row, = terms.vocabulary(_lines(written))["terms"]
    assert row["forms"] == [written]
    assert terms.concordance(_lines(written), written)["rows"][0]["term"] == written


def test_case_still_joins():
    assert _counts("Viuda viuda VIUDA") == {"viuda": 3}
