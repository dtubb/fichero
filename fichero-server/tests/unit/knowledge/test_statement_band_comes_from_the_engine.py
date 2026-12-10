"""kg.render.bands-come-from-the-engine (#6775): the engine says which band a statement's stated
confidence falls in; an unmeasured figure has no band."""

from __future__ import annotations

import pytest

from fichero_server.api.routes.kg.graph import _make_edge
from fichero_server.knowledge._common import statement_band
from fichero_server.models.knowledge import KnowledgeClaim


@pytest.mark.parametrize(
    ("value", "band"),
    [(0.0, "low"), (0.39, "low"), (0.4, "medium"), (0.74, "medium"), (0.75, "high"), (1.0, "high")],
)
def test_band_boundaries(value, band):
    assert statement_band(value) == band


def test_no_figure_has_no_band():
    assert statement_band(None) is None


def _edge(confidence, source):
    claim = KnowledgeClaim(
        id="c1", text="Ana signed the deed.", source_document_id="d1",
        confidence=confidence, confidence_source=source,
    )
    return _make_edge(
        source_id="a", target_id="b", target_label="deed", target_is_entity=False,
        predicate="signed", claim=claim, name_to_id={},
    )


def test_edge_carries_the_band_of_a_measured_figure():
    edge = _edge(0.8, "measured")
    assert (edge.confidence, edge.confidence_band) == (0.8, "high")


def test_edge_of_an_unmeasured_figure_has_neither():
    edge = _edge(0.8, "llm")
    assert (edge.confidence, edge.confidence_band) == (None, None)
