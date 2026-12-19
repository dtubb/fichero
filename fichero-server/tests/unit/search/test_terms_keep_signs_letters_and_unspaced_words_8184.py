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
