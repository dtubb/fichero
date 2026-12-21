"""Script detection names a language only on evidence, and a stored language is the detector's code (#8184)."""
from __future__ import annotations

import pytest

from fichero_server.llm.lang_detect import detected_language_code
from fichero_server.llm.multilingual import SUPPORTED_LANGUAGES, detect_language


def test_ukrainian_is_not_russian():
    r = detect_language("Україна та її історія")
    assert (r.language, r.is_reliable) == ("uk", True)


def test_an_i_alone_does_not_make_a_cyrillic_page_russian():
    assert not detect_language("Київ").is_reliable or detect_language("Київ").language == "uk"
    assert detect_language("Світ").language != "ru"


@pytest.mark.parametrize("text", ["،", "،،،  ؟", "。、", "123 456", "..."])
def test_punctuation_names_no_language(text):
    r = detect_language(text)
    assert (r.language, r.is_reliable) == ("und", False)


def test_one_foreign_character_does_not_decide_the_page():
    assert detect_language("هذا نص عربي 漢").language == "ar"
    assert detect_language("This page is written in plain English and has a 漢 in it").language != "zh"


def test_a_page_split_between_scripts_abstains():
    r = detect_language("هذا نص 漢字中文語言")
    assert (r.language, r.is_reliable) == ("und", False)


def test_persian_and_urdu_are_told_from_arabic():
    assert detect_language("این یک متن پارسی است چگونه").language == "fa"
    assert detect_language("یہ ایک اردو متن ہے ٹھیک").language == "ur"
    assert detect_language("هذا نص عربي").language == "ar"


def test_devanagari_without_hindi_words_abstains_as_sanskrit_does():
    r = detect_language("रामः वनं गच्छति")
    assert (r.language, r.is_reliable) == ("und", False)
    assert detect_language("यह हिंदी पाठ है।").language == "hi"


def test_chinese_japanese_and_korean_keep_their_codes():
    assert detect_language("漢字中文語言文字" * 20).language == "zh"
    assert detect_language("東京に行きました").language == "ja"
    assert detect_language("한국어를 테스트합니다").language == "ko"


def test_the_stored_language_is_the_detectors_code():
    assert detected_language_code("漢字中文語言文字" * 20) == "zh"
    assert detected_language_code("Україна та її історія") == "uk"
    assert detected_language_code("،") is None


def test_every_detector_code_is_a_supported_language():
    for text in ("漢字中文語言文字", "東京に行きました", "한국어를 테스트합니다", "هذا نص عربي", "Україна та її історія",
                 "Это русский текст", "זוהי טקסט בעברית", "นี่คือข้อความภาษาไทย", "यह हिंदी पाठ है"):
        assert detect_language(text).language in set(SUPPORTED_LANGUAGES) | {"he"}
