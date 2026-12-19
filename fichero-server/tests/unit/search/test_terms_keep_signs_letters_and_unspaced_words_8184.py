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


# --- item 11: a word of a script written without spaces is found inside its run ------------------------------------

@pytest.mark.parametrize("text, term", [
    ("東京東京", "東京"),  # the review's trigger: Chinese
    ("ไปตลาดไปบ้าน", "ไป"),  # Thai
    ("བཀྲ་ཤིས་བཀྲ", "བཀྲ"),  # Tibetan: syllables split by tsheg, not by spaces
])
def test_an_unspaced_word_has_each_occurrence_in_its_run(text, term):
    lines = _lines(text, f"{term} x")
    rows = terms.concordance(lines, term)["rows"]
    assert [(r["segment_id"], r["term"]) for r in rows] == [("s0", term), ("s0", term), ("s1", term)]
    first, second = rows[0], rows[1]
    assert "".join(first["left"]) + term + "".join(first["right"]) == text, "the run's other parts stand each side"
    assert "".join(second["left"]) + term + "".join(second["right"]) == text
    assert first["left"] != second["left"], "the two occurrences are told apart by where they stand"
    row, = [r for r in terms.vocabulary(lines)["terms"] if r["term"] == term]
    assert row["count"] == 3 and row["forms"] == [term], "the count is the rows its concordance opens to"


def test_an_unspaced_term_does_not_split_a_letter_from_its_vowel_sign():
    assert terms.concordance(_lines("กิน"), "ก")["count"] == 0  # Thai: ก is not a word inside กิ
    assert terms.concordance(_lines("กินก"), "ก")["count"] == 1


def test_a_spaced_word_is_not_found_inside_another():
    for text, term in [("Petrus petr", "petr"), ("كتب مكتبة", "كتب"), ("कि किसान", "कि"), ("dn̄s dn", "dn")]:
        assert terms.concordance(_lines(text), term)["count"] == 1, (text, term)


def test_an_unspaced_form_is_returned_as_written():
    # Tibetan U+0F73 is written as one character; NFC splits it into U+0F71 U+0F72. The key matches, the row shows
    # the run's own character.
    rows = terms.concordance(_lines("བཀ\u0F73བ"), "ཀ\u0F71\u0F72")["rows"]
    assert [r["term"] for r in rows] == ["ཀ\u0F73"]
    assert rows[0]["left"] == ["བ"] and rows[0]["right"] == ["བ"]


def test_an_unspaced_vocabulary_reads_each_line_once(monkeypatch):
    # Every Chinese line below is its own run and its own key; the scan must not re-read every line once per key.
    texts = [f"東{chr(0x4E00 + i)}京" for i in range(50)]
    reads = []
    real = terms.words_of
    monkeypatch.setattr(terms, "words_of", lambda text: reads.append(text) or real(text))
    counts = {row["term"]: row["count"] for row in terms.vocabulary(_lines(*texts))["terms"]}
    assert len(counts) == 50 and set(counts.values()) == {1}
    assert len(reads) == len(texts), f"{len(reads)} reads of {len(texts)} lines"


def test_the_same_term_does_not_overlap_itself_and_a_vocabulary_count_is_its_concordance():
    lines = _lines("ああああ", "あ ああ")  # Hiragana: ああ stands twice in the first run, once in the second line
    rows = terms.concordance(lines, "ああ")["rows"]
    assert [r["segment_id"] for r in rows] == ["s0", "s0", "s1"]
    for row in terms.vocabulary(lines)["terms"]:
        assert terms.concordance(lines, row["term"])["count"] == row["count"], row["term"]
