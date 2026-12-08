"""#5572: the heuristic is the detector; a text it cannot tell is 'not reliable', never 'en'."""
from __future__ import annotations

import fichero_server.llm.multilingual as multilingual
from fichero_server.llm.multilingual import detect_language


def test_latin_script_is_not_reliable_rather_than_english():
    result = detect_language("Hello, this is English text")
    assert (result.language, result.is_reliable) == ("und", False)


def test_empty_text_is_not_reliable_rather_than_english():
    result = detect_language("")
    assert (result.language, result.confidence, result.is_reliable) == ("und", 0.0, False)


def test_a_script_the_heuristic_can_tell_keeps_its_code():
    assert detect_language("한국어를 테스트합니다").language == "ko"
    assert detect_language("Привет, мир").language == "ru"


def test_there_is_no_cld3_import():
    assert not hasattr(multilingual, "cld3") and not hasattr(multilingual, "CLD3_AVAILABLE")


def test_an_undetermined_query_is_still_lowercased_for_matching():
    from fichero_server.llm.multilingual import normalize_text

    assert normalize_text("  London  Bridge ", detect_language("London Bridge").language) == "london bridge"


_ENGLISH = (
    "This document describes the case of Antonio Asprilla, who filed a petition with the court "
    "of first instance. The petition was reviewed and a ruling was issued in 1931."
)
_SPANISH = (
    "El documento describe el caso de Antonio Asprilla, que presentó una petición con el juzgado "
    "de primera instancia. La petición fue revisada y se emitió un fallo en 1931."
)


def test_function_word_prose_is_told_english_or_spanish_and_reliable():
    english, spanish = detect_language(_ENGLISH), detect_language(_SPANISH)
    assert (english.language, english.is_reliable) == ("en", True)
    assert (spanish.language, spanish.is_reliable) == ("es", True)


def test_a_too_short_latin_text_is_not_reliable():
    assert detect_language("the a").is_reliable is False


def test_the_name_adapter_returns_the_default_when_not_reliable_and_the_name_when_reliable():
    from fichero_server.llm.lang_detect import detected_language_name

    assert detected_language_name("the a", default="") == ""
    assert detected_language_name("the a") == "English"
    assert detected_language_name(_SPANISH, default="") == "Spanish"
    assert detected_language_name("Привет, мир", default="") == "Russian"


def test_entity_reading_of_unnamed_language_text_declines_when_the_detector_is_unsure():
    from fichero_server.knowledge import spacy_ner

    assert spacy_ner.extract_entities("London Bridge") == []
    assert not hasattr(spacy_ner, "detect_language")


def test_cross_language_matching_takes_the_query_language_from_the_one_detector(monkeypatch):
    seen = []
    real = multilingual.normalize_text
    monkeypatch.setattr(multilingual, "normalize_text", lambda text, lang: seen.append(lang) or real(text, lang))
    multilingual.find_cross_language_matches("the council records show the names and dates", [("a", "x", "en")])
    prose_first = seen[0]
    seen.clear()
    multilingual.find_cross_language_matches("Council records", [("a", "x", "en")])
    assert (prose_first, seen[0]) == ("en", "und")


def test_one_detect_language_is_defined_under_src():
    import ast
    import pathlib

    from _scan_files import scan_rglob

    src = pathlib.Path(multilingual.__file__).resolve().parents[1]
    defs = [
        str(path.relative_to(src))
        for path in scan_rglob(src, "*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == "detect_language"
    ]
    assert defs == ["llm/multilingual.py"]
