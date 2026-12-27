"""OpenRouter's own published prices, from its model listing (`ai.where.openrouter-prices-from-its-listing`, #8503).

OpenRouter prices every model it serves (`pricing.prompt` and `pricing.completion`, US dollars per token). A model it
prices is never "unpriced", whatever the static price table holds. The listing is read at most once an hour and the
date it was read is kept (`fetched_on`); where it cannot be read the static table answers. A model the listing gives no
price for (a negative or missing rate: a router that picks its model) stays as the table has it."""
from __future__ import annotations

import datetime
import threading
import time
from typing import Any

LISTING_URL = "https://openrouter.ai/api/v1/models"
TTL_SECONDS = 3600

_PRICES: dict[str, dict[str, float]] = {}  # model id -> per-token costs, as `usage` reads them
_FETCHED_AT = 0.0
_FETCHED_ON: str | None = None
_LOCK = threading.Lock()


def _rate(raw: Any) -> float | None:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        return None
    return value if value >= 0 else None


def parse(payload: dict[str, Any]) -> dict[str, dict[str, float]]:
    """The priced models of a listing payload. A model without both a prompt and a completion rate is left out."""
    table: dict[str, dict[str, float]] = {}
    for entry in payload.get("data") or []:
        pricing = entry.get("pricing") or {}
        rate_in, rate_out = _rate(pricing.get("prompt")), _rate(pricing.get("completion"))
        if entry.get("id") and rate_in is not None and rate_out is not None:
            table[entry["id"]] = {"input_cost_per_token": rate_in, "output_cost_per_token": rate_out}
    return table


def refresh() -> None:
    """Fetch the listing when the table is older than an hour. A failed fetch keeps the table as it was."""
    global _PRICES, _FETCHED_AT, _FETCHED_ON
    from fichero_server.llm.price_listing import fetch_json

    with _LOCK:
        if _FETCHED_AT and time.monotonic() - _FETCHED_AT < TTL_SECONDS:
            return
        _FETCHED_AT = time.monotonic()  # a failed fetch is not tried again for an hour
        payload = fetch_json(LISTING_URL, what="the request for OpenRouter's price listing", to="OpenRouter")
        if payload is not None:
            _PRICES = parse(payload)
            _FETCHED_ON = datetime.date.today().isoformat()


def price_entry(name: str) -> dict[str, Any] | None:
    """The listed price of an OpenRouter model, with the date the listing was read, or None."""
    price = _PRICES.get((name or "").strip())
    return {**price, "price_fetched_on": _FETCHED_ON} if price else None
