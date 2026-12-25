"""Open-weight vision models a provider such as OpenRouter serves, offered beside the frontier ones, with cheap defaults
(#8572). From the price list (`llm.model_types.list_models_for_provider`), never the network: a model whose id starts with an
open-weight prefix (`seed/open-weight-orgs.txt`), that reads pictures, is not retired and has a listed price. For each prefix the
cheapest per page is the default offered; one whose id holds a word of `seed/not-a-default-words.txt` (Pro, Ultra, Max) is never
that default."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path
from typing import Any

SEED = Path(__file__).parent / "seed"


def _lines(name: str) -> list[str]:
    return [x.strip().lower() for x in (SEED / name).read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")]


@lru_cache(maxsize=1)
def _orgs() -> tuple[str, ...]:
    return tuple(_lines("open-weight-orgs.txt"))


@lru_cache(maxsize=1)
def _not_default() -> frozenset[str]:
    return frozenset(_lines("not-a-default-words.txt"))


def _bare(provider: str, model_id: str) -> str:
    return model_id.lower().removeprefix(f"{provider}/")


def open_weight_prefix(provider: str, model_id: str) -> str | None:
    """The open-weight prefix a model id starts with (after the provider's own), or None."""
    bare = _bare(provider, model_id)
    return next((p for p in _orgs() if bare.startswith(p)), None)


def is_default_candidate(model_id: str) -> bool:
    """Whether a model may be offered first: its id holds none of the not-a-default words (Pro, Ultra, Max)."""
    return not (_not_default() & set(re.split(r"[/\-_.:]+", model_id.lower())))


def open_weight_catalog_models(provider: str, listed: list[dict[str, Any]] | None = None) -> list[str]:
    """One cheap default per open-weight prefix, cheapest first: the priced vision model of the lowest price per page."""
    from fichero_server.recipes.provider_search import price_per_page

    if listed is None:
        from fichero_server.llm.model_types import list_models_for_provider, retired_because

        try:
            listed = [m for m in list_models_for_provider(provider) if not retired_because(m["model_id"])]
        except Exception:  # noqa: BLE001 -- no price list: no offers, never a failed listing
            return []
    best: dict[str, tuple[float, str]] = {}
    for m in listed:
        prefix = open_weight_prefix(provider, m["model_id"])
        price = price_per_page(m)
        if not (m.get("supports_vision") and prefix and price is not None and is_default_candidate(m["model_id"])):
            continue
        if prefix not in best or (price, m["model_id"]) < best[prefix]:
            best[prefix] = (price, m["model_id"])
    return [model for _price, model in sorted(best.values())]


def hf_router_models() -> list[str]:
    """Open weights the Hugging Face router serves that read pictures: one cheapest-per-page default per open-weight family, priced by
    the router's own listing (`llm.hf_listing_prices`), never a not-a-default one, never one the listing gives no price."""
    from fichero_server.llm import hf_listing_prices
    from fichero_server.recipes.provider_search import price_per_page

    best: dict[str, tuple[float, str]] = {}
    for model_id, cost in hf_listing_prices.vision_models().items():
        prefix = open_weight_prefix("huggingface", model_id)
        price = price_per_page({"input_cost_per_million": cost["input_cost_per_token"] * 1e6,
                                "output_cost_per_million": cost["output_cost_per_token"] * 1e6})
        if prefix and price is not None and is_default_candidate(model_id) and (prefix not in best or (price, model_id) < best[prefix]):
            best[prefix] = (price, model_id)
    return [model for _price, model in sorted(best.values())]


def models(provider: str) -> list[str]:
    """The open-weight vision models a provider's row offers: the router's for Hugging Face, the price list's for OpenRouter, none else."""
    return hf_router_models() if provider == "huggingface" else open_weight_catalog_models(provider) if provider == "openrouter" else []
