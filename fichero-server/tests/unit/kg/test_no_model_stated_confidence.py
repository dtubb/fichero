"""kg.confidence.model-says-so-is-not-a-figure (#6761): a language model's own stated certainty is
never stored as a confidence; the prompts ask for none."""

from __future__ import annotations

from fichero_server.models.knowledge import EntityType, KnowledgeClaim, ReferenceCitationLocation  # noqa: F401
from fichero_server.workflows.tools.extractors import _SECTIONS, _write_kg_rows


def test_item_confidence_from_the_model_is_not_stored(db):
    _write_kg_rows(
        db,
        section={"name": "people", "entity_type": EntityType.person},
        items=[{"name": "Ana", "verb": "signed", "object": "the deed", "confidence": 0.99, "certainty": 0.9}],
        container_id="doc-1",
        source_excerpt="Ana signed the deed.",
        provider="anthropic",
        model="m",
    )
    (claim,) = db.query(KnowledgeClaim, source_document_id="doc-1")
    assert claim.confidence is None
    assert claim.confidence_source is None


def test_citation_usage_claim_takes_no_model_confidence(db):
    section = next(s for s in _SECTIONS if s["name"] == "citation_usage_extract")
    _write_kg_rows(
        db,
        section,
        [{"marker": "(Doe 1999)", "cited_work": "Doe 1999", "stance": "cites",
          "claim_text": "Smith cites Doe.", "excerpt": "Smith cites Doe (Doe 1999).", "confidence": 0.82}],
        "doc-2",
        source_excerpt="Smith cites Doe (Doe 1999).",
        provider="openai",
        model="gpt",
    )
    (claim,) = db.query(KnowledgeClaim, source_document_id="doc-2")
    assert claim.confidence is None
    assert claim.confidence_source is None


def test_no_extractor_prompt_asks_for_a_confidence():
    for section in _SECTIONS:
        assert "confidence" not in (section.get("item_shape") or ""), section["name"]
        assert "confidence" not in (section.get("instruction") or "").lower(), section["name"]


def test_book_index_topic_statement_has_no_confidence_field():
    from fichero_server.workflows.tools.book_index import _TopicStatement

    assert "confidence" not in _TopicStatement.model_fields
