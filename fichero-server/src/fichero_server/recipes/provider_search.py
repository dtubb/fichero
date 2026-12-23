"""The window's search over the model lists of the cloud providers that are set up (`models.search.includes-provider-catalogs`)."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

#: A page's size in tokens when a price is told per page: a page image and its prompt in, a page of text out.
#: ponytail: a fixed estimate; the measured tokens of a provider's own runs replace it.
PAGE_TOKENS_IN, PAGE_TOKENS_OUT = 1500, 800


def price_per_page(model: dict[str, Any]) -> float | None:
    """What one page costs in dollars from the model's per-million prices, None when the provider states none."""
    cost_in, cost_out = model.get("input_cost_per_million"), model.get("output_cost_per_million")
    if cost_in is None or cost_out is None:
        return None
    return round((cost_in * PAGE_TOKENS_IN + cost_out * PAGE_TOKENS_OUT) / 1_000_000, 6)


async def search_provider_catalogs(
    words: str, providers: dict[str, tuple[str, Callable[[], Awaitable[list[dict]]]]], has_key: Callable[[str], bool],
    *, online: bool = True,
) -> dict[str, Any]:
    """Cards for the models whose id or name holds `words` (any case), from each provider's own list.

    `providers` is {type: (display name, fetch)}. A provider whose list could not be read is one `sources` row saying why,
    never dropped; an engine that works offline (`online` false) asks none and says so for each; a provider with no key still lists its cards, `usable` false, saying "Needs a key at <Provider>"."""
    wanted = words.strip().lower()
    cards: list[dict[str, Any]] = []
    sources: list[dict[str, Any]] = []
    for kind, (name, fetch) in providers.items():
        if not online:
            sources.append({"source": kind, "name": name, "answered": False, "why": "this engine works offline"})
            continue
        try:
            models = await fetch()
        except Exception as exc:  # noqa: BLE001 -- any refusal is named in `sources`, the other providers still answer
            sources.append({"source": kind, "name": name, "answered": False, "why": f"{name} did not answer: {exc}"})
            continue
        keyed = has_key(kind)
        found = [m for m in models if wanted in f"{m.get('model_id', '')} {m.get('full_name', '')}".lower()]
        sources.append({"source": kind, "name": name, "answered": True, "why": None, "count": len(found)})
        for m in found:
            cards.append({"id": f"{kind}:{m['model_id']}", "name": m.get("full_name") or m["model_id"], "provider": name,
                          "provider_type": kind, "model_id": m["model_id"], "price_per_page": price_per_page(m),
                          "usable": keyed, "usable_words": "Usable" if keyed else f"Needs a key at {name}",
                          "supports_vision": bool(m.get("supports_vision"))})
    return {"cards": cards, "sources": sources}
