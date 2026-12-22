"""The one place a reading prompt names the source: language, script, direction, hand (#8408)."""
from __future__ import annotations

_UNKNOWN = ("und", "unknown", "auto", "", None)
_LANGUAGES = {"ojv": "Old Javanese", "jv": "Javanese", "ban": "Balinese", "si": "Sinhala", "mn": "Mongolian"}
_SCRIPTS = {"Bali": "Balinese script (Bali)", "Java": "Javanese script (Java)", "Sinh": "Sinhala script (Sinh)",
            "Mong": "Mongolian script (Mong)"}
_DIRECTIONS = {"ttb": "top to bottom", "btt": "bottom to top", "rtl": "right to left", "ltr": "left to right"}


def source_hint(language: str | None, script: str | None = None, direction: str | None = None, hand: str | None = None) -> str:
    """` (in <language>, <script>, written <direction>, <hand>)`, or "" when the language is unknown."""
    if language in _UNKNOWN:
        return ""
    parts = [_LANGUAGES.get(language, language)]
    if script and script not in _UNKNOWN:
        parts.append(_SCRIPTS.get(script, f"{script} script"))
    if direction in _DIRECTIONS:
        parts.append(f"written {_DIRECTIONS[direction]}")
    if hand:
        parts.append(hand)
    return f" (in {', '.join(parts)})"
