"""#8572: open-weight vision models are in the OpenRouter candidate list, with cheap defaults, not Pro. From the price list; the
prefixes and the not-a-default words are data."""
from __future__ import annotations

from fichero_server.recipes import open_weight_catalog as ow


def _m(model_id, cin=0.2, cout=0.6, vision=True):
    return {"model_id": f"openrouter/{model_id}", "supports_vision": vision, "input_cost_per_million": cin, "output_cost_per_million": cout}


LISTED = [_m("qwen/qwen3-vl-235b", 0.7, 2.8), _m("qwen/qwen3-vl-8b", 0.1, 0.3), _m("qwen/qwen-vl-max", 0.8, 3.2),
          _m("meta-llama/llama-4-scout", 0.08, 0.3), _m("google/gemma-3-27b", 0.1, 0.2), _m("google/gemini-2.5-pro", 1.2, 10),
          _m("qwen/qwen3-8b-text", 0.05, 0.1, vision=False), _m("z-ai/glm-4.7", None, None), _m("anthropic/claude-opus-4", 15, 75)]


def test_one_cheap_open_weight_vision_default_per_family_cheapest_first_and_never_pro_or_closed():
    got = ow.open_weight_catalog_models("openrouter", LISTED)
    assert got == ["openrouter/google/gemma-3-27b", "openrouter/meta-llama/llama-4-scout", "openrouter/qwen/qwen3-vl-8b"]


def test_an_open_prefix_and_the_not_a_default_words_come_from_the_data():
    assert ow.open_weight_prefix("openrouter", "openrouter/qwen/qwen3-vl-8b") == "qwen/"
    assert ow.open_weight_prefix("openrouter", "google/gemini-2.5-pro") is None
    assert not ow.is_default_candidate("qwen/qwen-vl-max") and ow.is_default_candidate("qwen/qwen3-vl-8b")


def test_the_real_price_list_offers_open_weight_vision_models_through_openrouter():
    got = ow.open_weight_catalog_models("openrouter")
    assert got and all(ow.open_weight_prefix("openrouter", m) and ow.is_default_candidate(m) for m in got)


def test_the_remote_reader_cards_offer_them_beside_the_frontier_ones(monkeypatch):
    from types import SimpleNamespace

    from fichero_server.recipes import discovery

    row = SimpleNamespace(id="row1", name="OpenRouter", enabled=True, api_base=None, provider_type=SimpleNamespace(value="openrouter"))
    app = SimpleNamespace(list_providers=lambda: [row], list_models=lambda rid: [])
    monkeypatch.setattr("fichero_server.db.app.get_app_db", lambda: app)
    monkeypatch.setattr("fichero_server.llm.places.place_of", lambda config: "provider")
    monkeypatch.setattr("fichero_server.llm.places.PROVIDER", "provider")
    monkeypatch.setattr(discovery, "frontier_catalog_models", lambda ptype: [])
    monkeypatch.setattr(ow, "open_weight_catalog_models", lambda provider, listed=None: ["openrouter/qwen/qwen3-vl-8b"])
    cards = [c for c in discovery.remote_reader_cards() if c.pin.get("cloud") == "openrouter"]
    (card,) = cards
    assert card.pin["model"] == "openrouter/qwen/qwen3-vl-8b" and card.offered_only and card.from_catalogue
    assert "open-weight" in card.offered_because


def test_a_huggingface_row_offers_the_routers_open_weight_readers(monkeypatch):
    from types import SimpleNamespace

    from fichero_server.recipes import discovery

    row = SimpleNamespace(id="row2", name="Hugging Face", enabled=True, api_base=None, provider_type=SimpleNamespace(value="huggingface"))
    app = SimpleNamespace(list_providers=lambda: [row], list_models=lambda rid: [])
    monkeypatch.setattr("fichero_server.db.app.get_app_db", lambda: app)
    monkeypatch.setattr("fichero_server.llm.places.place_of", lambda config: "provider")
    monkeypatch.setattr("fichero_server.llm.places.PROVIDER", "provider")
    monkeypatch.setattr(discovery, "frontier_catalog_models", lambda ptype: [])
    monkeypatch.setattr(ow, "hf_router_models", lambda: ["Qwen/Qwen2.5-VL-7B-Instruct"])
    (card,) = [c for c in discovery.remote_reader_cards() if c.pin.get("cloud") == "huggingface"]
    assert card.pin["model"] == "Qwen/Qwen2.5-VL-7B-Instruct" and card.offered_only
