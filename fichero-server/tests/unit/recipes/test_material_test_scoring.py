"""`source.try.test-on-your-material`, piece 3b (#2116): the candidates read the same pages; each is scored by CER against a
corrected reading when one exists, else against a reference made by two readers with a third reviewing only the lines they
disagree on; cost per page and seconds are recorded; the script-sanity flags count against a model as a penalty with
their reason. Readers are injected: no page is read here."""
from __future__ import annotations

from dataclasses import replace

import pytest

from fichero_server.recipes.assemble import Card
from fichero_server.recipes.material_test import RateLimited, Reading, make_reference, plan_run, run_test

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
    results = run_test(plan, ["p1", "p2"], _reader(reads, cost=0.01, seconds=2.0), truth=truth, scripts=["Cyrl"]).results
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
    results = run_test(plan, ["p"], _reader(reads), references=(a, b, rev), review=lambda *x: x[3], scripts=["Cyrl"]).results
    assert [r.card_id for r in results] == ["cand"] and results[0].reference == "consensus"
    assert results[0].cer == pytest.approx(1 / 5)


def test_script_drift_is_a_penalty_with_its_reason_and_is_never_corrected():
    plain, drifted = _cards("plain", "drifted")
    truth = {"p": ["Москва город"]}
    reads = {"plain": {"p": ["Москва город"]}, "drifted": {"p": ["Mосква город"]}}  # a Latin M
    results = run_test(plan_run([plain, drifted], pages=1, cap_usd=0.0), ["p"], _reader(reads), truth=truth, scripts=["Cyrl"]).results
    by = {r.card_id: r for r in results}
    assert by["plain"].penalty == 0 and by["plain"].score == 0 and by["plain"].penalty_reason == ""
    assert by["drifted"].penalty > 0 and "flagged" in by["drifted"].penalty_reason
    assert by["drifted"].score == pytest.approx(by["drifted"].cer + by["drifted"].penalty)
    assert by["drifted"].lines == {"p": ["Mосква город"]}  # the reading is kept as read
    assert [r.card_id for r in results] == ["plain", "drifted"]


def test_a_missing_or_short_reading_counts_as_unread_lines_not_a_crash():
    one = _cards("one")[0]
    results = run_test(plan_run([one], pages=1, cap_usd=0.0), ["p"], _reader({"one": {"p": ["аб"]}}),
                       truth={"p": ["аб", "вг"]}, scripts=["Cyrl"]).results
    assert results[0].cer == pytest.approx(2 / 4)


def _limited(card_ids_limited, texts, fail_times=None):
    """A reader that raises a rate limit for the named cards (always, or `fail_times` times each, then reads)."""
    seen = {}
    calls = []

    def read(card, page):
        calls.append((card.id, page))
        if card.id in card_ids_limited:
            seen[card.id] = seen.get(card.id, 0) + 1
            if fail_times is None or seen[card.id] <= fail_times:
                raise RateLimited(f"{card.id}: 429")
        return Reading(lines=list(texts[card.id][page]), cost_usd=0.01, seconds=1.0)
    read.calls = calls
    return read


def test_a_rate_limit_backs_off_then_reads_and_nothing_is_skipped():
    (a,) = _cards("a", runs_on="cloud:openrouter", cost_per_page=0.01)
    pauses = []
    read = _limited({"a"}, {"a": {"p": ["аб"]}}, fail_times=2)
    out = run_test(plan_run([a], pages=1, cap_usd=1.0), ["p"], read, truth={"p": ["аб"]}, scripts=["Cyrl"], sleep=pauses.append,
                   backoff=1.0)
    assert [r.card_id for r in out.results] == ["a"] and out.skipped == []
    assert pauses == [1.0, 2.0] and out.results[0].note == ""  # doubling pauses, then it read


def test_a_model_still_limited_after_its_tries_falls_back_to_the_next_candidate_with_the_reason_recorded():
    a, b = _cards("a", "b", runs_on="cloud:openrouter", cost_per_page=0.01)
    (spare,) = _cards("spare", runs_on="cloud:openrouter", cost_per_page=0.01)
    texts = {"a": {"p": ["аб"]}, "b": {"p": ["аб"]}, "spare": {"p": ["ав"]}}
    read = _limited({"a"}, texts)
    out = run_test(plan_run([a, b], pages=1, cap_usd=1.0), ["p"], read, truth={"p": ["аб"]}, scripts=["Cyrl"], sleep=lambda s: None,
                   retries=2, spare=[spare])
    assert [r.card_id for r in out.results] == ["b", "spare"]
    fallback = next(r for r in out.results if r.card_id == "spare")
    assert fallback.fallback_for == "a" and "rate limit" in fallback.note and "a" in fallback.note
    assert out.skipped == [("a", "rate limited: gave up after 2 retries on page p")]
    assert sum(1 for c, _ in read.calls if c == "a") == 3  # the first try and two retries, no more


def test_with_no_spare_left_the_model_is_skipped_with_its_reason_and_the_others_still_score():
    a, b = _cards("a", "b", runs_on="cloud:openrouter", cost_per_page=0.01)
    out = run_test(plan_run([a, b], pages=1, cap_usd=1.0), ["p"], _limited({"b"}, {"a": {"p": ["аб"]}, "b": {"p": ["аб"]}}),
                   truth={"p": ["аб"]}, scripts=["Cyrl"], sleep=lambda s: None, retries=1)
    assert [r.card_id for r in out.results] == ["a"] and out.skipped[0][0] == "b" and "rate limited" in out.skipped[0][1]


def test_a_spare_that_may_not_be_sent_is_never_used_and_spend_never_passes_the_cap():
    a = _cards("a", runs_on="cloud:openrouter", cost_per_page=0.01)[0]
    opus = replace(CARD, id="or:opus", pin={"cloud": "openrouter", "model": "anthropic/claude-opus-4"}, runs_on="cloud:openrouter",
                   cost_per_page=0.01)
    unpriced = _cards("unpriced", runs_on="cloud:openrouter", cost_per_page=0.0)[0]
    texts = {"a": {"p": ["аб"]}, "or:opus": {"p": ["аб"]}, "unpriced": {"p": ["аб"]}}
    out = run_test(plan_run([a], pages=1, cap_usd=1.0), ["p"], _limited({"a"}, texts), truth={"p": ["аб"]}, scripts=["Cyrl"],
                   sleep=lambda s: None, retries=0, spare=[opus, unpriced])
    assert out.results == [] and len(out.skipped) == 1  # neither spare was read
    tight = _cards("tight", runs_on="cloud:openrouter", cost_per_page=0.01)[0]

    def dear(card, page):  # the provider charged five times its estimate
        return Reading(lines=["аб"], cost_usd=0.05, seconds=1.0)
    out = run_test(plan_run([tight], pages=2, cap_usd=0.02), ["p", "q"], dear, truth={"p": ["аб"], "q": ["аб"]}, scripts=["Cyrl"],
                   sleep=lambda s: None)
    assert out.results == [] and "cap" in out.skipped[0][1]
