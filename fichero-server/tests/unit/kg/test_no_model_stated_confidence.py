"""`kg.confidence.model-says-so-is-not-a-figure` (#6761): the writer takes no figure from a model."""

from __future__ import annotations

import tempfile
from pathlib import Path

from fichero_server.db import Database
from fichero_server.models import DocType, Document
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.workflows.tools._entity_writer import save_claim


def test_save_claim_without_a_measurement_stores_no_figure():
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "t.fichero")
        doc = Document(name="src", doc_type=DocType.file)
        db.save(doc)
        claim_id = save_claim(
            db, text="Pedro owned the mine.", source_document_id=doc.id, predicate_verb="owned"
        )
        loaded = db.get(KnowledgeClaim, claim_id)
        assert loaded.confidence is None
        assert loaded.confidence_source is None


def test_a_model_stated_figure_is_not_stored():
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "t.fichero")
        doc = Document(name="src", doc_type=DocType.file)
        db.save(doc)
        claim_id = save_claim(
            db,
            text="Pedro owned the mine.",
            source_document_id=doc.id,
            predicate_verb="owned",
            confidence=0.9,
        )
        loaded = db.get(KnowledgeClaim, claim_id)
        assert loaded.confidence is None


def test_a_claim_with_no_true_source_stores_no_evidential_figure():
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "t.fichero")
        doc = Document(name="src", doc_type=DocType.file)
        db.save(doc)
        claim_id = save_claim(
            db, text="Pedro owned the mine.", source_document_id=doc.id, predicate_verb="owned", confidence=0.9
        )
        loaded = db.get(KnowledgeClaim, claim_id)
        assert loaded.evidential_confidence is None


def test_no_sub_row_carries_a_model_stated_figure():
    with tempfile.TemporaryDirectory() as tmp:
        db = Database(Path(tmp) / "t.fichero")
        doc = Document(name="src", doc_type=DocType.file)
        db.save(doc)
        claim_id = save_claim(
            db,
            text="Pedro owned the mine in 1850 in Lima.",
            source_document_id=doc.id,
            predicate_verb="owned",
            confidence=0.9,
            time_start="1850",
            claim_location="Lima",
            speaker_name="Pedro",
        )
        loaded = db.get(KnowledgeClaim, claim_id)
        figures = [v.confidence for v in loaded.date_values + loaded.place_values + loaded.attribution_chain]
        figures += [s.support_confidence for s in loaded.source_supports]
        assert 0.9 not in figures
        assert all(f is None for f in figures)
