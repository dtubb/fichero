"""The Translate step (`designer.translate.is-its-own-step`, `reads-the-chosen-reading`, `one-reading-per-language`, #6052).

The model is sent the text of the reading that counts (or the level chosen under "Translate from"), line by line in the
page's reading order, never the picture. Each language asked gives the page one reading of kind `translation` that says its
language and the reading it was made from; nothing already on the page is overwritten.
"""
from __future__ import annotations

import asyncio
from typing import Any, Callable

from fichero_server.recipes.answers import translate_languages, translation_title

SYSTEM = ("You translate historical documents. Translate the text you are given into the language asked, keeping its line "
          "order and meaning. Return only the translation, one translated line for each line given.")


def _lines_of(db: Any, doc_id: str) -> list[Any]:
    from fichero_server.llm.working_lines import working_lines

    found = working_lines(db, doc_id)
    return [line for line in (found.lines if found else []) if not getattr(line, "is_furniture", False)]


def translations_of(db: Any, doc_id: str, language: str, model: str) -> list[Any]:
    """The page's live translation readings in `language` made by `model` (its producer, provider-prefixed or not)."""
    from fichero_server.models import ContentRepresentation

    return [r for r in db.query(ContentRepresentation, document_id=doc_id)
            if r.kind == "translation" and r.language == language and not r.retracted_at
            and (r.producer_model or "").split("/", 1)[-1] == model.split("/", 1)[-1]]


def is_translated(db: Any, doc_id: str, languages: list[str], model: str) -> bool:
    """A page is done when each language asked has a live translation by the step's model (`recipes-run.translate.done-is-per-language-and-source`)."""
    return all(translations_of(db, doc_id, tag, model) for tag in languages)


def _prompt(language: str, texts: list[str]) -> str:
    from fichero_server.recipes.names import language_name

    numbered = "\n".join(f"{i}. {text}" for i, text in enumerate(texts, 1))
    return f"Translate into {language_name(language)}:\n\n{numbered}"


async def _chat(prompt: str, config: Any) -> str:
    from fichero_server import llm

    return str(await llm.chat(prompt, config, system=SYSTEM, use_case="translate"))


def translate_pages(db: Any, documents: list[str], *, provider: str, model: str, languages: list[str],
                    source_level: str | None, run_id: str | None, stop: Callable[[], bool] | None = None) -> dict[str, Any]:
    """Translate each page's chosen reading into each language not yet on it. Returns the step's account: pages looked at,
    pages translated, lines skipped for lacking the chosen reading, pages with no reading (they wait) and the failures in words."""
    from fichero_server.api.routes.document.segment_readings import counting_readings
    from fichero_server.llm import LLMConfig
    from fichero_server.llm.working_lines import write_readings

    config = LLMConfig(provider=provider, model=model)
    account: dict[str, Any] = {"pages": 0, "translated": 0, "lines_skipped": 0, "without_reading": 0, "failed": []}
    for doc_id in documents:
        if stop is not None and stop():
            break
        account["pages"] += 1
        todo = [tag for tag in languages if not translations_of(db, doc_id, tag, model)]
        if not todo:
            continue
        lines = _lines_of(db, doc_id)
        read = counting_readings(db, lines, "transcription", source_level)
        kept = [(line, read[line.id]) for line in lines if line.id in read and read[line.id].content.strip()]
        account["lines_skipped"] += len(lines) - len(kept)
        if not kept:
            account["without_reading"] += 1
            continue
        texts = [reading.content.strip() for _, reading in kept]
        # ponytail: the page's reading names the first of the readings it was made from; a reading per line would name each.
        first = kept[0][1]
        source = None if first.provisional else first.id
        for tag in todo:
            try:
                translated = asyncio.run(_chat(_prompt(tag, texts), config)).strip()
            except Exception as exc:  # noqa: BLE001 -- the model's failure, in its words, on the step
                account["failed"].append(f"{doc_id}: {exc}")
                continue
            if not translated:
                account["failed"].append(f"{doc_id}: the model returned no text for {tag}")
                continue
            write_readings(db, document_id=doc_id, readings=[(None, translated)], artifact_id=None, run_id=run_id,
                           kind="translation", derived_from={None: source} if source else None, tool="translate",
                           language=tag, producer_model=f"{provider}/{model}")
            account["translated"] += 1
    return account


def with_saved_translations(recipe: dict) -> dict:
    """A recipe saved with `translation:<tag>` among Normalise's levels, read as a Normalise step and a Translate step with
    that language (`designer.translate.is-its-own-step`): the Translate step is the Normalise step's own model, set after it."""
    from fichero_server.recipes.answers import split_saved_translations

    steps: list[dict] = []
    for step in recipe.get("steps") or []:
        target = (step.get("settings") or {}).get("target")
        levels, languages = split_saved_translations(target) if step.get("job") == "translate-transliterate-normalise" else ([], [])
        if not languages:
            steps.append(step)
            continue
        if levels:
            steps.append({**step, "settings": {**step["settings"], "target": levels}})
        steps.append({**step, "id": f"{step['id']}-translate" if levels else step["id"], "job": "translate",
                      "settings": {"languages": languages}})
    return {**recipe, "steps": steps}


def translate_entry(settings: dict, override: tuple[str, str] | None, pin: Any) -> dict | tuple[str, str]:
    """What Start's plan adds to the Translate step's entry: the model, the languages, the run's name and the reading it
    translates; or `(why, fix)` where it cannot run."""
    languages, wrong = translate_languages(settings.get("languages"))
    if wrong or not languages:
        return "; ".join(wrong) or "it names no language to translate into", "choose the languages under Translate in the project's setup"
    if override is None:
        return f"this step is done by a text model, and {pin} is not one", "choose-model"
    return {"provider": override[0], "model": override[1], "languages": languages,
            "workflow": translation_title(languages), "source_level": settings.get("from") or None}
