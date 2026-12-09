"""`models.manage.load-and-unload` (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): ONE model is
loaded or unloaded by its id in the models answer, with the reason when it cannot be."""
from __future__ import annotations

import sys
import threading
import types

import pytest
from fichero_server.execution import jobs
from fichero_server.workflows import activity_models, model_hold


def _row(provider, name, *, loaded=True, place="this-mac", fits="yes", note=None):
    row = activity_models._new(place, provider, name)
    row.update(loaded=loaded, fits_here=fits, fits_note=note)
    return row


@pytest.fixture
def rows(monkeypatch):
    listed = []
    monkeypatch.setattr(activity_models, "models", lambda db, **kw: listed)
    monkeypatch.setattr(activity_models, "places", lambda *a, **k: [])
    return listed


def test_unloading_one_embedder_leaves_the_other_loaded(client, rows, monkeypatch):
    held = {"a-embed": object(), "b-embed": object()}

    def release_model(name, reason):
        return [name] if held.pop(name, None) is not None else []

    monkeypatch.setitem(sys.modules, "fichero_server.db.embeddings", types.SimpleNamespace(release_model=release_model))
    rows += [_row("Embeddings", "a-embed"), _row("Embeddings", "b-embed")]
    done = client.post("/api/activity/models/unload", json={"id": rows[0]["id"]})
    assert done.status_code == 200, done.text
    assert done.json() == {"id": rows[0]["id"], "loaded": False, "freed": ["a-embed"]}
    assert list(held) == ["b-embed"]


def test_a_kraken_reader_with_a_page_in_flight_is_not_unloaded(client, rows, monkeypatch):
    released = []
    runtime = types.SimpleNamespace(_INFERENCE_LOCK=threading.Lock(), release_resident_models=released.append)
    monkeypatch.setitem(sys.modules, "fichero_server.llm.kraken_runtime", runtime)
    rows.append(_row("Kraken", "blla"))
    monkeypatch.setattr(jobs, "_kraken_pages_in_flight", lambda: True)
    busy = client.post("/api/activity/models/unload", json={"id": rows[0]["id"]})
    assert busy.status_code == 409 and "reading a page" in busy.json()["detail"] and released == []
    monkeypatch.setattr(jobs, "_kraken_pages_in_flight", lambda: False)
    assert client.post("/api/activity/models/unload", json={"id": rows[0]["id"]}).json()["freed"] == ["blla"]
    assert len(released) == 1


def test_unload_refusals_say_why(client, rows):
    rows += [_row("Kraken", "idle", loaded=False), _row("MLX", "qwen")]
    assert client.post("/api/activity/models/unload", json={"id": "this-mac|Nope|x"}).status_code == 404
    not_loaded = client.post("/api/activity/models/unload", json={"id": rows[0]["id"]})
    assert not_loaded.status_code == 409 and "not loaded" in not_loaded.json()["detail"]
    unknown = client.post("/api/activity/models/unload", json={"id": rows[1]["id"]})
    assert unknown.status_code == 422 and "MLX holds it" in unknown.json()["detail"]


def test_load_is_refused_when_it_does_not_fit_or_is_not_here(client, rows):
    rows += [_row("Embeddings", "big", loaded=False, fits="no", note="needs 9 GB, 2 GB free"),
             _row("Anthropic", "claude", loaded=False, place="cloud"), _row("Embeddings", "up", loaded=True)]
    no_fit = client.post("/api/activity/models/load", json={"id": rows[0]["id"]})
    assert no_fit.status_code == 409 and no_fit.json()["detail"] == "needs 9 GB, 2 GB free"
    assert client.post("/api/activity/models/load", json={"id": rows[1]["id"]}).status_code == 422
    assert "loaded already" in client.post("/api/activity/models/load", json={"id": rows[2]["id"]}).json()["detail"]


def test_load_brings_the_embedder_in(client, rows, monkeypatch):
    called = []
    from fichero_server.db import embeddings

    monkeypatch.setattr(embeddings, "load_default_embedder", lambda: called.append(1) or "bge")
    rows.append(_row("Embeddings", "bge", loaded=False))
    done = client.post("/api/activity/models/load", json={"id": rows[0]["id"]})
    assert done.status_code == 200 and done.json()["loaded"] is True and called == [1]


def test_find_row_names_the_missing_id():
    with pytest.raises(model_hold.ModelHoldError) as err:
        model_hold.find_row([], "x")
    assert err.value.status == 404
