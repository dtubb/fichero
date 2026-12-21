"""What a cloud step's pages share (#7336): the instructions that open every page's prompt."""
from __future__ import annotations

import contextlib
import contextvars
import json
import threading

#: The start of the prompt every page of this step sends unchanged (instructions, glossary, examples). `vision` marks it
#: cacheable for the providers that take a marker; the page's own context follows it and is never marked.
shared_prefix: contextvars.ContextVar[str | None] = contextvars.ContextVar("fichero_cloud_shared_prefix", default=None)

#: Providers that cache only what a `cache_control` marker names (OpenRouter passes it through to Anthropic).
MARKED_CACHE_PROVIDERS = frozenset({"anthropic", "openrouter"})


def cacheable_system(system: str, provider: str) -> str | list[dict]:
    """A system prompt as one block marked cacheable on the providers that cache by marker, else as it is."""
    if provider.lower() not in MARKED_CACHE_PROVIDERS:
        return system
    return [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}]


def text_blocks(prompt: str, provider: str, *, prefix: str | None = None) -> list[dict]:
    """The prompt as message text blocks: the shared prefix marked cacheable, then the rest of the prompt. `prefix`
    is the one a batch request captured; unset, the running step's."""
    prefix = shared_prefix.get() if prefix is None else prefix
    if not prefix or provider.lower() not in MARKED_CACHE_PROVIDERS or not prompt.startswith(prefix):
        return [{"type": "text", "text": prompt}]
    blocks = [{"type": "text", "text": prefix, "cache_control": {"type": "ephemeral"}}]
    if rest := prompt[len(prefix):]:
        blocks.append({"type": "text", "text": rest})
    return blocks


# --- One request per page for every reading of a step (`recipes-run.speed.one-call-many-outputs`) ---

#: The readings the running step asks for, each {key, prompt}; None for a step that asks for one.
together: contextvars.ContextVar[list[dict] | None] = contextvars.ContextVar("fichero_cloud_together", default=None)


@contextlib.contextmanager
def reading_together(group: list[dict] | None):
    token = together.set(group or None)
    try:
        yield
    finally:
        together.reset(token)


#: The readings of every page this recipe run has asked for, kept until the run ends (`reset_memo`, called by the recipe
#: runner): a card per target reads the same pages one after another, so no page may be dropped between cards (#8220).
_MEMO: dict[str, dict[str, str]] = {}
_MEMO_LOCK = threading.Lock()


def reset_memo() -> None:
    with _MEMO_LOCK:
        _MEMO.clear()


def _instruction(group: list[dict]) -> str:
    keys = ", ".join(g["key"] for g in group)
    lines = "\n".join(f"- {g['key']}: {g['prompt']}" for g in group)
    return (f"Read this page once and give every reading below. Answer with one JSON object and nothing else. Its keys "
            f"are exactly: {keys}. Each value is the text for that key, following that key's instruction.\n{lines}")


def _parse(raw: str, group: list[dict]) -> dict[str, str]:
    try:
        answer = json.loads(raw)
    except ValueError as exc:
        raise ValueError(f"The model's answer for the page was not JSON, so no reading of it was saved: {raw[:80]!r}") from exc
    if not isinstance(answer, dict):
        raise ValueError("The model's answer for the page was not a JSON object, so no reading of it was saved")
    missing = [g["key"] for g in group if not isinstance(answer.get(g["key"]), str)]
    if missing:
        raise ValueError(f"The model's answer for the page has no text for {', '.join(missing)}, so none of its readings were saved")
    return {g["key"]: answer[g["key"]] for g in group}


async def read_together(ask, prompt: str, key_of):
    """This run's reading of the page out of one request for all of the step's readings.

    `ask(prompt)` makes a plain request; `key_of(text)` is the page's short cache key (a digest of the images, never the images). Returns None when this prompt is none of the group's (a plain call follows).
    The first run to reach a page asks for every reading and keeps them; the other runs of the step take theirs from it.
    ponytail: two runs at the same page at the same instant both ask; levels run one after another, so it does not arise.
    """
    group = together.get()
    mine = next((g for g in group or () if g["prompt"] in prompt), None)
    if mine is None:
        return None
    rest = prompt.replace(mine["prompt"], "")
    key = key_of(rest)
    with _MEMO_LOCK:
        answers = _MEMO.get(key)
    if answers is None:
        block = _instruction(group)
        prefix = shared_prefix.get()
        t1, t2 = together.set(None), shared_prefix.set(prefix.replace(mine["prompt"], block) if prefix else None)
        try:
            raw = await ask(prompt.replace(mine["prompt"], block))
        finally:
            together.reset(t1)
            shared_prefix.reset(t2)
        answers = _parse(str(raw), group)
        with _MEMO_LOCK:
            _MEMO[key] = answers
    return answers[mine["key"]]
