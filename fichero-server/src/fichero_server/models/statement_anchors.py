"""A statement's anchor may not be empty (`etp.statement.anchor-offsets-are-half-open-code-points`, #7939).

`start == end` names no characters. The check is on the statement (`KnowledgeClaim`), not on the shared
`SourceAnchor`: a segment's anchor keeps its empty span for a line read as blank (ruling 2026-12-26). Kept apart
from `models/knowledge.py` so that module stays under its size ratchet.
"""

from __future__ import annotations

from typing import Any


def empty_anchor_reason(claim: Any) -> str | None:
    """Why a claim's offsets or one of its anchors is empty, or None."""
    spans = [("source_char_start/source_char_end", claim.source_char_start, claim.source_char_end)]
    anchors = [("source_anchor", claim.source_anchor)] if claim.source_anchor is not None else []
    anchors += [(f"evidence_anchors[{i}]", a) for i, a in enumerate(claim.evidence_anchors)]
    anchors += [(f"component_anchors[{k}][{i}]", a) for k, v in claim.component_anchors.items() for i, a in enumerate(v)]
    spans += [(name, a.char_start, a.char_end) for name, a in anchors]
    for name, start, end in spans:
        if start is not None and start == end:
            return f"a statement's anchor may not be empty: {name} is {start}..{end}"
    return None


def refuse_an_empty_anchor(claim: Any) -> Any:
    """`KnowledgeClaim`'s after-validator: raise on an empty anchor, else return the claim."""
    reason = empty_anchor_reason(claim)
    if reason:
        raise ValueError(reason)
    return claim
