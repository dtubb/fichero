"""Hugging Face serverless prices from the router's model listing (`recipes.unpriced-hf-assumed-price`, #8464).

The listing gives each model's providers and, for some, their price per million tokens. A model is priced at the
highest input and the highest output rate among the providers that list one, so a call is never booked lower than
the dearest provider serving it. A model the listing gives no price for stays unpriced (`price_entry` is None)."""
from __future__ import annotations

import json
import logging
import threading
import time
import urllib.request
from decimal import Decimal
from typing import Any

logger = logging.getLogger(__name__)

LISTING_URL = "https://router.huggingface.co/v1/models"
TTL_SECONDS = 3600
FETCH_TIMEOUT_SECONDS = 10

_PRICES: dict[str, dict[str, float]] = {}  # model id -> per-token costs, as `usage` reads them
_VISION: set[str] = set()  # model ids whose listing says they read pictures
_FETCHED_AT = 0.0
_LOCK = threading.Lock()


def _per_token(per_million: float) -> float:
    """A rate per million tokens as a rate per token, exact in decimal (0.2 per million is 2e-07, not 0.2/1e6)."""
    return float(Decimal(str(per_million)).scaleb(-6))


def parse(payload: dict[str, Any]) -> dict[str, dict[str, float]]:
    """The priced models of a listing payload. A model no provider prices is left out."""
    table: dict[str, dict[str, float]] = {}
    for entry in payload.get("data") or []:
        model_id = entry.get("id")
        inputs, outputs = [], []
        for provider in entry.get("providers") or []:
            pricing = provider.get("pricing") or {}
            rate_in, rate_out = pricing.get("input"), pricing.get("output")
            if isinstance(rate_in, (int, float)) and isinstance(rate_out, (int, float)):
                inputs.append(rate_in)
                outputs.append(rate_out)
        if model_id and inputs:
            table[model_id] = {"input_cost_per_token": _per_token(max(inputs)),
                               "output_cost_per_token": _per_token(max(outputs))}
    return table


def parse_vision(payload: dict[str, Any]) -> set[str]:
    """The models of a listing payload that take pictures as input, priced or not."""
    return {e["id"] for e in payload.get("data") or []
            if e.get("id") and "image" in ((e.get("architecture") or {}).get("input_modalities") or [])}


def vision_models() -> dict[str, dict[str, float]]:
    """The priced models that read pictures: id -> per-token costs."""
    refresh()
    return {m: _PRICES[m] for m in sorted(_VISION) if m in _PRICES}


def refresh() -> None:
    """Fetch the listing when the table is older than an hour. A failed fetch keeps the table as it was (empty at first),
    so the models stay unpriced rather than priced from nothing."""
    global _PRICES, _VISION, _FETCHED_AT
    from fichero_server.core.egress import EgressRefused, check_egress
    from fichero_server.core.tls import https_context

    with _LOCK:
        if _FETCHED_AT and time.monotonic() - _FETCHED_AT < TTL_SECONDS:
            return
        try:
            check_egress("cloud", what="the request for Hugging Face's price listing", to="Hugging Face")
        except EgressRefused:  # the places do not include a cloud service: no listing, so no listed prices
            return
        _FETCHED_AT = time.monotonic()
        try:
            with urllib.request.urlopen(LISTING_URL, timeout=FETCH_TIMEOUT_SECONDS, context=https_context()) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # no network, a refused request, a page that is not JSON: no prices, not a guess
            logger.info("Hugging Face price listing not read (%s): its models stay unpriced", exc)
            return
        _PRICES, _VISION = parse(payload), parse_vision(payload)


def price_entry(name: str) -> dict[str, float] | None:
    """The listed price of a model, the `:suffix` of a router name (`model:fastest`) left off, or None."""
    key = (name or "").strip().split(":", 1)[0]
    return _PRICES.get(key) if key else None
