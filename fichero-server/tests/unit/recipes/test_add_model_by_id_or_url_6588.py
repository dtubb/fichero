"""`models.manage.add-by-id-or-url` (#6588, #5460): a model added by its Hugging Face id or URL, or a Kraken repository DOI, becomes
one bookmarked card filled in from its source; an address it cannot read, or a model its source does not know, is refused in words."""
from __future__ import annotations

import pytest
from fichero_server.recipes import discovery


@pytest.fixture
def store(monkeypatch, tmp_path):
    monkeypatch.setenv("FICHERO_MODEL_STORE_ROOT", str(tmp_path / "store"))


@pytest.mark.parametrize("text, expected", [
    ("acme/old-hands-reader", ("hugging-face", "acme/old-hands-reader")),
    ("https://huggingface.co/acme/old-hands-reader", ("hugging-face", "acme/old-hands-reader")),
    ("https://huggingface.co/acme/old-hands-reader/tree/main?x=1", ("hugging-face", "acme/old-hands-reader")),
    ("https://zenodo.org/records/1234", ("zenodo", "10.5281/zenodo.1234")),
    ("https://doi.org/10.5281/zenodo.1234", ("zenodo", "10.5281/zenodo.1234")),
    ("10.5281/zenodo.1234", ("zenodo", "10.5281/zenodo.1234")),
    ("anthropic:claude-sonnet-4", ("provider", "anthropic:claude-sonnet-4")),
])
def test_an_address_is_read_as_hub_zenodo_or_a_provider_id(text, expected):
    assert discovery.parse_model_address(text) == expected


@pytest.mark.parametrize("text", ["", "   ", "just words", "https://example.com/a/b", "a/b/c",
                                  "https://huggingface.co/../x", "https://huggingface.co/acme/..", "https://huggingface.co/acme/%2e%2e",
                                  "https://huggingface.co/acme/name%3Fx", "https://hf.co/acme/na%2Fme", "acme/..", "./name"])
def test_an_address_that_names_no_model_is_refused(text):
    with pytest.raises(ValueError):
        discovery.parse_model_address(text)


def test_a_hub_model_is_added_as_a_bookmarked_card_filled_in_from_its_listing_and_card(store):
    listing = {"modelId": "acme/old-hands-reader", "tags": ["license:apache-2.0", "es", "mlx", "handwritten"],
               "pipeline_tag": "image-to-text"}
    card_text = "---\nlicense: apache-2.0\nlanguage: [es]\nmodel-index:\n- results:\n  - metrics:\n    - {type: cer, value: 0.07}\n---\n"
    key = discovery.add_by_address("https://huggingface.co/acme/old-hands-reader",
                                   fetch_model=lambda repo: listing, fetch_card=lambda repo: card_text)
    assert key == "acme/old-hands-reader"
    row = discovery.cached_hub()[key]
    assert row["bookmarked"] is True and row["licence"] == "apache-2.0" and "added by you" in row["offered_because"]
    assert "CER 7.0%" in row["offered_because"]
    cards = discovery.hub_cards(None, runnable_only=False)
    assert [c.pin.get("hf") for c in cards] == ["acme/old-hands-reader"]


def test_adding_the_same_model_twice_keeps_one_card(store):
    listing = {"modelId": "acme/x", "tags": []}
    for _ in range(2):
        discovery.add_by_address("acme/x", fetch_model=lambda repo: listing, fetch_card=lambda repo: None)
    assert list(discovery.cached_hub()) == ["acme/x"]


def test_a_model_the_hub_does_not_know_is_refused_and_nothing_is_kept(store):
    with pytest.raises(LookupError, match="acme/nothing"):
        discovery.add_by_address("acme/nothing", fetch_model=lambda repo: None, fetch_card=lambda repo: None)
    assert discovery.cached_hub() == {}


def test_a_provider_model_id_is_refused_with_where_to_add_it(store):
    with pytest.raises(ValueError, match="provider"):
        discovery.add_by_address("anthropic:claude-x", fetch_model=lambda repo: None, fetch_card=lambda repo: None)


def test_the_route_adds_a_hub_model_and_refuses_a_bad_address_with_422(client, store, monkeypatch):
    async def model(repo):
        return {"modelId": repo, "tags": ["license:mit"]}

    async def card(repo):
        return None

    from fichero_server.api.routes.system import recipes
    monkeypatch.setattr(recipes, "_fetch_hub_model", model, raising=False)
    monkeypatch.setattr(recipes, "_fetch_hub_card", card, raising=False)
    monkeypatch.setattr(discovery, "egress_allowed", lambda: True)
    done = client.post("/api/recipes/candidates/add", json={"address": "acme/x"})
    assert done.status_code == 200, done.text
    assert done.json() == {"key": "acme/x"}
    assert discovery.cached_hub()["acme/x"]["bookmarked"] is True
    assert client.post("/api/recipes/candidates/add", json={"address": "nonsense"}).status_code == 422


def test_the_candidates_list_answers_only_the_card_of_a_named_bookmark_key(client, store, monkeypatch):
    """#7239: after a model is added by its address the app reads that one card, by the key the add answered."""
    listing = {"modelId": "acme/old-hands-reader", "tags": ["license:apache-2.0", "es", "mlx", "handwritten"],
               "pipeline_tag": "image-to-text"}
    key = discovery.add_by_address("acme/old-hands-reader", fetch_model=lambda repo: listing, fetch_card=lambda repo: None)

    def listed(**more) -> dict:
        r = client.get("/api/recipes/candidates", params={"scripts": "Latn", "languages": "es", "worth_only": "false", **more})
        assert r.status_code == 200, r.text
        return r.json()

    everything = listed()["items"]
    assert len(everything) > 1
    named = listed(keys=[key])
    assert named["items"] == [i for i in everything if i["bookmark_key"] == key]
    assert [i["bookmark_key"] for i in named["items"]] == [key] and named["count"] == 1
    assert listed(keys=["acme/unknown"])["items"] == []


def test_more_than_fifty_keys_are_refused(client, store):
    """#7239: the `keys` list is bounded; a longer one is refused (422)."""
    asked = {"scripts": "Latn", "languages": "es", "worth_only": "false"}
    assert client.get("/api/recipes/candidates", params={**asked, "keys": [f"acme/m{i}" for i in range(50)]}).status_code == 200
    assert client.get("/api/recipes/candidates", params={**asked, "keys": [f"acme/m{i}" for i in range(51)]}).status_code == 422


def test_a_vision_model_added_by_address_is_a_remote_card_placed_on_hf_jobs_not_an_mlx_only_one(store, monkeypatch):
    """#9401 item 1: a transformers VLM added by address runs on Hugging Face Jobs, as the searched ones do."""
    monkeypatch.setattr(discovery, "remote_compute", lambda price=True: {
        "available": True, "where": "Hugging Face Jobs", "flavor": "a10g-small", "price_per_hour_usd": None, "why": ""})
    monkeypatch.setattr(discovery, "_catalogue_repo", lambda repo: False)
    listing = {"modelId": "acme/vlm-reader", "pipeline_tag": "image-text-to-text",
               "tags": ["safetensors", "license:other", "license_name:qwen-research"], "safetensors": {"total": 8_000_000_000}}
    key = discovery.add_by_address("acme/vlm-reader", fetch_model=lambda repo: listing, fetch_card=lambda repo: None)
    assert key == "remote:acme/vlm-reader"
    card = discovery.hub_cards(None, runnable_only=False)[0]
    assert card.runs_on == discovery.REMOTE_RUNS_ON and card.runs_here and card.id.startswith("remote:hf/")
    from fichero_server.recipes.where_it_runs import places_it_can_run
    places = {o["place"]: o for o in places_it_can_run(card, this_mac_gb=16, hf_ready=True, clusters=())}
    assert places["hf-jobs"]["can"] is True


def test_a_card_licence_of_other_shows_the_licence_name_the_card_gives_and_is_not_open(store):
    """#9401 item 3: `license: other` with `license_name: qwen-research` is shown as qwen-research, a non-open licence."""
    listing = {"modelId": "acme/r", "tags": ["license:other", "license_name:qwen-research"]}
    key = discovery.add_by_address("acme/r", fetch_model=lambda repo: listing, fetch_card=lambda repo: None)
    row = discovery.cached_hub()[key]
    assert row["licence"] == "qwen-research"
    assert discovery.hub_cards(None, runnable_only=False)[0].open_licence is False
