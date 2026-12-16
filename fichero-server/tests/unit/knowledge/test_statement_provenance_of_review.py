"""A written statement carries who proposed it, who reviewed it, the verdict and why (#7824)."""

from __future__ import annotations

import pytest

from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.workflows.tools.extractors import _SECTIONS, _write_kg_rows


@pytest.fixture(autouse=True)
def _no_embedding(db, monkeypatch):
    for name in ("schedule_entity_embedding", "schedule_claim_embedding", "schedule_claim_embeddings"):
        monkeypatch.setattr(db, name, lambda *a, **k: None)


def test_the_review_is_stored_on_the_claim(db):
    review = {"proposed_by": "spacy:es", "reviewed_by": "omlx:local-test", "verdict": "keep", "reason": "on the page"}
    section = next(s for s in _SECTIONS if s.get("entity_type"))
    _write_kg_rows(db, section, [{"name": "Ana", "verb": "compro", "object": "un huerto",
                                  "source_text": "Ana compro un huerto.", "review": review}],
                   "doc-1", grounding_text="Ana compro un huerto.")
    stored = [c for c in db.query(KnowledgeClaim) if c.source_document_id == "doc-1"]
    assert stored and stored[0].metadata["review"] == review
