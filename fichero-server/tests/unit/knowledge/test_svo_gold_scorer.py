"""The SVO gold set is well formed, and its scorer counts each field and each ungrounded span (#7824)."""
from __future__ import annotations

import copy
from pathlib import Path

from fichero_server.knowledge import svo_gold
from fichero_server.knowledge.svo_gold import gold_problems, load_gold, score_page, score_set

ROOT = Path(__file__).resolve().parents[2] / "fixtures" / "svo_gold"
TEXT = "Jane called us about three in the morning. The fire burned the church in Pudding-lane."
GOLD = [
    {"subject": "Jane", "verb": "called", "object": "us", "time": "about three in the morning", "place": "",
     "qualifiers": {}, "attributed_to": ""},
    {"subject": "The fire", "verb": "burned", "object": "the church", "time": "", "place": "Pudding-lane",
     "qualifiers": {}, "attributed_to": ""},
]


def test_every_gold_page_is_well_formed():
    pages = load_gold(ROOT)
    assert len(pages) >= 25
    assert {p["language"] for p in pages.values()} >= {"es", "en", "fr", "pt", "ar", "la"}
    assert [x for pid, p in pages.items() for x in gold_problems(pid, p)] == []
    assert all(p["statements"] for p in pages.values())


def test_a_span_that_is_not_a_slice_of_the_page_is_a_gold_problem():
    page = {"language": "en", "text": TEXT, "source": {"title": "t", "url": "u", "licence": "l"},
            "statements": [{**GOLD[0], "verb": "phoned"}]}
    assert gold_problems("p", page) == ["p[0]: verb is not a verbatim slice: 'phoned'"]
    page["source"] = {}
    assert len(gold_problems("p", page)) == 4


def test_the_gold_scored_against_itself_is_perfect():
    r = score_page(TEXT, GOLD, copy.deepcopy(GOLD))
    assert r["statements"] == {"predicted": 2, "gold": 2, "matched": 2}
    assert all(c["correct"] == c["predicted"] == c["gold"] for f, c in r["fields"].items() if c["gold"])
    assert r["grounding_failures"] == []


def test_a_wrong_place_costs_that_field_only():
    pred = copy.deepcopy(GOLD)
    pred[1]["place"] = "London"
    r = score_page(TEXT, GOLD, pred)
    assert r["fields"]["place"] == {"predicted": 1, "gold": 1, "correct": 0}
    assert r["fields"]["subject"]["correct"] == 2
    assert r["grounding_failures"] == ["place: 'London'"]


def test_an_invented_statement_lowers_precision_and_a_missed_one_lowers_recall():
    pred = [GOLD[0], {"subject": "Pepys", "verb": "slept", "object": "", "time": "", "place": "",
                      "qualifiers": {}, "attributed_to": ""}]
    s = score_set({"p": {"text": TEXT, "statements": GOLD}}, {"p": pred})
    assert s["statements"]["precision"] == 0.5
    assert s["statements"]["recall"] == 0.5
    assert s["fields"]["subject"]["precision"] == 0.5
    assert s["grounding_failures"]["count"] == 2  # "Pepys" and "slept"


def test_a_page_with_no_proposals_scores_zero_recall_and_no_precision():
    s = score_set({"p": {"text": TEXT, "statements": GOLD}}, {})
    assert s["statements"]["precision"] is None
    assert s["statements"]["recall"] == 0.0


def test_an_iso_date_is_right_when_its_year_is_in_the_gold_date_and_is_not_a_grounding_failure():
    text = "Teresa sold the house on 12 May 1721."
    gold = [{"subject": "Teresa", "verb": "sold", "object": "the house", "time": "12 May 1721"}]
    pred = [{"subject": "Teresa", "verb": "sold", "object": "the house", "time": "1721-05-12"}]
    r = score_page(text, gold, pred)
    assert r["fields"]["time"]["correct"] == 1
    assert r["grounding_failures"] == []
    pred[0]["time"] = "1722-05-12"
    assert score_page(text, gold, pred)["fields"]["time"]["correct"] == 0


def test_the_baseline_says_why_a_page_was_not_scored(monkeypatch):
    from fichero_server.knowledge import spacy_svo

    monkeypatch.setattr(spacy_svo, "_pipeline", lambda language: None)
    result = svo_gold.baseline(ROOT)
    assert result["scored_pages"] == []
    assert result["skipped_pages"]["ar-rihla-1"] == "no spaCy parser for language 'ar'"
    assert result["skipped_pages"]["en-pepys-1"] == "spaCy model en_core_web_sm is not installed"
    assert result["statements"]["predicted"] == 0 and result["statements"]["gold"] > 50
