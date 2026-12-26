"""`etp.statement.anchor-names-its-revision` (#8183): when a correction changes a page's text, a
statement's anchor is carried over by matching characters (`readings.replace_stretch`) or marked
unplaced; it is never re-measured by position alone. Through the real correction
(`representation.create` + `reading.choose`), as `test_highlights_follow_corrections.py` does."""
from __future__ import annotations

import pytest

from fichero_server.models import Document
from fichero_server.models.knowledge import KnowledgeClaim

from .test_page_content_is_a_cache import _converted, _correct

pytestmark = pytest.mark.source_model


def _claim(db, doc_id: str, words: str) -> KnowledgeClaim:
    text = db.get(Document, doc_id).page_content
    start = text.index(words)
    claim = KnowledgeClaim(text=f"a statement on {words}", source_document_id=doc_id, source_excerpt=words,
                           source_char_start=start, source_char_end=start + len(words),
                           metadata={"anchor_state": "exact"})
    db.save(claim)
    return claim


def test_correcting_a_word_before_the_name_moves_the_anchor_with_the_name(db, client):
    page, _art, row = _converted(db, client)
    claim = _claim(db, page.id, "sailed from Cadiz")
    old = (claim.source_char_start, claim.source_char_end)
    _correct(db, page, row)  # line 0 gets longer, so every later offset shifts
    got = db.get(KnowledgeClaim, claim.id)
    text = db.get(Document, page.id).page_content
    assert (got.source_char_start, got.source_char_end) != old
    assert text[got.source_char_start:got.source_char_end] == "sailed from Cadiz"
    assert got.metadata["anchor_state"] == "exact"


def test_deleting_the_name_leaves_the_anchor_unplaced_not_re_anchored(db, client):
    page, _art, row = _converted(db, client)
    claim = _claim(db, page.id, "our Lord")
    _correct(db, page, row, content="In the year of grace")
    got = db.get(KnowledgeClaim, claim.id)
    assert (got.source_char_start, got.source_char_end) == (None, None)
    assert got.metadata["anchor_state"] == "unplaced"
    assert "our Lord" in got.metadata["anchor_reason"]
    assert got.source_excerpt == "our Lord"
    assert got.evidence_anchors == [] and got.component_anchors == {}
