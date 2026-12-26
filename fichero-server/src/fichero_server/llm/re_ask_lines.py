"""A correcting step's answer that did not tie to the page's lines, asked again line by line
(`source.job.correct-re-asks-per-line-when-it-does-not-tie`, #5720).

The page was asked whole, by segment id (#5719). The lines it left out are cut from the page and asked in
batches of the model's `lines_per_request` (8 when its card states none), each with its current text and the page's answer beside it for context; a batch that does
not come back as one answer per line is asked line by line (as `line_reader`), never guessed. A line that still
has no answer fails the page's step, naming the model and the lines: nothing is written."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fichero_server.llm.reading_prompt import guide_note, page_words, source_hint
from fichero_server.media.upright import open_in_frame

from fichero_server.llm.line_reader import (
    REASK_NOTE,
    CONCURRENT_CALLS,
    _crop_data_uri,
    line_call_config,
    parse_answer,
)

logger = logging.getLogger(__name__)

PROMPT = (
    "Each of the {n} images is one line cut from a photographed page. Under each is the text it was "
    "given: {given}. The whole page was reviewed as: {page}. For each image, in order, write the line as "
    "it is written, correcting the given text where the writing differs; keep spelling, abbreviations and "
    "punctuation as written. Reply with only a JSON array of {n} strings, nothing else."
)


#: The same for lines asked on their own, with no page answer beside them (Kraken's text is what the model corrects).
PROMPT_LINES_ONLY = (
    "Each of the {n} images is one line cut from a photographed {page}{language}. Under each is the text a first "
    "reader gave it: {given}. For each image, in order, write the line as it is written, correcting the given text "
    "where the writing differs; keep spelling, abbreviations and punctuation as written; answer null for a line "
    "you cannot read. Reply with only a JSON array of {n} strings or nulls, nothing else."
)


def _prompt(texts: list[str], page_answer: str, language: str | None = None, script: str | None = None,
            direction: str | None = None, hand: str | None = None, material: str | None = None) -> str:
    given = "; ".join(f"{i + 1}. {t!r}" for i, t in enumerate(texts))
    if not page_answer:
        hint = source_hint(language, script, direction, hand)
        return PROMPT_LINES_ONLY.format(n=len(texts), given=given, language=hint, page=page_words(material)) + guide_note(language, script)
    return PROMPT.format(n=len(texts), given=given, page=" ".join((page_answer or "").split())[:1500])


async def re_ask(image_path: str, lines: list[dict[str, Any]], page_answer: str, config, batch: int = 8,
                 language: str | None = None, frame: str | None = None, script: str | None = None,
                 direction: str | None = None, hand: str | None = None, material: str | None = None,
                 prompts: list[str] | None = None) -> tuple[dict[str, str], list[str]]:
    """`lines`: {'id', 'text', 'polygon'} (pixels) for the lines to ask again. Returns ({id: text} for every
    line answered, [ids still unanswered])."""
    from fichero_server import llm

    page = open_in_frame(image_path, frame)  # the frame the lines' polygons were measured on (`media/upright.py`)
    gate = asyncio.Semaphore(CONCURRENT_CALLS)

    async def ask(group: list[dict[str, Any]], reask: bool = False) -> list[str | None] | None:
        prompt = (_prompt([g["text"] for g in group], page_answer, language, script, direction, hand, material)
                  + (REASK_NOTE.format(n=len(group)) if reask else ""))
        if prompts is not None and prompt not in prompts:
            prompts.append(prompt)  # the caller records the prompts the run used (#8408)
        async with gate:
            raw = await llm.vision(images=[_crop_data_uri(page, g["polygon"], g.get("orientation")) for g in group],
                                   prompt=prompt,
                                   config=line_call_config(config, len(group)))
        return parse_answer(raw, len(group))

    async def one_batch(group: list[dict[str, Any]]) -> list[str | None]:
        answer = await ask(group)
        if answer is not None and len(group) > 1 and answer[-1] is None:
            # A null at the end may be a dropped line padded out (#6305): once more with a changed prompt (the same one would be a
            # cache hit), then believed.
            logger.warning("re-ask: a batch of %d lines ended in null or empty; asked once more", len(group))
            answer = await ask(group, reask=True)
        if answer is None and len(group) > 1:
            singles = await asyncio.gather(*(ask([g]) for g in group))
            answer = [s[0] if s else None for s in singles]
        return answer or [None] * len(group)

    groups = [lines[i:i + batch] for i in range(0, len(lines), batch)]
    answers = [a for group in await asyncio.gather(*(one_batch(g) for g in groups)) for a in group]
    got = {line["id"]: text for line, text in zip(lines, answers) if text}
    return got, [line["id"] for line in lines if line["id"] not in got]
