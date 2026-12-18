"""`kg.teach.statements-set-and-scorer` (#5545, #5637): five curated and two rejected claims on a fixture page; a
candidate repeating a rejected claim loses precision; a page not marked gives precision only."""
from __future__ import annotations

from fichero_server.knowledge.statements_scorer import PRECISION_ONLY, score_statements

TEXT = "Pedro compro la casa. Ana vendio la casa. Juan firmo. Luis dio poder. Rosa pago. El Alcalde robo."


def st(verb, subject, obj):
    return {"verb": verb, "subject": subject, "object": obj}


CURATED = {"p": [st("compro", (0, 5), (12, 20)), st("vendio", (22, 25), (33, 41)), st("firmo", (43, 47), (48, 49)),
                 st("dio", (57, 61), (62, 67)), st("pago", (69, 73), (74, 75))]}
REJECTED = {"p": [st("robo", (78, 88), (89, 90)), st("compro", (22, 25), (33, 41))]}


def test_a_perfect_candidate_scores_one_and_recall_counts_marked_pages():
    r = score_statements(CURATED, REJECTED, CURATED, marked={"p"}, texts={"p": TEXT})
    assert r["precision"] == 1.0 and r["recall"] == 1.0 and r["reading"] is None


def test_a_candidate_repeating_a_rejected_claim_loses_precision():
    predicted = {"p": CURATED["p"] + REJECTED["p"][:1]}
    r = score_statements(CURATED, REJECTED, predicted, marked={"p"}, texts={"p": TEXT})
    assert r["precision"] == 5 / 6
    assert {"error": "repeats_rejected", "count": 1, "examples": []} in r["errors"]["table"]


def test_a_page_not_marked_gives_precision_only():
    predicted = {"p": [CURATED["p"][0], st("compro", (22, 25), (33, 41)), st("otra", (0, 5), (12, 20))]}
    r = score_statements(CURATED, REJECTED, predicted, marked=set(), texts={"p": TEXT})
    assert r["precision"] == 0.5 and r["not_judged"] == 1
    assert r["recall"] is None and r["reading"] == PRECISION_ONLY


def test_the_error_table_names_wrong_subject_object_verb_and_invented():
    predicted = {"p": [st("compro", (22, 25), (12, 20)), st("vendio", (22, 25), (62, 67)),
                       st("firmo mal", (43, 47), (48, 49)), st("zzz", (90, 95), (96, 99))]}
    r = score_statements(CURATED, {}, predicted, marked={"p"}, texts={"p": TEXT})
    assert [e["error"] for e in r["errors"]["table"]] == ["wrong_subject", "wrong_object", "wrong_verb", "invented"]


def test_a_role_or_date_as_subject_is_named_so():
    text = "El Alcalde compro. 7 de agosto compro."
    r = score_statements({"q": []}, {}, {"q": [st("compro", (3, 10), (11, 17))]}, marked={"q"}, texts={"q": text})
    assert r["errors"]["table"][0]["error"] == "date_or_role_as_person"


def test_the_same_entity_matches_without_the_same_span():
    truth = {"q": [{**st("compro", (0, 5), (12, 20)), "subject_entity": 7}]}
    pred = {"q": [{**st("compro", (50, 55), (12, 20)), "subject_entity": 7}]}
    assert score_statements(truth, {}, pred, marked={"q"})["precision"] == 1.0


def _claim(db, state, verb, subj, obj, doc="d1"):
    from fichero_server.models.knowledge import ClaimCurationState, KnowledgeClaim
    db.save(KnowledgeClaim(text="t", source_document_id=doc, predicate_verb=verb, subject_entity_id=subj,
                           object_entity_id=obj, curation_state=ClaimCurationState(state)))


def test_the_set_reads_curated_and_rejected_claims_by_page(db):
    from fichero_server.knowledge.statements_scorer import statements_set

    _claim(db, "curated", "compro", "e1", "e2")
    _claim(db, "rejected", "robo", "e3", "e2")
    _claim(db, "unreviewed", "vio", "e1", "e3")
    _claim(db, "curated", "pago", "e1", "e2", doc="d2")
    curated, rejected = statements_set(db)
    assert curated == {"d1": [{"verb": "compro", "subject_entity": "e1", "object_entity": "e2"}],
                       "d2": [{"verb": "pago", "subject_entity": "e1", "object_entity": "e2"}]}
    assert rejected == {"d1": [{"verb": "robo", "subject_entity": "e3", "object_entity": "e2"}]}
    r = score_statements(curated, rejected, {"d1": [{"verb": "robo", "subject_entity": "e3", "object_entity": "e2"}]},
                         marked=set())
    assert r["precision"] == 0.0 and r["reading"] == PRECISION_ONLY
