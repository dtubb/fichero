"""spaCy's cached pipelines (NER's and SVO's) are released with the other models once idle (#4999
`engine.idle-footprint-ceiling`): nothing freed them until quit."""
from __future__ import annotations

import time

import pytest

from fichero_server.db import embeddings
from fichero_server.knowledge import spacy_ner, spacy_svo


@pytest.fixture(autouse=True)
def _fresh():
    spacy_ner._pipelines.clear()
    spacy_svo._pipeline.cache_clear()
    yield
    spacy_ner._pipelines.clear()
    spacy_svo._pipeline.cache_clear()
    spacy_svo._page_morphology.cache_clear()


def _load_both(monkeypatch):
    monkeypatch.setattr(spacy_svo, "MODELS", {"es": "x"})
    monkeypatch.setattr("fichero_server.llm.local_models.load_spacy_pipeline", lambda name: object())
    spacy_ner._pipelines["es"] = object()
    with spacy_ner._turn(False):
        assert spacy_svo._pipeline("es") is not None


def test_idle_pipelines_are_dropped_by_the_embedders_release_path(monkeypatch):
    _load_both(monkeypatch)
    assert spacy_ner.loaded()
    released = embeddings.release_idle_embedders(idle_seconds=0, reason="test")
    assert "es" in released and "svo" in released
    assert spacy_ner._pipelines == {} and spacy_svo._pipeline.cache_info().currsize == 0
    assert not spacy_ner.loaded()


def test_a_pipeline_used_a_moment_ago_stays(monkeypatch):
    _load_both(monkeypatch)
    assert spacy_ner.release_idle_pipelines(idle_seconds=600) == []
    assert spacy_ner._pipelines


def test_a_pipeline_in_use_stays(monkeypatch):
    _load_both(monkeypatch)
    with spacy_ner._spacy_lock:
        assert spacy_ner.release_idle_pipelines(idle_seconds=0) == []
    assert spacy_ner._pipelines


def test_the_idle_releaser_runs_while_a_pipeline_is_held(monkeypatch):
    monkeypatch.setattr(embeddings, "EMBEDDER_IDLE_SECONDS", 0.0)
    monkeypatch.setattr(embeddings, "_RELEASER", None)  # a releaser an earlier test started sleeps up to 60 s
    _load_both(monkeypatch)
    for _ in range(100):
        if not spacy_ner.loaded():
            break
        time.sleep(0.1)
    assert not spacy_ner.loaded(), "the idle releaser did not free the pipelines"


def test_svo_used_on_its_own_counts_as_use_and_starts_the_releaser(monkeypatch):
    """SVO parses never pass through NER's `_turn`: they must still mark use, so the pipeline is neither freed mid-job
    nor left to a releaser that never started."""
    monkeypatch.setattr(spacy_svo, "MODELS", {"es": "x"})
    monkeypatch.setattr(spacy_ner, "_last_use", 0.0)
    monkeypatch.setattr(embeddings, "EMBEDDER_IDLE_SECONDS", 600.0)
    monkeypatch.setattr(embeddings, "_RELEASER", None)

    class _Nlp:
        def __call__(self, text):
            return []

    monkeypatch.setattr("fichero_server.llm.local_models.load_spacy_pipeline", lambda name: _Nlp())
    spacy_svo._page_morphology.cache_clear()
    spacy_svo.propose_triples("Juan compró una casa.", "es")
    assert spacy_ner._last_use > 0.0
    assert embeddings._RELEASER is not None and embeddings._RELEASER.is_alive()
    assert spacy_ner.release_idle_pipelines(idle_seconds=600) == []
    assert spacy_svo._pipeline.cache_info().currsize == 1
    spacy_svo._page_morphology("una casa", "es")
    assert spacy_ner.release_idle_pipelines(idle_seconds=0) == ["svo"]
