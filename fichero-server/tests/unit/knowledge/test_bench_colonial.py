"""The colonial-Spanish gold set (#8183): its pages are well formed, and the free tier does not score below the recorded
baseline on it. The ratchet needs the spaCy Spanish model and runs in the nightly (`-m bench_network`); without the model it fails."""

from __future__ import annotations

import json
import re

import pytest

from fichero_server.knowledge.bench import datasets, run

BASELINE = datasets.COLONIAL_ES.with_name("colonial_es_baseline.json")


def _file() -> dict:
    return json.loads(datasets.COLONIAL_ES.read_text(encoding="utf-8"))


def test_the_gold_set_has_28_pages_and_five_ocr_variants_of_them():
    pages = _file()["pages"]
    clean = {p["id"] for p in pages if p["variant"] == "clean"}
    ocr = [p for p in pages if p["variant"] == "ocr"]
    assert len(clean) == 28 and len(ocr) == 5
    assert all(p["id"].removesuffix("-ocr") in clean for p in ocr)


def test_every_mention_is_a_slice_with_a_known_id_and_every_triple_has_an_iso_date_or_none():
    doc = _file()
    for p in doc["pages"]:
        for m in p["mentions"]:
            assert p["text"][m["start"]:m["end"]].strip() and m["id"] in doc["entities"], (p["id"], m)
            assert m["type"] in {"person", "location", "organization"}
        for t in p["triples"]:
            assert t["subject"] and t["object"] and t["relation"], (p["id"], t)
            assert not t["date"] or re.fullmatch(r"\d{4}(-\d\d){0,2}", t["date"]), (p["id"], t)


def test_an_ocr_variant_keeps_the_gold_ids_of_its_page_and_changes_its_spelling():
    pages = {p["id"]: p for p in _file()["pages"]}
    for pid, p in pages.items():
        if p["variant"] != "ocr":
            continue
        clean = pages[pid.removesuffix("-ocr")]
        assert [m["id"] for m in p["mentions"]] == [m["id"] for m in clean["mentions"]]
        assert p["text"] != clean["text"] and "ſ" in p["text"]


def test_doubtful_rows_are_in_the_file_but_not_in_the_gold():
    pages = _file()["pages"]
    assert any(row.get("doubtful") for p in pages for row in p["mentions"] + p["triples"])
    for docs, key in ((datasets.load_colonial_entities(), "mentions"), (datasets.load_colonial_statements(), "triples")):
        assert docs and all(not row.get("doubtful") for d in docs for row in d[key])


def test_a_person_has_one_id_across_spelling_variants():
    ids = {}
    for p in _file()["pages"]:
        for m in p["mentions"]:
            ids.setdefault(m["id"], set()).add(p["text"][m["start"]:m["end"]])
    assert {"Cortés"} <= ids["cortes"] and {"Pitalpitoque", "Ovandillo"} <= ids["pitalpitoque"]
    assert {"Pedro de Albarado", "Pº de Albarado"} <= ids["albarado"]


@pytest.mark.bench_network
@pytest.mark.slow
@pytest.mark.parametrize(("dataset", "metric", "pick"), [
    ("colonial-entities", "entity_f1", lambda s: s["overall"]["f1"]),
    ("colonial-entities", "merge_f1", lambda s: s["merge"]["f1"]),
    ("colonial-statements", "statement_f1", lambda s: s["f1"]),
])
def test_the_free_tier_does_not_score_below_the_recorded_baseline(dataset, metric, pick):
    result = run.run_dataset(dataset)
    assert "es" in result["languages"], f"the Spanish model is missing: {result['skipped']}"
    recorded = json.loads(BASELINE.read_text(encoding="utf-8"))[dataset][metric]
    assert pick(result["languages"]["es"]) >= recorded, f"{metric} fell below the baseline {recorded}"
