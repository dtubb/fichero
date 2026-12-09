"""
Provider model discovery routes.

Pydantic request/response models + LiteLLM model registry discovery.
Included by providers.py via router.include_router().
"""

from __future__ import annotations

import asyncio

import logging
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from fichero_server.security.keychain import get_api_key
from fichero_server.llm.providers import get_provider_info
from fichero_server.llm.model_types import infer_vision_support, is_batch_only_model

logger = logging.getLogger(__name__)
router = APIRouter()


def generate_model_description(model_data: dict) -> str:
    """Generate a factual description from model capabilities.

    Creates descriptions based on what the model actually does,
    derived from LiteLLM's capability flags and pricing data.
    """
    parts = []

    max_input = model_data.get("max_input_tokens")
    if max_input:
        if max_input >= 1_000_000:
            parts.append(f"{max_input // 1_000_000}M token context")
        elif max_input >= 100_000:
            parts.append(f"{max_input // 1_000}K token context")

    caps = []
    if model_data.get("supports_vision"):
        caps.append("vision")
    if model_data.get("supports_reasoning"):
        caps.append("reasoning")
    if model_data.get("supports_function_calling"):
        caps.append("tool use")
    if model_data.get("supports_audio_input"):
        caps.append("audio")
    if model_data.get("supports_pdf_input"):
        caps.append("PDF")
    if model_data.get("supports_web_search"):
        caps.append("web search")
    if model_data.get("supports_batch_api"):
        caps.append("batch API")

    if caps:
        parts.append(", ".join(caps))

    input_cost = model_data.get("input_cost_per_million")
    output_cost = model_data.get("output_cost_per_million")
    if input_cost == 0 and output_cost == 0:
        parts.append("free")

    if not parts:
        return None

    desc = ", ".join(parts)
    return desc[0].upper() + desc[1:] if desc else None


# =============================================================================
# Curated Model Lists (recommended models for major providers)
# =============================================================================

# Curated list of recommended models per provider.
# These are just model IDs and is_recommended flags.
# All other info (description, pricing, capabilities) comes from LiteLLM.
RECOMMENDED_MODELS: dict[str, list[dict]] = {
    "openai": [
        {
            "model_id": "gpt-5",
            "is_recommended": True,
            "supports_vision": True,
            "supports_pdf_input": True,
            "description": "General-purpose multimodal model for OCR, handwriting, and structured extraction.",
        },
        {"model_id": "gpt-4.1", "is_recommended": True},
        {"model_id": "gpt-4.1-mini", "is_recommended": True},
        {"model_id": "gpt-4.1-nano", "is_recommended": True},
        {"model_id": "gpt-4o", "is_recommended": True},
        {"model_id": "gpt-4o-mini", "is_recommended": True},
        {"model_id": "o3-mini", "is_recommended": True},
        {"model_id": "o1"},
        {"model_id": "o1-mini"},
        {"model_id": "gpt-4-turbo"},
        {"model_id": "gpt-3.5-turbo"},
    ],
    "anthropic": [
        # Anthropic's current models (models overview, fetched 2026-10-28, #6259); priced in model_prices_local.json.
        {"model_id": "claude-sonnet-5-5", "is_recommended": True, "supports_vision": True},
        {"model_id": "claude-haiku-5-5", "is_recommended": True, "supports_vision": True},
        {"model_id": "claude-opus-5-5", "is_recommended": True, "supports_vision": True},
        {"model_id": "claude-fable-5-1", "supports_vision": True},
    ],
    "google": [
        {
            "model_id": "gemini-3-pro-preview",
            "is_recommended": True,
            "supports_vision": True,
            "supports_pdf_input": True,
            "description": "Preview Gemini 3 multimodal model for OCR, handwriting, and document understanding.",
        },
        {"model_id": "gemini-2.0-flash-exp", "is_recommended": True},
        {"model_id": "gemini-1.5-pro", "is_recommended": True},
        {"model_id": "gemini-1.5-flash"},
        {"model_id": "gemini-1.0-pro"},
    ],
    "groq": [
        {"model_id": "llama-3.3-70b-versatile", "is_recommended": True},
        {"model_id": "llama-3.1-70b-versatile"},
        {"model_id": "llama-3.1-8b-instant"},
        {"model_id": "mixtral-8x7b-32768"},
        {"model_id": "llama-3.2-90b-vision-preview"},
    ],
    "together": [
        {"model_id": "meta-llama/Llama-3.3-70B-Instruct-Turbo", "is_recommended": True},
        {"model_id": "meta-llama/Llama-Vision-Free", "is_recommended": True},
        {"model_id": "Qwen/Qwen2.5-72B-Instruct-Turbo"},
        {"model_id": "mistralai/Mixtral-8x22B-Instruct-v0.1"},
    ],
    "deepseek": [
        {"model_id": "deepseek-chat", "is_recommended": True},
        {"model_id": "deepseek-coder"},
    ],
    "mistral": [
        {"model_id": "mistral-large-latest", "is_recommended": True},
        {"model_id": "mistral-small-latest"},
        {"model_id": "pixtral-large-latest"},
        {"model_id": "codestral-latest"},
    ],
    "dashscope": [
        {"model_id": "qwen-vl-max", "is_recommended": True},
        {"model_id": "qwen-vl-plus"},
        {"model_id": "qwen-max"},
        {"model_id": "qwen-turbo"},
    ],
    "xai": [
        {"model_id": "grok-2-latest", "is_recommended": True},
        {"model_id": "grok-2-vision-1212"},
        {"model_id": "grok-beta"},
    ],
    "perplexity": [
        {"model_id": "llama-3.1-sonar-large-128k-online", "is_recommended": True},
        {"model_id": "llama-3.1-sonar-small-128k-online"},
        {"model_id": "llama-3.1-sonar-large-128k-chat"},
    ],
    "fireworks": [
        {
            "model_id": "accounts/fireworks/models/llama-v3p1-70b-instruct",
            "is_recommended": True,
        },
        {
            "model_id": "accounts/fireworks/models/llama-v3p2-11b-vision-instruct",
            "is_recommended": True,
        },
        {"model_id": "accounts/fireworks/models/mixtral-8x22b-instruct"},
        {"model_id": "accounts/fireworks/models/qwen2-vl-72b-instruct"},
    ],
    # Daniel's picks (2026-08-25): the cheap-and-good tier, pinned on top of
    # the LIVE list — recommendation flags only, the catalog itself is live.
    "openrouter": [
        {"model_id": "anthropic/claude-haiku-4.5", "is_recommended": True,
         "description": "Cheap, fast Anthropic tier — Daniel's pick for everyday runs."},
        {"model_id": "openai/gpt-5-mini", "is_recommended": True,
         "description": "OpenAI's cheap tier — Daniel's pick."},
        {"model_id": "google/gemini-3.1-flash-lite", "is_recommended": True, "supports_vision": True,
         "description": "The known-good paleography draft model — cheap, vision-capable."},
        {"model_id": "qwen/qwen3-vl-8b-instruct", "is_recommended": True, "supports_vision": True,
         "description": "Small vision model for OCR/handwriting — Daniel's pick."},
    ],
    "huggingface": [
        {
            "model_id": "Qwen/Qwen3-VL-8B-Instruct",
            "is_recommended": True,
            "supports_vision": True,
            "supports_pdf_input": True,
            "description": "Qwen3-VL 8B Instruct for OCR, handwriting, and general document reasoning.",
        },
        {
            "model_id": "datalab-to/chandra-ocr-2",
            "is_recommended": True,
            "supports_vision": True,
            "supports_pdf_input": True,
            "description": "Chandra OCR model for high-accuracy document and handwriting extraction.",
        },
    ],
    "omlx": [
        {
            "model_id": "Qwen3-VL",
            "is_recommended": True,
            "supports_vision": True,
            "description": "Local MLX vision model for OCR and document understanding.",
        },
        {
            "model_id": "Chandra-OCR",
            "is_recommended": True,
            "supports_vision": True,
            "description": "Local OCR-focused MLX model.",
        },
    ],
    "cohere": [
        {"model_id": "command-r-plus", "is_recommended": True},
        {"model_id": "command-r"},
        {"model_id": "embed-english-v3.0"},
        {"model_id": "embed-multilingual-v3.0"},
    ],
}


# =============================================================================
# Response Models
# =============================================================================


class ProviderCatalogResponse(BaseModel):
    """Provider from the hardcoded catalog."""

    type: str
    name: str
    description: str
    api_key_env: Optional[str]
    api_key_url: Optional[str]
    is_local: bool
    is_builtin: bool  # True if built into macOS (no config needed)
    # False for a provider that answers no prompts — spaCy, Kraken. A model
    # picker for a chat or transcription step must filter on this, or it
    # offers a tagger as a choice of language model (#4671).
    supports_chat: bool = True
    supports_vision: bool
    supports_embeddings: bool
    supports_streaming: bool
    default_model: Optional[str]
    has_api_key: bool  # Whether user has stored key
    # UI metadata (for SwiftUI - no hardcoded values in frontend)
    icon: str  # SF Symbol name (fallback)
    logo_asset: Optional[str]  # Bundled image asset name (e.g., "Providers/OpenAI")
    color: str  # Color name for SwiftUI
    sort_order: int  # Display order (lower = first)
    # The window's card for it (`models.providers.about-and-link`, #6588): what it is, who makes it, its own page.
    about: Optional[str] = None
    made_by: Optional[str] = None
    homepage_url: Optional[str] = None
    takes_api_base: bool = False
    """True for a server the person runs and points Fichero at (Ollama, LM Studio, a local OpenAI-compatible server): the add sheet asks for its address."""
    default_api_base: Optional[str] = None
    """The address to offer for such a server; null when the provider takes none."""
    price_per_mtok_in: Optional[float] = None
    """US$ per million input tokens of the default model; null when it has no listed price (a local provider is free, not unpriced: see `is_local`)."""
    price_per_mtok_out: Optional[float] = None
    what_it_does: str = ""
    """One line saying what the provider is for."""


class ProviderCatalogListResponse(BaseModel):
    """Envelope for a list of catalog providers."""

    items: list[ProviderCatalogResponse]
    count: int


class ProviderResponse(BaseModel):
    """User-configured provider."""

    id: str
    name: str
    provider_type: str
    api_base: Optional[str]
    enabled: bool
    sort_order: int
    has_api_key: bool
    created_at: str
    place: str = "provider"
    """Where this row's models run, by its address (`llm.places.place_of`, #5586): `this_mac`,
    `own_machine` (a server at an address off this Mac: "your machine") or `provider`."""
    spend_usd_this_month: Optional[float] = None
    """What cloud calls to this provider booked this UTC month in the open project; null when no project is open."""
    spend_usd_total: Optional[float] = None
    needs_credit: bool = False
    """The provider's last call was refused for want of credit (402 or credit words); cleared by an answered call or a new key."""
    over_limit: bool = False
    """The provider's last call was refused for a rate or quota limit."""


class ProviderListResponse(BaseModel):
    """Envelope for a list of user-configured providers."""

    items: list[ProviderResponse]
    count: int
    cloud_allowed: Optional[bool] = None
    """Whether the open project lets its pages go to a cloud model (Set Up's answer, else the app's); null when no project is open."""


class ModelResponse(BaseModel):
    """Rich model info from LiteLLM or local provider."""

    model_id: str
    full_name: str
    description: Optional[str] = None
    is_recommended: bool = False
    is_local: bool = False  # True for Ollama/LM Studio/Apple - shows "Free" in UI

    # Pricing (per million tokens)
    input_cost_per_million: Optional[float] = None
    output_cost_per_million: Optional[float] = None
    batch_input_cost_per_million: Optional[float] = None  # Batch API pricing
    batch_output_cost_per_million: Optional[float] = None
    cache_read_cost_per_million: Optional[float] = None  # Prompt caching

    # Context windows
    max_input_tokens: Optional[int] = None
    max_output_tokens: Optional[int] = None

    # Mode (chat, embedding, image_generation, audio_transcription, etc.)
    mode: str = "chat"

    # Capabilities
    supports_vision: bool = False
    supports_function_calling: bool = False
    supports_audio_input: bool = False
    supports_audio_output: bool = False
    supports_pdf_input: bool = False
    supports_prompt_caching: bool = False
    supports_reasoning: bool = False
    supports_web_search: bool = False
    supports_streaming: bool = True
    supports_batch_api: bool = False

    # Provider info
    provider: Optional[str] = None  # e.g., "openai", "anthropic"


class ModelListResponse(BaseModel):
    """Envelope for a list of discovered models."""

    items: list[ModelResponse]
    count: int


class UserModelResponse(BaseModel):
    """User-configured model."""

    id: str
    provider_id: str
    name: str
    model_id: str
    capabilities: list[str]
    is_default: bool
    enabled: bool
    input_cost: Optional[float]
    output_cost: Optional[float]


class UserModelListResponse(BaseModel):
    """Envelope for a list of user-configured models."""

    items: list[UserModelResponse]
    count: int


def _configured_api_base(provider_type: str, default: str) -> str:
    """Return the first configured api_base for provider_type, else default: the row's Server URL
    by the one lookup a call uses (`llm.places.row_server_url`, #5587)."""
    from fichero_server.llm.places import row_server_url

    return (row_server_url(provider_type) or default).rstrip("/")


# ---------------------------------------------------------------------------
# LIVE catalogs (2026-08-25). LiteLLM's bundled registry is a SNAPSHOT — the
# standing rule is "litellm for PRICING only", yet it had become the model
# catalog: HuggingFace showed exactly our 3 curated entries and OpenRouter
# lagged its weekly churn ("some seemed off"). Providers that publish a live
# catalog get asked LIVE, with an in-process TTL cache and the old static
# path as the fallback — a network hiccup can never make the list worse
# than it was before this.
# ---------------------------------------------------------------------------

_LIVE_CATALOG_TTL_SECONDS = 3600.0
_live_catalog_cache: dict[str, tuple[float, list[dict]]] = {}


def _live_cache_get(key: str) -> list[dict] | None:
    import time

    hit = _live_catalog_cache.get(key)
    if hit and (time.monotonic() - hit[0]) < _LIVE_CATALOG_TTL_SECONDS:
        return hit[1]
    return None


def _live_cache_put(key: str, models: list[dict]) -> None:
    import time

    _live_catalog_cache[key] = (time.monotonic(), models)


async def _live_openrouter_models() -> list[dict]:
    """OpenRouter's own /models — id, name, per-token pricing, modality."""
    import httpx  # lazy, matching the route's own import discipline

    if (cached := _live_cache_get("openrouter")) is not None:
        return cached
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://openrouter.ai/api/v1/models", timeout=8.0
        )
        response.raise_for_status()
        payload = response.json()

    def per_million(raw: object) -> float | None:
        try:
            return float(raw) * 1_000_000  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None

    models: list[dict] = []
    for m in payload.get("data", []):
        modality = str((m.get("architecture") or {}).get("modality") or "")
        pricing = m.get("pricing") or {}
        models.append({
            "model_id": m.get("id", ""),
            "full_name": m.get("name") or m.get("id", ""),
            "input_cost_per_million": per_million(pricing.get("prompt")),
            "output_cost_per_million": per_million(pricing.get("completion")),
            "supports_vision": "image" in modality,
            "supports_pdf_input": "file" in modality,
            "max_input_tokens": m.get("context_length"),
            "description": (m.get("description") or "")[:200],
            "provider": "openrouter",
            "mode": "chat",
        })
    models = [m for m in models if m["model_id"]]
    if models:
        _live_cache_put("openrouter", models)
    return models


async def _live_huggingface_models() -> list[dict]:
    """HF Hub models with WARM serverless inference — the ones an API key can
    actually call. Two sweeps: vision document models and text generation,
    by downloads, capped so the browser stays navigable."""
    import httpx

    if (cached := _live_cache_get("huggingface")) is not None:
        return cached
    sweeps = [
        ("image-text-to-text", True),
        ("image-to-text", True),
        ("text-generation", False),
    ]
    models: list[dict] = []
    seen: set[str] = set()
    async with httpx.AsyncClient() as client:
        for pipeline, vision in sweeps:
            response = await client.get(
                "https://huggingface.co/api/models",
                params={
                    "pipeline_tag": pipeline,
                    "sort": "downloads",
                    "limit": 60,
                    "inference": "warm",
                },
                timeout=8.0,
            )
            response.raise_for_status()
            for m in response.json():
                model_id = m.get("id", "")
                if not model_id or model_id in seen:
                    continue
                seen.add(model_id)
                models.append({
                    "model_id": model_id,
                    "full_name": model_id,
                    "supports_vision": vision,
                    "description": f"{pipeline} · Hugging Face serverless inference",
                    "provider": "huggingface",
                    "mode": "chat",
                    "is_local": False,
                })
    if models:
        _live_cache_put("huggingface", models)
    return models


async def _live_openai_compatible_models(provider_type: str) -> list[dict]:
    """GET {base}/v1/models with the stored key — the OpenAI wire format a
    dozen providers speak. Returns ids only (these endpoints carry no
    pricing); costs enrich from LiteLLM afterwards, pricing-only."""
    import httpx

    cache_key = f"oai:{provider_type}"
    if (cached := _live_cache_get(cache_key)) is not None:
        return cached
    from fichero_server.llm import _OPENAI_COMPATIBLE_BASE_URLS

    default_base = (
        "https://api.openai.com/v1"
        if provider_type == "openai"
        else _OPENAI_COMPATIBLE_BASE_URLS.get(provider_type, "")
    )
    if not default_base:
        raise RuntimeError(f"no known base URL for {provider_type}")
    base = _configured_api_base(provider_type, default_base)
    api_key = get_api_key(provider_type)
    if not api_key:
        raise RuntimeError(f"no API key stored for {provider_type}")
    async with httpx.AsyncClient() as client:
        response = await client.get(
            _openai_models_url(base),
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=8.0,
        )
        response.raise_for_status()
        payload = response.json()
    models = [
        {
            "model_id": m.get("id", ""),
            "full_name": m.get("id", ""),
            "provider": provider_type,
            "mode": "chat",
            # Same floor as the Anthropic/Google live catalogs: /v1/models on
            # the OpenAI wire format carries ids and nothing else, so without
            # this every GPT-4o-class model reads as text-only.
            "supports_vision": infer_vision_support(m.get("id", "")),
        }
        for m in payload.get("data", [])
        if m.get("id")
    ]
    if models:
        _live_cache_put(cache_key, models)
    return models


async def _live_anthropic_models() -> list[dict]:
    import httpx

    if (cached := _live_cache_get("anthropic")) is not None:
        return cached
    api_key = get_api_key("anthropic")
    if not api_key:
        raise RuntimeError("no API key stored for anthropic")
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://api.anthropic.com/v1/models",
            headers={"x-api-key": api_key, "anthropic-version": "2023-06-01"},
            timeout=8.0,
        )
        response.raise_for_status()
        payload = response.json()
    # A live catalog ships ids with NO capability flags. Without a floor
    # every freshly released Claude arrived as supports_vision=False and was
    # filtered straight out of the vision pickers (Daniel, 2026-09-01:
    # "cannot select a model like Opus"). The static registry still wins
    # wherever it has a row — the enrichment in list_models_for_provider
    # overwrites this key from the static entry whenever one exists, so the
    # floor only survives for models the registry has never heard of.
    models = [
        {
            "model_id": m.get("id", ""),
            "full_name": m.get("display_name") or m.get("id", ""),
            "provider": "anthropic",
            "mode": "chat",
            "supports_vision": infer_vision_support(m.get("id", "")),
        }
        for m in payload.get("data", [])
        if m.get("id")
    ]
    if models:
        _live_cache_put("anthropic", models)
    return models


async def _live_google_models() -> list[dict]:
    import httpx

    if (cached := _live_cache_get("google")) is not None:
        return cached
    api_key = get_api_key("google")
    if not api_key:
        raise RuntimeError("no API key stored for google")
    async with httpx.AsyncClient() as client:
        response = await client.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"pageSize": 200},
            headers={"x-goog-api-key": api_key},  # never in the URL: httpx logs the URL at INFO (#6696)
            timeout=8.0,
        )
        response.raise_for_status()
        payload = response.json()
    models = []
    for m in payload.get("models", []):
        name = str(m.get("name", "")).removeprefix("models/")
        if not name or "generateContent" not in (m.get("supportedGenerationMethods") or []):
            continue
        # Gemini's ListModels reports supportedGenerationMethods, not
        # modalities — so the vision floor is the only thing that keeps a new
        # Gemini out of the "text only" bucket (Daniel, 2026-09-01: "or
        # Google"). inputTokenLimit alone never implied it.
        models.append({
            "model_id": name,
            "full_name": m.get("displayName") or name,
            "max_input_tokens": m.get("inputTokenLimit"),
            "description": (m.get("description") or "")[:200],
            "provider": "google",
            "mode": "chat",
            "supports_vision": infer_vision_support(name),
        })
    if models:
        _live_cache_put("google", models)
    return models


def _openai_compatible_fetcher(provider_type: str):
    async def fetch() -> list[dict]:
        return await _live_openai_compatible_models(provider_type)
    return fetch


_LIVE_CATALOG_FETCHERS = {
    "openrouter": _live_openrouter_models,
    "huggingface": _live_huggingface_models,
    "anthropic": _live_anthropic_models,
    "google": _live_google_models,
    **{
        p: _openai_compatible_fetcher(p)
        for p in (
            "openai", "groq", "together", "deepseek",
            "dashscope", "xai", "perplexity", "fireworks",
        )
    },
}


def _openai_models_url(api_base: str) -> str:
    base = api_base.rstrip("/")
    if base.endswith("/v1"):
        return f"{base}/models"
    return f"{base}/v1/models"


def _local_server_root(api_base: str) -> str:
    base = api_base.rstrip("/")
    return base[:-3] if base.endswith("/v1") else base


def _local_model_is_vision(model_id: str) -> bool:
    model_lower = model_id.lower()
    return any(
        token in model_lower
        for token in ("vl", "vision", "ocr", "nanonets", "chandra")
    )


# =============================================================================
# Request Models
# =============================================================================


class ProviderCreate(BaseModel):
    """Create a new provider configuration."""

    provider_type: str  # e.g., "openai"
    name: Optional[str] = None  # Custom display name
    api_base: Optional[str] = None  # Custom endpoint
    api_key: Optional[str] = None  # Store in keychain


class ProviderUpdate(BaseModel):
    """Update provider settings."""

    name: Optional[str] = None
    api_base: Optional[str] = None
    enabled: Optional[bool] = None
    api_key: Optional[str] = None  # Update keychain


class ModelCreate(BaseModel):
    """Add a model to a provider."""

    provider_id: str
    model_id: str  # LiteLLM model ID
    name: Optional[str] = None  # Display name
    is_default: bool = False


# =============================================================================
# Models Discovery (from LiteLLM registry)
# =============================================================================


# =============================================================================
# The built-in Apple rows (#935/#937), as DATA.
#
# One statement per model of what it can do — and it has to agree with
# `_CANONICAL_APPLE_CAPABILITIES` in providers.py, which is what a saved row
# carries and what every capability check reads. The two had drifted:
# `apple-intelligence` was served here with supports_vision=True while its
# canonical capabilities are ["text"] — and FoundationModels takes no image
# input at all (fm-bridge opens a SystemLanguageModel session; there is no
# image path in it). A row that claims a capability the framework does not
# have is exactly how a vision step ends up pointed at a text-only on-device
# model.
#
# Hoisted out of the route so a test can hold the two sources side by side —
# a rule with no fixture proving it fires is not a rule.
# =============================================================================
APPLE_BUILTIN_MODELS: list[ModelResponse] = [
    ModelResponse(
        model_id="apple-vision",
        full_name="Apple Vision (OCR)",
        input_cost_per_million=0,
        output_cost_per_million=0,
        supports_vision=True,
        description=(
            "On-device text recognition using Vision Framework (macOS 10.15+). "
            "Fast, private, works offline."
        ),
        is_local=True,
        is_recommended=True,
        mode="chat",
    ),
    ModelResponse(
        model_id="apple-speech",
        full_name="Apple Speech (Transcription)",
        input_cost_per_million=0,
        output_cost_per_million=0,
        supports_audio_input=True,
        description=(
            "On-device audio transcription using Speech Framework (macOS 10.15+). "
            "Supports streaming."
        ),
        is_local=True,
        is_recommended=True,
        mode="audio_transcription",
    ),
    ModelResponse(
        model_id="apple-intelligence",
        full_name="Apple Intelligence (Foundation Models)",
        input_cost_per_million=0,
        output_cost_per_million=0,
        # TEXT ONLY. Guided generation with a schema-constrained decoder
        # (DynamicGenerationSchema via fm-bridge), no image input — see above.
        supports_vision=False,
        description=(
            "On-device text LLM using Apple Foundation Models (macOS 26+). "
            "Schema-constrained structured output, private, free, offline."
        ),
        is_local=True,
        is_recommended=True,
        mode="chat",
    ),
]


class CloudModelHit(BaseModel):
    """One model in a cloud provider's own list (`models.search.over-every-model`)."""

    provider_type: str
    model_id: str
    full_name: str
    input_cost_per_million: Optional[float] = None
    output_cost_per_million: Optional[float] = None
    max_input_tokens: Optional[int] = None
    supports_vision: bool = False
    description: Optional[str] = None


class CloudModelSearchResponse(BaseModel):
    items: list[CloudModelHit]
    count: int
    errors: dict[str, str] = Field(default_factory=dict, description="a provider whose list could not be read, with the reason in words")
    skipped: list[str] = Field(default_factory=list, description="providers with no key stored: their lists need one")


def _search_words(text: str) -> str:
    import unicodedata

    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


#: The providers whose list is public: every other one asks for the key a call uses.
_LIST_NEEDS_NO_KEY = ("openrouter", "huggingface")


@router.get("/search/cloud-models", response_model=CloudModelSearchResponse)
async def search_cloud_models(
    q: str = Query("", description="every word must be in the provider, id or name, ignoring case and accents"),
    refresh: bool = Query(False, description="read every provider's list again instead of the one kept for an hour"),
) -> CloudModelSearchResponse:
    """The cloud providers' own model lists, filtered for the window's search (`models.search.over-every-model`, #6588).
    Each list is the provider's live answer kept for an hour in this process; `refresh` asks again. A provider with no
    key is in `skipped`, one that failed is in `errors` with the reason: neither is left out silently."""
    if refresh:
        _live_catalog_cache.clear()
    types = [p for p in _LIVE_CATALOG_FETCHERS if p in _LIST_NEEDS_NO_KEY or get_api_key(p)]
    skipped = [p for p in _LIVE_CATALOG_FETCHERS if p not in types]
    results = await asyncio.gather(*(_LIVE_CATALOG_FETCHERS[p]() for p in types), return_exceptions=True)
    words = _search_words(q).split()
    items: list[CloudModelHit] = []
    errors: dict[str, str] = {}
    for provider, found in zip(types, results):
        if isinstance(found, BaseException):
            errors[provider] = f"{type(found).__name__}: {found}"
            continue
        for m in found:
            hay = _search_words(f"{provider} {m.get('model_id', '')} {m.get('full_name', '')}")
            if all(w in hay for w in words):
                items.append(CloudModelHit(
                    provider_type=provider, model_id=m["model_id"], full_name=m.get("full_name") or m["model_id"],
                    input_cost_per_million=m.get("input_cost_per_million"), output_cost_per_million=m.get("output_cost_per_million"),
                    max_input_tokens=m.get("max_input_tokens"), supports_vision=bool(m.get("supports_vision")),
                    description=m.get("description")))
    return CloudModelSearchResponse(items=items, count=len(items), errors=errors, skipped=skipped)


@router.get("/models/{provider_type}", response_model=ModelListResponse)
async def list_models_for_provider(
    provider_type: str,
    search: Optional[str] = Query(None, description="Filter models by name"),
    vision_only: bool = Query(False, description="Only show vision-capable models"),
    sort_by: str = Query("name", description="Sort by: name, cost"),
) -> ModelListResponse:
    """List available models for a provider.

    For local providers (ollama, lmstudio, apple_vision, apple_intelligence),
    queries the running server or returns built-in models.
    For cloud providers, uses LiteLLM's static registry with cost info.
    """
    import httpx  # lazy (#3985): keep off the engine boot path

    info = get_provider_info(provider_type)
    if not info:
        raise HTTPException(
            status_code=404, detail=f"Provider type not found: {provider_type}"
        )

    models = []

    # Apple - built-in macOS frameworks (Vision, Speech, Intelligence)
    if provider_type == "apple":
        models = list(APPLE_BUILTIN_MODELS)

    # Ollama - query local server
    elif provider_type == "ollama":
        try:
            api_base = _configured_api_base("ollama", "http://localhost:11434")
            tags_url = f"{_local_server_root(api_base)}/api/tags"
            async with httpx.AsyncClient() as client:
                response = await client.get(tags_url, timeout=5.0)
                if response.status_code == 200:
                    data = response.json()
                    for m in data.get("models", []):
                        details = m.get("details", {})
                        families = details.get("families", [])
                        size_gb = m.get("size", 0) / (1024**3)
                        param_size = details.get("parameter_size", "")
                        is_vision = "vision" in families or "clip" in families
                        desc_parts = []
                        if param_size:
                            desc_parts.append(f"{param_size} parameters")
                        desc_parts.append(f"{size_gb:.1f}GB on disk")
                        if is_vision:
                            desc_parts.append("supports images")
                        desc_parts.append("runs locally, free")
                        models.append(
                            ModelResponse(
                                model_id=m["name"],
                                full_name=m["name"],
                                input_cost_per_million=0,
                                output_cost_per_million=0,
                                supports_vision=is_vision,
                                description=", ".join(desc_parts),
                                is_local=True,
                            )
                        )
        except Exception as e:
            logger.warning(f"Failed to query Ollama: {e}")

    # LM Studio - query local server
    elif provider_type == "lmstudio":
        try:
            api_base = _configured_api_base("lmstudio", "http://localhost:1234")
            models_url = _openai_models_url(api_base)
            async with httpx.AsyncClient() as client:
                response = await client.get(models_url, timeout=5.0)
                if response.status_code == 200:
                    data = response.json()
                    for m in data.get("data", []):
                        model_id = m["id"]
                        is_vision = (
                            "vl" in model_id.lower() or "vision" in model_id.lower()
                        )
                        is_embed = "embed" in model_id.lower()
                        model_lower = model_id.lower()
                        if is_vision:
                            if "qwen" in model_lower:
                                desc = "Qwen Vision model - excellent for OCR and image understanding. Runs locally, free."
                            elif "llava" in model_lower:
                                desc = "LLaVA vision model - good for image description. Runs locally, free."
                            else:
                                desc = "Vision/multimodal model - supports image input. Runs locally, free."
                        elif is_embed:
                            if "nomic" in model_lower:
                                desc = "Nomic text embeddings - great for semantic search. Runs locally, free."
                            else:
                                desc = "Embedding model - converts text to vectors for search. Runs locally, free."
                        else:
                            if "llama" in model_lower:
                                desc = "Meta Llama model - versatile chat/instruction model. Runs locally, free."
                            elif "qwen" in model_lower:
                                desc = "Alibaba Qwen model - strong multilingual support. Runs locally, free."
                            elif "mistral" in model_lower or "mixtral" in model_lower:
                                desc = "Mistral AI model - efficient and fast. Runs locally, free."
                            elif "phi" in model_lower:
                                desc = "Microsoft Phi model - small but capable. Runs locally, free."
                            elif "gemma" in model_lower:
                                desc = "Google Gemma model - efficient open model. Runs locally, free."
                            else:
                                desc = "Chat/instruction model. Runs locally, free."
                        models.append(
                            ModelResponse(
                                model_id=model_id,
                                full_name=model_id,
                                input_cost_per_million=0,
                                output_cost_per_million=0,
                                supports_vision=is_vision,
                                description=desc,
                                is_local=True,
                            )
                        )
        except Exception as e:
            logger.warning(f"Failed to query LM Studio: {e}")

    # oMLX - local OpenAI-compatible MLX server
    elif provider_type == "omlx":
        # Downloaded models are listed from the STORE first, not only from a
        # running server (#4560). Asking `GET /v1/models` was the whole answer,
        # which meant a model the user had explicitly downloaded was invisible
        # in every picker until the sidecar happened to be up -- and the
        # sidecar starts on demand FOR A RUN, so there was no way to pick the
        # model that would have started it. Downloading a model is the user
        # saying they want it; the catalog says so too, server or no server.
        seen_model_ids: set[str] = set()
        try:
            from fichero_server.llm.mlx_model_store import get_mlx_model_store

            for entry in get_mlx_model_store().list_catalog_entries():
                if not entry.installed:
                    continue
                is_vision = "vision" in entry.capabilities
                seen_model_ids.add(entry.model_id)
                models.append(
                    ModelResponse(
                        model_id=entry.model_id,
                        full_name=entry.display_name,
                        input_cost_per_million=0,
                        output_cost_per_million=0,
                        supports_vision=is_vision,
                        description=(
                            "Downloaded MLX vision/OCR model. Runs locally, free."
                            if is_vision
                            else "Downloaded local MLX model. Runs locally, free."
                        ),
                        is_local=True,
                        is_recommended=True,
                        provider="omlx",
                    )
                )
        except Exception as e:
            logger.warning(f"Failed to read the local MLX model store: {e}")
        try:
            api_base = _configured_api_base("omlx", "http://localhost:8000/v1")
            headers = {}
            api_key = await asyncio.to_thread(get_api_key, "omlx")
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            # The installed models are already listed from the STORE (disk)
            # above; this live query only ADDS server-reported models. So it
            # must never make the picker wait: when the managed sidecar is down
            # (its normal state until a run starts it), a 5s total timeout let
            # the endpoint hang for seconds before falling back to the store —
            # Daniel's "loading models is slow". A short CONNECT timeout fails
            # fast on a refused/absent localhost server while still allowing a
            # running server time to answer.
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    _openai_models_url(api_base),
                    headers=headers,
                    timeout=httpx.Timeout(5.0, connect=0.5),
                )
                if response.status_code == 200:
                    data = response.json()
                    curated_models = {
                        m["model_id"]: m
                        for m in RECOMMENDED_MODELS.get(provider_type, [])
                    }
                    for m in data.get("data", []):
                        model_id = m["id"]
                        if model_id in seen_model_ids:
                            # Already listed from the store; the store knows
                            # its real display name and capabilities, and the
                            # server reports a bare snapshot path.
                            continue
                        curated = curated_models.get(model_id, {})
                        is_vision = bool(
                            curated.get("supports_vision")
                            or _local_model_is_vision(model_id)
                        )
                        desc = curated.get("description")
                        if not desc:
                            if is_vision:
                                desc = (
                                    "Local MLX vision/OCR model. Runs locally, free."
                                )
                            else:
                                desc = (
                                    "Local OpenAI-compatible MLX model. Runs locally, free."
                                )
                        models.append(
                            ModelResponse(
                                model_id=model_id,
                                full_name=model_id,
                                input_cost_per_million=0,
                                output_cost_per_million=0,
                                supports_vision=is_vision,
                                description=desc,
                                is_local=True,
                                is_recommended=bool(curated.get("is_recommended")),
                                provider="omlx",
                            )
                        )
        except Exception as e:
            logger.warning(f"Failed to query oMLX: {e}")

    # DeepL — a translation service, not an LLM catalog. It publishes no
    # /models endpoint and the vendored LiteLLM snapshot has never heard of
    # it, so the generic cloud path below returns an EMPTY list: Settings
    # could add the provider and then offer nothing to select, leaving the
    # key unsavable through the normal flow (Daniel, 2026-09-03: the DeepL
    # key belongs in the provider screen like every other key). One engine,
    # named once, priced per CHARACTER — so the per-token cost fields stay
    # None rather than carrying a number that would be a lie.
    elif provider_type == "deepl":
        models = [
            ModelResponse(
                model_id="deepl-default",
                full_name="DeepL Translate",
                description=(
                    "DeepL's translation engine (/v2/translate). Billed per "
                    "character, not per token. Translation only — it does not "
                    "answer prompts."
                ),
                mode="translation",
                supports_streaming=False,
                is_recommended=True,
                provider="deepl",
            )
        ]

    # Cloud providers — LIVE catalog when the provider publishes one
    # (2026-08-25), else LiteLLM's static registry; curated flags merge on
    # top either way. A live fetch that fails falls straight through to the
    # static path, so the list can never be worse than before.
    else:
        from fichero_server.llm import list_models_for_provider as llm_list_models

        raw_models: list[dict] = []
        if (fetch_live := _LIVE_CATALOG_FETCHERS.get(provider_type)) is not None:
            try:
                raw_models = await fetch_live()
            except Exception as exc:
                logger.warning(
                    "Live model catalog for %s failed (%s) — using the static registry",
                    provider_type, exc,
                )
        if raw_models:
            # PRICING-ONLY enrichment (the LiteLLM rule): live catalogs
            # mostly ship ids without costs; fill missing cost/capability
            # fields from the static registry WITHOUT letting it decide
            # which models exist. Absent pricing stays absent — an honest
            # blank beats a stale number.
            static_by_id: dict[str, dict] = {}
            try:
                for m in llm_list_models(provider_type):
                    static_by_id[m["model_id"]] = m
                    static_by_id[m["model_id"].split("/", 1)[-1]] = m
            except Exception:
                static_by_id = {}
            for live in raw_models:
                static = static_by_id.get(live["model_id"]) or static_by_id.get(
                    live["model_id"].split("/", 1)[-1]
                )
                if static:
                    for key, value in static.items():
                        if value is not None:
                            live.setdefault(key, value)
                    # The live row's supports_vision is a FAMILY FLOOR, not a
                    # statement — setdefault would let a guess outrank the
                    # registry. Where the registry has an opinion, it wins;
                    # the floor only survives for models it has never heard
                    # of, which is exactly what it is for.
                    if "supports_vision" in static:
                        live["supports_vision"] = bool(static["supports_vision"])
        else:
            raw_models = llm_list_models(provider_type)
        litellm_models = {m["model_id"]: m for m in raw_models}
        curated_models = {
            m["model_id"]: m for m in RECOMMENDED_MODELS.get(provider_type, [])
        }

        for model_id, model_data in litellm_models.items():
            curated = curated_models.get(model_id)
            if curated:
                model_data["is_recommended"] = True
                if curated.get("description") and not model_data.get("description"):
                    model_data["description"] = curated["description"]
                for key in ("supports_vision", "supports_pdf_input", "mode", "provider"):
                    if key in curated and curated[key] is not None:
                        model_data.setdefault(key, curated[key])

            if not model_data.get("description"):
                model_data["description"] = generate_model_description(model_data)

            models.append(ModelResponse(**model_data))

        litellm_ids = set(litellm_models.keys())
        for model_id, model_data in curated_models.items():
            if model_id not in litellm_ids:
                data = dict(model_data)
                data.setdefault("full_name", model_id)
                data.setdefault("provider", provider_type)
                models.append(ModelResponse(**data))

    # A model Fichero cannot actually call must not be OFFERED. Batch-only
    # SKUs answer a normal run with a 404 naming the provider's batches
    # endpoint; Fichero has no batch client, so listing one only buys the
    # user a failed run (Daniel, 2026-09-01). The preflight refuses one too
    # — this is the half that stops it being picked in the first place.
    models = [m for m in models if not is_batch_only_model(m.model_id)]

    # Apply filters
    if search:
        search_lower = search.lower()
        models = [
            m
            for m in models
            if search_lower in m.model_id.lower() or search_lower in m.full_name.lower()
        ]

    if vision_only:
        models = [m for m in models if m.supports_vision]

    # Apply sorting - recommended models always at top
    if sort_by == "cost":
        models.sort(
            key=lambda m: (
                0 if m.is_recommended else 1,
                (m.input_cost_per_million or 0) + (m.output_cost_per_million or 0),
            )
        )
    else:  # Default: name, but recommended first
        models.sort(
            key=lambda m: (
                0 if m.is_recommended else 1,
                m.model_id.lower(),
            )
        )

    return ModelListResponse(items=models, count=len(models))


# =============================================================================
# Unified local-runtime status (#4671 — one shape for four runtimes)
#
# MLX, spaCy, Kraken and local Whisper are all "download-then-use" local
# runtimes, but each grew its own status/install surface (mlx-runtime jobs,
# the spaCy model catalog, the new Kraken install endpoint, the whisper rows).
# Settings has to render them as PEER rows with the same affordances, so this
# gives it ONE list: per runtime an installed/available flag, a human size
# note, and — reusing the endpoints that already exist — where to POST to
# install and where to GET to poll. It reports STATE; it triggers nothing, so
# no ~1 GB download ever starts as a side effect of reading this.
# =============================================================================


class LocalRuntimeAction(BaseModel):
    """Where to call to install/provision a runtime (an existing endpoint)."""

    method: str
    path: str


class LocalRuntimeRow(BaseModel):
    """One local runtime as a uniform provider-peer row."""

    provider_type: str
    name: str
    #: The runtime can actually act right now (usable this instant).
    installed: bool
    #: The row can be acted on at all on this machine/engine (e.g. spaCy needs
    #: the [kg] extra; MLX needs Apple Silicon). False disables the install
    #: button rather than letting a click fail.
    available: bool
    size_note: str
    #: Recommended default model to provision first, when the runtime has a
    #: notion of one (whisper -> turbo). None for runtimes without models.
    recommended_model: Optional[str] = None
    reason: Optional[str] = None
    #: null when nothing to trigger (spaCy small models ship in the bundle).
    install_action: Optional[LocalRuntimeAction] = None
    #: Where to GET fine-grained status (job progress, per-model rows).
    status_path: str


class LocalRuntimeListResponse(BaseModel):
    items: list[LocalRuntimeRow]
    count: int


def _mlx_runtime_row() -> LocalRuntimeRow:
    from fichero_server.llm.mlx_runtime import get_mlx_runtime

    try:
        status = get_mlx_runtime().status()
        provisioned = bool(status.get("provisioned"))
        if not provisioned:
            reason = "Provision the MLX runtime to run local vision/OCR and text models."
        elif not status.get("audio_ready"):
            # Ready for vision and text, and NOT for audio (#5523): the row said a plain 'ready'
            # while its Whisper part had not installed. Say which part is missing.
            reason = (
                "Ready for vision and text models; its audio part (mlx-whisper) is not installed, "
                "so it cannot transcribe audio. Provision the MLX runtime again to add it."
            )
        else:
            reason = None
    except Exception as exc:  # noqa: BLE001 — one bad runtime must not blank the list
        logger.warning("local-runtimes: MLX status failed: %s", exc)
        provisioned = False
        reason = f"MLX runtime status unavailable: {exc}"
    from fichero_server.llm.mlx_runtime import bundled_versions

    bundled = bundled_versions() is not None  # the app: MLX ships inside it (#4973), nothing to provision
    return LocalRuntimeRow(
        provider_type="mlx",
        name="MLX (local vision & text)",
        installed=provisioned,
        available=True,
        size_note="bundled with the app; models download separately" if bundled else "~2 GB runtime + models",
        reason=reason,
        install_action=None if bundled else LocalRuntimeAction(
            method="POST", path="/api/local-inference/runtime/provision"
        ),
        status_path="/api/local-inference/runtime",
    )


def _spacy_runtime_row() -> LocalRuntimeRow:
    from fichero_server.llm.local_models import LocalModelManager

    try:
        rows = LocalModelManager().list_spacy_models()
        available = any(r.available for r in rows)
        installed = any(r.is_downloaded for r in rows)
        reason = None if available else next(
            (r.unavailable_reason for r in rows if r.unavailable_reason), None
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("local-runtimes: spaCy status failed: %s", exc)
        available = installed = False
        reason = f"spaCy status unavailable: {exc}"
    return LocalRuntimeRow(
        provider_type="spacy",
        name="spaCy (local NLP)",
        installed=installed,
        available=available,
        size_note="Ships in the app (~54 MB); more languages addable",
        reason=reason,
        # The two small models are bundled, so the PROVIDER needs no install;
        # adding a language/size is a per-model POST the catalog rows carry.
        install_action=None,
        status_path="/api/local-models?model_type=spacy",
    )


def _kraken_runtime_row() -> LocalRuntimeRow:
    # #4959, 2026-09-20: Kraken is bundled at build time now — no install
    # action, the same shape as the "two small [spaCy] models" row above.
    from fichero_server.llm.kraken_runtime import runtime_status

    try:
        status = runtime_status()
        installed = bool(status.get("installed"))
        reason = status.get("reason")
    except Exception as exc:  # noqa: BLE001
        logger.warning("local-runtimes: Kraken status failed: %s", exc)
        installed = False
        reason = f"Kraken status unavailable: {exc}"
    return LocalRuntimeRow(
        provider_type="kraken",
        name="Kraken (line segmentation)",
        installed=installed,
        available=True,
        size_note="bundled with the app",
        reason=reason,
        install_action=None,
        status_path="/api/local-models/kraken/status",
    )


def _whisper_runtime_row() -> LocalRuntimeRow:
    from fichero_server.llm.local_models import LocalModelManager
    from fichero_server.llm.whisper_runtime import audio_runtime_status

    try:
        runtime = audio_runtime_status()
        ready = bool(runtime.get("ready"))
        rows = LocalModelManager().list_whisper_models()
        has_model = any(r.is_downloaded for r in rows)
        # "Installed" for whisper means it can transcribe now: a transcriber
        # runtime AND at least one downloaded model.
        installed = ready and has_model
        reason = None if ready else str(runtime.get("reason") or "")
    except Exception as exc:  # noqa: BLE001
        logger.warning("local-runtimes: whisper status failed: %s", exc)
        ready = installed = False
        reason = f"Whisper status unavailable: {exc}"
    return LocalRuntimeRow(
        provider_type="whisper",
        name="Whisper (local transcription)",
        installed=installed,
        # The transcriber lives in the MLX runtime, so a machine without it
        # provisioned cannot download weights yet — that gate is honest here.
        available=ready,
        size_note="Models ~75 MB–1.5 GB each",
        recommended_model="turbo",
        reason=reason,
        install_action=LocalRuntimeAction(
            method="POST", path="/api/local-models/download/whisper/turbo"
        ),
        status_path="/api/local-models?model_type=whisper",
    )


@router.get("/local-runtimes", response_model=LocalRuntimeListResponse)
async def list_local_runtimes() -> LocalRuntimeListResponse:
    """One uniform list of the four local runtimes for Settings to render.

    Reports state only; it starts no installs. Each row points at the existing
    install/poll endpoints so the UI drives them the same way for every row.
    """
    rows = [
        _mlx_runtime_row(),
        _spacy_runtime_row(),
        _kraken_runtime_row(),
        _whisper_runtime_row(),
    ]
    return LocalRuntimeListResponse(items=rows, count=len(rows))
