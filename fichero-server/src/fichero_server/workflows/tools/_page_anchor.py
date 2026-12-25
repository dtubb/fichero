"""Where a model's quotation sits on the page: exact places, and the closest real span of a light paraphrase."""

from __future__ import annotations

import difflib
import re as _re
import unicodedata
from typing import Any

from fichero_server.models.anchors import SourceAnchor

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


def line_anchors(lines: list[Any], document_id: str, start: int, end: int) -> list[SourceAnchor]:
    """A span `[start, end)` of a page text as one anchor per tied line it covers, in the lines' order
    (`etp.statement.evidence-anchors-are-ordered`): a name broken over a line end is two anchors."""
    from fichero_server.checking.tie_text import lines_under

    return [SourceAnchor(document_id=document_id, segment_id=line.segment_id,
                         representation_id=line.representation_id,
                         char_start=max(start, line.start) - line.start,
                         char_end=min(end, line.end) - line.start)
            for line in lines_under(lines, start, end)]


def _ordered_evidence(
    lines: list[Any], document_id: str, page_text: str, clause: tuple[int, int], item: dict[str, Any],
) -> tuple[list[SourceAnchor], dict[str, list[SourceAnchor]]]:
    """A statement's ordered evidence and each component's anchors (`etp.statement.evidence-anchors-are-ordered`).

    A component (the subject, verb and object as the model gave them) is anchored when its words occur exactly
    once inside the clause's span; the evidence is the components' anchors and the clause's own, each place
    once, by line in reading order and then by start."""
    start, end = clause
    components: dict[str, list[SourceAnchor]] = {}
    for key, words in (("subject", item.get("name")), ("verb", item.get("verb")), ("object", item.get("object"))):
        words = str(words or "").strip()
        places = _exact_places(page_text[start:end], words) if words else []
        if len(places) == 1:
            on_lines = line_anchors(lines, document_id, start + places[0][0], start + places[0][1])
            if on_lines:
                components[key] = on_lines
    order = {line.segment_id: index for index, line in enumerate(lines)}
    by_place: dict[tuple[Any, ...], SourceAnchor] = {}
    for anchor in [*line_anchors(lines, document_id, start, end), *(a for c in components.values() for a in c)]:
        by_place.setdefault((order[anchor.segment_id], anchor.char_start, anchor.char_end), anchor)
    return [by_place[key] for key in sorted(by_place)], components


def anchor_from_line_map(
    db: Any, document_id: str, start: int | None, end: int | None, given: SourceAnchor | None = None,
) -> SourceAnchor | None:
    """The line a character span of a page's text sits on, from the page's stored line map
    (`kg.statement.source-is-the-line`, #8577), merged into `given` (a rectangle the model gave) when there is one. `given`
    when the span is missing, the page has no map, or its text is no longer the one the map was made for: no line
    beats a wrong one."""
    if given is not None and given.segment_id is not None or start is None or not document_id:
        return given
    from fichero_server.actions.page_text_cache import cached_line_map
    from fichero_server.models import Document

    page = db.get(Document, document_id)
    text = (page.page_content or "") if page is not None else ""
    runs = cached_line_map(db, document_id, text) if text else None
    stop = end if end is not None and end > start else start + 1
    for run in runs or []:
        if run["char_start"] <= start < run["char_end"]:
            line = {"segment_id": run["segment_id"], "representation_id": run.get("representation_id"),
                    "char_start": start - run["char_start"], "char_end": min(stop, run["char_end"]) - run["char_start"]}
            return given.model_copy(update=line) if given is not None else SourceAnchor(document_id=document_id, **line)
    return given
