"""The strict cloud replay book (#8263): with `FICHERO_BENCH_REPLAY_BOOK` set, every vision call is answered from the recorded
`AnswerBook`, offline: no socket, no spend, the recorded tokens priced exactly per page; a call whose key is not in the book
(a drifted prompt) raises instead of reaching a provider."""
from __future__ import annotations

import asyncio
import socket

import pytest

from fichero_server import llm
from fichero_server.llm import LLMConfig, provider_batch as pb, usage
from fichero_server.observability import episodes

IN_RATE, OUT_RATE = 1e-6, 1e-5
CONFIG = LLMConfig(provider="openrouter", model="replay-model", max_tokens=64)
PAGES = [(f"read page {i}", [f"data:image/png;base64,AAAA{i:04d}"], 100 + i, 10 + i) for i in range(5)]


@pytest.fixture
def book(tmp_path, monkeypatch):
    # The egress gate still runs in a replay: the project says yes to cloud models, as a real run's would.
    folder = tmp_path / "Replay.fichero" / "recipe"
    folder.mkdir(parents=True)
    (folder / "setup.yaml").write_text("cloud_allowed: true\ncloud_spend_cap_usd: 5\n", encoding="utf-8")
    token = episodes.set_library(str(tmp_path / "Replay.fichero"))
    monkeypatch.setattr(usage, "_registry_entry", lambda model, provider="": {
        "input_cost_per_token": IN_RATE, "output_cost_per_token": OUT_RATE, "max_output_tokens": 8192})
    path = tmp_path / "answers.jsonl"
    pb.AnswerBook(path).keep([
        pb.BatchLine(llm._vision_cache_key(CONFIG, prompt, images), True, text=f"text of page {i}",
                     usage={"input_tokens": tokens_in, "output_tokens": tokens_out}, finish="stop")
        for i, (prompt, images, tokens_in, tokens_out) in enumerate(PAGES)])
    monkeypatch.setenv(pb.REPLAY_BOOK_ENV, str(path))
    llm._LLM_RESULT_CACHE.clear()

    def no_socket(*_a, **_k):
        raise AssertionError("the replay opened a network connection")

    monkeypatch.setattr(socket.socket, "connect", no_socket)
    monkeypatch.setattr(socket, "create_connection", no_socket)
    yield path
    llm._LLM_RESULT_CACHE.clear()
    episodes._episode_library_path.reset(token)


def _read(prompt, images):
    return asyncio.run(llm.vision(images, prompt, CONFIG))


def test_a_replay_answers_every_page_offline_with_its_recorded_tokens_and_price(book):
    with llm.collect_usage() as bucket:
        texts = [_read(prompt, images) for prompt, images, *_ in PAGES]
    assert texts == [f"text of page {i}" for i in range(len(PAGES))]
    totals = usage.aggregate_usage(bucket)
    assert [(c.input_tokens, c.output_tokens) for c in totals.calls] == [(t_in, t_out) for *_, t_in, t_out in PAGES]
    assert totals.cost_usd == pytest.approx(sum(t_in * IN_RATE + t_out * OUT_RATE for *_, t_in, t_out in PAGES))
    assert totals.priced


def test_a_replay_books_nothing_against_the_cap(book, monkeypatch):
    from fichero_server.llm import spend

    seen = []
    monkeypatch.setattr(spend, "note_actual", lambda *a, **k: seen.append(a))
    _read(PAGES[0][0], PAGES[0][1])
    assert seen == []


def test_a_mutated_prompt_fails_loudly_and_never_calls_a_provider(book):
    with pytest.raises(pb.ReplayMiss, match="no recorded answer"):
        _read(PAGES[0][0] + " (changed)", PAGES[0][1])


def test_a_missing_book_fails_loudly(book, monkeypatch, tmp_path):
    monkeypatch.setenv(pb.REPLAY_BOOK_ENV, str(tmp_path / "absent.jsonl"))
    with pytest.raises(FileNotFoundError):
        _read(*PAGES[0][:2])


def test_a_warm_result_cache_never_answers_a_call_the_book_lacks(book):
    prompt, images = PAGES[0][0] + " (changed)", PAGES[0][1]
    llm._LLM_RESULT_CACHE[llm._vision_cache_key(CONFIG, prompt, images)] = "a stale cached text"
    with pytest.raises(pb.ReplayMiss, match="no recorded answer"):
        _read(prompt, images)


def test_the_book_answers_before_the_result_cache(book):
    prompt, images = PAGES[1][0], PAGES[1][1]
    llm._LLM_RESULT_CACHE[llm._vision_cache_key(CONFIG, prompt, images)] = "a stale cached text"
    assert _read(prompt, images) == "text of page 1"
