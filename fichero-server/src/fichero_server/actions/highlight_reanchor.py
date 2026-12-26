"""Highlights follow the words they quoted when a page's text changes (#5077, ruled 2026-10-01).

A text highlight stores ``char_start``/``char_end`` as UTF-16 offsets into ``Document.page_content``
(the Swift frontend's units, #3262). When a correction changes the page's text, those offsets would
land on other words: a plausible wrong quotation that ``promote-to-claim`` would copy into a claim.
So whenever the cache writer replaces the text, every highlight on the page is re-found by the words
it quoted plus a little context on each side (the W3C TextQuoteSelector idea). A highlight that
cannot be found unambiguously keeps its offsets and is FLAGGED in ``metadata["reanchor"]`` with its
quote, so a person can decide; it is never moved silently. A flagged highlight is retried on every
later change, which is how undoing a correction brings it back.
"""
from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

from fichero_server.core.utf16_offsets import utf16_range_to_codepoint_range

CONTEXT = 32
REANCHOR = "reanchor"


def _utf16(text: str, cp: int) -> int:
    return len(text[:cp].encode("utf-16-le")) // 2


def _mapped(matcher: SequenceMatcher, cp: int) -> int:
    """Where an old code-point position sits in the new text (inside an edit: the edit's start)."""
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if i1 <= cp < i2 or (cp == i2 and tag == "equal"):
            return j1 + (cp - i1 if tag == "equal" else 0)
    return len(matcher.b)


def _common_suffix(a: str, b: str) -> int:
    n = 0
    while n < min(len(a), len(b)) and a[-1 - n] == b[-1 - n]:
        n += 1
    return n


def _common_prefix(a: str, b: str) -> int:
    n = 0
    while n < min(len(a), len(b)) and a[n] == b[n]:
        n += 1
    return n


def find_quote(new_text: str, quote: dict, near: int) -> tuple[str, int | None]:
    """Locate ``quote`` ({exact, prefix, suffix}) in ``new_text``. Returns (status, code-point start):
    ``ok`` with a position, or ``lost`` / ``ambiguous`` with None."""
    exact = quote["exact"]
    if not exact:
        return "ok", min(near, len(new_text))
    hits, start = [], new_text.find(exact)
    while start != -1:
        hits.append(start)
        start = new_text.find(exact, start + 1)
    if not hits:
        return "lost", None
    if len(hits) == 1:
        return "ok", hits[0]

    # Several: the context decides; distance from where the edit map puts it breaks a tie.
    def score(h: int) -> tuple[int, int]:
        ctx = _common_suffix(new_text[:h], quote["prefix"]) + _common_prefix(
            new_text[h + len(exact):], quote["suffix"]
        )
        return ctx, -abs(h - near)

    ranked = sorted(hits, key=score, reverse=True)
    if score(ranked[0]) == score(ranked[1]):
        return "ambiguous", None
    return "ok", ranked[0]


def reanchor_highlights(db: Any, document_id: str, old_text: str, new_text: str) -> dict[str, int]:
    """Move every text highlight on ``document_id`` from ``old_text`` to ``new_text``. Returns counts
    by outcome. ponytail: one SequenceMatcher per page change, quadratic in the worst case; a page is
    a few thousand characters, so fine until somebody stores a book as one page."""
    from fichero_server.models.knowledge import Annotation

    counts = {"moved": 0, "unchanged": 0, "flagged": 0}
    anns = [a for a in db.query(Annotation, document_id=document_id)
            if a.char_start is not None and a.char_end is not None]
    if not anns or old_text == new_text:
        return counts
    matcher = SequenceMatcher(None, old_text, new_text, autojunk=False)
    for ann in anns:
        metadata = dict(ann.metadata or {})
        flagged = metadata.get(REANCHOR)
        if flagged:  # its offsets point into some earlier text; only its quote is trustworthy
            quote, near = flagged["quote"], len(new_text) // 2
        else:
            s, e = utf16_range_to_codepoint_range(old_text, ann.char_start, ann.char_end)
            quote = {"exact": old_text[s:e], "prefix": old_text[max(0, s - CONTEXT):s], "suffix": old_text[e:e + CONTEXT]}
            near = _mapped(matcher, s)
        status, cp = find_quote(new_text, quote, near)
        if status != "ok":
            metadata[REANCHOR] = {"status": status, "quote": quote}
            if metadata != (ann.metadata or {}):
                ann.metadata = metadata
                db.save(ann)
            counts["flagged"] += 1
            continue
        start, end = _utf16(new_text, cp), _utf16(new_text, cp + len(quote["exact"]))
        metadata.pop(REANCHOR, None)
        if (start, end) == (ann.char_start, ann.char_end) and metadata == (ann.metadata or {}):
            counts["unchanged"] += 1
            continue
        if ann.anchor is not None and (ann.anchor.char_start, ann.anchor.char_end) == (ann.char_start, ann.char_end):
            ann.anchor = ann.anchor.model_copy(update={"char_start": start, "char_end": end})
        ann.char_start, ann.char_end, ann.metadata = start, end, metadata
        db.save(ann)
        counts["moved"] += 1
    return counts


def reanchor_mark_targets(
    db: Any, document_id: str, old_text: str, old_lines: list[dict], new_text: str, new_lines: list[dict]
) -> dict[str, int]:
    """Move the character ranges of marks made on a SELECTION (`Annotation.targets`, offsets in
    UTF-16 into one line's reading) when that line's text changes. Each line's old and new text come
    from the page text and its line map before and after the change. Same rule as highlights: re-found
    by its quote and context, flagged (``metadata["reanchor"]`` with ``segment_id``) when lost or
    ambiguous, never moved silently (#5077)."""
    from fichero_server.models.knowledge import Annotation

    counts = {"moved": 0, "unchanged": 0, "flagged": 0}
    old_by = {ln["segment_id"]: old_text[ln["char_start"]:ln["char_end"]] for ln in old_lines}
    new_by = {ln["segment_id"]: new_text[ln["char_start"]:ln["char_end"]] for ln in new_lines}
    for ann in db.query(Annotation, document_id=document_id):
        targets = list(ann.targets or [])
        changed = False
        for i, target in enumerate(targets):
            seg = target.segment_id
            if target.char_start is None or seg not in old_by or seg not in new_by:
                continue
            before, after = old_by[seg], new_by[seg]
            if before == after:
                continue
            s, e = utf16_range_to_codepoint_range(before, target.char_start, target.char_end)
            quote = {"exact": before[s:e], "prefix": before[max(0, s - CONTEXT):s], "suffix": before[e:e + CONTEXT]}
            status, cp = find_quote(after, quote, _mapped(SequenceMatcher(None, before, after, autojunk=False), s))
            metadata = dict(ann.metadata or {})
            if status != "ok":
                metadata[REANCHOR] = {"status": status, "quote": quote, "segment_id": seg}
                ann.metadata, changed = metadata, True
                counts["flagged"] += 1
                continue
            targets[i] = target.model_copy(update={
                "char_start": _utf16(after, cp), "char_end": _utf16(after, cp + len(quote["exact"]))})
            changed = True
            counts["moved"] += 1
        if changed:
            ann.targets = targets
            db.save(ann)
    return counts


def reanchor_claims(db: Any, document_id: str, old_text: str, new_text: str) -> dict[str, int]:
    """Carry every placed statement on ``document_id`` from ``old_text`` to ``new_text`` by its
    characters (`etp.statement.anchor-names-its-revision`, `readings.replace_stretch`): found once,
    its offsets and line anchors move with its words; found several times, ``anchor_state`` is
    ``ambiguous`` with the candidates kept; not found, ``unplaced``. When not placed, the offsets and line
    anchors are cleared and ``source_excerpt`` is kept: never re-measured by position. Offsets are
    code points. Returns counts by outcome."""
    from fichero_server.checking.tie_text import line_spans
    from fichero_server.models.knowledge import KnowledgeClaim
    from fichero_server.models.readings import replace_stretch
    from fichero_server.workflows.tools._page_anchor import _exact_places, line_anchors
    from fichero_server.workflows.tools.extractors import _on_line

    counts = {"moved": 0, "unchanged": 0, "ambiguous": 0, "unplaced": 0}
    claims = [c for c in db.query(KnowledgeClaim, source_document_id=document_id)
              if c.source_char_start is not None and c.source_char_end is not None]
    if not claims or old_text == new_text:
        return counts
    lines = None
    for claim in claims:
        start, end = claim.source_char_start, claim.source_char_end
        # The page text is the document's cache, not one reading; the line anchors name their readings.
        placed = replace_stretch(old_text=old_text, char_start=start, char_end=end,
                                 new_text=new_text, new_representation_id=document_id)
        meta = dict(claim.metadata or {})
        if placed.placed:
            if (placed.char_start, placed.char_end) == (start, end):
                counts["unchanged"] += 1
                continue
            if lines is None:
                lines = line_spans(db, document_id, new_text)
            on_lines = line_anchors(lines, document_id, placed.char_start, placed.char_end)
            claim.source_char_start, claim.source_char_end = placed.char_start, placed.char_end
            claim.source_anchor = _on_line(claim.source_anchor, on_lines[0] if on_lines else None)
            claim.evidence_anchors = on_lines
            # ponytail: component anchors are line-relative and name the reading they were measured on,
            # so they stay true of that reading; re-finding each component in the new line is the upgrade.
            meta["anchor_state"] = "exact"
            for key in ("anchor_candidates", "anchor_reason"):
                meta.pop(key, None)
            counts["moved"] += 1
        else:
            candidates = _exact_places(new_text, old_text[start:end]) if 0 <= start < end <= len(old_text) else []
            if len(candidates) > 1:
                meta["anchor_state"] = "ambiguous"
                meta["anchor_candidates"] = [list(place) for place in candidates]
            else:
                meta["anchor_state"] = "unplaced"
                meta.pop("anchor_candidates", None)
            meta["anchor_reason"] = placed.reason
            claim.source_char_start = claim.source_char_end = None
            claim.evidence_anchors, claim.component_anchors = [], {}
            if claim.source_anchor is not None:
                claim.source_anchor = claim.source_anchor.model_copy(update={"char_start": None, "char_end": None})
            counts[meta["anchor_state"]] += 1
        claim.metadata = meta
        db.save(claim)
    return counts
