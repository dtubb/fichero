"""kg.confidence.source-is-true and kg.confidence.no-made-up-figure (#6761).

A figure's source names what produced it; nothing is stored as a confidence that nobody measured.
The closed vocabulary is `measured`, `rule`, `prior` and absent. The extractor writer used to stamp
`llm` on rows no language model made and stored 0.7 / 0.5 / 0.3 chosen in code.
"""

from __future__ import annotations

import pytest

from fichero_server.knowledge._common import CONFIDENCE_SOURCES, stated_confidence
from fichero_server.models.knowledge import (
    AttributionStep,
    EvidentialDateRange,
    EvidentialPlace,
    KnowledgeClaim,
    SourceSupport,
    EntityType,
)
from fichero_server.workflows.tools._entity_writer import save_claim
from fichero_server.workflows.tools.extractors import _write_kg_rows


def _import(db, provider, item=None, doc="doc-1"):
    _write_kg_rows(
        db,
        section={"name": "people", "entity_type": EntityType.person},
        items=[item or {"name": "Ana", "verb": "signed", "object": "the deed"}],
        container_id=doc,
        page_label="1",
        source_excerpt="Ana signed the deed.",
        provider=provider,
        model="m",
    )
    (claim,) = db.query(KnowledgeClaim, source_document_id=doc)
    return claim


@pytest.mark.parametrize("provider", ["spacy", "anthropic", "openai", "ner:token-classification"])
def test_extractor_row_names_no_source_it_did_not_have(db, provider):
    claim = _import(db, provider)
    assert claim.confidence_source is None
    assert claim.evidential_confidence_source is None


def test_extractor_row_has_no_made_up_figure(db):
    complete = _import(db, "anthropic", doc="doc-a")
    synthesised = _import(db, "anthropic", {"name": "Ben", "context": "was there"}, doc="doc-b")
    rejected = _import(
        db,
        "anthropic",
        {"name": "Cy", "verb": "owned", "object": "a mill", "epistemic_status": "rejected"},
        doc="doc-c",
    )
    for claim in (complete, synthesised, rejected):
        assert claim.confidence is None
        assert claim.evidential_confidence is None
        for support in claim.source_supports:
            assert support.support_confidence is None
        for step in claim.attribution_chain:
            assert step.confidence is None


def test_save_claim_without_a_figure_stores_none(db):
    claim_id = save_claim(db, text="Ana signed.", source_document_id="doc-1")
    claim = db.get(KnowledgeClaim, claim_id)
    assert claim.confidence is None
    assert claim.confidence_source is None


def test_model_defaults_are_absent():
    assert KnowledgeClaim(text="t", source_document_id="d").confidence is None
    assert EvidentialDateRange(basis="asserted").confidence is None
    assert EvidentialPlace(label="Lima", basis="asserted").confidence is None
    assert AttributionStep(role="asserter", basis="asserted").confidence is None
    assert SourceSupport(source_document_id="d").support_confidence is None


def test_date_from_document_description_is_unmeasured(db):
    from fichero_server.models import Document, DocType

    doc = Document(name="d", path="/tmp/d.pdf", doc_type=DocType.file, source_metadata={"date": "1560-04-10"})
    db.save(doc)
    claim = _import(db, "anthropic", doc=doc.id)
    anchored = [v for v in claim.date_values if v.basis == "source_anchored"]
    assert anchored, "the document's date should bound the claim"
    assert all(v.confidence is None for v in anchored)


def test_closed_vocabulary():
    assert CONFIDENCE_SOURCES == ("measured", "rule", "prior")


@pytest.mark.parametrize("source", [None, "llm", "heuristic", "default", "llm_logprob", "corroboration"])
def test_stored_old_figure_reads_as_unmeasured(source):
    assert stated_confidence(0.7, source) is None


@pytest.mark.parametrize("source", ["measured", "rule", "prior"])
def test_closed_vocabulary_figure_is_read(source):
    assert stated_confidence(0.7, source) == 0.7


def test_no_figure_reads_as_none():
    assert stated_confidence(None, "measured") is None
