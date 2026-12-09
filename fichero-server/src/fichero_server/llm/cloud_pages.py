"""What a cloud step's pages share (#7336): the instructions that open every page's prompt."""
from __future__ import annotations

import contextvars

#: The start of the prompt every page of this step sends unchanged (instructions, glossary, examples). `vision` marks it
#: cacheable for the providers that take a marker; the page's own context follows it and is never marked.
shared_prefix: contextvars.ContextVar[str | None] = contextvars.ContextVar("fichero_cloud_shared_prefix", default=None)

#: Providers that cache only what a `cache_control` marker names (OpenRouter passes it through to Anthropic).
MARKED_CACHE_PROVIDERS = frozenset({"anthropic", "openrouter"})


def text_blocks(prompt: str, provider: str) -> list[dict]:
    """The prompt as message text blocks: the shared prefix marked cacheable, then the rest of the prompt."""
    prefix = shared_prefix.get()
    if not prefix or provider.lower() not in MARKED_CACHE_PROVIDERS or not prompt.startswith(prefix):
        return [{"type": "text", "text": prompt}]
    blocks = [{"type": "text", "text": prefix, "cache_control": {"type": "ephemeral"}}]
    if rest := prompt[len(prefix):]:
        blocks.append({"type": "text", "text": rest})
    return blocks
