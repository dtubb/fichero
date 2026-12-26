"""A model on a provider (OpenRouter) added by its address, `openrouter:vendor/model` (`models.manage.add-by-id-or-url`, #8572).

The address is read by the one parser (`discovery.parse_model_address`, #8614), which answers ("provider", "openrouter:vendor/model");
this turns that into the cloud card the candidate list and "Test on these pages" take. Only a provider that lists models by their
address is accepted; another is refused in words."""
from __future__ import annotations

from fichero_server.recipes.assemble import Card

#: Providers whose models are named `provider:vendor/model` and read pictures through the one cloud reader.
ADDRESSABLE = ("openrouter",)


def provider_card(ident: str) -> Card:
    """The cloud reader card for `openrouter:vendor/model`; ValueError, in words, for a provider or a model id that is not one."""
    from fichero_server.recipes.discovery import READER_JOBS

    provider, _, model = ident.partition(":")
    if provider not in ADDRESSABLE:
        raise ValueError(f"{ident}: add a model by its address for {', '.join(ADDRESSABLE)}; for another provider, add it on its page "
                         "under Keys, Defaults & Downloads")
    if "/" not in model or model.startswith("/") or model.endswith("/") or ".." in model:
        raise ValueError(f"{ident} does not name an {provider} model (vendor/model)")
    return Card(id=f"{provider}:{model}@added", pin={"cloud": provider, "model": model}, jobs=READER_JOBS, scripts=None, languages=None,
                material=frozenset(), runs_on=f"cloud:{provider}", note=f"{provider}: {model}", short_name=model, source="remote",
                offered_only=True, from_catalogue=False, offered_because=f"added by you by its {provider} address")
