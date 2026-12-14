"""What each provider and runtime is, who makes it, and its own page (`models.providers.about-and-link`, #6588).

The Models & Providers window's card for a provider or a runtime says these three things (owner 2026-12-13: "explain MLX,
Apple, spaCy, Kraken, Whisper ... with text about them from their sites, with links"). The words paraphrase how each
project describes itself on its own site, read 2026-12-13; they are never copied, and they say nothing a person must
take on trust: cost, place and capability are the catalogue's own fields.
"""
from __future__ import annotations

from typing import NamedTuple


class About(NamedTuple):
    about: str
    made_by: str
    homepage_url: str


ABOUT: dict[str, About] = {
    "apple": About(
        "Apple's Foundation Models framework opens the large language models behind Apple Intelligence to apps, for tasks "
        "an app chooses. Fichero uses the model on this Mac, so pages never leave it.", "Apple",
        "https://developer.apple.com/documentation/foundationmodels"),
    "ollama": About(
        "Runs open models such as Llama, Qwen and Gemma on this Mac through a small local server.", "Ollama",
        "https://ollama.com"),
    "lmstudio": About(
        "A desktop app that downloads open models and serves them on this Mac.", "Element Labs", "https://lmstudio.ai"),
    "omlx": About(
        "Apple's open-source framework for machine learning on Apple silicon. Fichero runs vision and text models through "
        "it on this Mac's GPU.", "Apple (ml-explore)", "https://github.com/ml-explore/mlx"),
    "huggingface": About(
        "The largest open hub of models and datasets. Its hosted inference runs models in the cloud, and its Jobs run "
        "training and long reads.", "Hugging Face", "https://huggingface.co"),
    "openrouter": About(
        "One account and one key for models from many companies, such as Anthropic, OpenAI, Google and Meta, billed by use.",
        "OpenRouter", "https://openrouter.ai"),
    "openai": About("The company behind the GPT models; its API serves them in the cloud.", "OpenAI",
                    "https://openai.com/api"),
    "anthropic": About("The company behind the Claude models; its API serves them in the cloud.", "Anthropic",
                       "https://www.anthropic.com/api"),
    "google": About("Google's Gemini models, through the Gemini API.", "Google", "https://ai.google.dev"),
    "groq": About("Runs open models on its own chips, built for fast answers.", "Groq", "https://groq.com"),
    "together": About("A cloud for running and fine-tuning open models.", "Together AI", "https://www.together.ai"),
    "deepseek": About("The lab behind the DeepSeek models; its API serves them in the cloud.", "DeepSeek",
                      "https://www.deepseek.com"),
    "mistral": About("The French company behind the Mistral models, an OCR model among them.", "Mistral AI",
                     "https://mistral.ai"),
    "cohere": About("Models for search and retrieval, with embedding and reranking models.", "Cohere", "https://cohere.com"),
    "dashscope": About("Alibaba Cloud's model service, home of the Qwen models.", "Alibaba Cloud",
                       "https://www.alibabacloud.com"),
    "xai": About("The company behind the Grok models.", "xAI", "https://x.ai/api"),
    "perplexity": About("Models that answer with a web search built in.", "Perplexity", "https://www.perplexity.ai"),
    "fireworks": About("A cloud for running open models quickly.", "Fireworks AI", "https://fireworks.ai"),
    "spacy": About(
        "An open-source library for language processing. Its models find the names, places and dates in a text, on this "
        "Mac.", "Explosion", "https://spacy.io"),
    "kraken": About(
        "An open-source engine for reading historical handwriting and print: it finds the lines on a page and reads them. "
        "Made for scholars of historical documents; its models are shared on Zenodo.", "Benjamin Kiessling and contributors",
        "https://kraken.re"),
    "yolo": About("Detection models that find the regions of a page, such as text blocks, pictures and tables, on this Mac.",
                  "Ultralytics", "https://docs.ultralytics.com"),
    "whisper": About("OpenAI's open speech-recognition model, run on this Mac to transcribe recordings.", "OpenAI",
                     "https://github.com/openai/whisper"),
    "deepl": About("Machine translation from the German company DeepL.", "DeepL", "https://www.deepl.com/pro-api"),
    "azure": About("OpenAI's models in Microsoft's Azure cloud, for an organisation's own account.", "Microsoft",
                   "https://azure.microsoft.com/products/ai-services/openai-service"),
    "bedrock": About("Amazon's service for models from Anthropic, Meta, Mistral and others, in an AWS account.",
                     "Amazon Web Services", "https://aws.amazon.com/bedrock"),
}


def about(provider_type: str) -> About | None:
    """The about, maker and homepage of a provider type; None for one the window does not show (the debug mock)."""
    return ABOUT.get(provider_type)
