"""The provider-batch seam answers chat, structured, vision and audio calls from a book, offline, and injects faults."""
from __future__ import annotations

import asyncio
import json
import socket

import pytest
from pydantic import BaseModel, ValidationError

from fichero_server import llm
from fichero_server.llm import provider_batch as pb
from fichero_server.llm.read_guard import finish_reason_of


class Row(BaseModel):
    name: str
    year: int = 0


CLOUD = llm.LLMConfig(provider="openai", model="gpt-fake")
LOCAL = llm.LLMConfig(provider="ollama", model="fake-local")  # vision's seam sits after the egress check
IMAGES = ["data:image/png;base64,AAAA"]


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    tried: list[object] = []

    def deny(self, *args, **kwargs):
        tried.append(args)
        raise AssertionError(f"a socket connect was tried: {args}")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket.socket, "connect_ex", deny)
    yield
    assert tried == []


@pytest.fixture(autouse=True)
def this_mac(monkeypatch):
    """Vision's seam sits after the egress check, which would read the app's database: a Mac-local model skips it."""
    monkeypatch.setattr(llm, "_runs_on_this_mac", lambda config: True)
    llm._LLM_RESULT_CACHE.clear()
    yield
    llm._LLM_RESULT_CACHE.clear()


def key(kind: str, config, prompt: str, images=()) -> str:
    return llm._vision_cache_key(config, prompt, list(images)) if kind == "vision" else f"{kind}|{llm._vision_cache_key(config, prompt, list(images))}"


def call(kind: str):
    llm._LLM_RESULT_CACHE.clear()  # a read answer is cached by its key
    return {
        "chat": lambda: llm.chat("say hi", CLOUD),
        "structured": lambda: llm.chat_structured("a row", Row, CLOUD),
        "vision": lambda: llm.vision(IMAGES, "read", LOCAL),
        "audio": lambda: llm.audio_transcription("/x/a.wav", "words", CLOUD),
    }[kind]()


def keys():
    return {
        "chat": key("chat", CLOUD, "say hi"),
        "structured": key("structured", CLOUD, "a row\0Row"),
        "vision": key("vision", LOCAL, "read", IMAGES),
        "audio": key("audio", CLOUD, "words\0a.wav"),
    }


def line(kind: str, **kw) -> dict:
    return {keys()[kind]: pb.BatchLine(keys()[kind], kw.pop("ok", True), **kw)}


def test_every_call_kind_replays_from_the_book_and_fails_as_the_provider_does():
    book = {
        **line("chat", text="hello"),
        **line("structured", text=json.dumps({"name": "Ana", "year": 1901})),
        **line("vision", text="page text"),
        **line("audio", text="spoken"),
    }
    with pb.answering(book):
        assert asyncio.run(call("chat")) == "hello"
        assert asyncio.run(call("structured")) == Row(name="Ana", year=1901)
        assert asyncio.run(call("vision")) == "page text"
        assert asyncio.run(call("audio")) == "spoken"

    for kind in ("chat", "vision", "audio", "structured"):
        with pb.answering(line(kind, ok=False, why="timeout")), pytest.raises(asyncio.TimeoutError):
            asyncio.run(call(kind))
        with pb.answering(line(kind, ok=False, why="429")), pytest.raises(llm.ProviderQuotaError) as quota:
            asyncio.run(call(kind))
        assert quota.value.status_code == 429
    for kind in ("chat", "vision"):
        with pb.answering(line(kind, text="", finish="content_filter")):
            answer = asyncio.run(call(kind))
        assert answer == "" and finish_reason_of(answer) == "content_filter"
        with pb.answering(line(kind, text="")):
            assert asyncio.run(call(kind)) == ""
    with pb.answering(line("audio", text="", finish="content_filter")), pytest.raises(RuntimeError, match="content_filter"):
        asyncio.run(call("audio"))
    for text in ("", "{not json"):  # empty and malformed structured answers
        with pb.answering(line("structured", text=text)), pytest.raises(ValidationError):
            asyncio.run(call("structured"))


def test_the_strict_book_answers_each_kind_and_a_missing_key_raises_replay_miss(tmp_path, monkeypatch):
    path = tmp_path / "book.jsonl"
    rows = [{"key": keys()["chat"], "text": "hello"}, {"key": keys()["audio"], "why": "429"}]
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    monkeypatch.setenv(pb.REPLAY_BOOK_ENV, str(path))
    assert asyncio.run(call("chat")) == "hello"
    with pytest.raises(llm.ProviderQuotaError):
        asyncio.run(call("audio"))
    with pytest.raises(pb.ReplayMiss):
        asyncio.run(call("structured"))
    with pytest.raises(pb.ReplayMiss):
        asyncio.run(llm.chat("another prompt", CLOUD))
