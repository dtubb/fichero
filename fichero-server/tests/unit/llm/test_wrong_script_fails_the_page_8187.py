"""processing.checks.wrong-script-fails-the-page (#8187): a read in the wrong script fails its page; only a confident,
genuine mismatch does, and every other check stays a visible warning."""
from __future__ import annotations

import pytest

from fichero_server.llm.script_guard import WRONG_SCRIPT, check_script, expected_script

ARABIC = "بسم الله الرحمن الرحيم والحمد لله رب العالمين"
HEBREW = "בראשית ברא אלהים את השמים ואת הארץ והארץ היתה תהו"
LATIN = "In principio creavit Deus caelum et terram, terra autem erat inanis"
ENGLISH = "In the beginning God created the heaven and the earth and the earth was void"


@pytest.mark.parametrize("text,expected", [(ARABIC, "Arab"), (HEBREW, "Hebr"), (LATIN, "Latn"), (ENGLISH, "Latn")])
def test_a_read_in_the_expected_script_passes(text, expected):
    assert check_script(text, expected) is None


@pytest.mark.parametrize("text,expected", [(LATIN, "Arab"), (ARABIC, "Hebr"), (HEBREW, "Latn"), (ARABIC, "Latn")])
def test_a_confident_mismatch_is_a_wrong_script_flag(text, expected):
    flag = check_script(text, expected, model="the model")
    assert flag is not None and flag.kind == WRONG_SCRIPT
    assert flag.measure["expected"] == expected and flag.reason


def test_a_mixed_script_page_is_not_a_mismatch():
    assert check_script(ARABIC + " " + LATIN, "Arab") is None
    assert check_script(ARABIC + " " + LATIN, "Latn") is None


def test_a_quotation_in_another_script_is_not_a_mismatch():
    assert check_script(ARABIC * 3 + " In principio", "Arab") is None


def test_text_without_letters_is_not_a_mismatch():
    assert check_script("— . , ; 1234 ...", "Arab") is None
    assert check_script("", "Arab") is None


def test_a_short_text_is_not_confident():
    assert check_script("abc", "Arab") is None


def test_an_unknown_expected_script_checks_nothing():
    assert check_script(ARABIC, None) is None


def test_a_script_variant_is_the_same_script():
    assert check_script(LATIN, "Latf") is None
    assert check_script(ARABIC, "Aran") is None


def test_an_arabic_to_english_translation_expects_latin_not_arabic():
    assert expected_script(None, None, reading_kind="translation", target_language="en") == "Latn"
    assert check_script(ENGLISH, "Latn") is None
    assert check_script(ARABIC, "Latn") is not None  # the page was not translated


def test_a_translation_into_arabic_expects_arabic():
    assert expected_script(None, None, reading_kind="translation", target_language="ar") == "Arab"


def test_a_translation_into_an_unknown_language_expects_nothing():
    assert expected_script(None, None, reading_kind="translation", target_language="zz-nonexistent") is None


def test_a_transcription_with_no_library_expects_nothing():
    assert expected_script(None, None, reading_kind=None, target_language=None) is None
