"""The parser tier proposes one statement per clause, dates in `time_start`, mentions in one entity (#7823).

spec: entities-things-and-places-1-picture-and-statements (`etp.extract.the-parser-tier-is-an-optional-proposer`)

The four sources are invented pages, each read by a hand-built dependency parse in the shape the small models
give, so the tests run in every build, with no model installed. Each page's triples are asserted, and the first
page's triples are rendered as a paragraph.
"""
from __future__ import annotations

import pytest
from spacy.tokens import Doc
from spacy.vocab import Vocab

from fichero_server.knowledge import spacy_svo
from fichero_server.knowledge.readable import render_entry_with_mentions
from fichero_server.knowledge.spacy_svo import (
    ProposedTriple,
    filter_proposals,
    link_mentions,
    propose_triples,
)
from fichero_server.models.knowledge import KnowledgeClaim, KnowledgeEntity


def _doc(rows: list[tuple]) -> Doc:
    """``rows`` are (word, head index, dep, pos[, entity tag]); a token with itself as head is a root."""
    words = [r[0] for r in rows]
    spaces = [i + 1 < len(words) and words[i + 1] not in {".", ","} for i in range(len(words))]
    return Doc(
        Vocab(), words=words, spaces=spaces,
        heads=[r[1] for r in rows], deps=[r[2] for r in rows], pos=[r[3] for r in rows],
        ents=[r[4] if len(r) > 4 else "O" for r in rows],
    )


def _propose(monkeypatch, rows: list[tuple], language: str) -> list[ProposedTriple]:
    doc = _doc(rows)
    monkeypatch.setattr(spacy_svo, "_pipeline", lambda lang: (lambda text: doc))
    return propose_triples(doc.text, language)


# Source 1: a sale, with a date and a place.
SALE = [
    ("Pedro", 0, "nsubj", "PROPN"), ("de", 0, "flat", "ADP"), ("Lara", 0, "flat", "PROPN"),
    ("vendió", 3, "ROOT", "VERB"),
    ("una", 5, "det", "DET"), ("mina", 3, "obj", "NOUN"),
    ("a", 7, "case", "ADP"), ("Juan", 3, "obj", "PROPN"), ("Ortiz", 7, "flat", "PROPN"),
    ("el", 10, "det", "DET", "B-DATE"), ("10", 3, "obl", "NUM", "I-DATE"), ("de", 12, "case", "ADP", "I-DATE"),
    ("marzo", 10, "nmod", "NOUN", "I-DATE"), ("de", 14, "case", "ADP", "I-DATE"), ("1650", 12, "nmod", "NUM", "I-DATE"),
    ("en", 16, "case", "ADP"), ("Sevilla", 3, "obl", "PROPN", "B-LOC"), (".", 3, "punct", "PUNCT"),
]
# Fix the indices above: the subject's flat tokens point at "Pedro" (0) and "vendió" is token 3.
SALE[0] = ("Pedro", 3, "nsubj", "PROPN")


def test_a_sale_is_one_triple_with_its_date_place_and_recipient(monkeypatch):
    (triple,) = _propose(monkeypatch, SALE, "es")
    assert (triple.subject, triple.verb, triple.object) == ("Pedro de Lara", "vendió", "una mina")
    assert triple.time_start == "1650-03-10"
    assert triple.place == "Sevilla"
    assert triple.qualifiers == {"a": "Juan Ortiz"}
    assert triple.attributed_to is None
    assert triple.as_item()["time_precision"] == "day"


class _Db:
    def __init__(self, claims):
        self.claims = claims

    def get(self, model, key):
        return KnowledgeEntity(id="ent-pedro", canonical_name="Pedro de Lara")

    def query_json_list_intersects(self, model, field, values):
        return list(self.claims)

    def query(self, model, **kw):
        return []

    def query_in(self, model, column, values):
        return []

    def entity_ids_by_canonical_name(self, names):
        return {}


def test_the_sale_reads_as_a_paragraph_with_the_date_leading_and_the_place_after(monkeypatch):
    (triple,) = _propose(monkeypatch, SALE, "es")
    item = triple.as_item()
    claim = KnowledgeClaim(
        id="c1", text="Pedro de Lara vendió una mina", svo_subject=triple.subject, svo_verb=triple.verb,
        svo_object=triple.object, subject_entity_id="ent-pedro", entity_ids=["ent-pedro"], source_languages=["es"],
        time_start=item["time_start"], time_precision=item["time_precision"], claim_location=item["claim_location"],
    )
    sentences, _ = render_entry_with_mentions(_Db([claim]), "ent-pedro")
    assert sentences[0]["text"].startswith("El 10 de marzo de 1650, Pedro de Lara vendió una mina")
    assert "Sevilla" in sentences[0]["text"]


# Source 2: an excavation record in English, with an appositive and an object that keeps its head.
RECORD = [
    ("Maria", 1, "compound", "PROPN"), ("Santos", 7, "nsubj", "PROPN"), (",", 1, "punct", "PUNCT"),
    ("the", 5, "det", "DET"), ("site", 5, "compound", "NOUN"), ("supervisor", 1, "appos", "NOUN"),
    (",", 1, "punct", "PUNCT"), ("recorded", 7, "ROOT", "VERB"),
    ("context", 7, "dobj", "NOUN"), ("405", 8, "nummod", "NUM"),
    ("on", 7, "prep", "ADP"), ("4", 12, "nummod", "NUM", "B-DATE"), ("June", 10, "pobj", "PROPN", "I-DATE"),
    ("1981", 12, "nummod", "NUM", "I-DATE"),
    ("in", 7, "prep", "ADP"), ("Cuzco", 14, "pobj", "PROPN", "B-LOC"), (".", 7, "punct", "PUNCT"),
]


def test_a_record_trims_the_subject_keeps_the_objects_head_and_states_the_appositive(monkeypatch):
    triples = _propose(monkeypatch, RECORD, "en")
    clause, appositive = triples
    assert (clause.subject, clause.verb, clause.object) == ("Maria Santos", "recorded", "context 405")
    assert (clause.time_start, clause.place, clause.qualifiers) == ("1981-06-04", "Cuzco", {})
    assert (appositive.subject, appositive.verb, appositive.object) == ("Maria Santos", "is", "the site supervisor")
    assert appositive.source == "spacy:dep:appositive"


# Source 3: reported speech.
REPORT = [
    ("Los", 1, "det", "DET"), ("testigos", 2, "nsubj", "NOUN"), ("declararon", 2, "ROOT", "VERB"),
    ("que", 6, "mark", "SCONJ"), ("Juan", 6, "nsubj", "PROPN"), ("Ortiz", 4, "flat", "PROPN"),
    ("entregó", 2, "ccomp", "VERB"), ("la", 8, "det", "DET"), ("llave", 6, "obj", "NOUN"),
    ("a", 11, "case", "ADP"), ("la", 11, "det", "DET"), ("cofradía", 6, "obj", "NOUN"), (".", 2, "punct", "PUNCT"),
]


def test_reported_speech_is_an_attributed_statement_not_a_plain_fact(monkeypatch):
    (triple,) = _propose(monkeypatch, REPORT, "es")
    assert (triple.subject, triple.verb, triple.object) == ("Juan Ortiz", "entregó", "la llave")
    assert triple.qualifiers == {"a": "la cofradía"}
    assert triple.attributed_to == "Los testigos"
    item = triple.as_item()
    assert (item["epistemic_status"], item["attributed_to"]) == ("tentative", "Los testigos")


# Source 4: one entity named in full, then by a short form.
TWO_SENTENCES = [
    ("Ana", 1, "flat", "PROPN"), ("Gil", 2, "nsubj", "PROPN"), ("fundó", 2, "ROOT", "VERB"),
    ("la", 4, "det", "DET"), ("Cofradía", 2, "obj", "PROPN"), ("de", 4, "flat", "ADP"),
    ("San", 4, "flat", "PROPN"), ("Miguel", 4, "flat", "PROPN"), (".", 2, "punct", "PUNCT"),
    ("La", 10, "det", "DET"), ("cofradía", 11, "nsubj", "NOUN"), ("compró", 11, "ROOT", "VERB"),
    ("un", 13, "det", "DET"), ("huerto", 11, "obj", "NOUN"), (".", 11, "punct", "PUNCT"),
]


def test_a_short_form_in_one_document_is_the_entity_named_in_full(monkeypatch):
    first, second = _propose(monkeypatch, TWO_SENTENCES, "es")
    assert (first.subject, first.object) == ("Ana Gil", "la Cofradía de San Miguel")
    assert (second.subject, second.verb, second.object) == ("la Cofradía de San Miguel", "compró", "un huerto")


def _named(subject: str, obj: str, *, subject_named=False, object_named=False) -> ProposedTriple:
    return ProposedTriple(subject, "tiene", obj, "x", 0, 1,
                          meta={"subject_named": subject_named, "object_named": object_named})


def test_the_alias_index_resolves_a_name_and_a_definite_short_form():
    proposals = [_named("Ana Gil", "Silver Pin", subject_named=True, object_named=True), _named("the pin", "un huerto")]
    linked = link_mentions(proposals, {"ana gil": "Ana Gil de Lara"})
    assert [(p.subject, p.object) for p in linked] == [("Ana Gil de Lara", "Silver Pin"), ("Silver Pin", "un huerto")]


def test_two_names_that_could_both_be_meant_are_not_resolved():
    proposals = [_named("Ana Gil", "Pin Rojo", subject_named=True, object_named=True),
                 _named("Luis", "Pin Azul", subject_named=True, object_named=True), _named("the pin", "algo")]
    assert link_mentions(proposals)[2].subject == "the pin"


@pytest.mark.parametrize("subject,verb,obj", [
    ("Ana", "compró", "la mina de"),
    ("Ana", "compró", "(la mina"),
    ("Ana", "compró", ", la mina"),
    ("Ana", "compró", "la mina\n12"),
    ("Ana ,", "compró", "un huerto"),
])
def test_filter_proposals_rejects_a_malformed_span(subject, verb, obj):
    triple = ProposedTriple(subject, verb, obj, "x", 0, 1)
    kept, rejected = filter_proposals([triple], "Ana compró la mina de Juan, un huerto")
    assert kept == [] and len(rejected) == 1


def test_the_same_page_gives_the_same_triples_twice(monkeypatch):
    assert _propose(monkeypatch, SALE, "es") == _propose(monkeypatch, SALE, "es")
