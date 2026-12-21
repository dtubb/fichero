"""The benchmark's loaders, the run per language and the error-rate history (#8183)."""

from __future__ import annotations

import hashlib

import pytest

from fichero_server.knowledge.bench import datasets, history, run, scorer

from .test_bench_scorer import ENTITY_DOC, STATEMENT_DOC

CONLLU = "\n".join(
    [
        "# text = Juan vendió la mina.",
        "1\tJuan\tJuan\tPROPN\t_\t_\t2\tnsubj\t_\t_",
        "2\tvendió\tvender\tVERB\t_\t_\t0\troot\t_\t_",
        "3\tla\tel\tDET\t_\t_\t4\tdet\t_\t_",
        "4\tmina\tmina\tNOUN\t_\t_\t2\tobj\t_\t_",
        "5\t.\t.\tPUNCT\t_\t_\t2\tpunct\t_\t_",
        "",
        "# text = La mina fue vendida.",
        "1\tLa\tel\tDET\t_\t_\t2\tdet\t_\t_",
        "2\tmina\tmina\tNOUN\t_\t_\t4\tnsubj:pass\t_\t_",
        "3\tfue\tser\tAUX\t_\t_\t4\taux:pass\t_\t_",
        "4\tvendida\tvender\tVERB\t_\t_\t0\troot\t_\t_",
        "",
    ]
)


def test_ud_gives_a_gold_triple_for_an_active_verb_and_none_for_a_passive():
    sentences = list(datasets._sentences(CONLLU))
    assert datasets.ud_triples(sentences[0][1]) == [{"subject": "Juan", "relation": ["vender", "vendió"], "object": "la mina", "date": ""}]
    assert datasets.ud_triples(sentences[1][1]) == []


def test_wikiann_tags_become_character_spans():
    text, mentions = datasets.wikiann_mentions(["Jilguero", "del", "Huascarán", "en", "Perú"], [1, 2, 2, 0, 5])
    assert text == "Jilguero del Huascarán en Perú"
    assert mentions == [{"start": 0, "end": 22, "type": "person", "id": None}, {"start": 26, "end": 30, "type": "location", "id": None}]
    assert text[26:30] == "Perú"


def test_a_download_is_kept_only_when_it_matches_its_pin(tmp_path, monkeypatch):
    monkeypatch.setenv("FICHERO_BENCH_CACHE", str(tmp_path / "cache"))
    body = tmp_path / "data.conllu"
    body.write_text(CONLLU, encoding="utf-8")
    good = datasets.Source("es", body.as_uri(), hashlib.sha256(body.read_bytes()).hexdigest())
    assert datasets.fetch(good).read_text(encoding="utf-8") == CONLLU
    assert len(datasets.load_ud([good])) == 1 and datasets.load_ud([good])[0]["language"] == "es"
    with pytest.raises(ValueError, match="sha256"):
        datasets.fetch(datasets.Source("es", body.as_uri(), "0" * 64))


def test_a_language_without_a_model_is_skipped_not_scored(monkeypatch):
    docs = [{"language": "es", "text": "t", "mentions": ENTITY_DOC["gold"]}, {"language": "la", "text": "t", "mentions": []}]
    monkeypatch.setitem(datasets.LOADERS, "fake", ("entities", lambda **kw: docs))
    monkeypatch.setattr(run, "_unavailable", lambda lang, step: "no model" if lang == "la" else None)
    monkeypatch.setattr(run, "predict_entities", lambda text, lang: [{**m, "text": "x"} for m in ENTITY_DOC["pred"]])
    out = run.run_dataset("fake")
    assert list(out["languages"]) == ["es"] and out["skipped"] == {"la": "no model"}
    assert out["languages"]["es"]["overall"]["f1"] == 0.5


def test_predicted_mentions_share_an_id_when_one_name_is_inside_the_other():
    preds = [[{"text": "Hernán Cortés", "type": "person"}, {"text": "Cortés", "type": "person"}, {"text": "Cortés", "type": "location"}]]
    run.assign_ids(preds)
    assert preds[0][0]["id"] == preds[0][1]["id"] != preds[0][2]["id"]


def _result(f1):
    scores = scorer.score_entities([ENTITY_DOC])
    scores["overall"]["f1"] = f1
    return {"dataset": "wikiann", "step": "entities", "languages": {"es": scores}}


def test_the_history_keeps_a_row_per_metric_and_the_report_shows_the_change(tmp_path):
    path = tmp_path / "state" / "bench.csv"
    history.append(path, history.rows_of(_result(0.5), "aaa1111", "2026-12-18"))
    history.append(path, history.rows_of(_result(0.6), "bbb2222", "2026-12-19"))
    table = history.report(path).splitlines()
    f1 = next(line for line in table if line.split()[3] == "f1")
    assert f1.split()[:3] == ["wikiann", "es", "entities"] and "0.6000" in f1 and "+0.1000" in f1 and f1.endswith("2026-12-19 bbb2222")
    unchanged = next(line for line in table if line.split()[3] == "recall")
    assert "+0.0000" in unchanged


def test_statement_metrics_carry_the_error_kinds_and_the_name_only_share():
    scores = {**scorer.score_statements([STATEMENT_DOC]), "paragraph": {"share": 0.5}}
    flat = history.metrics_of("statements", scores)
    assert flat["wrong_relation_rate"] == 0.25 and flat["missing_date_rate"] == 1.0 and flat["name_only_share"] == 0.5


def test_the_history_needs_a_file(monkeypatch):
    monkeypatch.delenv("FICHERO_BENCH_HISTORY", raising=False)
    with pytest.raises(ValueError):
        history.history_path(None)
