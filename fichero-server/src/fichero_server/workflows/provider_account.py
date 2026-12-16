"""A cloud provider's account as its API shows it: whether its key is accepted, its balance and limits where the API
offers them (`models.row.account-from-a-probe`, `models.row.credit-and-limits`, #6588). A probe is one authenticated GET
of the provider's own routes; the answer is kept in this process for `TTL_SECONDS` and read again by `refresh`.

What each API offers is all this reports: OpenRouter's key route and credits route give the balance, the key's spend limit
and its rate limit; every other provider's models list gives whether the key is accepted and the rate-limit headers the
answer carried. A provider that offers no balance leaves `balance_usd` null, never 0.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

logger = logging.getLogger(__name__)

TTL_SECONDS = 600.0
_LOCK = threading.Lock()
_KEPT: dict[str, tuple[float, dict[str, Any]]] = {}  # provider type -> (monotonic time, answer)

_OPENROUTER_BASE = "https://openrouter.ai/api/v1"
_OPENAI_URL = "https://api.openai.com/v1/models"
_ANTHROPIC_URL = "https://api.anthropic.com/v1/models"

# provider_type -> (models-list URL, human label for the success message).
# All seven speak the same OpenAI-compatible wire format for this one call —
# `Authorization: Bearer`, GET a models list, 200/401/else — so one probe
# function replaces seven near-identical elif blocks (#4816). URLs match the
# bases `fichero_server.llm._OPENAI_COMPATIBLE_BASE_URLS` uses for real calls.
BEARER_PROBE_TARGETS: dict[str, tuple[str, str]] = {
    "mistral": ("https://api.mistral.ai/v1/models", "Mistral"),
    "together": ("https://api.together.xyz/v1/models", "Together"),
    "deepseek": ("https://api.deepseek.com/v1/models", "DeepSeek"),
    "xai": ("https://api.x.ai/v1/models", "xAI"),
    "perplexity": ("https://api.perplexity.ai/models", "Perplexity"),
    "fireworks": ("https://api.fireworks.ai/inference/v1/models", "Fireworks"),
    "cohere": ("https://api.cohere.com/v1/models", "Cohere"),
}


def _answer(provider: str, account: str, note: str, **more: Any) -> dict[str, Any]:
    from datetime import datetime, timezone

    return {"provider_type": provider, "account": account, "note": note, "balance_usd": None, "limit_usd": None,
            "used_usd": None, "rate_limits": {}, "probed_at": datetime.now(timezone.utc).isoformat(), **more}


def _rate_headers(headers: Any) -> dict[str, str]:
    return {k.lower(): v for k, v in headers.items() if "ratelimit" in k.lower()}


def _models_request(provider: str) -> tuple[str, dict[str, str]]:
    from fichero_server.llm import get_api_key

    key = get_api_key(provider) or ""
    if provider == "anthropic":
        return _ANTHROPIC_URL, {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if provider == "openai":
        return _OPENAI_URL, {"Authorization": f"Bearer {key}"}
    if provider == "google":
        return "https://generativelanguage.googleapis.com/v1beta/models", {"x-goog-api-key": key}
    if provider in BEARER_PROBE_TARGETS:
        return BEARER_PROBE_TARGETS[provider][0], {"Authorization": f"Bearer {key}"}
    raise KeyError(provider)


def _openrouter(client: Any, key: str) -> dict[str, Any]:
    headers = {"Authorization": f"Bearer {key}"}
    info = client.get(f"{_OPENROUTER_BASE}/auth/key", headers=headers, timeout=10.0)
    if info.status_code in (401, 403):
        return _answer("openrouter", "needs-key", "OpenRouter refused the key")
    info.raise_for_status()
    data = info.json().get("data") or {}
    out = _answer("openrouter", "ready", "OpenRouter accepted the key", used_usd=data.get("usage"), limit_usd=data.get("limit"),
                  rate_limits={k: str(v) for k, v in (data.get("rate_limit") or {}).items()})
    credits = client.get(f"{_OPENROUTER_BASE}/credits", headers=headers, timeout=10.0)
    if credits.status_code == 200:  # a key that is not a management key is refused here: the balance stays null
        total = credits.json().get("data") or {}
        if total.get("total_credits") is not None and total.get("total_usage") is not None:
            out["balance_usd"] = round(float(total["total_credits"]) - float(total["total_usage"]), 6)
    return out


def probe(provider: str) -> dict[str, Any]:
    """Ask the provider about the key a call uses now; keep and return the answer. A provider this does not know raises
    `KeyError`; a network failure answers `not-reachable` with its reason in `note`."""
    import httpx

    from fichero_server.llm import get_api_key

    key = get_api_key(provider)
    if not key:
        out = _answer(provider, "needs-key", "No API key")
    else:
        try:
            with httpx.Client() as client:
                if provider == "openrouter":
                    out = _openrouter(client, key)
                else:
                    url, headers = _models_request(provider)
                    response = client.get(url, headers=headers, timeout=10.0)
                    if response.status_code in (401, 403):
                        out = _answer(provider, "needs-key", f"{provider} refused the key")
                    elif response.status_code == 402:
                        out = _answer(provider, "ready", f"{provider} accepted the key and says it has no credit")
                    elif response.status_code == 200:
                        out = _answer(provider, "ready", f"{provider} accepted the key", rate_limits=_rate_headers(response.headers))
                    else:
                        out = _answer(provider, "not-reachable", f"{provider} answered status {response.status_code}")
        except httpx.HTTPError as exc:
            out = _answer(provider, "not-reachable", f"{type(exc).__name__}: {exc}")
    with _LOCK:
        _KEPT[provider] = (time.monotonic(), out)
    return out


def kept(provider: str) -> dict[str, Any] | None:
    """The last probe of `provider` if it is younger than `TTL_SECONDS`, else None; reads no network."""
    with _LOCK:
        hit = _KEPT.get(provider)
    return hit[1] if hit and time.monotonic() - hit[0] < TTL_SECONDS else None


def probe_later(provider: str) -> None:
    """Probe `provider` on a daemon thread (a provider just added); a failure is logged, the next read probes again."""
    def run() -> None:
        try:
            probe(provider)
        except Exception:  # noqa: BLE001 -- nothing waits on this
            logger.warning("Account probe of %s failed", provider, exc_info=True)

    threading.Thread(target=run, name=f"probe-{provider}", daemon=True).start()


def forget() -> None:
    with _LOCK:
        _KEPT.clear()
