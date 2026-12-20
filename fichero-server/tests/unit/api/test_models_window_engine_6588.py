"""`models.manage.load-and-unload` (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): ONE model is
loaded or unloaded by its id in the models answer, with the reason when it cannot be."""
from __future__ import annotations

import httpx
import pytest
import sys
import threading
import types
from fichero_server.execution import jobs
from fichero_server.llm import model_run_settings as mrs
from fichero_server.workflows import activity_models
from fichero_server.workflows import model_hold
from fichero_server.workflows import provider_account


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

    from fichero_server.db import embedder_hold

    monkeypatch.setattr(embedder_hold, "release_model", release_model)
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
    from fichero_server.db import embedder_hold

    monkeypatch.setattr(embedder_hold, "load_default_embedder", lambda: called.append(1) or "bge")
    rows.append(_row("Embeddings", "bge", loaded=False))
    done = client.post("/api/activity/models/load", json={"id": rows[0]["id"]})
    assert done.status_code == 200 and done.json()["loaded"] is True and called == [1]


def test_find_row_names_the_missing_id():
    with pytest.raises(model_hold.ModelHoldError) as err:
        model_hold.find_row([], "x")
    assert err.value.status == 404


def _setting_row(provider, name, place="this-mac"):
    return activity_models._new(place, provider, name)



def test_each_kind_has_its_own_knobs_all_on_auto_at_first(client, rows):
    rows += [_setting_row("Kraken", "blla"), _setting_row("YOLO layout", "yolo"), _setting_row("MLX", "qwen"), _setting_row("Anthropic", "claude", "cloud")]
    seen = {}
    for row in rows:
        got = client.get("/api/activity/models/run-settings", params={"id": row["id"]}).json()
        seen[got["kind"]] = got
        assert set(got["settings"].values()) == {None}
    assert set(seen["cloud"]["settings"]) == {"calls_at_once"}
    assert set(seen["kraken"]["settings"]) == {"max_image_side", "lines_at_once", "device", "threads", "precision"}
    assert seen["yolo"]["bounds"]["confidence"] == ["float", 0.01, 0.99]


def test_a_value_is_kept_per_model_and_reset_returns_to_auto(client, rows):
    rows += [_setting_row("Kraken", "blla"), _setting_row("Kraken", "catmus")]
    a, b = rows[0]["id"], rows[1]["id"]
    done = client.put("/api/activity/models/run-settings", json={"id": a, "values": {"lines_at_once": 4, "device": "cpu"}})
    assert done.status_code == 200 and done.json()["settings"]["lines_at_once"] == 4
    assert client.get("/api/activity/models/run-settings", params={"id": b}).json()["settings"]["lines_at_once"] is None
    back = client.put("/api/activity/models/run-settings", json={"id": a, "values": {"lines_at_once": None, "device": None}})
    assert set(back.json()["settings"].values()) == {None} and mrs.model_settings("kraken", a) == back.json()["settings"]


def test_a_place_keeps_its_own_value_for_the_same_name(client, rows):
    rows += [_setting_row("MLX", "qwen"), _setting_row("MLX", "qwen", "remote")]
    client.put("/api/activity/models/run-settings", json={"id": rows[0]["id"], "values": {"output_tokens": 512}})
    other = client.get("/api/activity/models/run-settings", params={"id": rows[1]["id"]}).json()
    assert other["settings"]["output_tokens"] is None


def test_out_of_range_and_unknown_are_refused_in_words(client, rows):
    rows.append(_setting_row("Kraken", "blla"))
    too_big = client.put("/api/activity/models/run-settings", json={"id": rows[0]["id"], "values": {"lines_at_once": 500}})
    assert too_big.status_code == 422 and "from 1 to 64" in too_big.json()["detail"]
    unknown = client.put("/api/activity/models/run-settings", json={"id": rows[0]["id"], "values": {"temperature": 1}})
    assert unknown.status_code == 422 and "temperature" in unknown.json()["detail"]
    assert client.get("/api/activity/models/run-settings", params={"id": rows[0]["id"]}).json()["settings"]["lines_at_once"] is None


def test_a_model_the_engine_reads_nothing_for_or_not_listed_is_404(client, rows):
    rows.append(_setting_row("Whisper", "turbo"))
    assert client.get("/api/activity/models/run-settings", params={"id": rows[0]["id"]}).status_code == 404
    assert client.put("/api/activity/models/run-settings", json={"id": "nope", "values": {}}).status_code == 404


class _Reply:
    def __init__(self, status, body=None, headers=None):
        self.status_code, self._body, self.headers = status, body or {}, headers or {}

    def json(self):
        return self._body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise httpx.HTTPStatusError("bad", request=None, response=None)


@pytest.fixture(autouse=True)
def _clean(monkeypatch):
    provider_account.forget()
    monkeypatch.setattr("fichero_server.llm.get_api_key", lambda p: "sk-test")
    yield
    provider_account.forget()


def _serve(monkeypatch, routes):
    seen = []

    def get(self, url, **kw):
        seen.append(url)
        return routes[url]

    monkeypatch.setattr(httpx.Client, "get", get)
    return seen


def test_openrouter_gives_balance_limit_and_rate_limit(monkeypatch):
    _serve(monkeypatch, {
        "https://openrouter.ai/api/v1/auth/key": _Reply(200, {"data": {"usage": 1.5, "limit": 10, "rate_limit": {"requests": 20, "interval": "10s"}}}),
        "https://openrouter.ai/api/v1/credits": _Reply(200, {"data": {"total_credits": 12.0, "total_usage": 4.5}}),
    })
    got = provider_account.probe("openrouter")
    assert (got["account"], got["balance_usd"], got["limit_usd"], got["used_usd"]) == ("ready", 7.5, 10, 1.5)
    assert got["rate_limits"] == {"requests": "20", "interval": "10s"}


def test_a_balance_the_api_does_not_offer_stays_null_not_zero(monkeypatch):
    _serve(monkeypatch, {
        "https://openrouter.ai/api/v1/auth/key": _Reply(200, {"data": {"usage": 0}}),
        "https://openrouter.ai/api/v1/credits": _Reply(403),
    })
    assert provider_account.probe("openrouter")["balance_usd"] is None
    _serve(monkeypatch, {"https://api.openai.com/v1/models": _Reply(200, headers={"x-ratelimit-limit-requests": "500"})})
    got = provider_account.probe("openai")
    assert got["balance_usd"] is None and got["rate_limits"] == {"x-ratelimit-limit-requests": "500"}


def test_a_refused_key_is_needs_key_and_a_dead_network_is_not_reachable(monkeypatch):
    _serve(monkeypatch, {"https://api.openai.com/v1/models": _Reply(401)})
    assert provider_account.probe("openai")["account"] == "needs-key"

    def down(self, url, **kw):
        raise httpx.ConnectError("no route")

    monkeypatch.setattr(httpx.Client, "get", down)
    got = provider_account.probe("openai")
    assert got["account"] == "not-reachable" and "ConnectError" in got["note"]


def test_the_probe_route_keeps_the_answer_and_the_place_carries_it(client, app_db, monkeypatch):
    from fichero_server.models import Provider, ProviderType
    from fichero_server.workflows import activity_models

    app_db.save_provider(Provider(id="p-or", name="OR", provider_type=ProviderType("openrouter")))
    _serve(monkeypatch, {"https://api.openai.com/v1/models": _Reply(401),
                         "https://openrouter.ai/api/v1/auth/key": _Reply(401)})
    assert client.get("/api/providers/openrouter/account").json() is None
    done = client.post("/api/providers/openrouter/probe")
    assert done.status_code == 200 and done.json()["account"] == "needs-key"
    assert client.get("/api/providers/openrouter/account").json()["account"] == "needs-key"
    monkeypatch.setattr(activity_models, "models", lambda db, **kw: [])
    place = next(p for p in client.get("/api/activity/models").json()["places"] if p["provider"] == "OpenRouter")
    assert place["account"] == "needs-key" and place["probe"]["note"] == "OpenRouter refused the key"


def test_a_local_provider_has_no_account_to_probe(client):
    assert client.post("/api/providers/ollama/probe").status_code == 404


def test_keeping_run_settings_is_undoable_with_the_previous_settings_as_its_inverse(client, rows):
    """`models.run-settings.per-model` (#6588): the write is audited with an inverse that puts the model's earlier settings back."""
    from fichero_server.actions.registry import registry

    rows += [_setting_row("Kraken", "blla")]
    a = rows[0]["id"]
    action = registry.get("models.set_model_run_settings")
    assert action.undoable
    client.put("/api/activity/models/run-settings", json={"id": a, "values": {"lines_at_once": 4}})
    before = mrs.model_settings("kraken", a)
    kept = client.put("/api/activity/models/run-settings", json={"id": a, "values": {"lines_at_once": 8, "device": "cpu"}}).json()
    name, params = action.invert({"id": a, "settings": before}, {"id": a, "settings": kept["settings"]}, None)
    assert name == "models.set_model_run_settings" and params == {"id": a, "values": before}
    assert before["lines_at_once"] == 4 and kept["settings"]["lines_at_once"] == 8
