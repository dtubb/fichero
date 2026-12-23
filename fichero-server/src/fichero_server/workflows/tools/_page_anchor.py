"""Where a model's quotation sits on the page: exact places, and the closest real span of a light paraphrase."""

from __future__ import annotations

import difflib
import re as _re
import unicodedata

# Fuzzy verbatim anchoring (#4494 follow-up). A model's supporting quote is
# often a light paraphrase of the page — a dropped "Also", a "Those" the model
# left out — so an EXACT substring search finds nothing and a genuine statement
# is orphaned with no page anchor (observed: "believed to be among His Party"
# vs the page's "Also Believed to be Among Those in His Party"). Rather than
# reject outright, find the CLOSEST real page span: tokenise both, align with
# difflib, and if enough of the quote's words land contiguously on the page,
# anchor to that REAL span. The stored quote is then the page's OWN words (a
# true substring, so highlight still lands), and the model's version is kept as
# a labelled `model_paraphrase` signal so nothing pretends it was verbatim.
_ANCHOR_WORD_RE = _re.compile(r"\S+")


def _fold_for_anchor(word: str) -> str:
    """Case-, accent- and edge-punctuation-folded word, for fuzzy alignment."""
    folded = unicodedata.normalize("NFKD", word)
    folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
    return folded.casefold().strip(".,;:!?¿¡\"'“”‘’()[]{}")


def _exact_places(page: str, quote: str) -> list[tuple[int, int]]:
    """Every `[start, end)` where ``quote`` occurs in ``page`` code point for code point, no folding."""
    places: list[tuple[int, int]] = []
    idx = page.find(quote)
    while idx >= 0:
        places.append((idx, idx + len(quote)))
        idx = page.find(quote, idx + 1)
    return places


def _fuzzy_anchor(
    page: str,
    quote: str,
    *,
    min_coverage: float = 0.75,
    max_span_ratio: float = 3.0,
) -> tuple[int, int] | None:
    """Character span of ``page`` best matching ``quote``, or None.

    Word-level difflib alignment on case/accent-folded tokens. Requires at
    least two quote words (a one-word quote is too weak to anchor without
    false hits), that ``min_coverage`` of the quote's words align onto the
    page, and that the matched page window does not balloon past
    ``max_span_ratio`` × the quote length (which would mean the words matched
    scattered across unrelated text rather than one contiguous span).
    """
    page_words = [(m.start(), m.end()) for m in _ANCHOR_WORD_RE.finditer(page)]
    page_norm = [_fold_for_anchor(page[s:e]) for s, e in page_words]
    quote_norm = [
        folded
        for folded in (_fold_for_anchor(w) for w in _ANCHOR_WORD_RE.findall(quote))
        if folded
    ]
    if len(quote_norm) < 2 or not page_norm:
        return None
    matcher = difflib.SequenceMatcher(a=page_norm, b=quote_norm, autojunk=False)
    blocks = [b for b in matcher.get_matching_blocks() if b.size]
    if not blocks:
        return None
    matched_words = sum(b.size for b in blocks)
    if matched_words / len(quote_norm) < min_coverage:
        return None
    first_page_word = blocks[0].a
    last_page_word = blocks[-1].a + blocks[-1].size - 1
    span_words = last_page_word - first_page_word + 1
    if span_words > max_span_ratio * len(quote_norm):
        return None
    return page_words[first_page_word][0], page_words[last_page_word][1]
