"""catalogue.description-marker-is-in-its-own-language (#6277): the newest folder description prompt names the uncertainty
and illegible markers of the description's language, the lint fails a description that holds another language's marker, and
the shipped versions keep their words."""
from __future__ import annotations

import asyncio

from fichero_server import llm
from fichero_server.llm import catalogue_lint as lint
from fichero_server.llm.prompts import get_prompt, list_versions
from fichero_server.recipes import catalogue_step as step


def _newest(language: str) -> str:
    """The stage's prompt, which is the newest version rendered with the language's markers."""
    uncertain, illegible = lint.markers(language)
    newest = get_prompt("catalogue", "folder_description", version=list_versions("catalogue", "folder_description")[-1])
    prompt = step.description_prompt(language, 500)
    assert prompt == newest.render(output_language=language, max_words=500, uncertain_marker=uncertain,
                                   illegible_marker=illegible)
    return prompt


def test_the_newest_prompt_for_spanish_names_the_spanish_markers_and_never_the_english():
    prompt = _newest("Spanish")
    assert "[incierto]" in prompt and "[ilegible]" in prompt
    assert "[uncertain]" not in prompt and "[illegible]" not in prompt
    assert "{" not in prompt  # every placeholder is filled


def test_the_newest_prompt_for_english_names_the_english_markers():
    prompt = _newest("English")
    assert "[uncertain]" in prompt and "[illegible]" in prompt and "[incierto]" not in prompt


def test_the_stage_sends_the_newest_prompt_and_v4_keeps_its_words(monkeypatch):
    sent: list[str] = []

    async def describe(material, config=None, system=None, permissive_guardrails=False):
        sent.append(system)
        return "Título: Una caja."

    monkeypatch.setattr(llm, "chat_with_fallback", describe)
    asyncio.run(step._write("Page 1:\nuna carta", None, "Spanish", 500, []))
    assert sent == [_newest("Spanish")]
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


def test_the_resolver_runs_once_for_a_language_and_never_for_none(monkeypatch):
    asked: list[str] = []
    real = lint.resolve_language

    def counted(value: str) -> str:
        asked.append(value)
        return real(value)

    monkeypatch.setattr(lint, "resolve_language", counted)
    lint.listed_language.cache_clear()
    for _ in range(2):  # the per-item path lints with no language
        assert lint.check("Dos páginas.", long_item=False)[0] == []
    assert asked == []
    got = step.parse_fields("Condition: una [uncertain].\nExtent: dos [illegible].\nCondition: una [uncertain].", "Spanish")
    assert got["catalogue_condition"] == "una [incierto]."
    assert lint.check("Una página [uncertain].", long_item=False, language="Spanish")[0]
    assert asked == ["Spanish"]
    lint.listed_language.cache_clear()  # the counted resolver's answers do not outlive the test
