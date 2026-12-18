"""Per-model capability and on-device model listing, through the routes that remain.

These behaviours were tested through ``GET /api/chat/providers`` (#4187, #4671, #4560), which is removed
(#6954). Each is kept where it is still reachable:

* a configured model's saved capabilities: ``GET /api/providers/{id}/models``
* a provider type's vision support and default model: ``GET /api/providers/catalog``
* the always-present on-device runtimes: ``GET /api/providers``
* a runtime's installed models: ``GET /api/local-models?model_type=mlx``
"""

import pytest

from fichero_server.api.routes.ai.providers import get_app_database
from fichero_server.models import Model, Provider, ProviderType


@pytest.fixture(autouse=True)
def use_test_app_db(app_db):
    from fichero_server.api.main import app

    app.dependency_overrides[get_app_database] = lambda: app_db
    yield
    app.dependency_overrides.pop(get_app_database, None)


def _provider(app_db, ptype: str = "apple") -> Provider:
    provider = Provider(name=f"Test {ptype}", provider_type=ProviderType(ptype), enabled=True)
    app_db.save_provider(provider)
    return provider


def _model(app_db, provider: Provider, model_id: str, capabilities: list[str]) -> Model:
    model = Model(
        provider_id=provider.id, name=model_id, model_id=model_id, capabilities=capabilities, enabled=True
    )
    app_db.save_model(model)
    return model


def _capabilities(client, provider: Provider) -> dict[str, list[str]]:
    response = client.get(f"/api/providers/{provider.id}/models")
    assert response.status_code == 200
    return {m["model_id"]: m["capabilities"] for m in response.json()["items"]}


def test_vision_capability_is_reported_per_model(client, app_db):
    provider = _provider(app_db)
    _model(app_db, provider, "apple-vision", ["vision"])

    assert "vision" in _capabilities(client, provider)["apple-vision"]


def _catalog(client) -> dict[str, dict]:
    response = client.get("/api/providers/catalog")
    assert response.status_code == 200
    return {i["type"]: i for i in response.json()["items"]}


def test_text_only_model_is_not_reported_vision_capable(client, app_db):
    """A text-only model lists no vision capability, so a vision node's menu can leave it out (#4187)."""
    provider = _provider(app_db)
    _model(app_db, provider, "apple-intelligence", ["llm"])

    capabilities = _capabilities(client, provider)["apple-intelligence"]

    assert capabilities == ["llm"]
    assert "vision" not in capabilities


def test_empty_capabilities_inherit_provider_vision_support(client, app_db):
    """A model with no saved capabilities lists none (unknown, not text-only); the provider's vision
    support is the catalog's flag for its type."""
    provider = _provider(app_db)
    _model(app_db, provider, "some-unlabelled-model", [])

    assert _capabilities(client, provider)["some-unlabelled-model"] == []
    assert isinstance(_catalog(client)["apple"]["supports_vision"], bool)


def test_catalog_default_model_has_no_row_and_inherits_provider(client, app_db):
    """Fresh install: the provider has no configured models, and the catalog names the default model and
    the provider's vision support."""
    provider = _provider(app_db)

    assert _capabilities(client, provider) == {}
    entry = _catalog(client)["apple"]
    assert entry["default_model"]
    assert isinstance(entry["supports_vision"], bool)


_LOCAL_RUNTIME_IDS = {"omlx", "spacy", "kraken", "whisper"}


def test_workflow_bar_lists_the_on_device_runtimes_out_of_the_box(client, app_db):
    """With no configured providers the four on-device runtimes are listed (#4671), need no key, and the
    catalog gives each a model id to pick."""
    items = {i["provider_type"]: i for i in client.get("/api/providers").json()["items"]}
    catalog = _catalog(client)

    for rid in _LOCAL_RUNTIME_IDS:
        assert items[rid]["has_api_key"] is True, rid  # local: no key needed
        assert catalog[rid]["default_model"], f"{rid} listed with no model to pick"


def _local_entry(provider_type: str, model_id: str, capabilities: list[str], installed: bool):
    from fichero_server.llm.local_inference import LocalModelCatalogEntry

    return LocalModelCatalogEntry(
        provider_type=provider_type,
        model_id=model_id,
        display_name=model_id,
        capabilities=capabilities,
        installed=installed,
    )


def test_on_device_runtime_lists_its_installed_models(client, app_db, monkeypatch):
    """The Models tree lists each installed on-device model under its runtime, and the readers route lists the
    MLX vision models with the capabilities the catalog knows; a model not downloaded and another runtime's
    download are left out of the MLX rows."""
    from fichero_server.api.routes.ai import local_inference
    from fichero_server.workflows import activity_models

    monkeypatch.setattr(
        local_inference,
        "_local_catalog_entries",
        lambda: [
            _local_entry("omlx", "Chandra-OCR", ["text", "vision"], installed=True),
            _local_entry("omlx", "Qwen3-4B-Instruct", ["text"], installed=True),
            _local_entry("omlx", "Qwen2.5-VL-3B", ["text", "vision"], installed=False),
            _local_entry("whisper", "turbo", ["audio"], installed=True),
        ],
    )
    monkeypatch.setattr(activity_models, "_installed_cache", None)

    rows = client.get("/api/activity/models").json()["models"]
    mlx = [r["model_id"] for r in rows if r.get("model_type") == "omlx"]
    whisper = [r["model_id"] for r in rows if r.get("model_type") == "whisper"]

    assert sorted(mlx) == ["Chandra-OCR", "Qwen3-4B-Instruct"]
    assert whisper == ["turbo"]

    readers = client.get("/api/local-models", params={"model_type": "mlx"}).json()["models"]
    assert [r["model_id"] for r in readers] == ["Chandra-OCR"]
    assert readers[0]["metadata"]["capabilities"] == ["text", "vision"]


def test_on_device_runtime_with_nothing_installed_keeps_the_catalog_default(client, app_db, monkeypatch):
    """Nothing downloaded: the installed list is empty and the catalog still names a default model."""
    from fichero_server.api.routes.ai import local_inference

    monkeypatch.setattr(local_inference, "_local_catalog_entries", lambda: [])

    assert client.get("/api/local-models", params={"model_type": "mlx"}).json()["models"] == []
    assert _catalog(client)["omlx"]["default_model"]


def test_configured_rows_win_over_the_local_catalog(client, app_db, monkeypatch):
    """A user who configured MLX models keeps exactly those: the provider's models route lists its saved rows
    and the installed catalog adds none."""
    from fichero_server.api.routes.ai import local_inference

    provider = _provider(app_db, "omlx")
    _model(app_db, provider, "my-pinned-model", ["text"])
    monkeypatch.setattr(
        local_inference,
        "_local_catalog_entries",
        lambda: [_local_entry("omlx", "Chandra-OCR", ["text", "vision"], installed=True)],
    )

    assert _capabilities(client, provider) == {"my-pinned-model": ["text"]}


def test_models_list_shape_is_unchanged(client, app_db):
    """The provider's models route lists plain string ids with a capabilities list each."""
    provider = _provider(app_db)
    _model(app_db, provider, "apple-vision", ["vision"])

    items = client.get(f"/api/providers/{provider.id}/models").json()["items"]

    assert [m["model_id"] for m in items] == ["apple-vision"]
    assert all(isinstance(m["model_id"], str) for m in items)
    assert all(isinstance(m["capabilities"], list) for m in items)
