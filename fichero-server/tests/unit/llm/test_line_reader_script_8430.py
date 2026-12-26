"""reading.script-matches-tag (#8430) on the line reader: each line's reading records its script_share in the page's tagged
script and a line in another script is marked `wrong_script`, the same scorer as the page-level read path."""
from __future__ import annotations

from fichero_server.llm.line_reader import line_check
from fichero_server.llm.script_guard import WRONG_SCRIPT_MARK

BALINESE = "".join(chr(0x1B05 + i) for i in range(32))
MYANMAR = "".join(chr(0x1000 + i) for i in range(33))
LATIN = "In principio creavit Deus caelum et terram, terra autem erat inanis"


def test_a_line_in_myanmar_letters_of_a_bali_page_is_marked_and_records_its_share():
    flag, share = line_check(MYANMAR, script="Bali", model="the model")
    assert flag is not None and flag.kind == WRONG_SCRIPT_MARK
    assert flag.measure["top_other"] == "Mymr"
    assert share == 0.0


def test_a_line_in_balinese_letters_of_a_bali_page_is_not_marked_and_records_full_share():
    flag, share = line_check(BALINESE, script="Bali", model="the model")
    assert flag is None
    assert share == 1.0


def test_a_latin_line_of_a_latin_page_is_not_marked():
    flag, share = line_check(LATIN, script="Latn", model="the model")
    assert flag is None
    assert share == 1.0


def test_a_line_of_an_untagged_page_is_not_checked():
    flag, share = line_check(MYANMAR, script=None, model="the model")
    assert flag is None
    assert share is None
