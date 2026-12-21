"""One of six modalities, stated by default, searchable (#7937)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from fichero_server.models.statement_shape import Modality

from ._shape_helpers import claim, graph_of


def test_the_six_values_and_the_default():
    assert [m.value for m in Modality] == ["stated", "reported", "hearsay", "conditional", "intended", "obliged"]
    assert claim().modality is Modality.stated


def test_a_value_outside_the_six_is_refused():
    with pytest.raises(ValidationError):
        claim(modality="doubtful")  # doubt is epistemic_status, not a modality


def test_a_bequest_is_found_as_intended_and_not_as_stated():
    g = graph_of(claim(id="c1", modality="intended"), claim(id="c2"))
    q = 'PREFIX fichero: <https://fichero.app/ns#> SELECT ?c WHERE { ?c fichero:modality "%s" }'
    assert [str(r.c).rsplit("/", 1)[-1] for r in g.query(q % "intended")] == ["c1"]
    assert len(list(g.query(q % "stated"))) == 1


def test_a_reported_claim_is_saved_as_reported(db):
    """The model proposes a modality on the item; the writer saves it on the claim as written (#7819)."""
    from fichero_server.models.knowledge import KnowledgeClaim
    from fichero_server.workflows.tools.extractors import _SECTIONS, _write_kg_rows

    section = next(s for s in _SECTIONS if s["name"] == "places_extract")
    _write_kg_rows(db, section, [{"name": "Chocó", "verb": "is", "object": "a region", "modality": "reported"}],
                   "doc-1", page_label="Page 1")
    [stored] = db.query(KnowledgeClaim, source_document_id="doc-1")
    assert stored.modality is Modality.reported


def test_an_item_with_no_modality_is_saved_as_stated(db):
    from fichero_server.models.knowledge import KnowledgeClaim
    from fichero_server.workflows.tools.extractors import _SECTIONS, _write_kg_rows

    section = next(s for s in _SECTIONS if s["name"] == "places_extract")
    _write_kg_rows(db, section, [{"name": "Chocó", "verb": "is", "object": "a region"}],
                   "doc-2", page_label="Page 1")
    [stored] = db.query(KnowledgeClaim, source_document_id="doc-2")
    assert stored.modality is Modality.stated
