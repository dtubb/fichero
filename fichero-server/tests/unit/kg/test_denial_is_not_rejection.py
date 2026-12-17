"""What a source says did not happen is a denied statement, not a rejected one (#7937)."""

from __future__ import annotations

import pytest

from fichero_server.knowledge.statement_shape import spans_missing
from fichero_server.models.knowledge import EpistemicStatus
from fichero_server.models.statement_shape import Polarity

from ._shape_helpers import PAGES, claim, graph_of, span


@pytest.mark.parametrize("lang,page,phrase", PAGES)
def test_a_denial_keeps_its_negating_words_in_its_span_and_is_not_rejected(lang, page, phrase):
    c = claim(polarity="denied", evidence_spans=[span(page, phrase, "polarity")])
    assert c.polarity is Polarity.denied and c.epistemic_status is not EpistemicStatus.rejected
    assert spans_missing(c) == [] and c.evidence_spans[0].text == phrase


def test_a_denial_whose_negating_words_were_dropped_fails_the_grounding_gate():
    assert spans_missing(claim(polarity="denied")) == ["polarity"]


def test_everyone_who_could_not_sign_is_one_query_over_denied_statements():
    g = graph_of(*[claim(id=f"c{i}", polarity="denied", evidence_spans=[span(p, ph, "polarity")])
                   for i, (_, p, ph) in enumerate(PAGES)], claim(id="ok"))
    rows = list(g.query('PREFIX fichero: <https://fichero.app/ns#> SELECT ?c WHERE { ?c fichero:polarity "denied" }'))
    assert len(rows) == len(PAGES)


def test_the_schema_text_no_longer_says_a_negative_sentence_is_rejected():
    from fichero_server.workflows.tools import extractors

    text = extractors._EPISTEMIC_FIELD.description
    assert "never set because the source's sentence is negative" in text
