"""`recipe.check.script-sanity` (#4948, step 2b): a line is flagged, never corrected, where a reader drifted out of the
project's scripts: Latin inside Cyrillic, Arabic presentation forms, private-use characters unless a named set is allowed
(MUFI for medieval Latin), unassigned code points, controls and U+FFFD. Scripts and private-use sets are data."""
from __future__ import annotations

import pytest

from fichero_server.recipes import script_sanity as ss

LATIN_M = "M"                     # Latin capital M inside a Cyrillic word: a confusable
LATIN_O = "o"                     # Latin small o
MUFI_CHAR = ""              # a private-use code point
FEFB = "ﻻ"                   # ARABIC LIGATURE LAM WITH ALEF ISOLATED FORM


def _kinds(text, scripts, pua=()):
    return [f.kind for f in ss.check_line(text, scripts, pua)]


def test_clean_cyrillic_has_no_flags_and_common_characters_are_free():
    assert ss.check_line("Москва, 1708 год — «ясно».", {"Cyrl"}) == ()


def test_latin_intrusions_in_cyrillic_are_outside_the_script_and_a_mixed_word():
    line = f"{LATIN_M}осква и г{LATIN_O}род"
    flags = ss.check_line(line, {"Cyrl"})
    kinds = sorted(f.kind for f in flags)
    assert kinds.count("outside-script") == 2 and kinds.count("mixed-script-word") == 2
    outside = next(f for f in flags if f.kind == "outside-script")
    assert (outside.index, outside.codepoint, outside.scripts) == (0, "U+004D", ("Latn",))
    assert "Latin" in outside.detail


def test_a_whole_latin_word_in_cyrillic_is_outside_but_not_mixed():
    assert set(_kinds("это word тут", {"Cyrl"})) == {"outside-script"}


def test_greek_look_alikes_in_latin_are_found():
    assert "mixed-script-word" in _kinds("Αlpha", {"Latn"})  # Greek capital alpha


def test_arabic_presentation_forms_are_flagged_and_plain_arabic_is_not():
    assert ss.check_line("لا", {"Arab"}) == ()
    assert _kinds(f"{FEFB}", {"Arab"}) == ["presentation-form"]
    assert "isolated" in ss.check_line(FEFB, {"Arab"})[0].detail


def test_private_use_is_flagged_unless_the_project_allows_a_named_set():
    line = f"ſeñor{MUFI_CHAR}"
    assert _kinds(line, {"Latn"}) == ["private-use"]
    assert _kinds(line, {"Latn"}, pua=["mufi"]) == []
    assert "mufi" in ss.pua_set_names()
    with pytest.raises(KeyError):
        ss.check_line(line, {"Latn"}, pua=["no-such-set"])


def test_unassigned_controls_and_the_replacement_character():
    assert _kinds("a͸b", {"Latn"}) == ["unassigned"]
    assert _kinds("a\u0007b", {"Latn"}) == ["control"]
    assert _kinds("a�b", {"Latn"}) == ["replacement"]


def test_ordinary_compatibility_characters_are_not_presentation_forms():
    assert ss.check_line("1.ª edición, 2º, ½ real", {"Latn"}) == ()


def test_a_variant_or_composite_script_is_judged_as_its_parent_and_parts():
    assert ss.check_line("Ein Fraktur Satz", {"Latf"}) == ()
    assert ss.check_line("日本語のひらがなカタカナ", {"Jpan"}) == ()
    assert "outside-script" in _kinds("日本語 Москва", {"Jpan"})


def test_scripts_are_detected_from_the_text_when_none_is_declared():
    assert ss.detect_scripts(["Москва город", "Moscow"], min_share=0.2) == {"Cyrl", "Latn"}
    assert ss.detect_scripts(["Москва город", "Moscow"], min_share=0.5) == {"Cyrl"}
    assert ss.detect_scripts(["", "123"]) == frozenset()


def test_no_declared_scripts_runs_only_the_script_free_checks():
    assert _kinds("Mосква�", set()) == ["mixed-script-word", "replacement"]


def test_pages_count_flags_and_the_penalty_gives_a_share_and_a_reason():
    bad = ss.check_page([f"{LATIN_M}осква", "чисто"], {"Cyrl"})
    good = ss.check_page(["чисто", "ясно"], {"Cyrl"})
    assert bad.counts["outside-script"] == 1 and bad.counts["mixed-script-word"] == 1
    p = ss.penalty([bad])
    assert p.share == pytest.approx(6 / 11)  # the six letters of the mixed word, over eleven characters
    assert "6 characters flagged" in p.reason and "outside-script" in p.reason
    clean = ss.penalty([good])
    assert (clean.share, clean.reason, clean.counts) == (0.0, "", {})


# #8598 items 1-2: the allowed set is the scripts plus the document's transcription convention (guide data).
DIPLOMATIC = "diplomatic-medieval-latin"
NORMALISED = "normalised-edition"
ABBREV = "ꝑ ꝓ ꝛ ꝭ ſ"


def test_a_diplomatic_latin_document_with_abbreviation_marks_has_no_findings():
    assert ss.check_line(ABBREV, {"Latn"}, convention=DIPLOMATIC) == ()


def test_the_same_text_as_a_normalised_edition_flags_the_marks():
    flags = ss.check_line(ABBREV, {"Latn"}, convention=NORMALISED)
    assert [f.kind for f in flags] == ["outside-convention"] * 5
    assert "normalised" in flags[0].detail


def test_an_unknown_convention_is_an_error_and_none_keeps_the_scripts_alone():
    with pytest.raises(KeyError):
        ss.check_line("a", {"Latn"}, convention="no-such-convention")
    assert ss.check_line(ABBREV, {"Latn"}) == ()
    assert set(ss.convention_names()) >= {DIPLOMATIC, NORMALISED}


def test_a_cyrillic_a_in_a_latin_word_is_a_confusable_from_unicode_data():
    flags = ss.check_line("mаrket", {"Latn"})
    conf = [f for f in flags if f.kind == "confusable"]
    assert [(f.index, f.codepoint) for f in conf] == [(1, "U+0430")]
    assert "'a'" in conf[0].detail
    assert "confusable" not in _kinds("это word тут", {"Cyrl"})  # a whole foreign word is not a lookalike inside a word


def test_greek_omicron_for_o_is_a_confusable():
    assert "confusable" in _kinds("lοve", {"Latn"})


def test_not_nfc_text_is_flagged_once_per_line():
    flags = ss.check_line("é", {"Latn"})
    assert [f.kind for f in flags] == ["not-nfc"]
    assert ss.check_line("é", {"Latn"}) == ()


def test_an_unexpected_combining_stack_is_flagged():
    stacked = "a" + "̣̇́̈"
    assert "combining-stack" in _kinds(stacked, {"Latn"})
    assert "combining-stack" not in _kinds("ạ̇", {"Latn"})


def test_invisible_characters_are_flagged_but_joiners_are_not():
    assert _kinds("a​b", {"Latn"}) == ["invisible"]
    assert _kinds("a‍b", {"Latn"}) == []


def test_characters_the_fonts_cannot_draw_are_flagged_when_a_font_check_is_given():
    flags = ss.check_line("ab", {"Latn"}, drawable=lambda ch: ch != "b")
    assert [(f.kind, f.index) for f in flags] == [("undrawable", 1)]
    assert ss.check_line("ab", {"Latn"}) == ()
