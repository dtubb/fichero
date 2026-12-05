"""kg.confidence.three-questions-apart (#6764).

A second source repeating a statement adds to the evidential count and leaves the first
source's extraction confidence, its source label and the evidential figure as they were.
"""

from __future__ import annotations

from fichero_server.models.knowledge import KnowledgeClaim, SourceSupport
from fichero_server.workflows.tools._entity_writer import save_claim


def _save(db, doc, confidence, *, support_from=None):
    """The same statement on another page, with the support it carries, reaches the corroborating
    merge (the same page is the earlier dedup, which does not corroborate)."""
    return save_claim(
        db,
        text="Ana signed the deed.",
        source_page_label=doc,
        source_document_id="doc-1",
        source_supports=[SourceSupport(source_document_id=doc)] if support_from is None else None,
        subject_canonical="Ana",
        predicate_verb="signed",
        object_phrase="the deed",
        confidence=confidence,
        confidence_origin="measured" if confidence is not None else None,
    )


def test_a_second_source_leaves_the_extraction_confidence_alone(db):
    first = _save(db, "doc-1", 0.6)
    before = db.get(KnowledgeClaim, first)
    evidential = (before.evidential_confidence, before.evidential_confidence_source)

    again = _save(db, "doc-2", 0.5)
    third = _save(db, "doc-3", 0.4)

    assert again == first and third == first
    loaded = db.get(KnowledgeClaim, first)
    assert loaded.corroboration_count == 3
    assert loaded.confidence == 0.6
    assert loaded.confidence_source == "measured"
    assert (loaded.evidential_confidence, loaded.evidential_confidence_source) == evidential


def test_a_source_with_no_figure_adds_no_figure(db):
    first = _save(db, "doc-1", None)
    _save(db, "doc-2", None)
    loaded = db.get(KnowledgeClaim, first)
    assert loaded.corroboration_count == 2
    assert loaded.confidence is None
    assert loaded.confidence_source is None
    assert loaded.evidential_confidence is None

