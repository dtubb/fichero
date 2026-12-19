"""The benchmark scorer gives exact numbers on a hand-made fixture (#8183)."""

from __future__ import annotations

from fichero_server.knowledge.bench import scorer


def _m(start, end, type_, id_=None):
    return {"start": start, "end": end, "type": type_, "id": id_}


ENTITY_DOC = {
    "gold": [_m(0, 5, "person", "a"), _m(10, 15, "person", "a"), _m(20, 25, "location", "c"), _m(30, 35, "organization", "d")],
    "pred": [_m(0, 5, "person", "p1"), _m(10, 15, "person", "p2"), _m(20, 25, "organization", "p3"), _m(40, 45, "person", "p4")],
}


def test_entity_scores_by_type_and_the_three_error_kinds():
    s = scorer.score_entities([ENTITY_DOC])
    assert s["overall"] == {"precision": 0.5, "recall": 0.5, "f1": 0.5, "tp": 2, "fp": 2, "fn": 2}
    assert s["by_type"]["person"] == {"precision": 0.6667, "recall": 1.0, "f1": 0.8, "tp": 2, "fp": 1, "fn": 0}
    assert s["by_type"]["organization"]["f1"] is None and s["by_type"]["organization"]["recall"] == 0.0
    assert s["errors"] == {"type_errors": 1, "missed": 1, "spurious": 1}
    assert s["rates"] == {"type_error_rate": 0.25, "missed_rate": 0.25, "spurious_rate": 0.25}


def test_a_split_entity_costs_recall_and_one_wrong_split():
    merge = scorer.score_entities([ENTITY_DOC])["merge"]
    assert merge == {"precision": 1.0, "recall": 0.6667, "f1": 0.8, "wrong_merges": 0, "wrong_splits": 1, "mentions": 3}


def test_two_entities_joined_cost_precision_and_one_wrong_merge():
    doc = {"gold": [_m(0, 3, "person", "x"), _m(5, 8, "person", "y")], "pred": [_m(0, 3, "person", "p"), _m(5, 8, "person", "p")]}
    merge = scorer.score_entities([doc])["merge"]
    assert (merge["precision"], merge["recall"], merge["wrong_merges"], merge["wrong_splits"]) == (0.5, 1.0, 1, 0)


def test_no_gold_ids_means_no_merge_score():
    doc = {"gold": [_m(0, 3, "person")], "pred": [_m(0, 3, "person")]}
    assert scorer.score_entities([doc])["merge"] is None


def test_a_mention_is_its_words_or_a_run_of_them():
    assert scorer.same_entity("Pedro", "Pedro Mosquera")
    assert scorer.same_entity("la  MINA", "la mina")
    assert not scorer.same_entity("Pedro", "Pablo")
    assert not scorer.same_entity("", "Pedro")


def _t(subject, relation, obj, date=""):
    return {"subject": subject, "relation": relation, "object": obj, "date": date}


STATEMENT_DOC = {
    "gold": [_t("Juan", ["vender", "vendió"], "la mina", "1580"), _t("Pedro", ["comprar"], "la casa"), _t("Ana", ["ver"], "el mar"), _t("Luis", ["dar"], "pan")],
    "pred": [_t("Juan", "vendió", "la mina"), _t("Pedro", "comprar", "el campo"), _t("Ana", "miró", "el mar"), _t("Marta", "cantó", "canciones")],
}


def test_statements_are_scored_and_every_miss_has_a_kind():
    s = scorer.score_statements([STATEMENT_DOC])
    assert (s["precision"], s["recall"], s["f1"]) == (0.25, 0.25, 0.25)
    assert s["errors"] == {"wrong_subject": 0, "wrong_relation": 1, "wrong_object": 1, "spurious": 1, "missed": 1, "missing_date": 1}
    assert s["rates"] == {"wrong_subject_rate": 0.0, "wrong_relation_rate": 0.25, "wrong_object_rate": 0.25, "missed_rate": 0.25,
                          "spurious_rate": 0.25, "missing_date_rate": 1.0}


def test_a_wrong_subject_is_named_when_relation_and_object_agree():
    doc = {"gold": [_t("Juan", ["vender"], "la mina")], "pred": [_t("Pedro", "vender", "la mina")]}
    assert scorer.score_statements([doc])["errors"]["wrong_subject"] == 1


def test_the_share_of_sentences_that_are_only_a_name():
    assert scorer.name_only_share(["Juan.", "Juan vendió la mina."], ["Juan"]) == {"sentences": 2, "name_only": 1, "share": 0.5}
    assert scorer.name_only_share([], ["Juan"])["share"] is None


def test_scores_group_by_language():
    out = scorer.by_language([("es", ENTITY_DOC), ("en", ENTITY_DOC)], scorer.score_entities)
    assert list(out) == ["en", "es"]
