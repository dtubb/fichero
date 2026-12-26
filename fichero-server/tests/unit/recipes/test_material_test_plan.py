"""`source.try.test-on-your-material`, piece 3a (#2116, #8572): the top N candidates by coverage band, and the refusals that
come before any paid call: no cap, an estimate over the cap, a paid model with no listed price, Fable, Opus or Argon on
OpenRouter. Nothing here reads a page."""
from __future__ import annotations

from dataclasses import replace

import pytest

from fichero_server.recipes.assemble import Answers, Card
from fichero_server.recipes.material_test import NotTestable, OverCap, pick_candidates, plan_run

A = Answers(purposes=("transcribe",), languages=frozenset({"ru"}), scripts=frozenset({"Cyrl"}), materials=("print",),
            material="print", cloud_allowed=True)
BASE = Card(id="vlm", pin={"hf": "org/vlm"}, jobs=frozenset({"read-a-page"}), scripts=None, languages=None,
            material=frozenset({"print"}), runs_on="this-mac", coverage="unknown")


def _card(i, **kw):
    return replace(BASE, id=i, pin={"hf": f"org/{i}"}, **kw)


def test_the_top_n_by_coverage_band_and_the_rest_are_left_out():
    cards = [_card("poor", coverage="poor"), _card("unknown"), _card("covered", coverage="covered"), _card("covered2", coverage="covered")]
    got = pick_candidates(cards, A, "read-a-page", 2)
    assert [c.id for c in got] == ["covered", "covered2"]


def test_a_model_that_cannot_write_the_script_or_is_not_a_reader_is_never_picked():
    other = _card("other", scripts=frozenset({"Grek"}), coverage="covered")
    finder = _card("finder", jobs=frozenset({"find-lines"}), coverage="covered")
    assert pick_candidates([other, finder, _card("ok")], A, "read-a-page", 5) == [_card("ok")]


def test_fable_opus_and_argon_are_never_picked_through_openrouter():
    def router(model):
        return Card(id=f"or:{model}", pin={"cloud": "openrouter", "model": model}, jobs=frozenset({"read-a-page"}), scripts=None,
                    languages=None, material=frozenset({"print"}), runs_on="cloud:openrouter", cost_per_page=0.01)
    cards = [router("anthropic/claude-opus-4"), router("anthropic/fable-5"), router("x/argon-2"), router("qwen/qwen2.5-vl-72b")]
    assert [c.pin["model"] for c in pick_candidates(cards, A, "read-a-page", 9)] == ["qwen/qwen2.5-vl-72b"]


def test_a_run_without_a_cap_is_refused_before_any_call():
    with pytest.raises(OverCap, match="cap"):
        plan_run([_card("a")], pages=5, cap_usd=None)


def test_an_estimate_over_the_cap_is_refused_and_says_the_figures():
    dear = _card("dear", runs_on="cloud:openrouter", cost_per_page=0.05)
    with pytest.raises(OverCap, match=r"\$0\.50.*\$0\.10"):
        plan_run([dear, replace(dear, id="dear2")], pages=5, cap_usd=0.10)
    plan = plan_run([dear], pages=5, cap_usd=1.00)
    assert plan.cost_usd == pytest.approx(0.25) and plan.pages == 5


def test_a_paid_model_with_no_listed_price_is_refused_unless_accepted_and_a_free_local_one_is_not():
    unpriced = _card("or", runs_on="cloud:openrouter", cost_per_page=0.0)
    hf = _card("hf-hosted", runs_on="cloud:huggingface", cost_per_page=0.0)
    for card in (unpriced, hf):
        with pytest.raises(NotTestable, match=card.id):
            plan_run([card], pages=3, cap_usd=1.0)
        assert plan_run([card], pages=3, cap_usd=1.0, accept_unpriced={card.id}).candidates == (card,)
    assert plan_run([_card("local")], pages=3, cap_usd=0.0).cost_usd == 0.0


def test_the_reference_readers_and_the_reviewer_cost_counts_against_the_cap():
    cheap = _card("cheap", runs_on="cloud:openrouter", cost_per_page=0.01)
    ref = _card("ref", runs_on="cloud:openrouter", cost_per_page=0.05)
    assert plan_run([cheap], pages=2, cap_usd=1.0, also=[ref, ref]).cost_usd == pytest.approx(0.22)
    with pytest.raises(OverCap):
        plan_run([cheap], pages=2, cap_usd=0.2, also=[ref, ref])


def test_a_card_the_finder_only_offers_is_still_a_candidate_to_test():
    offered = _card("offered", offered_only=True, coverage="covered")
    assert [c.id for c in pick_candidates([offered, _card("plain")], A, "read-a-page", 5)] == ["offered", "plain"]
