"""Per-model capability and on-device model listing, through the routes that remain.

These behaviours were tested through ``GET /api/chat/providers`` (#4187, #4671, #4560), which is removed
(#6954). Each is kept where it is still reachable:

* a configured model's saved capabilities: ``GET /api/providers/{id}/models``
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


def test_text_only_model_is_not_reported_vision_capable(client, app_db):
    provider = _provider(app_db)
    _model(app_db, provider, "apple-intelligence", ["llm"])

    assert _capabilities(client, provider)["apple-intelligence"] == ["llm"]


def test_a_model_with_no_saved_capabilities_lists_none(client, app_db):
    provider = _provider(app_db)
    _model(app_db, provider, "some-unlabelled-model", [])

    assert _capabilities(client, provider)["some-unlabelled-model"] == []


def test_on_device_runtimes_are_listed_out_of_the_box_and_need_no_key(client, app_db):
    items = {i["provider_type"]: i for i in client.get("/api/providers").json()["items"]}

    for runtime in ("omlx", "spacy", "kraken", "whisper"):
        assert items[runtime]["has_api_key"] is True, runtime


def _local_entry(provider_type: str, model_id: str, capabilities: list[str], installed: bool):
    from fichero_server.llm.local_inference import LocalModelCatalogEntry

    return LocalModelCatalogEntry(
        provider_type=provider_type,
        model_id=model_id,
        display_name=model_id,
        capabilities=capabilities,
        installed=installed,
    )


def test_on_device_runtime_lists_its_installed_readers_with_their_capabilities(client, monkeypatch):
    from fichero_server.api.routes.ai import local_inference

    monkeypatch.setattr(
        local_inference,
        "_local_catalog_entries",
        lambda: [
            _local_entry("omlx", "Chandra-OCR", ["text", "vision"], installed=True),
            # Downloadable but NOT downloaded: cannot run, so not listed.
            _local_entry("omlx", "Qwen2.5-VL-3B", ["text", "vision"], installed=False),
            # Another runtime's download must not leak into MLX's list.
            _local_entry("whisper", "turbo", ["audio"], installed=True),
        ],
    )

    rows = client.get("/api/local-models", params={"model_type": "mlx"}).json()["models"]

    assert [r["model_id"] for r in rows] == ["Chandra-OCR"]
    assert rows[0]["metadata"]["capabilities"] == ["text", "vision"]
