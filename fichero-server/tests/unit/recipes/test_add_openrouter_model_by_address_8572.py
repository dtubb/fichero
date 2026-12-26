"""#8572: an OpenRouter model is added by its address, `openrouter:vendor/model`, read by the one parser (#8614): one bookmarked cloud card
the candidate list offers and "Test on these pages" can read with. Another provider, or an id that is no model, is refused in words."""
from __future__ import annotations

import pytest

from fichero_server.recipes import discovery


@pytest.fixture(autouse=True)
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))


def _add(address):
    return discovery.add_by_address(address, fetch_model=lambda _: pytest.fail("no lookup"), fetch_card=lambda _: pytest.fail("no lookup"))


def test_an_openrouter_address_is_kept_as_a_bookmarked_cloud_card_the_candidate_list_offers():
    assert discovery.parse_model_address("openrouter:qwen/qwen2.5-vl-72b-instruct") == ("provider", "openrouter:qwen/qwen2.5-vl-72b-instruct")
    key = _add("openrouter:qwen/qwen2.5-vl-72b-instruct")
    assert discovery.cached_hub()[key]["bookmarked"] is True
    (card,) = [c for c in discovery.hub_cards(None, runnable_only=False) if c.pin.get("cloud")]
    assert card.id == "openrouter:qwen/qwen2.5-vl-72b-instruct@added" and card.pin == {"cloud": "openrouter", "model": "qwen/qwen2.5-vl-72b-instruct"}
    assert card.runs_on == "cloud:openrouter" and card.offered_only and "read-a-page" in card.jobs and card.source == "remote"


def test_adding_the_same_address_twice_keeps_one_card():
    assert _add("openrouter:qwen/x") == _add("openrouter:qwen/x")
    assert len(discovery.cached_hub()) == 1


@pytest.mark.parametrize("address, words", [("anthropic:claude-sonnet-4", "openrouter"), ("openrouter:nomodel", "vendor/model"),
                                            ("openrouter:a/../b", "vendor/model")])
def test_another_provider_or_an_id_that_is_no_model_is_refused_in_words_and_nothing_is_kept(address, words):
    with pytest.raises(ValueError, match=words):
        _add(address)
    assert discovery.cached_hub() == {}
