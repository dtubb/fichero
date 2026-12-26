"""The one place a reading prompt names the source: language, script, direction, hand and the script's reading guide (#8408).

Every reader (page, region, line, re-ask, review) takes its hint from `source_hint`, built from the RESOLVED settings
(`workflows/tools/vision_base.page_reading_source`). Names come from `recipes/names` (the language and script tables);
the guide is the context of the review profile that fits (`recipes/review_profiles.choose`), never a second copy.
"""
from __future__ import annotations

_UNKNOWN = ("und", "unknown", "auto", "", None)
_DIRECTIONS = {"ttb": "top to bottom", "btt": "bottom to top", "rtl": "right to left", "ltr": "left to right"}
#: Names a tag is also known by, said beside the table's own (Kawi is the Old Javanese of the inscriptions and kakawin).
_ALSO_CALLED = {"kaw": "Old Javanese"}


def _language_words(language: str) -> str:
    from fichero_server.recipes.names import language_name

    name = language_name(language)
    also = _ALSO_CALLED.get(language.split("-")[0].lower())
    return f"{name} (also called {also})" if also else name


#: What a line picture is cut from, by the project's material (`readers.kinds.prompt-names-the-material`). A project that ticked
#: several materials has no one word for its pages, so the instruction says only "page"; one that said nothing keeps "handwritten".
_PAGE_OF = {"handwriting": "handwritten page", "print": "printed page", "typescript": "typewritten page", "mixed": "page"}


def page_words(material: str | None) -> str:
    """The noun phrase for the page the pictures are cut from; refuses a material it has no words for."""
    if material in (None, ""):
        return _PAGE_OF["handwriting"]
    if material not in _PAGE_OF:
        raise ValueError(f"no words for material {material!r}; known: {', '.join(_PAGE_OF)}")
    return _PAGE_OF[material]


def source_hint(language: str | None, script: str | None = None, direction: str | None = None, hand: str | None = None) -> str:
    """` (in <language>, <script>, written <direction>, <hand>)`, or "" when the language is unknown."""
    from fichero_server.recipes.names import script_name

    if language in _UNKNOWN:
        return ""
    parts = [_language_words(language)]
    if script and script not in _UNKNOWN:
        parts.append(f"{script_name(script)} script ({script})")
    if direction in _DIRECTIONS:
        parts.append(f"written {_DIRECTIONS[direction]}")
    if hand:
        parts.append(hand)
    return f" (in {', '.join(parts)})"


def reading_guide(language: str | None, script: str | None = None) -> str:
    """The reading guide for the source: the context of the shipped review profile that fits its language and script;
    "" when only the generic profile does (no guide is made for it)."""
    from fichero_server.recipes.review_profiles import choose

    if language in _UNKNOWN:
        return ""
    answers = {"languages": [language], **({"scripts": [script]} if script and script not in _UNKNOWN else {})}
    profile, _why = choose(answers)
    return "" if profile.id == "generic" else profile.context


def guide_note(language: str | None, script: str | None = None) -> str:
    """The reading guide as a sentence to append to a prompt; "" when the source has none."""
    guide = reading_guide(language, script)
    return f" Reading guide: {guide}" if guide else ""
