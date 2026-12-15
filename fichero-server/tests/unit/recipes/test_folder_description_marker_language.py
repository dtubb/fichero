"""catalogue.description-marker-is-in-its-own-language (#6277): the newest folder description prompt names the uncertainty
and illegible markers of the description's language, the lint fails a description that holds another language's marker, and
the shipped versions keep their words."""
from __future__ import annotations

from pathlib import Path

from fichero_server.llm import catalogue_lint as lint
from fichero_server.llm.prompts import get_prompt, list_versions
from fichero_server.recipes import catalogue_step as step


def _newest(language: str) -> str:
    version = list_versions("catalogue", "folder_description")[-1]
    return step.description_prompt(language, 500, version=version)


def test_the_newest_prompt_for_spanish_names_the_spanish_markers_and_never_the_english():
    prompt = _newest("Spanish")
    assert "[incierto]" in prompt and "[ilegible]" in prompt
    assert "[uncertain]" not in prompt and "[illegible]" not in prompt
    assert "{" not in prompt  # every placeholder is filled


def test_the_newest_prompt_for_english_names_the_english_markers():
    prompt = _newest("English")
    assert "[uncertain]" in prompt and "[illegible]" in prompt and "[incierto]" not in prompt


def test_the_stage_writes_with_the_newest_version_and_v4_keeps_its_words():
    assert f"version={list_versions('catalogue', 'folder_description')[-1]}" in Path(step.__file__).read_text()
    v4 = get_prompt("catalogue", "folder_description", version=4).render(output_language="Spanish", max_words=500)
    assert "every [ilegible] / [uncertain] marker as written" in v4


def test_a_spanish_description_holding_the_english_marker_fails_the_lint():
    errors, _ = lint.check("Condición: dos páginas [uncertain].", long_item=False, language="Spanish")
    assert errors == ["marker in another language: '[uncertain]' (write '[incierto]')"]
    assert lint.check("Condición: dos páginas [incierto] y una [ilegible].", long_item=False, language="es")[0] == []


def test_a_language_with_no_markers_listed_is_not_checked():
    assert lint.check("État: deux pages [uncertain].", long_item=False, language="French")[0] == []
    assert lint.check("Condición: dos páginas [uncertain].", long_item=False)[0] == []


def test_the_attribute_and_the_lint_read_one_marker_table():
    got = step.parse_fields("Condition: dos páginas [uncertain], una [illegible].", "es")
    assert got["catalogue_condition"] == "dos páginas [incierto], una [ilegible]."


def test_the_language_is_resolved_by_the_engines_own_resolver():
    # recipes.names.resolve_language: a name in the language's own words, a code and a tag with a region all find the row
    for spanish in ("Español", "spa", "es-CO"):
        assert lint.markers(spanish) == ("[incierto]", "[ilegible]"), spanish
    assert lint.listed_language("estonian") is None  # a word the resolver refuses has no row
    assert not hasattr(lint, "_LANGUAGE_NAMES")
