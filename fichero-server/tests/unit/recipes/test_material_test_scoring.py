"""`source.try.test-on-your-material`, piece 3b (#2116): the candidates read the same pages; each is scored by CER against a
corrected reading when one exists, else against a reference made by two readers with a third reviewing only the lines they
disagree on; cost per page and seconds are recorded; the script-sanity flags count against a model as a penalty with
their reason. Readers are injected: no page is read here."""
from __future__ import annotations

from dataclasses import replace

import pytest

from fichero_server.recipes.assemble import Card
from fichero_server.recipes.material_test import Reading, make_reference, plan_run, run_test

CARD = Card(id="m", pin={"hf": "org/m"}, jobs=frozenset({"read-a-page"}), scripts=None, languages=None,
            material=frozenset({"print"}))


def _cards(*ids, **kw):
    return [replace(CARD, id=i, **kw) for i in ids]


def _reader(texts, cost=0.0, seconds=1.0):
    """card id -> {page: lines}; a call counter per card."""
    calls = []

    def read(card, page):
        calls.append((card.id, page))
        return Reading(lines=list(texts[card.id][page]), cost_usd=cost, seconds=seconds)
    read.calls = calls
    return read


def test_a_corrected_reading_is_the_reference_and_the_score_is_cer_with_cost_and_seconds():
    good, bad = _cards("good", "bad", runs_on="cloud:openrouter", cost_per_page=0.01)
    truth = {"p1": ["привет мир"], "p2": ["как дела"]}
    reads = {"good": truth, "bad": {"p1": ["привет мер"], "p2": ["как дело"]}}
    plan = plan_run([good, bad], pages=2, cap_usd=1.0)
    results = run_test(plan, ["p1", "p2"], _reader(reads, cost=0.01, seconds=2.0), truth=truth, scripts=["Cyrl"])
    by = {r.card_id: r for r in results}
    assert by["good"].cer == 0 and by["bad"].cer == pytest.approx(2 / 18)
    assert by["good"].reference == "corrected" and by["good"].pages == 2
    assert by["good"].cost_per_page == pytest.approx(0.01) and by["good"].seconds_per_page == pytest.approx(2.0)
    assert [r.card_id for r in results] == ["good", "bad"]  # best first


def test_without_a_correction_two_readers_make_the_reference_and_a_third_reviews_only_disagreements():
    a, b, reviewer = _cards("a", "b", "rev")
    pages = {"a": {"p": ["один", "два", "три"]}, "b": {"p": ["один", "два", "тры"]}}
    asked = []

    def review(card, page, index, first, second):
        asked.append((index, first, second))
        return first if first.endswith("и") else second
    ref = make_reference(a, b, reviewer, ["p"], _reader(pages), review)
    assert ref == {"p": ["один", "два", "три"]} and asked == [(2, "три", "тры")]


def test_candidates_are_scored_against_the_consensus_and_the_references_themselves_are_not_scored():
    a, b, rev, cand = _cards("a", "b", "rev", "cand")
    reads = {"a": {"p": ["аб вг"]}, "b": {"p": ["аб вг"]}, "rev": {"p": ["аб вг"]}, "cand": {"p": ["аб ыг"]}}
    plan = plan_run([cand], pages=1, cap_usd=1.0)
    results = run_test(plan, ["p"], _reader(reads), references=(a, b, rev), review=lambda *x: x[3], scripts=["Cyrl"])
    assert [r.card_id for r in results] == ["cand"] and results[0].reference == "consensus"
    assert results[0].cer == pytest.approx(1 / 5)


def test_script_drift_is_a_penalty_with_its_reason_and_is_never_corrected():
    plain, drifted = _cards("plain", "drifted")
    truth = {"p": ["Москва город"]}
    reads = {"plain": {"p": ["Москва город"]}, "drifted": {"p": ["Mосква город"]}}  # a Latin M
    results = run_test(plan_run([plain, drifted], pages=1, cap_usd=0.0), ["p"], _reader(reads), truth=truth, scripts=["Cyrl"])
    by = {r.card_id: r for r in results}
    assert by["plain"].penalty == 0 and by["plain"].score == 0 and by["plain"].penalty_reason == ""
    assert by["drifted"].penalty > 0 and "flagged" in by["drifted"].penalty_reason
    assert by["drifted"].score == pytest.approx(by["drifted"].cer + by["drifted"].penalty)
    assert by["drifted"].lines == {"p": ["Mосква город"]}  # the reading is kept as read
    assert [r.card_id for r in results] == ["plain", "drifted"]


def test_a_missing_or_short_reading_counts_as_unread_lines_not_a_crash():
    one = _cards("one")[0]
    results = run_test(plan_run([one], pages=1, cap_usd=0.0), ["p"], _reader({"one": {"p": ["аб"]}}),
                       truth={"p": ["аб", "вг"]}, scripts=["Cyrl"])
    assert results[0].cer == pytest.approx(2 / 4)
