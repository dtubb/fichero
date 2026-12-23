"""`search.model-fetches-itself` (#8458): the first need for the search model queues its download, once; the "being
fetched" words are said only while a fetch runs. WHY: on a fresh engine the embed waited thousands of times ("being
fetched") while nothing queued the download (local-models said idle); a manual download started it at once."""
from __future__ import annotations

import threading

import pytest

from fichero_server.db import embed_process, embeddings
from fichero_server.execution import jobs
from fichero_server.llm import local_models
from tests.unit.jobs.test_runs_are_jobs import _wait_for


@pytest.fixture
def no_model(db, monkeypatch):
    jobs.load_kinds()
    embeddings.forget_load_failures()
    monkeypatch.setattr(embed_process, "_cached", lambda *a: False)  # the model is absent
    monkeypatch.setattr(embed_process, "in_process", lambda: False)  # the engine's path: the child is refused before any fork
    return db


def _request(db) -> str:
    """One embed request for a search; the words it waits with."""
    try:
        db._embed_text("a question about the archive")
    except embed_process.EmbedderUnavailable as exc:
        return str(exc)
    raise AssertionError("the embed did not wait for the model")


def _download_rows(db) -> list:
    return db.execute_fetchall("SELECT id FROM jobs WHERE kind = ?", [local_models.DOWNLOAD_KIND])


def test_the_first_need_queues_exactly_one_download(no_model, monkeypatch):
    monkeypatch.setattr(local_models.LocalModelManager, "_fetch_embeddings_into_one_folder", lambda *a, **k: None)
    _request(no_model)
    assert len(_download_rows(no_model)) == 1


def test_a_second_request_starts_no_other_download(no_model, monkeypatch):
    monkeypatch.setattr(local_models.LocalModelManager, "_fetch_embeddings_into_one_folder", lambda *a, **k: None)
    _request(no_model)
    _request(no_model)
    assert len(_download_rows(no_model)) == 1


def test_no_download_can_be_queued_says_it_is_not_being_fetched(no_model, monkeypatch):
    def refused(*_a, **_k):
        raise ValueError("no download here")

    monkeypatch.setattr(local_models, "enqueue_download", refused)
    words = _request(no_model)
    assert "not downloaded" in words
    assert "being fetched" not in words


def test_the_words_say_being_fetched_only_while_the_fetch_runs(no_model, monkeypatch):
    gate = threading.Event()  # the mocked downloader holds the fetch open until the test lets it finish
    monkeypatch.setattr(local_models.LocalModelManager, "_fetch_embeddings_into_one_folder",
                        lambda *a, **k: gate.wait(60))
    try:
        _request(no_model)  # queues the download; the lane picks it up and the fetch holds
        assert _wait_for(lambda: _running(no_model), 60)
        assert "being fetched" in _request(no_model)
    finally:
        gate.set()


def _running(db) -> bool:
    return bool(db.execute_fetchall("SELECT 1 FROM jobs WHERE kind = ? AND state = 'running'",
                                    [local_models.DOWNLOAD_KIND]))
