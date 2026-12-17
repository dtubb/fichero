"""Every part from a source is a span; what Fichero derives is the reading beside it (#7937)."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from fichero_server.knowledge.statement_shape import NO_SPAN_RECORDED, refuse_ungrounded, span_status
from fichero_server.models.knowledge import KnowledgeClaim
from fichero_server.models.statement_shape import EvidenceSpan
from fichero_server.workflows.tools._entity_writer import save_claim

from ._shape_helpers import PAGES, claim, graph_of, span


@pytest.mark.parametrize("lang,page,phrase", PAGES)
def test_a_span_keeps_the_slice_and_its_offsets_in_every_script(lang, page, phrase):
    s = span(page, phrase, "polarity")
    assert page[s.char_start:s.char_end] == s.text == phrase


def test_a_span_that_ends_before_it_starts_is_refused():
    with pytest.raises(ValidationError):
        EvidenceSpan(part="x", reading_id="p", reading_level="page", char_start=5, char_end=2, text="")


def test_a_reading_with_no_span_is_not_grounded_and_is_not_written(db):
    with pytest.raises(ValueError, match="not grounded"):
        save_claim(db, "x", "doc-1", entity_ids=["e-1"], shape={"role": "agent"})
    assert not [c for c in db.query(KnowledgeClaim) if c.source_document_id == "doc-1"]


def test_a_reading_with_its_span_is_written(db):
    page = PAGES[0][1]
    cid = save_claim(db, "x", "doc-1", entity_ids=["e-1"],
                     shape={"role": "agent", "evidence_spans": [span(page, "Juan", "agent")]})
    stored = db.get(KnowledgeClaim, cid)
    assert stored.evidence_spans[0].text == "Juan" and stored.role == "agent"


def test_a_stored_statement_without_spans_reads_as_no_span_recorded():
    assert span_status(claim()) == NO_SPAN_RECORDED
    refuse_ungrounded(claim())  # nothing derived, nothing to ground


def test_a_span_is_reachable_by_its_selectors_in_sparql():
    page, phrase = PAGES[2][1], PAGES[2][2]
    g = graph_of(claim(id="c1", evidence_spans=[span(page, phrase, "polarity")]))
    rows = list(g.query("""
        PREFIX oa: <http://www.w3.org/ns/oa#>
        SELECT ?q ?s WHERE { ?a a oa:Annotation ; oa:hasTarget ?t .
          ?t oa:hasSelector ?p, ?x . ?p a oa:TextPositionSelector ; oa:start ?s .
          ?x a oa:TextQuoteSelector ; oa:exact ?q }"""))
    assert [(str(r.q), int(r.s)) for r in rows] == [(phrase, page.index(phrase))]


def test_a_library_made_before_this_step_still_loads(db):
    old = {"id": "old-1", "text": "Ana compro un huerto.", "source_document_id": "doc-0", "entity_ids": ["e-1"],
           "time_precision": "year"}
    c = KnowledgeClaim.model_validate(old)
    assert (c.modality.value, c.polarity.value, c.evidence_spans, c.role) == ("stated", "affirmed", [], None)
    db.save(c)
    assert db.get(KnowledgeClaim, "old-1").text == "Ana compro un huerto."
