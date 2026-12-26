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
