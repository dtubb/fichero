"""A translation of a statement or a name form into one target (#7162).

`kg.lang.translation-is-a-field-on-the-statement` in `specs/kg/kg-entities-and-statements.md`. Imports only
pydantic and the clock, so `models.knowledge` can import it without a cycle.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from fichero_server.core.timeutil import utc_now


#: Bounds on what a client may store on a claim (#7162 review): entries per statement, and string lengths.
MAX_TRANSLATIONS = 64
_Text = Annotated[str, Field(max_length=10_000)]
_Name = Annotated[str, Field(max_length=256)]


class TranslationProducer(BaseModel):
    """Who or what made a translation record (`kg.lang.translation-is-a-field-on-the-statement`)."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["tool", "model", "person"]
    #: The Tool's name (`text_translate`), when a Tool made it.
    tool: _Name | None = None
    model: _Name | None = None
    prompt_version: _Name | None = None
    #: The recipe Step and run that wrote it.
    step: _Name | None = None
    run: _Name | None = None


class StatementTranslation(BaseModel):
    """One translation of a statement, or of a name form, into one target (#7162).

    The original stays the record; this is derived from it. `of` is a hash of the original's
    subject, verb and object as they stood when it was made."""

    model_config = ConfigDict(extra="forbid")

    #: `translation:<tag>` (BCP 47) or a level name such as `modernised`.
    target: str = Field(
        max_length=64, pattern=r"^(translation:[A-Za-z0-9]{1,8}(-[A-Za-z0-9]{1,8})*|[a-z][a-z0-9_-]{0,31})$"
    )
    #: The translated parts and the composed sentence; a part with no translation is null.
    subject: _Text | None = None
    verb: _Text | None = None
    object: _Text | None = None
    text: _Text | None = None
    producer: TranslationProducer
    made_at: datetime = Field(default_factory=utc_now)
    of: _Name | None = None
    state: Literal["machine", "corrected", "stale"] = "machine"
    corrected_by: _Name | None = None
    corrected_at: datetime | None = None
    #: The machine text the correction replaced.
    was: _Text | None = None


def _one_translation_per_target(entries: list[StatementTranslation]) -> list[StatementTranslation]:
    repeated = sorted(target for target, n in Counter(entry.target for entry in entries).items() if n > 1)
    if repeated:
        raise ValueError(f"more than one translation for target(s) {repeated}")
    return entries


#: At most one entry per target.
StatementTranslations = Annotated[
    list[StatementTranslation], Field(max_length=MAX_TRANSLATIONS), AfterValidator(_one_translation_per_target)
]


def merge_translations(
    current: list[StatementTranslation], written: list[StatementTranslation]
) -> list[StatementTranslation]:
    """`current` with each written entry replacing the one for its target; other targets kept.

    Raises ValueError when the result would pass MAX_TRANSLATIONS: a claim holding more would not load."""
    replaced = {entry.target for entry in written}
    merged = [entry for entry in current if entry.target not in replaced] + list(written)
    if len(merged) > MAX_TRANSLATIONS:
        raise ValueError(f"a statement holds at most {MAX_TRANSLATIONS} translations; this write makes {len(merged)}")
    return merged


def stamp_corrections(
    entries: list[StatementTranslation], actor: str, *, agent: bool
) -> list[StatementTranslation]:
    """The written entries with `corrected_by` and `corrected_at` set by the server.

    A client-sent value is never kept: an entry in state `corrected` is attributed to the
    authenticated actor (`agent:<actor>` when the write came through an agent surface), now; any other
    entry carries neither."""
    now = utc_now()
    by = f"agent:{actor}" if agent else actor
    return [
        entry.model_copy(update={"corrected_by": by, "corrected_at": now})
        if entry.state == "corrected"
        else entry.model_copy(update={"corrected_by": None, "corrected_at": None})
        for entry in entries
    ]


def stamp_request(request, actor: str, *, agent: bool):
    """`request` (a claim create or patch) with the translations it sent stamped by `stamp_corrections`."""
    if "translations" not in request.model_fields_set:
        return request
    return request.model_copy(update={"translations": stamp_corrections(request.translations, actor, agent=agent)})
