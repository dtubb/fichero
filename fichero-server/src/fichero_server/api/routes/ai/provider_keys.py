"""
Provider API key management and connection testing routes.

Included by providers.py via router.include_router().
"""

from __future__ import annotations

import asyncio

import logging
import time
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from fichero_server.api.routes.auth.accounts import _require_owner_or_bootstrap
# The connection test reads the key the way a call does (#6588): the app's supplied key first, then the keychain,
# then the environment. The keychain's own reader cannot see a key the app has just supplied.
from fichero_server.llm import get_api_key
from fichero_server.llm.providers import get_provider_info
from fichero_server.security.keychain import (
    set_api_key,
    delete_api_key,
    ProviderKeyState,
    api_key_state,
    is_available as keychain_available,
)
from fichero_server.security.provider_keys import (
    NO_APP_REMEDY,
    forget_api_key,
    has_supplied_api_key,
    supply_api_key,
)
from fichero_server.llm.provider_validation import (
    validate_provider_config,
    ProviderValidationError,
)

logger = logging.getLogger(__name__)
router = APIRouter()


# =============================================================================
# Response Models
# =============================================================================


class APIKeyStoredResponse(BaseModel):
    status: str  # "stored"


class APIKeyDeletedResponse(BaseModel):
    status: str  # "deleted"


class APIKeyStatusResponse(BaseModel):
    provider_type: str
    #: True only when a key was actually READ. False now means "not usable",
    #: which is two different situations -- read `key_state` to tell them
    #: apart. Kept for compatibility, but it is no longer the whole answer:
    #: `has_api_key: false` was a true value and a false statement, and that
    #: is what reported Daniel's existing OpenRouter key as missing (#4534).
    has_api_key: bool
    #: WHICH of the three states. An enum, not a bare str, so the generated
    #: Swift client turns a vocabulary mismatch into a compile error rather
    #: than a dead feature (the #4418 lesson).
    key_state: ProviderKeyState
    #: Present only for `unreadable`: the engine's own explanation, for the UI
    #: to show. Never invented -- absent when the tool gave no reason.
    key_error: str | None = None
    is_local: bool
    keychain_available: bool


# =============================================================================
# API Key Management
# =============================================================================


class APIKeyRequest(BaseModel):
    """Request body for setting API key."""

    api_key: str


def check_provider_api_key(provider_type: str, api_key: str) -> None:
    """The guards a key must pass, with NO keychain write (#5257): the provider exists, is not
    local, and the key's format is valid. Raises ``HTTPException`` exactly as the write path does."""
    info = get_provider_info(provider_type)
    if not info:
        raise HTTPException(
            status_code=404, detail=f"Provider type not found: {provider_type}"
        )

    if info.is_local:
        raise HTTPException(
            status_code=400, detail="Local providers don't need API keys"
        )

    try:
        validate_provider_config(
            provider_type=provider_type,
            api_key=api_key,
        )
    except ProviderValidationError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


def set_provider_api_key_impl(provider_type: str, api_key: str) -> None:
    """Validate + store an API key in the keychain -- the ENGINE-OWNED path (the audited
    ``provider.set_api_key`` action, e.g. from the CLI). An owning app's supplied key never comes
    here (#5257): the app owns its keychain item, and the engine writing a second copy was both a
    second lifetime and, inside the supply route, a stall of the whole engine.
    """
    if not keychain_available():
        raise HTTPException(status_code=503, detail="Keychain not available")
    check_provider_api_key(provider_type, api_key)

    logger.info(f"Saving API key for {provider_type}")
    success = set_api_key(provider_type, api_key)
    if not success:
        logger.error(f"Failed to store API key for {provider_type}")
        raise HTTPException(status_code=500, detail="Failed to store API key")

    logger.info(f"Successfully stored API key for {provider_type}")


def delete_provider_api_key_impl(provider_type: str) -> None:
    """Delete an API key from the keychain.

    Extracted from the ``delete_provider_api_key`` route so route + the
    ``provider.delete_api_key`` action share the same guard + keychain delete.
    """
    if not keychain_available():
        raise HTTPException(status_code=503, detail="Keychain not available")

    delete_api_key(provider_type)


class ProviderKeyError(BaseModel):
    """The body of a refused key request: `{"detail": "<why, in words>"}`, as FastAPI's HTTPException writes it."""

    detail: str


@router.post(
    "/{provider_type}/api-key",
    responses={
        400: {"model": ProviderKeyError, "description": "The key's format is not valid for this provider, or the provider is local"},
        404: {"model": ProviderKeyError, "description": "No such provider type"},
        503: {"model": ProviderKeyError, "description": "The keychain is not available"},
    },
)
def set_provider_api_key(  # plain def (#5257): FastAPI runs it off the event loop
    provider_type: str,
    request: APIKeyRequest,
    _owner: None = Depends(_require_owner_or_bootstrap),
) -> APIKeyStoredResponse:
    """Accept a provider API key from an owning app (#4534): checked, then held in MEMORY for this
    process's lifetime. NEVER written to the keychain (maintainer, 2026-09-28): the app owns that item,
    and a second copy written by the engine is a second lifetime and a risk to the user's keychain.

    A plain ``def`` (#5257): FastAPI runs it off the event loop, so nothing here can stall the engine.
    """
    # Checked, then held in memory ONLY (maintainer, 2026-09-28: never write the app's key back to
    # the keychain). The app owns the keychain item; this process holds the key for its lifetime.
    check_provider_api_key(provider_type, request.api_key)
    supply_api_key(provider_type, request.api_key)
    # A key landing flips the provider's `available` flag — tell every
    # window so provider-derived caches (Run Workflow submenu) drop (#4276).
    from fichero_server.api.routes.ai.providers import _broadcast_provider_change

    _broadcast_provider_change("updated")
    return APIKeyStoredResponse(status="stored")


@router.delete("/{provider_type}/api-key")
def delete_provider_api_key(
    provider_type: str,
    _owner: None = Depends(_require_owner_or_bootstrap),
) -> APIKeyDeletedResponse:
    """Delete a provider API key.

    Drops the in-memory supplied copy FIRST (#4534). A delete that left the
    supplied key live would answer `deleted` while the provider kept working
    — the same class of false statement as `has_api_key: false` for a key
    that exists.
    """
    forget_api_key(provider_type)
    delete_provider_api_key_impl(provider_type)
    from fichero_server.api.routes.ai.providers import _broadcast_provider_change

    _broadcast_provider_change("updated")
    return APIKeyDeletedResponse(status="deleted")


@router.get("/{provider_type}/api-key/status")
def check_api_key_status(provider_type: str) -> APIKeyStatusResponse:
    """Check if API key exists for a provider type."""
    info = get_provider_info(provider_type)
    if not info:
        raise HTTPException(
            status_code=404, detail=f"Provider type not found: {provider_type}"
        )

    # A local provider needs no key at all, so it is FOUND by definition and
    # never consults the keychain. Everything else reports what the read
    # actually returned (#4534).
    if info.is_local:
        return APIKeyStatusResponse(
            provider_type=provider_type,
            has_api_key=True,
            key_state=ProviderKeyState.FOUND,
            is_local=True,
            keychain_available=keychain_available(),
        )

    # App-supplied wins (#4534): under app-owned keys this is the normal
    # source, and it must not be reported through a keychain lens.
    if has_supplied_api_key(provider_type):
        return APIKeyStatusResponse(
            provider_type=provider_type,
            has_api_key=True,
            key_state=ProviderKeyState.FOUND,
            is_local=False,
            keychain_available=keychain_available(),
        )

    lookup = api_key_state(provider_type)
    # A keychain that genuinely has nothing is NOT the end of the story now:
    # the key may simply not have been supplied yet. Reporting that as
    # `absent` would tell a user with a working key in the app that they have
    # no key -- the exact collapse this program exists to remove.
    if lookup.state is ProviderKeyState.ABSENT:
        return APIKeyStatusResponse(
            provider_type=provider_type,
            has_api_key=False,
            key_state=ProviderKeyState.NOT_SUPPLIED,
            key_error=NO_APP_REMEDY,
            is_local=False,
            keychain_available=keychain_available(),
        )

    return APIKeyStatusResponse(
        provider_type=provider_type,
        has_api_key=lookup.is_found,
        key_state=lookup.state,
        key_error=lookup.detail if lookup.state is ProviderKeyState.UNREADABLE else None,
        is_local=False,
        keychain_available=keychain_available(),
    )


# =============================================================================
# Connection Testing
# =============================================================================


class ConnectionTestResponse(BaseModel):
    """Result of a provider connection test."""

    success: bool
    provider_type: str
    message: str
    latency_ms: Optional[float] = None
    model_tested: Optional[str] = None
    #: Distinguishes a REAL probe from a saved-but-untested key (#4816: a dead
    #: OpenRouter key reported success on every "Test Connection" click because
    #: the untested branch treated "non-empty key" as proof). `True` = the
    #: engine made a real authenticated request and the provider confirmed the
    #: key. `False` = the provider could not be probed from here even though
    #: `success=True` (key saved, never verified). `None` (default) covers
    #: every other path — a failed real probe, a local-provider reachability
    #: check, "no API key configured" — none of which claim to have verified a
    #: key either way. The UI must render a green check ONLY when
    #: `verified is True`; `False`/`None` both render neutral or failed.
    verified: bool | None = None


# provider_type -> (models-list URL, human label for the success message).
# All seven speak the same OpenAI-compatible wire format for this one call —
# `Authorization: Bearer`, GET a models list, 200/401/else — so one probe
# function replaces seven near-identical elif blocks (#4816). URLs match the
# bases `fichero_server.llm._OPENAI_COMPATIBLE_BASE_URLS` uses for real calls.
_BEARER_PROBE_TARGETS: dict[str, tuple[str, str]] = {
    "mistral": ("https://api.mistral.ai/v1/models", "Mistral"),
    "together": ("https://api.together.xyz/v1/models", "Together"),
    "deepseek": ("https://api.deepseek.com/v1/models", "DeepSeek"),
    "xai": ("https://api.x.ai/v1/models", "xAI"),
    "perplexity": ("https://api.perplexity.ai/models", "Perplexity"),
    "fireworks": ("https://api.fireworks.ai/inference/v1/models", "Fireworks"),
    "cohere": ("https://api.cohere.com/v1/models", "Cohere"),
}


async def _probe_bearer_models(
    client, start_time: float, provider_type: str, url: str, label: str, api_key: str
) -> ConnectionTestResponse:
    """Shared shape for the `_BEARER_PROBE_TARGETS` providers (#4816)."""
    response = await client.get(
        url, headers={"Authorization": f"Bearer {api_key}"}, timeout=10.0
    )
    latency = (time.time() - start_time) * 1000
    if response.status_code == 200:
        return ConnectionTestResponse(
            success=True,
            provider_type=provider_type,
            message=f"{label} API connected",
            latency_ms=latency,
            verified=True,
        )
    elif response.status_code in (401, 403):
        return ConnectionTestResponse(
            success=False,
            provider_type=provider_type,
            message="Invalid API key",
            latency_ms=latency,
        )
    else:
        # Only an auth answer (401/403) proves the KEY is bad. A wrong/rate-
        # limited/unsupported endpoint (404/405/429/5xx) is NOT proof of
        # that — some of these models-list URLs are unverifiable from here
        # (Perplexity in particular has no documented one) — so this must
        # not paint a good key as broken and send the user re-entering it
        # (#4816 field report, team-lead review).
        return ConnectionTestResponse(
            success=True,
            provider_type=provider_type,
            message=f"Key saved — could not verify (provider returned status {response.status_code})",
            latency_ms=latency,
            verified=False,
        )


class ProviderAccountResponse(BaseModel):
    """A cloud provider's account as its API shows it (`models.row.account-from-a-probe`, `models.row.credit-and-limits`)."""

    provider_type: str
    account: Literal["ready", "needs-key", "not-reachable"]
    note: str = Field(description="what the probe found, in words")
    balance_usd: Optional[float] = Field(default=None, description="credit left, where the provider's API offers it; null otherwise")
    limit_usd: Optional[float] = Field(default=None, description="the key's spend limit, where the API offers it")
    used_usd: Optional[float] = Field(default=None, description="what the key has spent, where the API offers it")
    rate_limits: dict[str, str] = Field(default_factory=dict, description="the rate limits the provider named, as it names them")
    probed_at: str = Field(description="when the provider was asked, ISO 8601 UTC")


@router.post("/{provider_type}/probe", response_model=ProviderAccountResponse)
async def probe_provider_account(
    provider_type: str,
    _owner: None = Depends(_require_owner_or_bootstrap),
) -> ProviderAccountResponse:
    """Ask a cloud provider about its account now: key accepted, balance and limits where its API offers them.
    The answer is kept ten minutes and rides on the place in the models answer. 404 for an unknown or local provider."""
    from fichero_server.workflows import provider_account

    info = get_provider_info(provider_type)
    if not info or info.is_local:
        raise HTTPException(status_code=404, detail=f"No account to probe for {provider_type}")
    try:
        return ProviderAccountResponse(**await asyncio.to_thread(provider_account.probe, provider_type))
    except KeyError:
        raise HTTPException(status_code=404, detail=f"{provider_type} has no account route to probe") from None


@router.get("/{provider_type}/account", response_model=Optional[ProviderAccountResponse])
async def get_provider_account(
    provider_type: str,
    _owner: None = Depends(_require_owner_or_bootstrap),
) -> Optional[ProviderAccountResponse]:
    """The last probe of the provider if it is under ten minutes old, else null. Reads no network."""
    from fichero_server.workflows import provider_account

    found = provider_account.kept(provider_type)
    return ProviderAccountResponse(**found) if found else None


@router.post("/{provider_type}/test")
async def test_provider_connection(
    provider_type: str,
    _owner: None = Depends(_require_owner_or_bootstrap),
) -> ConnectionTestResponse:
    """
    Test connection to a provider.

    Makes a minimal API call to verify:
    - Network connectivity
    - API key validity (for cloud providers)
    - Server availability (for local providers)
    """
    import httpx  # lazy (#3985): keep off the engine boot path

    info = get_provider_info(provider_type)
    if not info:
        raise HTTPException(
            status_code=404, detail=f"Provider type not found: {provider_type}"
        )

    start_time = time.time()

    try:
        if provider_type == "apple_vision":
            return ConnectionTestResponse(
                success=True,
                provider_type=provider_type,
                message="Apple Vision Framework is available",
                latency_ms=0,
            )

        elif provider_type == "apple_intelligence":
            import platform

            version = platform.mac_ver()[0]
            major = int(version.split(".")[0]) if version else 0
            if major >= 15:
                return ConnectionTestResponse(
                    success=True,
                    provider_type=provider_type,
                    message=f"Apple Intelligence available (macOS {version})",
                    latency_ms=0,
                )
            else:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message=f"Apple Intelligence requires macOS 15+ (current: {version})",
                )

        elif provider_type == "ollama":
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "http://localhost:11434/api/tags", timeout=5.0
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    data = response.json()
                    model_count = len(data.get("models", []))
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Ollama running with {model_count} models",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message=f"Ollama returned status {response.status_code}",
                        latency_ms=latency,
                    )

        elif provider_type == "lmstudio":
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "http://localhost:1234/v1/models", timeout=5.0
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    data = response.json()
                    model_count = len(data.get("data", []))
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"LM Studio running with {model_count} models loaded",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message=f"LM Studio returned status {response.status_code}",
                        latency_ms=latency,
                    )

        elif provider_type == "openai":
            api_key = await asyncio.to_thread(get_api_key, "openai")
            if not api_key:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.openai.com/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=10.0,
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message="OpenAI API connected",
                        latency_ms=latency,
                        verified=True,
                    )
                elif response.status_code == 401:
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message="Invalid API key",
                        latency_ms=latency,
                    )
                else:
                    # Only 401 proves the key is bad (#4816 team-lead review,
                    # applied uniformly to the pre-existing probes).
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Key saved — could not verify (provider returned status {response.status_code})",
                        latency_ms=latency,
                        verified=False,
                    )

        elif provider_type == "anthropic":
            # Was format-only (`sk-ant-` prefix check, no request) — the same
            # class of false positive as the #4816 bug, just narrower. Real
            # probe now: the models-list endpoint, same headers used by the
            # live catalog fetch (provider_models.py:_live_anthropic_models).
            api_key = await asyncio.to_thread(get_api_key, "anthropic")
            if not api_key:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.anthropic.com/v1/models",
                    headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
                    timeout=10.0,
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message="Anthropic API connected",
                        latency_ms=latency,
                        verified=True,
                    )
                elif response.status_code in (401, 403):
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message="Invalid API key",
                        latency_ms=latency,
                    )
                else:
                    # See `_probe_bearer_models`: only 401/403 proves the key
                    # is bad. A wrong/rate-limited status is not proof.
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Key saved — could not verify (provider returned status {response.status_code})",
                        latency_ms=latency,
                        verified=False,
                    )

        elif provider_type == "huggingface":
            api_key = await asyncio.to_thread(get_api_key, "huggingface")
            headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://huggingface.co/api/whoami-v2",
                    headers=headers,
                    timeout=10.0,
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    data = response.json()
                    username = data.get("name", "anonymous")
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Connected as {username}",
                        latency_ms=latency,
                        verified=True,
                    )
                elif response.status_code == 401:
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message="Invalid API key",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Key saved — could not verify (provider returned status {response.status_code})",
                        latency_ms=latency,
                        verified=False,
                    )

        elif provider_type == "google":
            api_key = await asyncio.to_thread(get_api_key, "google")
            if not api_key:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )
            async with httpx.AsyncClient() as client:
                response = await client.get(  # the key in a header: httpx logs the URL at INFO (#6696)
                    "https://generativelanguage.googleapis.com/v1/models",
                    headers={"x-goog-api-key": api_key},
                    timeout=10.0,
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    data = response.json()
                    model_count = len(data.get("models", []))
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Google AI connected ({model_count} models)",
                        latency_ms=latency,
                        verified=True,
                    )
                elif response.status_code == 400:
                    # Google's API-key errors surface as 400 (the body's
                    # `reason` is API_KEY_INVALID), not 401/403 -- this IS
                    # the real bad-key signal for this provider, kept as-is.
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message="Invalid API key",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Key saved — could not verify (provider returned status {response.status_code})",
                        latency_ms=latency,
                        verified=False,
                    )

        elif provider_type == "groq":
            api_key = await asyncio.to_thread(get_api_key, "groq")
            if not api_key:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.groq.com/openai/v1/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=10.0,
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message="Groq API connected",
                        latency_ms=latency,
                        verified=True,
                    )
                elif response.status_code == 401:
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message="Invalid API key",
                        latency_ms=latency,
                    )
                else:
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Key saved — could not verify (provider returned status {response.status_code})",
                        latency_ms=latency,
                        verified=False,
                    )

        elif provider_type == "deepl":
            api_key = await asyncio.to_thread(get_api_key, "deepl")
            if not api_key:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )
            # DeepL answers a free key on the pro host (and vice versa) with a
            # bare 403 and no hint, so the host is chosen from the key itself —
            # the same rule the translate path uses (2026-09-03). /v2/usage is
            # the cheap probe: it costs no characters and proves the pairing.
            from fichero_server.llm import _deepl_default_base

            base = _deepl_default_base(api_key).rstrip("/")
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{base}/v2/usage",
                    headers={"Authorization": f"DeepL-Auth-Key {api_key}"},
                    timeout=10.0,
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    data = response.json()
                    used = data.get("character_count")
                    limit = data.get("character_limit")
                    detail = (
                        f" ({used:,}/{limit:,} characters used)"
                        if isinstance(used, int) and isinstance(limit, int)
                        else ""
                    )
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"DeepL API connected{detail}",
                        latency_ms=latency,
                        verified=True,
                    )
                if response.status_code in (401, 403):
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message="Invalid API key (DeepL refused it)",
                        latency_ms=latency,
                    )
                return ConnectionTestResponse(
                    success=True,
                    provider_type=provider_type,
                    message=f"Key saved — could not verify (provider returned status {response.status_code})",
                    latency_ms=latency,
                    verified=False,
                )

        elif provider_type == "openrouter":
            # The field report (#4816): nine "Test Connection" clicks on a
            # dead OpenRouter key, nine green checks. `/key` is OpenRouter's
            # own cheap authenticated GET -- it echoes back the key's status
            # instead of a models list.
            api_key = await asyncio.to_thread(get_api_key, "openrouter")
            if not api_key:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://openrouter.ai/api/v1/key",
                    headers={"Authorization": f"Bearer {api_key}"},
                    timeout=10.0,
                )
                latency = (time.time() - start_time) * 1000
                if response.status_code == 200:
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message="OpenRouter API connected",
                        latency_ms=latency,
                        verified=True,
                    )
                elif response.status_code in (401, 403):
                    return ConnectionTestResponse(
                        success=False,
                        provider_type=provider_type,
                        message="Invalid API key",
                        latency_ms=latency,
                    )
                else:
                    # See `_probe_bearer_models`: only 401/403 proves the key
                    # is bad. A wrong/rate-limited status is not proof.
                    return ConnectionTestResponse(
                        success=True,
                        provider_type=provider_type,
                        message=f"Key saved — could not verify (provider returned status {response.status_code})",
                        latency_ms=latency,
                        verified=False,
                    )

        elif provider_type in _BEARER_PROBE_TARGETS:
            api_key = await asyncio.to_thread(get_api_key, provider_type)
            if not api_key:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )
            url, label = _BEARER_PROBE_TARGETS[provider_type]
            async with httpx.AsyncClient() as client:
                return await _probe_bearer_models(
                    client, start_time, provider_type, url, label, api_key
                )

        else:
            # azure, bedrock, dashscope, and anything else not listed above:
            # each needs config this endpoint doesn't have (a resource/
            # deployment name, AWS credentials+region, ...) to make a real
            # authenticated call, so it is honestly reported as unverified
            # rather than faked as a pass (#4816 keys.untested-provider-
            # reports-not-verified) -- a saved key still counts as configured
            # for a local provider, which needs none.
            api_key = await asyncio.to_thread(get_api_key, provider_type)
            if info.is_local:
                return ConnectionTestResponse(
                    success=True,
                    provider_type=provider_type,
                    message="Configuration valid (connection not tested)",
                    latency_ms=(time.time() - start_time) * 1000,
                )
            elif api_key:
                return ConnectionTestResponse(
                    success=True,
                    provider_type=provider_type,
                    message="Key saved — this provider cannot be verified from here",
                    latency_ms=(time.time() - start_time) * 1000,
                    verified=False,
                )
            else:
                return ConnectionTestResponse(
                    success=False,
                    provider_type=provider_type,
                    message="No API key configured",
                )

    except httpx.ConnectError:
        return ConnectionTestResponse(
            success=False,
            provider_type=provider_type,
            message="Connection failed - server not reachable",
            latency_ms=(time.time() - start_time) * 1000,
        )
    except httpx.TimeoutException:
        return ConnectionTestResponse(
            success=False,
            provider_type=provider_type,
            message="Connection timed out",
            latency_ms=(time.time() - start_time) * 1000,
        )
    except Exception as e:
        logger.error(f"Connection test failed for {provider_type}: {e}")
        return ConnectionTestResponse(
            success=False,
            provider_type=provider_type,
            message=f"Error: {str(e)}",
            latency_ms=(time.time() - start_time) * 1000,
        )


# =============================================================================
# Action layer registration (EPIC #1848 / sweep #2014) — PROVIDER api-key ops
# =============================================================================
#
# API-key ops are NON-undoable by design (undoable=False): the keychain stores a
# secret we never snapshot, so there is no before/after to reverse to. Critically,
# ``registry.invoke`` dumps ``params.model_dump()`` into the ActionAudit row, so
# the key field is ``Field(exclude=True)`` — present as an attribute inside
# ``execute`` but NEVER serialized into the audit (no plaintext secret at rest).

from pydantic import Field  # noqa: E402

from fichero_server.actions.registry import action, ActionContext, ChangeSpec  # noqa: E402


class SetApiKeyParams(BaseModel):
    """provider.set_api_key params. ``api_key`` is secret → excluded from audit."""

    provider_type: str
    api_key: str = Field(exclude=True)


class DeleteApiKeyParams(BaseModel):
    provider_type: str


@action(
    "provider.set_api_key",
    SetApiKeyParams,
    domains=["provider"],
    undoable=False,
)
def _action_set_api_key(
    db, params: SetApiKeyParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    set_provider_api_key_impl(params.provider_type, params.api_key)
    spec = ChangeSpec(
        domains=["provider"],
        target_ids=[params.provider_type],
        # No secret in before/after — only the fact that a key now exists.
        after={"provider_type": params.provider_type, "has_api_key": True},
        emit_type="provider.api_key_set",
    )
    return {"status": "stored", "provider_type": params.provider_type}, spec


@action(
    "provider.delete_api_key",
    DeleteApiKeyParams,
    domains=["provider"],
    undoable=False,
    owner_only=True,
    owner_scope="app",
)
def _action_delete_api_key(
    db, params: DeleteApiKeyParams, ctx: ActionContext
) -> tuple[dict, ChangeSpec]:
    delete_provider_api_key_impl(params.provider_type)
    spec = ChangeSpec(
        domains=["provider"],
        target_ids=[params.provider_type],
        after={"provider_type": params.provider_type, "has_api_key": False},
        emit_type="provider.api_key_deleted",
    )
    return {"status": "deleted", "provider_type": params.provider_type}, spec
