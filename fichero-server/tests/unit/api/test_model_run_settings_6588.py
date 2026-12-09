"""`models.run-settings.per-model` (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): a model's run
settings are engine state kept per model per place, Reset to Auto is null, and a value out of range is refused in words."""
from __future__ import annotations

import pytest
from fichero_server.llm import model_run_settings as mrs
from fichero_server.workflows import activity_models


def _row(provider, name, place="this-mac"):
    return activity_models._new(place, provider, name)


@pytest.fixture
def rows(monkeypatch):
    listed = []
    monkeypatch.setattr(activity_models, "models", lambda db, **kw: listed)
    monkeypatch.setattr(activity_models, "places", lambda *a, **k: [])
    return listed


def test_each_kind_has_its_own_knobs_all_on_auto_at_first(client, rows):
    rows += [_row("Kraken", "blla"), _row("YOLO layout", "yolo"), _row("MLX", "qwen"), _row("Anthropic", "claude", "cloud")]
    seen = {}
    for row in rows:
        got = client.get("/api/activity/models/run-settings", params={"id": row["id"]}).json()
        seen[got["kind"]] = got
        assert set(got["settings"].values()) == {None}
    assert set(seen["cloud"]["settings"]) == {"calls_at_once"}
    assert set(seen["kraken"]["settings"]) == {"max_image_side", "lines_at_once", "device", "threads", "precision"}
    assert seen["yolo"]["bounds"]["confidence"] == ["float", 0.01, 0.99]


def test_a_value_is_kept_per_model_and_reset_returns_to_auto(client, rows):
    rows += [_row("Kraken", "blla"), _row("Kraken", "catmus")]
    a, b = rows[0]["id"], rows[1]["id"]
    done = client.put("/api/activity/models/run-settings", json={"id": a, "values": {"lines_at_once": 4, "device": "cpu"}})
    assert done.status_code == 200 and done.json()["settings"]["lines_at_once"] == 4
    assert client.get("/api/activity/models/run-settings", params={"id": b}).json()["settings"]["lines_at_once"] is None
    back = client.put("/api/activity/models/run-settings", json={"id": a, "values": {"lines_at_once": None, "device": None}})
    assert set(back.json()["settings"].values()) == {None} and mrs.model_settings("kraken", a) == back.json()["settings"]


def test_a_place_keeps_its_own_value_for_the_same_name(client, rows):
    rows += [_row("MLX", "qwen"), _row("MLX", "qwen", "remote")]
    client.put("/api/activity/models/run-settings", json={"id": rows[0]["id"], "values": {"output_tokens": 512}})
    other = client.get("/api/activity/models/run-settings", params={"id": rows[1]["id"]}).json()
    assert other["settings"]["output_tokens"] is None


def test_out_of_range_and_unknown_are_refused_in_words(client, rows):
    rows.append(_row("Kraken", "blla"))
    too_big = client.put("/api/activity/models/run-settings", json={"id": rows[0]["id"], "values": {"lines_at_once": 500}})
    assert too_big.status_code == 422 and "from 1 to 64" in too_big.json()["detail"]
    unknown = client.put("/api/activity/models/run-settings", json={"id": rows[0]["id"], "values": {"temperature": 1}})
    assert unknown.status_code == 422 and "temperature" in unknown.json()["detail"]
    assert client.get("/api/activity/models/run-settings", params={"id": rows[0]["id"]}).json()["settings"]["lines_at_once"] is None


def test_a_model_the_engine_reads_nothing_for_or_not_listed_is_404(client, rows):
    rows.append(_row("Whisper", "turbo"))
    assert client.get("/api/activity/models/run-settings", params={"id": rows[0]["id"]}).status_code == 404
    assert client.put("/api/activity/models/run-settings", json={"id": "nope", "values": {}}).status_code == 404
