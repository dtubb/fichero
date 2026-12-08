"""
Lightweight language detection for catalogue / extractor / cleanup tools.

Default scope: English vs Spanish (the two languages Fichero ships
prompts for today). Returns the canonical English name of the language
that callers can pass straight into the prompt builders. Detection itself is `multilingual.detect_language` (the one detector, #7242);
this module adapts its answer to the canonical language name the prompt
builders take, and holds the output-language resolution.
"""

from __future__ import annotations

from collections import Counter

from fichero_server.llm.multilingual import (
    _LANG_HINTS,
    _WORD_RE,
    SUPPORTED_LANGUAGES,
    _select_detection_sample,
)

def detected_language_name(text: str, default: str = "English") -> str:
    """The canonical English name of the language `multilingual.detect_language` finds in `text`, or `default`
    when it says it is not reliable."""
    from fichero_server.llm.multilingual import detect_language

    result = detect_language(text)
    if not result.is_reliable:
        return default
    return SUPPORTED_LANGUAGES.get(result.language, default)


#: What it takes to call a page another language than its project's (#5708): this many function words, and the
#: winner this many times the other. A page of HTR noise ("L isdusnt. crst a it") has a handful of stray "a"/"it"
#: and is never confidently English.
CONFIDENT_HITS = 8
CONFIDENT_RATIO = 3.0


def confident_language(text: str) -> str | None:
    """The page's language only when its text says so clearly (`CONFIDENT_HITS`, `CONFIDENT_RATIO`), else None."""
    if not text:
        return None
    words = [w.lower() for w in _WORD_RE.findall(_select_detection_sample(text))]
    counts: Counter[str] = Counter()
    for word in words:
        for lang, hints in _LANG_HINTS.items():
            if word in hints:
                counts[lang] += 1
    if not counts:
        return None
    (top, hits), *rest = counts.most_common() + [("", 0)]
    second = rest[0][1] if rest else 0
    return top if hits >= CONFIDENT_HITS and hits >= CONFIDENT_RATIO * max(second, 1) else None


def resolve_output_language(
    requested: str | None,
    text: str,
    default: str = "English",
    primary_language: str | None = None,
) -> str:
    """Resolve a tool's `output_language` config value into a concrete
    language name. Treats "" / None / "auto" as "detect from text";
    everything else passes through unchanged so users can still pin a
    specific language in the workflow editor. When a primary-language
    override is configured, it wins over auto-detect but not over an
    explicit per-workflow language.
    """
    if requested and requested.lower() not in {"", "auto"}:
        return requested
    if primary_language and primary_language.strip():
        return primary_language.strip()
    return detected_language_name(text, default=default)


def configured_primary_language() -> str | None:
    """The library's master output language, or None when unset (#4172).

    Every tool that resolves an output language must consult this, or the same
    library produces different languages depending on which extraction path
    ran — which is what made SVO statements drift with no LLM misbehaviour
    involved. Two of the three call sites were skipping it.

    Imported lazily: `fichero_server.db.app` pulls in the app database, and
    `lang_detect` is imported from tool modules that must stay cheap.
    """
    from fichero_server.db.app import get_app_db

    return get_app_db().get_setting("default_primary_language")
