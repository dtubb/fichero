"""The accent-insensitive fold search matches under (#4363, #6897), moved out of the package `__init__`."""
from __future__ import annotations

import unicodedata


def _fold_for_search(text: str) -> str:
    """Normalise text for accent/diacritic-insensitive substring MATCHING.

    The fold, stated explicitly (#4363): ``casefold`` → ``NFKD`` → drop
    combining marks (category Mn). Applied symmetrically to the query and to
    the content AT MATCH TIME ONLY — the stored text keeps every mark
    exactly as transcribed (folding storage would destroy evidence of what
    the document says; see the diplomatic/normalized split, #3312).

    Why each step:
    * ``casefold`` not ``lower`` — Greek final sigma (ς) folds to σ, German
      ß to ss; ``lower`` does neither, so 'ΧΟΧΌΣ'-style queries missed.
    * ``NFKD`` not ``NFD`` — compatibility decomposition also folds CJK
      full-width forms (ａ→a), ligatures (ﬁ→fi) and Arabic presentation
      forms toward their base letters; NFD left all of those unmatchable
      from an ordinary keyboard. NFC-vs-NFD input differences vanish under
      either, so normalization-form insensitivity is preserved.
    * Mn-strip — 'Quibdó' → 'quibdo', 'CAFÉ' → 'cafe', typed-ASCII queries
      match full-diacritic transcription, which is the corpus's daily case.

    Declared limitation, decided rather than pretended away: Turkish dotless
    ı folds to itself. Equating i/ı needs locale knowledge a corpus-wide
    fold does not have, and folding them together would corrupt matching for
    every other language. (İ does fold to i: casefold yields i+combining
    dot, and the Mn-strip removes the dot.)

    Stable + fast (no compilation, no regex). Pure-string in/out so it
    composes with pandas `str.contains` and any other str path.
    """
    if not text:
        return ""
    if text.isascii():  # NFKD leaves ASCII alone and ASCII has no combining marks: the fold is the casefold (#6897)
        return text.casefold()
    # SCRIPT-AWARE mark handling (Daniel's ruling, #4604 Q9): combining marks
    # are ACCENTS in Latin/Greek/Cyrillic (and optional pointing in
    # Arabic/Hebrew) — strip them so keyboard-ASCII queries match. In the
    # abugidas (Devanagari, the other Indic scripts, Thai/Lao, Tibetan,
    # Myanmar, Khmer) a combining mark IS a vowel — stripping it collapses
    # distinct words (कि→क) and mangles Sanskrit search. So a mark survives
    # exactly when its BASE character belongs to a mark-significant script.
    out: list[str] = []
    base_preserves_marks = False
    for c in unicodedata.normalize("NFKD", text.casefold()):
        if unicodedata.category(c) == "Mn":
            if base_preserves_marks:
                out.append(c)
            continue
        base_preserves_marks = c >= "\u0900" and _script_preserves_marks(ord(c))  # every significant range starts at U+0900
        out.append(c)
    return "".join(out)


def _script_preserves_marks(codepoint: int) -> bool:
    """True for scripts whose combining marks carry lexical meaning (vowel
    signs, not accents) and must survive `_fold_for_search`."""
    return any(lo <= codepoint <= hi for lo, hi in _MARK_SIGNIFICANT_RANGES)


# The abugida blocks: Indic (Devanagari…Sinhala), Thai/Lao, Tibetan,
# Myanmar, Khmer, and the Devanagari Extended/Vedic blocks Sanskrit uses.
_MARK_SIGNIFICANT_RANGES: tuple[tuple[int, int], ...] = (
    (0x0900, 0x0DFF),  # Devanagari … Sinhala
    (0x0E00, 0x0EFF),  # Thai, Lao
    (0x0F00, 0x0FFF),  # Tibetan
    (0x1000, 0x109F),  # Myanmar
    (0x1780, 0x17FF),  # Khmer
    (0x1CD0, 0x1CFF),  # Vedic Extensions
    (0xA8E0, 0xA8FF),  # Devanagari Extended
)
