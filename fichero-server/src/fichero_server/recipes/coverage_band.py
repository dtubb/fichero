"""A card's coverage band for the project's languages and scripts (`designer.filter.coverage-band`, #4948, Step 4.1).

Three sources, and the band says which: Loove's tokenizer coverage for a language or vision-language model
(`llm/language_coverage.py`, read from its cache, never fetched here), the character set for a reader that writes from a
codec (Kraken, Tesseract: `Card.charset`) against the project's glyph inventory or, before any ground truth, the script's
exemplar characters, and else the heuristic, which is "unknown". A band is a rank slot and a row word; it is a refusal
only where a codec writes none of the script (`cannot_write`). Lookups are injected so no test reaches the network.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Callable

if TYPE_CHECKING:
    from fichero_server.recipes.assemble import Answers, Card

#: A band's place in the rank: covered first, unknown between, poor last.
BAND_ORDER = {"covered": 0, "unknown": 1, "poor": 2}
#: Loove's own score bands (`llm.language_coverage.score_band`) read as the card's three.
_LOOVE_BAND = {"excellent": "covered", "good": "covered", "limited": "unknown", "poor": "poor", "unknown": "unknown"}

#: (provider, model, language code) -> Loove's score band word, or None where there is none.
LooveLookup = Callable[[str, str, str], "str | float | None"]


@dataclass(frozen=True)
class Band:
    band: str
    source: str   # loove | character-set | heuristic
    words: str


def _score_band(value: "str | float | None") -> str:
    if value is None:
        return "unknown"
    if isinstance(value, str):
        return _LOOVE_BAND.get(value, "unknown")
    from fichero_server.llm.language_coverage import score_band

    return _LOOVE_BAND[score_band(value)]


def cached_loove(provider: str, model: str, language: str) -> str | None:
    """Loove's band for a model and language from the derived JSON already on this Mac; None when there is none."""
    from fichero_server.llm.language_coverage import cached_language_fit

    return cached_language_fit(provider, model, language)


def _model_of(card: "Card") -> tuple[str, str] | None:
    pin = card.pin or {}
    if pin.get("cloud") and pin.get("model"):
        return str(pin["cloud"]), str(pin["model"])
    if pin.get("hf"):
        return "hf", str(pin["hf"])
    return None


def required_chars(a: "Answers") -> frozenset[str]:
    """The characters a reader must write: the project's glyph inventory, else its scripts' exemplar letters."""
    if a.glyphs:
        return a.glyphs
    from fichero_server.llm.script_coverage import SCRIPT_EXEMPLARS
    from fichero_server.recipes.names import script_name

    return frozenset("".join(SCRIPT_EXEMPLARS.get(script_name(s), "") for s in a.scripts))


def cannot_write(card: "Card", a: "Answers") -> bool:
    """A codec that writes none of what the project needs (the rules refuse it before any call)."""
    need = required_chars(a)
    return card.charset is not None and bool(need) and not (card.charset & need)


def band_of(card: "Card", a: "Answers", *, loove: LooveLookup | None = None,
            inventory: frozenset[str] | None = None) -> Band:
    if card.charset is not None:
        need = inventory if inventory else required_chars(a)
        if not need:
            return Band("unknown", "heuristic", "no characters to judge it on yet")
        missing = need - card.charset
        if not missing:
            return Band("covered", "character-set", f"writes all {len(need)} of your characters")
        return Band("poor", "character-set", f"cannot write {len(missing)} of your {len(need)} characters")
    model = _model_of(card)
    if model is None or not a.languages:
        return Band("unknown", "heuristic", "coverage not measured for this model")
    look = loove or cached_loove
    found = [look(model[0], model[1], lang) for lang in sorted(a.languages)]
    if all(f is None for f in found):
        return Band("unknown", "heuristic", "no Loove coverage for this model and language")
    bands = [_score_band(f) for f in found]
    if "poor" in bands:
        band = "poor"
    elif "unknown" in bands:
        band = "unknown"
    else:
        band = "covered"
    return Band(band, "loove", f"coverage {band}, from Loove")


def with_coverage(cards: "list[Card]", a: "Answers", *, loove: LooveLookup | None = None) -> "list[Card]":
    """The cards with their band set for these answers (`Card.coverage`, `Card.coverage_source`)."""
    out = []
    for c in cards:
        b = band_of(c, a, loove=loove)
        out.append(replace(c, coverage=b.band, coverage_source=b.source, coverage_words=b.words))
    return out
