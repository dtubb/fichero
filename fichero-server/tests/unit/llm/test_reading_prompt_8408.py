"""One prompt builder for every reading path (#8408)."""
from pathlib import Path

from fichero_server.llm import line_reader, re_ask_lines
from fichero_server.llm.reading_prompt import source_hint

SRC = Path(line_reader.__file__).parent


def test_balinese_page_names_the_script_and_old_javanese():
    hint = source_hint("ojv", script="Bali", direction="ltr")
    assert "Balinese script (Bali)" in hint
    assert "Old Javanese" in hint


def test_vertical_direction_and_hand_are_named():
    hint = source_hint("mn", script="Mong", direction="ttb", hand="secretary hand")
    assert "top to bottom" in hint and "secretary hand" in hint


def test_unknown_language_gives_no_hint():
    assert source_hint("und") == "" and source_hint(None) == ""


def test_line_and_re_ask_prompts_use_the_builder():
    assert "Balinese script (Bali)" in line_reader.prompt_for(2, "ojv", script="Bali")
    assert "Balinese script (Bali)" in re_ask_lines._prompt(["a"], "", "ojv", script="Bali")


def test_no_reader_builds_its_own_hint():
    for name in ("line_reader.py", "re_ask_lines.py"):
        assert 'f" (in {language})"' not in (SRC / name).read_text(), name
