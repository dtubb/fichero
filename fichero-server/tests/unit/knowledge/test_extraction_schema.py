"""The modality the model proposes on an item becomes the statement's shape; an unknown value is refused (#7819)."""

from __future__ import annotations

from fichero_server.knowledge.extraction_schema import WithModality, modality_shape_of
from fichero_server.models.statement_shape import Modality


def test_a_proposed_modality_becomes_the_shape():
    assert modality_shape_of({"modality": "reported"}) == {"modality": Modality.reported}


def test_the_proposal_is_read_whatever_its_case_or_spacing():
    assert modality_shape_of({"modality": "  Intended "}) == {"modality": Modality.intended}


def test_an_absent_or_unknown_value_leaves_the_default():
    assert modality_shape_of({}) is None
    assert modality_shape_of({"modality": ""}) is None
    assert modality_shape_of({"modality": "doubtful"}) is None


def test_the_schema_default_is_stated():
    assert WithModality.model_fields["modality"].default == "stated"
