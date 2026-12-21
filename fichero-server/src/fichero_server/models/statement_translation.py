"""A translation of a statement or a name form into one target (#7162).

`kg.lang.translation-is-a-field-on-the-statement` in `specs/kg/kg-entities-and-statements.md`. Imports only
pydantic and the clock, so `models.knowledge` can import it without a cycle.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from fichero_server.core.timeutil import utc_now


class TranslationProducer(BaseModel):
    """Who or what made a translation record (`kg.lang.translation-is-a-field-on-the-statement`)."""

    model_config = ConfigDict(extra="forbid")

    kind: Literal["tool", "model", "person"]
    #: The Tool's name (`text_translate`), when a Tool made it.
    tool: str | None = None
    model: str | None = None
    prompt_version: str | None = None
    #: The recipe Step and run that wrote it.
    step: str | None = None
    run: str | None = None


class StatementTranslation(BaseModel):
    """One translation of a statement, or of a name form, into one target (#7162).

    The original stays the record; this is derived from it. `of` is a hash of the original's
    subject, verb and object as they stood when it was made."""

    model_config = ConfigDict(extra="forbid")

    #: `translation:<tag>` (BCP 47) or a level name such as `modernised`.
    target: str = Field(min_length=1)
    #: The translated parts and the composed sentence; a part with no translation is null.
    subject: str | None = None
    verb: str | None = None
    object: str | None = None
    text: str | None = None
    producer: TranslationProducer
    made_at: datetime = Field(default_factory=utc_now)
    of: str | None = None
    state: Literal["machine", "corrected", "stale"] = "machine"
    corrected_by: str | None = None
    corrected_at: datetime | None = None
    #: The machine text the correction replaced.
    was: str | None = None


def _one_translation_per_target(entries: list[StatementTranslation]) -> list[StatementTranslation]:
    targets = [entry.target for entry in entries]
    repeated = sorted({target for target in targets if targets.count(target) > 1})
    if repeated:
        raise ValueError(f"more than one translation for target(s) {repeated}")
    return entries


#: At most one entry per target.
StatementTranslations = Annotated[list[StatementTranslation], AfterValidator(_one_translation_per_target)]


def merge_translations(
    current: list[StatementTranslation], written: list[StatementTranslation]
) -> list[StatementTranslation]:
    """`current` with each written entry replacing the one for its target; other targets kept."""
    replaced = {entry.target for entry in written}
    return [entry for entry in current if entry.target not in replaced] + list(written)
