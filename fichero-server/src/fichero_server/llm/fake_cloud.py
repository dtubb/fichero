"""A zero-network, $0 stand-in for every cloud call kind: chat, structured, vision and audio.

Inside `fake_cloud(book, faults)` each entry point of `fichero_server.llm` answers from `book` by the key
`(kind, model, sha256(prompt + images))` and never builds a client, so no socket is opened. A key the book lacks
raises `FakeCloudMiss` (a structured call falls back to the deterministic `llm.mock` instance instead). A fault
per kind makes the call fail the way a provider does: `empty`, `content_filter`, `timeout` or `429`."""
from __future__ import annotations

import asyncio
import contextlib
import contextvars
import hashlib
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

KINDS = ("chat", "structured", "vision", "audio")
FAULTS = ("empty", "content_filter", "timeout", "429")


class FakeCloudMiss(RuntimeError):
    """A call under the fake cloud has no recorded answer and no fault."""


@dataclass
class FakeCloud:
    book: dict[str, Any] = field(default_factory=dict)
    faults: dict[str, str] = field(default_factory=dict)  # kind -> fault
    calls: list[tuple[str, str]] = field(default_factory=list)  # (kind, key), in order


_ACTIVE: contextvars.ContextVar[FakeCloud | None] = contextvars.ContextVar("fake_cloud", default=None)


def key_of(kind: str, model: str, prompt: str, images: tuple[str, ...] | list[str] = ()) -> str:
    digest = hashlib.sha256("\0".join([prompt, *images]).encode("utf-8")).hexdigest()
    return f"{kind}|{model}|{digest}"


@contextlib.contextmanager
def fake_cloud(book: dict[str, Any] | None = None, faults: dict[str, str] | None = None) -> Iterator[FakeCloud]:
    for kind, fault in (faults or {}).items():
        if kind not in KINDS or fault not in FAULTS:
            raise ValueError(f"unknown fake cloud fault {kind}={fault}")
    fake = FakeCloud(dict(book or {}), dict(faults or {}))
    token = _ACTIVE.set(fake)
    try:
        yield fake
    finally:
        _ACTIVE.reset(token)


def answer(kind: str, config: Any, prompt: str, images: tuple[str, ...] | list[str] = (), schema: Any = None) -> Any:
    """The entry points' hook: None when no fake cloud is active, else the answer or the fault."""
    fake = _ACTIVE.get()
    if fake is None:
        return None
    key = key_of(kind, config.model, prompt, images)
    fake.calls.append((kind, key))
    fault = fake.faults.get(kind)
    if fault == "timeout":
        raise asyncio.TimeoutError()
    if fault == "429":
        from fichero_server.llm import ProviderQuotaError

        raise ProviderQuotaError(config.provider, status_code=429, detail="fake 429", model=config.model)
    if fault == "empty":
        if kind == "structured":
            raise ValueError("the provider returned no structured answer")
        return ""
    if fault == "content_filter":
        if kind in ("chat", "vision"):
            from fichero_server.llm.read_guard import ModelText

            return ModelText("", "content_filter")
        raise RuntimeError("the provider stopped the answer: content_filter")
    if key in fake.book:
        found = fake.book[key]
        return schema.model_validate(found) if kind == "structured" and not isinstance(found, schema) else found
    if kind == "structured":
        from fichero_server.llm.mock import mock_structured_response

        return mock_structured_response(schema, prompt)
    raise FakeCloudMiss(f"no recorded answer for {key}")
