"""#8572: open weights read through the Hugging Face router, priced by its listing (`llm/hf_listing_prices.py`): the listing says
which models read pictures, the cheapest per family is offered, never a Pro one, and a model with no listed price is not offered."""
from __future__ import annotations

from fichero_server.llm import hf_listing_prices as hf
from fichero_server.recipes import open_weight_catalog as ow


def _entry(model_id, price_in, price_out, images=True):
    providers = [{"pricing": {"input": price_in, "output": price_out}}] if price_in is not None else [{}]
    return {"id": model_id, "architecture": {"input_modalities": ["text", "image"] if images else ["text"]}, "providers": providers}


PAYLOAD = {"data": [_entry("Qwen/Qwen2.5-VL-72B-Instruct", 0.7, 0.7), _entry("Qwen/Qwen2.5-VL-7B-Instruct", 0.1, 0.1),
                    _entry("Qwen/Qwen-VL-Max", 0.05, 0.05), _entry("google/gemma-3-27b-it", 0.2, 0.2),
                    _entry("Qwen/Qwen3-8B", 0.01, 0.01, images=False), _entry("meta-llama/Llama-4-Scout", None, None)]}


def test_the_listing_keeps_which_models_read_pictures(monkeypatch):
    monkeypatch.setattr(hf, "_VISION", set())
    assert hf.parse_vision(PAYLOAD) == {"Qwen/Qwen2.5-VL-72B-Instruct", "Qwen/Qwen2.5-VL-7B-Instruct", "Qwen/Qwen-VL-Max",
                                        "google/gemma-3-27b-it", "meta-llama/Llama-4-Scout"}


def test_the_router_offers_the_cheapest_priced_picture_reader_per_family_never_pro_or_unpriced(monkeypatch):
    monkeypatch.setattr(hf, "refresh", lambda: None)
    monkeypatch.setattr(hf, "_PRICES", hf.parse(PAYLOAD))
    monkeypatch.setattr(hf, "_VISION", hf.parse_vision(PAYLOAD))
    assert ow.hf_router_models() == ["Qwen/Qwen2.5-VL-7B-Instruct", "google/gemma-3-27b-it"]
