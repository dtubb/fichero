"""
Fichero Provider Catalog

Hardcoded provider definitions for supported LLM services.
Uses LiteLLM for model info, costs, and unified calling.

The catalog is version-controlled and defines:
- Provider types and their capabilities
- API key environment variables
- Local vs cloud providers

User configurations (enabled providers, custom endpoints)
are stored in DuckDB via the Provider model.

Usage:
    from fichero_server.llm.providers import PROVIDERS, ProviderType, get_provider_info

    # Get all providers
    for ptype, info in PROVIDERS.items():
        print(f"{info.name}: {info.description}")

    # Check if provider needs API key
    info = get_provider_info(ProviderType.openai)
    if info.api_key_env:
        print(f"Set {info.api_key_env} for {info.name}")
"""

from enum import Enum
from dataclasses import dataclass


class ProviderType(str, Enum):
    """Supported LLM provider types."""

    # On-device (Apple)
    apple = "apple"
    # Built-in deterministic debug provider (no LLM, no cost) — #1566
    mock = "mock"
    # Local NLP runtimes — models, but not language models (#4671)
    spacy = "spacy"
    # Line segmenter for historical hands (finds lines, reads nothing). A
    # user-chosen ~1 GB install, not an LLM — answers no prompts.
    kraken = "kraken"
    # On-device audio transcription (mlx-whisper), served from the MLX runtime.
    # Its own provider row so Settings shows a "Local Whisper", not audio buried
    # under oMLX.
    whisper = "whisper"
    # On-device page layout (YOLO, ultralytics): finds a page's regions, reads nothing (#5654).
    yolo = "yolo"
    # Local servers
    ollama = "ollama"
    lmstudio = "lmstudio"
    omlx = "omlx"
    # Open source / aggregators
    huggingface = "huggingface"
    openrouter = "openrouter"  # Multi-provider aggregator
    # Cloud providers
    openai = "openai"
    anthropic = "anthropic"
    google = "google"
    groq = "groq"
    together = "together"
    deepseek = "deepseek"
    mistral = "mistral"
    cohere = "cohere"
    # Additional LiteLLM providers
    dashscope = "dashscope"  # Alibaba Qwen (great for OCR)
    xai = "xai"  # Grok
    perplexity = "perplexity"  # Search-augmented
    fireworks = "fireworks"  # Fast inference
    deepl = "deepl"  # DeepL translation API
    azure = "azure"  # Azure OpenAI
    bedrock = "bedrock"  # AWS Bedrock


@dataclass(frozen=True)
class ProviderInfo:
    """Static provider metadata."""

    type: ProviderType
    name: str
    description: str
    api_key_env: str | None  # Environment variable name for API key
    api_key_url: str | None  # Where to get API key
    is_local: bool = False  # True if runs locally (no API key needed)
    is_builtin: bool = False  # True if built into macOS (no config needed at all)
    # Does this provider answer PROMPTS at all? (#4671)
    #
    # Every other capability here refines what an LLM can do; this one says
    # whether the row is an LLM. spaCy is a part-of-speech tagger and Kraken
    # is a line segmenter — real providers with real models that belong in
    # Settings, and that must never appear in a model picker for a chat or
    # transcription step, because there is nothing there to pick.
    #
    # Defaulted True so every existing row keeps its meaning untouched: the
    # field adds a way to say NO, it does not ask 20 providers to re-declare
    # yes.
    supports_chat: bool = True
    supports_vision: bool = False
    supports_embeddings: bool = False
    supports_streaming: bool = True
    default_model: str | None = None
    # UI metadata (for SwiftUI - no hardcoded values in frontend)
    icon: str = "cpu"  # SF Symbol name (fallback)
    logo_asset: str | None = None  # Bundled image asset name (e.g., "Providers/OpenAI")
    color: str = "blue"  # Color name for SwiftUI
    sort_order: int = 100  # Display order (lower = first)
    # A server the person runs and points Fichero at: the add sheet asks for its address, and this is the one to offer.
    takes_api_base: bool = False
    default_api_base: str | None = None
    # One line saying what the provider is for, for the sidebar and the add sheet; empty falls back to `description`.
    what_it_does: str = ""


# =============================================================================
# Provider Catalog
# =============================================================================

PROVIDERS: dict[ProviderType, ProviderInfo] = {
    # ==========================================================================
    # On-Device (Apple) - sort_order 0
    # ==========================================================================
    ProviderType.apple: ProviderInfo(
        type=ProviderType.apple,
        name="Apple Intelligence",
        description="On-device LLM (Foundation Models, macOS 26+)",
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        is_builtin=True,  # macOS frameworks, no config needed
        supports_vision=True,
        supports_embeddings=True,
        supports_streaming=True,
        default_model="apple-vision",
        icon="apple.logo",
        color="gray",
        sort_order=0,
    ),
    # ==========================================================================
    # Built-in Debug Provider (#1566) - deterministic, zero-cost.
    #
    # Selected only by explicit LLMConfig(provider="mock"). Registered
    # is_local + is_builtin so it inherits every free / no-PAID gate via
    # llm.places.place_of (in-process: this Mac). No alias / preset / fallback ever
    # yields "mock", so it can never activate by accident — it exists so a
    # whole folder/PDF catalogue run can be debugged end-to-end (output,
    # persistence, per-page artifacts, UI) with ZERO paid LLM calls.
    # ==========================================================================
    ProviderType.mock: ProviderInfo(
        type=ProviderType.mock,
        name="Mock (Debug)",
        description="Built-in deterministic responder — zero-cost catalogue debug runs",
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        is_builtin=True,  # inherits the free / no-PAID gates
        supports_vision=False,
        supports_embeddings=False,
        supports_streaming=False,
        default_model="mock",
        icon="wrench.and.screwdriver",
        color="gray",
        sort_order=999,
    ),
    # ==========================================================================
    # Local Servers - sort_order 1-2
    # ==========================================================================
    ProviderType.ollama: ProviderInfo(
        type=ProviderType.ollama,
        name="Ollama",
        description="Run models locally: Llama, Qwen, Mistral",
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        supports_vision=True,
        supports_embeddings=True,
        default_model="llama3.2",
        icon="server.rack",
        logo_asset="Providers/Ollama",
        color="purple",
        sort_order=1,
        takes_api_base=True,
        default_api_base="http://localhost:11434/v1",
    ),
    ProviderType.lmstudio: ProviderInfo(
        type=ProviderType.lmstudio,
        name="LM Studio",
        description="Local GUI for running models",
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        supports_vision=True,
        supports_embeddings=True,
        default_model="local-model",
        icon="desktopcomputer",
        logo_asset="Providers/LMStudio",
        color="indigo",
        sort_order=2,
        takes_api_base=True,
        default_api_base="http://localhost:1234/v1",
    ),
    ProviderType.omlx: ProviderInfo(
        type=ProviderType.omlx,
        name="MLX (Local)",
        description="Local OpenAI-compatible MLX server for Qwen3-VL and Chandra-OCR",
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        supports_vision=True,
        supports_embeddings=False,
        default_model="local-model",
        icon="cpu",
        color="teal",
        sort_order=3,
        takes_api_base=True,
        default_api_base="http://localhost:8000/v1",
    ),
    # ==========================================================================
    # Open Source - sort_order 4
    # ==========================================================================
    ProviderType.huggingface: ProviderInfo(
        type=ProviderType.huggingface,
        name="Hugging Face",
        description="Inference API with thinking models (NuMarkdown, DeepSeek, Qwen)",
        api_key_env="HUGGINGFACE_API_KEY",
        api_key_url="https://huggingface.co/settings/tokens",
        supports_vision=True,
        supports_embeddings=True,
        default_model="Qwen/Qwen3-VL-8B-Instruct",
        icon="face.smiling",
        logo_asset="Providers/HuggingFace",
        color="yellow",
        sort_order=4,
    ),
    ProviderType.openrouter: ProviderInfo(
        type=ProviderType.openrouter,
        name="OpenRouter",
        description="Access 100+ models: Claude, GPT-4, Llama, Gemini",
        api_key_env="OPENROUTER_API_KEY",
        api_key_url="https://openrouter.ai/keys",
        supports_vision=True,
        supports_embeddings=True,
        default_model="openai/gpt-4o-mini",
        icon="point.3.connected.trianglepath.dotted",  # Network/routing icon
        logo_asset="Providers/OpenRouter",
        color="teal",
        sort_order=5,
    ),
    # ==========================================================================
    # Cloud Providers - sort_order 6+
    # ==========================================================================
    ProviderType.openai: ProviderInfo(
        type=ProviderType.openai,
        name="OpenAI",
        description="GPT-5, GPT-4.1, GPT-4o, DALL-E, Whisper",
        api_key_env="OPENAI_API_KEY",
        api_key_url="https://platform.openai.com/api-keys",
        supports_vision=True,
        supports_embeddings=True,
        default_model="gpt-5",
        icon="sparkles",
        logo_asset="Providers/OpenAI",
        color="green",
        sort_order=6,
    ),
    ProviderType.anthropic: ProviderInfo(
        type=ProviderType.anthropic,
        name="Anthropic",
        description="Claude Fable, Opus, Sonnet and Haiku",
        api_key_env="ANTHROPIC_API_KEY",
        api_key_url="https://console.anthropic.com/settings/keys",
        supports_vision=True,
        supports_embeddings=False,
        default_model="claude-sonnet-5-5",
        icon="brain",
        logo_asset="Providers/Anthropic",
        color="orange",
        sort_order=7,
    ),
    ProviderType.google: ProviderInfo(
        type=ProviderType.google,
        name="Google AI",
        description="Gemini 3, Gemini 2.0, Gemini 1.5 Pro/Flash",
        api_key_env="GOOGLE_API_KEY",
        api_key_url="https://makersuite.google.com/app/apikey",
        supports_vision=True,
        supports_embeddings=True,
        default_model="gemini-3-pro-preview",
        icon="globe",
        logo_asset="Providers/GoogleAI",
        color="blue",
        sort_order=8,
    ),
    ProviderType.groq: ProviderInfo(
        type=ProviderType.groq,
        name="Groq",
        description="Ultra-fast inference: Llama 3, Mixtral",
        api_key_env="GROQ_API_KEY",
        api_key_url="https://console.groq.com/keys",
        supports_vision=True,
        supports_embeddings=False,
        default_model="llama-3.3-70b-versatile",
        icon="bolt.fill",
        logo_asset="Providers/Groq",
        color="orange",
        sort_order=9,
    ),
    ProviderType.together: ProviderInfo(
        type=ProviderType.together,
        name="Together AI",
        description="Open source models: Llama, Qwen, Mixtral",
        api_key_env="TOGETHER_API_KEY",
        api_key_url="https://api.together.xyz/settings/api-keys",
        supports_vision=True,
        supports_embeddings=True,
        default_model="meta-llama/Llama-3.3-70B-Instruct-Turbo",
        icon="square.stack.3d.up",
        logo_asset="Providers/TogetherAI",
        color="teal",
        sort_order=10,
    ),
    ProviderType.deepseek: ProviderInfo(
        type=ProviderType.deepseek,
        name="DeepSeek",
        description="DeepSeek V3, DeepSeek Coder",
        api_key_env="DEEPSEEK_API_KEY",
        api_key_url="https://platform.deepseek.com/api_keys",
        supports_vision=False,
        supports_embeddings=False,
        default_model="deepseek-chat",
        icon="water.waves",
        logo_asset="Providers/DeepSeek",
        color="cyan",
        sort_order=11,
    ),
    ProviderType.mistral: ProviderInfo(
        type=ProviderType.mistral,
        name="Mistral AI",
        description="Mistral Large, Codestral, Pixtral",
        api_key_env="MISTRAL_API_KEY",
        api_key_url="https://console.mistral.ai/api-keys",
        supports_vision=True,
        supports_embeddings=True,
        default_model="mistral-large-latest",
        icon="wind",
        logo_asset="Providers/MistralAI",
        color="blue",
        sort_order=12,
    ),
    ProviderType.cohere: ProviderInfo(
        type=ProviderType.cohere,
        name="Cohere",
        description="Command R+, Embed, Rerank",
        api_key_env="COHERE_API_KEY",
        api_key_url="https://dashboard.cohere.com/api-keys",
        supports_vision=False,
        supports_embeddings=True,
        default_model="command-r-plus",
        icon="text.alignleft",
        logo_asset="Providers/Cohere",
        color="pink",
        sort_order=13,
    ),
    # ==========================================================================
    # Additional LiteLLM Providers - sort_order 14+
    # ==========================================================================
    ProviderType.dashscope: ProviderInfo(
        type=ProviderType.dashscope,
        name="DashScope (Alibaba)",
        description="Qwen VL, Qwen Max - excellent for OCR",
        api_key_env="DASHSCOPE_API_KEY",
        api_key_url="https://www.alibabacloud.com/en/solutions/generative-ai/dashscope",
        supports_vision=True,
        supports_embeddings=True,
        default_model="qwen-vl-max",
        icon="eye.circle.fill",
        logo_asset="Providers/DashScope",
        color="orange",
        sort_order=14,
    ),
    ProviderType.xai: ProviderInfo(
        type=ProviderType.xai,
        name="xAI",
        description="Grok models from xAI",
        api_key_env="XAI_API_KEY",
        api_key_url="https://console.x.ai/",
        supports_vision=True,
        supports_embeddings=False,
        default_model="grok-2-latest",
        icon="x.circle.fill",  # X logo style
        logo_asset="Providers/xAI",
        color="gray",
        sort_order=15,
    ),
    ProviderType.perplexity: ProviderInfo(
        type=ProviderType.perplexity,
        name="Perplexity",
        description="Search-augmented AI models",
        api_key_env="PERPLEXITY_API_KEY",
        api_key_url="https://www.perplexity.ai/settings/api",
        supports_vision=False,
        supports_embeddings=False,
        default_model="llama-3.1-sonar-large-128k-online",
        icon="magnifyingglass.circle.fill",
        logo_asset="Providers/Perplexity",
        color="teal",
        sort_order=16,
    ),
    ProviderType.fireworks: ProviderInfo(
        type=ProviderType.fireworks,
        name="Fireworks AI",
        description="Fast inference for open models",
        api_key_env="FIREWORKS_API_KEY",
        api_key_url="https://fireworks.ai/api-keys",
        supports_vision=True,
        supports_embeddings=True,
        default_model="accounts/fireworks/models/llama-v3p1-70b-instruct",
        icon="flame.fill",
        logo_asset="Providers/Fireworks",
        color="red",
        sort_order=17,
    ),
    # ==========================================================================
    # Local NLP runtimes — sort_order 5, beside the other local engines
    # ==========================================================================
    ProviderType.spacy: ProviderInfo(
        type=ProviderType.spacy,
        name="spaCy (local NLP)",
        description=(
            "On-device grammar and named entities. Judges extracted "
            "statements — a predicate that is not a verb, a first-person verb "
            "under someone else's name — and answers no prompts."
        ),
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        # BUILTIN as of Daniel's 2026-09-04 ruling: spaCy and both small
        # models ship inside the app (~54 MB), so the grammar gate works on
        # first launch, offline, with nothing to configure. That is what this
        # flag means to Settings — no setup — and it is now true of the
        # shipped build.
        #
        # A dev checkout without the `[kg]` extra still has no runtime, and
        # this static row cannot know that. It does not have to: the MODEL
        # rows carry the truth about what is actually present
        # (`local_models.list_spacy_models` asks the runtime and reports
        # `available` / `unavailable_reason`). The provider says "no
        # configuration needed"; the models say "here is what is installed".
        is_builtin=True,
        supports_chat=False,
        supports_vision=False,
        supports_embeddings=False,
        supports_streaming=False,
        default_model="es_core_news_sm",
        icon="text.magnifyingglass",
        color="teal",
        sort_order=5,
    ),
    ProviderType.kraken: ProviderInfo(
        type=ProviderType.kraken,
        name="Kraken (line segmentation)",
        description=(
            "On-device line segmentation for historical hands. Finds where the "
            "written lines are — a polygon and a baseline per line — and reads "
            "nothing. Answers no prompts. A ~1 GB download, never installed "
            "automatically."
        ),
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        # NOT builtin: unlike spaCy's ~54 MB, Kraken drags torch (~1 GB) and is
        # a deliberate, user-chosen install. The provider row exists so Settings
        # can offer it; whether it is present is the catalog entry's job.
        is_builtin=False,
        supports_chat=False,
        supports_vision=False,
        supports_embeddings=False,
        supports_streaming=False,
        default_model="kraken-blla",
        icon="text.viewfinder",
        color="indigo",
        sort_order=6,
    ),
    ProviderType.yolo: ProviderInfo(
        type=ProviderType.yolo,
        name="YOLO (page layout)",
        description=(
            "On-device page layout: finds a page's regions (text, titles, tables, pictures) and reads "
            "nothing. Answers no prompts. A small download (about 6 MB)."
        ),
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        is_builtin=False,
        supports_chat=False,
        supports_vision=False,
        supports_embeddings=False,
        supports_streaming=False,
        default_model="yolo-doclaynet-11n",
        icon="rectangle.3.group",
        color="indigo",
        sort_order=6,
    ),
    ProviderType.whisper: ProviderInfo(
        type=ProviderType.whisper,
        name="Whisper (local transcription)",
        description=(
            "On-device audio transcription (mlx-whisper), served from the MLX "
            "runtime. Curated model sizes from tiny to large-v3; turbo is the "
            "recommended default. Answers no chat prompts."
        ),
        api_key_env=None,
        api_key_url=None,
        is_local=True,
        # Needs the MLX runtime provisioned (the transcriber) plus a downloaded
        # model, so it is available but not builtin.
        is_builtin=False,
        supports_chat=False,
        supports_vision=False,
        supports_embeddings=False,
        supports_streaming=False,
        default_model="turbo",
        icon="waveform",
        color="purple",
        sort_order=6,
    ),
    ProviderType.deepl: ProviderInfo(
        type=ProviderType.deepl,
        name="DeepL",
        description="High-quality translation API",
        api_key_env="DEEPL_API_KEY",
        api_key_url="https://www.deepl.com/pro-api",
        supports_vision=False,
        supports_embeddings=False,
        default_model="deepl-default",
        icon="character.bubble",
        color="blue",
        sort_order=18,
    ),
    ProviderType.azure: ProviderInfo(
        type=ProviderType.azure,
        name="Azure OpenAI",
        description="OpenAI models on Azure (enterprise)",
        api_key_env="AZURE_API_KEY",
        api_key_url="https://portal.azure.com/",
        supports_vision=True,
        supports_embeddings=True,
        default_model="gpt-4o",
        icon="cloud.fill",
        logo_asset="Providers/Azure",
        color="blue",
        sort_order=18,
    ),
    ProviderType.bedrock: ProviderInfo(
        type=ProviderType.bedrock,
        name="AWS Bedrock",
        description="Claude, Llama, Titan on AWS",
        api_key_env="AWS_ACCESS_KEY_ID",  # Uses AWS credentials
        api_key_url="https://console.aws.amazon.com/bedrock/",
        supports_vision=True,
        supports_embeddings=True,
        default_model="anthropic.claude-3-sonnet-20240229-v1:0",
        icon="square.stack.3d.up.fill",
        logo_asset="Providers/Bedrock",
        color="orange",
        sort_order=19,
    ),
}


# =============================================================================
# Helper Functions
# =============================================================================


def get_provider_info(provider_type: ProviderType | str) -> ProviderInfo | None:
    """Get provider info by type.

    Args:
        provider_type: ProviderType enum or string name

    Returns:
        ProviderInfo or None if not found
    """
    if isinstance(provider_type, str):
        try:
            provider_type = ProviderType(provider_type)
        except ValueError:
            return None
    return PROVIDERS.get(provider_type)


def list_providers() -> list[ProviderInfo]:
    """Get all providers as a list."""
    return list(PROVIDERS.values())


def get_cloud_providers() -> list[ProviderInfo]:
    """Get providers that require API keys (cloud services)."""
    return [p for p in PROVIDERS.values() if not p.is_local]


def get_local_providers() -> list[ProviderInfo]:
    """Get providers that run locally."""
    return [p for p in PROVIDERS.values() if p.is_local]


def get_vision_providers() -> list[ProviderInfo]:
    """Get providers that support vision/image input."""
    return [p for p in PROVIDERS.values() if p.supports_vision]


def get_embedding_providers() -> list[ProviderInfo]:
    """Get providers that support embeddings."""
    return [p for p in PROVIDERS.values() if p.supports_embeddings]


__all__ = [
    "ProviderType",
    "ProviderInfo",
    "PROVIDERS",
    "get_provider_info",
    "list_providers",
    "get_cloud_providers",
    "get_local_providers",
    "get_vision_providers",
    "get_embedding_providers",
]
