"""reading.script-matches-tag (#8430): every reading records its script_share for the page's tagged script; below 0.6 it is
marked `wrong_script` (shown, kept out of agreement and downstream steps); a page with no tag is not checked; a Latin
page behaves as before. The 0.8 page failure of #8187 is unchanged (test_wrong_script_fails_the_page_8187.py)."""
from __future__ import annotations

from fichero_server.llm.script_guard import MARK_SHARE, WRONG_SCRIPT, WRONG_SCRIPT_MARK, check_script, script_mark

# Balinese letters (U+1B05 to U+1B24) and Myanmar letters (U+1000 to U+1020): every code point is a letter.
BALINESE = "".join(chr(0x1B05 + i) for i in range(32))
MYANMAR = "".join(chr(0x1000 + i) for i in range(33))
LATIN = "In principio creavit Deus caelum et terram, terra autem erat inanis"


def test_a_reading_in_myanmar_letters_of_a_bali_page_is_marked_wrong_script():
    flag = script_mark(MYANMAR, "Bali", model="the model")
    assert flag is not None and flag.kind == WRONG_SCRIPT_MARK
    assert flag.measure["script"] == "Bali"
    assert flag.measure["top_other"] == "Mymr"
    assert flag.measure["script_share"] < MARK_SHARE
    assert "Mymr" in flag.reason or "Myanmar" in flag.reason


def test_a_reading_in_balinese_letters_of_a_bali_page_is_not_marked():
    assert script_mark(BALINESE, "Bali") is None


def test_a_latin_reading_of_a_latin_page_is_not_marked():
    assert script_mark(LATIN, "Latn") is None


def test_a_reading_of_an_untagged_page_is_not_checked():
    assert script_mark(MYANMAR, None) is None
    assert check_script(MYANMAR, None) is None


def test_a_text_below_the_letter_floor_is_not_marked():
    assert script_mark("ကခ", "Bali") is None


def test_a_mark_is_not_the_page_failure():
    # A mark is a flag a person looks at; the page failure of #8187 is the other kind, and a mark never carries it.
    flag = script_mark(MYANMAR, "Bali")
    assert flag is not None and flag.kind != WRONG_SCRIPT


def test_every_mismatched_reading_records_its_script_share_even_when_it_fails_the_page():
    # A pure Myanmar read fails the page (#8187, 80%+ another script); its flag still records the share in the tagged script.
    flag = check_script(MYANMAR, "Bali", model="the model")
    assert flag is not None and flag.kind == WRONG_SCRIPT
    assert flag.measure["script_share"] == 0.0


def test_a_half_and_half_reading_is_marked_and_not_failed():
    # Balinese at 50%: under the 0.6 mark, but the other script (Myanmar) is under the 0.8 page failure.
    half = BALINESE[:16] + MYANMAR[:16]
    flag = script_mark(half, "Bali")
    assert flag is not None and flag.kind == WRONG_SCRIPT_MARK
    assert flag.measure["script_share"] == 0.5 and flag.measure["top_other"] == "Mymr"
    assert check_script(half, "Bali") is None


def test_a_marked_reading_is_kept_out_of_agreement():
    from types import SimpleNamespace

    from fichero_server.api.routes.document.compare_readings import _script_marked

    marked = SimpleNamespace(data={"read_flag": script_mark(MYANMAR, "Bali").as_data()})
    clean = SimpleNamespace(data={})
    reading = SimpleNamespace(derived_from_artifact_id="a")
    assert _script_marked(reading, {"a": marked}) is True
    assert _script_marked(reading, {"a": clean}) is False
    assert _script_marked(SimpleNamespace(derived_from_artifact_id="missing"), {}) is False
