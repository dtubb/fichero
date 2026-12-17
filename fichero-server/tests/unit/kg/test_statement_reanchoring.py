"""A span is looked for again when its reading is replaced; never moved silently, never dropped (#7972)."""

from __future__ import annotations

import pytest

from fichero_server.knowledge import statement_revisions as sr
from fichero_server.knowledge import triples
from fichero_server.knowledge.statement_reanchor import reanchor_statements
from fichero_server.models.knowledge import KnowledgeClaim

from ._shape_helpers import PAGES, claim, span

OA = "http://www.w3.org/ns/oa#"


def _saved(db, page, phrase):
    c = claim(text=page, evidence_spans=[span(page, phrase, "polarity")], polarity="denied")
    db.save(c)
    return c


@pytest.mark.parametrize("lang,page,phrase", PAGES)
def test_a_span_found_exactly_gets_a_revision_with_the_new_place(db, lang, page, phrase):
    c = _saved(db, page, phrase)
    new_text = "Nota del copista. " + page
    reanchor_statements(db, old_reading_id="page-1", new_reading_id="page-2", new_level="transcription", new_text=new_text)
    got = db.get(KnowledgeClaim, c.id)
    s = got.evidence_spans[0]
    assert s.reading_id == "page-2" and new_text[s.char_start:s.char_end] == phrase and s.matched_by == "exact"
    assert not got.evidence_changed
    (rev,) = sr.history(db, c.id)
    assert rev.kind == "reanchor" and rev.before["evidence_spans"][0]["reading_id"] == "page-1"


def test_a_spelling_corrected_span_is_found_by_tolerance(db):
    page = "Juan vendio la mina a Pedro ante el notario."
    c = _saved(db, page, "vendio la mina")
    new_text = "Juan vendió la mina a Pedro ante el notario."
    reanchor_statements(db, old_reading_id="page-1", new_reading_id="page-2", new_level="transcription", new_text=new_text)
    s = db.get(KnowledgeClaim, c.id).evidence_spans[0]
    assert s.matched_by == "tolerance" and s.text == "vendió la mina"
    assert new_text[s.char_start:s.char_end] == s.text


def test_words_that_are_not_there_mark_the_statement_and_move_nothing(db):
    page, phrase = PAGES[1][1], PAGES[1][2]
    c = _saved(db, page, phrase)
    reanchor_statements(db, old_reading_id="page-1", new_reading_id="page-2", new_level="transcription",
                        new_text="A wholly different page about wheat.")
    got = db.get(KnowledgeClaim, c.id)
    assert got.evidence_changed is True
    assert got.evidence_spans[0].reading_id == "page-1" and got.evidence_spans[0].text == phrase
    assert got.curation_state == c.curation_state
    (rev,) = sr.history(db, c.id)
    assert rev.kind == "reanchor" and rev.reason_code == "evidence_changed"


def test_a_statement_on_another_reading_is_left_alone(db):
    c = _saved(db, PAGES[0][1], PAGES[0][2])
    reanchor_statements(db, old_reading_id="page-9", new_reading_id="page-10", new_level="transcription", new_text="x")
    assert sr.history(db, c.id) == []


def test_the_new_selector_and_the_waiting_mark_are_exported(db):
    page, phrase = PAGES[0][1], PAGES[0][2]
    found = _saved(db, page, phrase)
    reanchor_statements(db, old_reading_id="page-1", new_reading_id="page-2", new_level="transcription", new_text="> " + page)
    g = triples.make_graph()
    triples.claim_to_triples(g, db.get(KnowledgeClaim, found.id))
    rows = list(g.query(f"""PREFIX oa: <{OA}> SELECT ?start WHERE {{ ?a oa:hasTarget ?t .
        ?t oa:hasSource <https://fichero.app/ns#text/page-2> ; oa:hasSelector ?p . ?p a oa:TextPositionSelector ; oa:start ?start }}"""))
    assert rows and int(rows[0][0]) == 2 + page.index(phrase)

    waiting = _saved(db, PAGES[1][1], PAGES[1][2])
    reanchor_statements(db, old_reading_id="page-1", new_reading_id="page-3", new_level="transcription", new_text="nothing")
    g = triples.make_graph()
    triples.claim_to_triples(g, db.get(KnowledgeClaim, waiting.id))
    assert list(g.query("PREFIX fichero: <https://fichero.app/ns#> SELECT ?s WHERE { ?s fichero:evidenceChanged true }"))
