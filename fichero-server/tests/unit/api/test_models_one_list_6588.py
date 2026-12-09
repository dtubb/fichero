"""`models.window.one-list` (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): the one models
answer carries the providers list, the catalog and the clusters list, so the window reads one route."""
from __future__ import annotations

import json

from fichero_server.workflows import activity_models


def test_the_models_answer_folds_in_providers_catalog_and_clusters(client, app_db, monkeypatch):
    monkeypatch.setattr(activity_models, "models", lambda db, **kw: [])
    monkeypatch.setattr(activity_models, "places", lambda *a, **k: [])
    app_db.set_setting("hpc.clusters", json.dumps({"acenet": {"cluster_id": "acenet", "name": "ACENET"}}))
    body = client.get("/api/activity/models").json()
    assert [c["name"] for c in body["clusters"]["items"]] == ["ACENET"]
    assert body["catalog"]["count"] == len(body["catalog"]["items"]) > 0
    types = {p["provider_type"] for p in body["providers"]["items"]}
    assert {"kraken", "whisper"} <= types
    alone = client.get("/api/providers").json()
    assert body["providers"]["items"] == alone["items"]
    assert body["catalog"] == client.get("/api/providers/catalog").json()
