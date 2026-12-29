"""OpenRouter prices from its published model listing (`ai.where.openrouter-listed-price`, #8503).

OpenRouter's `/api/v1/models` gives each model's `pricing` (`prompt` and `completion`, in US$ per token, as strings). The
listing is the price of an OpenRouter call when it has one; the static price table is the fallback. The listing is cached for
an hour and remembers the day it was read. A model it gives no price for stays unpriced (`price_entry` is None)."""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import urllib.request
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger(__name__)

LISTING_URL = "https://openrouter.ai/api/v1/models"
TTL_SECONDS = 3600
FETCH_TIMEOUT_SECONDS = 10

_PRICES: dict[str, dict[str, float]] = {}  # model id -> per-token costs, as `usage` reads them
_FETCHED_AT = 0.0
_FETCHED_ON: str | None = None  # the UTC day the table was read
_LOCK = threading.Lock()


def _rate(value: Any) -> float | None:
    try:
        rate = float(value)
    except (TypeError, ValueError):
        return None
    return rate if rate >= 0 else None  # OpenRouter's -1 on a router model means "varies": no price


def parse(payload: dict[str, Any]) -> dict[str, dict[str, float]]:
    """The priced models of a listing payload. A model with no prompt and completion rate is left out."""
    table: dict[str, dict[str, float]] = {}
    for entry in payload.get("data") or []:
        pricing = entry.get("pricing") or {}
        rate_in, rate_out = _rate(pricing.get("prompt")), _rate(pricing.get("completion"))
        if entry.get("id") and rate_in is not None and rate_out is not None:
            table[entry["id"]] = {"input_cost_per_token": rate_in, "output_cost_per_token": rate_out}
    return table


def refresh() -> None:
    """Fetch the listing when the table is older than an hour. A failed fetch keeps the table as it was, so a model stays
    priced by the static table or unpriced rather than priced from nothing."""
    global _PRICES, _FETCHED_AT, _FETCHED_ON
    if os.environ.get("PYTEST_CURRENT_TEST"):  # a test never reaches the network for prices (as `reasoning_policy` does)
        return
    from fichero_server.core.egress import EgressRefused, check_egress
    from fichero_server.core.tls import https_context

    with _LOCK:
        if _FETCHED_AT and time.monotonic() - _FETCHED_AT < TTL_SECONDS:
            return
        try:
            check_egress("cloud", what="the request for OpenRouter's price listing", to="OpenRouter")
        except EgressRefused:  # the places do not include a cloud service: no listing
            return
        _FETCHED_AT = time.monotonic()
        try:
            with urllib.request.urlopen(LISTING_URL, timeout=FETCH_TIMEOUT_SECONDS, context=https_context()) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # no network, a refused request, a page that is not JSON: no listed prices
            logger.info("OpenRouter price listing not read (%s): the static table prices its models", exc)
            return
        _PRICES = parse(payload)
        _FETCHED_ON = datetime.now(timezone.utc).date().isoformat()


def fetched_on() -> str | None:
    """The UTC day the listing was last read, or None before it was."""
    return _FETCHED_ON


def price_entry(name: str) -> dict[str, float] | None:
    """The listed price of an OpenRouter model, or None. The id is exact: no other provider's name is tried."""
    key = (name or "").strip()
    return _PRICES.get(key) if key else None
