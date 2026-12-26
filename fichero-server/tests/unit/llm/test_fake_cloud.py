"""The fake cloud answers chat, structured, vision and audio calls with no socket, and injects the four faults."""
from __future__ import annotations

import asyncio
import socket

import pytest
from pydantic import BaseModel

from fichero_server import llm
from fichero_server.llm.fake_cloud import FakeCloudMiss, fake_cloud, key_of
from fichero_server.llm.read_guard import finish_reason_of


class Row(BaseModel):
    name: str
    year: int = 0


CONFIG = llm.LLMConfig(provider="openai", model="gpt-fake")


@pytest.fixture(autouse=True)
def no_sockets(monkeypatch):
    opened: list[object] = []

    def deny(self, *args, **kwargs):
        opened.append(args)
        raise AssertionError(f"a socket connect was tried: {args}")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket.socket, "connect_ex", deny)
    yield opened
    assert opened == []


def run(coro):
    return asyncio.run(coro)


def calls():
    return {
        "chat": lambda: llm.chat("say hi", CONFIG),
        "structured": lambda: llm.chat_structured("a row", Row, CONFIG),
        "vision": lambda: llm.vision(["data:image/png;base64,AAAA"], "read", CONFIG),
        "audio": lambda: llm.audio_transcription("/x/a.wav", "words", CONFIG),
    }


def test_fake_cloud_seam_covers_all_call_kinds_and_faults():
    book = {
        key_of("chat", "gpt-fake", "say hi"): "hello",
        key_of("structured", "gpt-fake", "a row"): {"name": "Ana", "year": 1901},
        key_of("vision", "gpt-fake", "read", ["data:image/png;base64,AAAA"]): "page text",
        key_of("audio", "gpt-fake", "words\0a.wav"): "spoken",
    }
    with fake_cloud(book) as fake:
        assert run(calls()["chat"]()) == "hello"
        assert run(calls()["structured"]()) == Row(name="Ana", year=1901)
        assert run(calls()["vision"]()) == "page text"
        assert run(calls()["audio"]()) == "spoken"
        assert [kind for kind, _ in fake.calls] == ["chat", "structured", "vision", "audio"]

    for kind in ("chat", "vision", "audio"):
        with fake_cloud({}, {kind: "empty"}):
            assert run(calls()[kind]()) == ""
        with fake_cloud({}, {kind: "timeout"}), pytest.raises(asyncio.TimeoutError):
            run(calls()[kind]())
        with fake_cloud({}, {kind: "429"}), pytest.raises(llm.ProviderQuotaError) as quota:
            run(calls()[kind]())
        assert quota.value.status_code == 429
    for kind in ("chat", "vision"):
        with fake_cloud({}, {kind: "content_filter"}):
            assert finish_reason_of(run(calls()[kind]())) == "content_filter"
    with fake_cloud({}, {"audio": "content_filter"}), pytest.raises(RuntimeError, match="content_filter"):
        run(calls()["audio"]())
    with fake_cloud({}, {"structured": "empty"}), pytest.raises(ValueError):
        run(calls()["structured"]())
    with fake_cloud({}, {"structured": "429"}), pytest.raises(llm.ProviderQuotaError):
        run(calls()["structured"]())


def test_a_call_the_book_lacks_raises_and_never_reaches_a_provider():
    with fake_cloud({}), pytest.raises(FakeCloudMiss):
        run(llm.chat("unknown", CONFIG))


def test_an_unknown_fault_is_refused():
    with pytest.raises(ValueError):
        with fake_cloud({}, {"chat": "meltdown"}):
            pass
