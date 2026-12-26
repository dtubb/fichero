"""`etp.statement.anchor-offsets-are-half-open-code-points` (#7939): a claim's `source_char_start` and
`source_char_end` count Unicode code points of the page's stored text, half-open, so the slice is
`text[start:end]` in Python.

A highlight is still recorded in UTF-16 (what the app's text view reports); promoting it to a claim is
where the unit changes, and the claim must not carry the highlight's UTF-16 numbers.
"""
from __future__ import annotations

import pytest

from fichero_server.api.routes.document.annotations import promote_to_claim_impl
from fichero_server.models import Document
from fichero_server.models.anchors import SourceAnchor
from fichero_server.models.knowledge import Annotation, AnnotationKind

pytestmark = pytest.mark.source_model

# A combining accent, a character outside the Basic Multilingual Plane and a right-to-left word.
_TEXT = "José \U0001d11e paid שלום to the notary"
_WORDS = "שלום to the notary"


def _u16(text: str, cp: int) -> int:
    return len(text[:cp].encode("utf-16-le")) // 2


def test_a_promoted_highlight_gives_the_claim_code_point_offsets(db):
    doc = Document(name="deed", page_content=_TEXT)
    db.save(doc)
    start = _TEXT.index(_WORDS)
    end = start + len(_WORDS)
    u16_start, u16_end = _u16(_TEXT, start), _u16(_TEXT, end)
    assert (u16_start, u16_end) != (start, end)  # the page makes the two units differ
    ann = Annotation(
        document_id=doc.id, kind=AnnotationKind.highlight, char_start=u16_start, char_end=u16_end,
        anchor=SourceAnchor(document_id=doc.id, char_start=u16_start, char_end=u16_end),
    )
    db.save(ann)

    _ann, claim, _before = promote_to_claim_impl(db, ann.id)

    assert (claim.source_char_start, claim.source_char_end) == (start, end)
    assert _TEXT[claim.source_char_start:claim.source_char_end] == _WORDS
    assert claim.source_excerpt == _WORDS
    assert (claim.source_anchor.char_start, claim.source_anchor.char_end) == (start, end)
    # The highlight itself keeps the unit it was recorded in.
    kept = db.get(Annotation, ann.id)
    assert (kept.char_start, kept.char_end) == (u16_start, u16_end)


def test_the_apps_selection_and_the_engines_slice_give_the_same_two_integers():
    """The app half is `CodePointOffset` (SpanOffsetConversionTests.swift), which turns the UTF-16 selection 9..13
    of this same line into 8..12: the engine's slice of the right-to-left word at those integers."""
    line = "José \U0001F600 שלום"
    assert line[8:12] == "שלום"
    assert (_u16(line, 8), _u16(line, 12)) == (9, 13)
