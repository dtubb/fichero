"""Every candidate says where it can run and what it needs (`source.onboard.model-search-says-where-it-runs-and-what-it-needs`,
#5976): this Mac, Hugging Face Jobs, each cluster set up here. A place it cannot use says why in words. The cluster is listed
for Kraken readers and vision-language models, but sending from the app stays refused until the app's key and sign-in step
exist (#5238), and the option says so. Pure: the Mac's memory, the Hugging Face account and the clusters are passed in."""

from __future__ import annotations

from fichero_server.recipes import discovery
from fichero_server.recipes.assemble import Card
from fichero_server.recipes.where_it_runs import places_it_can_run

READ = frozenset({"read-a-line"})


def card(**kw) -> Card:
    base = dict(id="c", pin={}, jobs=READ, scripts=None, languages=None, material=frozenset(), runs_on="this-mac")
    base.update(kw)
    return Card(**base)


def by_place(options):
    return {(o["place"], o["name"]): o for o in options}


def test_a_kraken_reader_runs_on_the_mac_on_hugging_face_and_on_each_cluster():
    kraken = card(pin={"kraken_hf": "a/b"}, size_gb=0.013)
    got = by_place(places_it_can_run(kraken, this_mac_gb=16, hf_ready=True, clusters=["acenet", "other"]))
    assert list(got) == [("this-mac", "this Mac"), ("huggingface-jobs", "Hugging Face Jobs"), ("cluster", "acenet"),
                         ("cluster", "other")]
    assert got[("this-mac", "this Mac")]["can"] and got[("huggingface-jobs", "Hugging Face Jobs")]["can"]
    acenet = got[("cluster", "acenet")]
    assert acenet["can"] and "#5238" in acenet["blocked"]  # a place it could run; the live send waits for the key
    assert "Kraken" in got[("this-mac", "this Mac")]["needs"]


def test_hugging_face_without_an_account_says_what_to_add():
    got = by_place(places_it_can_run(card(pin={"zenodo": "10.5281/zenodo.1"}), this_mac_gb=16, hf_ready=False, clusters=[]))
    hf = got[("huggingface-jobs", "Hugging Face Jobs")]
    assert not hf["can"] and "Settings" in hf["why"]


def test_an_mlx_build_too_big_for_this_mac_says_how_much_it_needs_and_what_this_mac_has():
    big = card(pin={"hf": "mlx-community/Qwen3-VL-8B-Instruct-4bit", "revision": "main"}, memory_gb=24.0)
    got = by_place(places_it_can_run(big, this_mac_gb=8, hf_ready=True, clusters=["acenet"]))
    mac = got[("this-mac", "this Mac")]
    assert not mac["can"] and "24 GB" in mac["why"] and "8 GB" in mac["why"]
    assert not got[("huggingface-jobs", "Hugging Face Jobs")]["can"]
    assert "MLX" in got[("huggingface-jobs", "Hugging Face Jobs")]["why"]  # an MLX build runs only on a Mac


def test_a_vision_model_with_no_mlx_build_runs_on_hugging_face_and_the_cluster_not_the_mac():
    remote = card(pin={"hf": "kranidiotis/ottoman-ocr-qwen2.5-vl-7b", "revision": "main"},
                  runs_on=discovery.REMOTE_RUNS_ON, size_gb=15.5)
    got = by_place(places_it_can_run(remote, this_mac_gb=16, hf_ready=True, clusters=["acenet"]))
    assert not got[("this-mac", "this Mac")]["can"] and "MLX" in got[("this-mac", "this Mac")]["why"]
    assert got[("huggingface-jobs", "Hugging Face Jobs")]["can"]
    assert got[("cluster", "acenet")]["can"] and got[("cluster", "acenet")]["blocked"]
    assert "GB" in got[("huggingface-jobs", "Hugging Face Jobs")]["needs"]


def test_a_reader_this_build_cannot_run_names_why_in_every_place():
    stuck = card(pin={"hf": "x/trocr"}, runs_here=False, cannot_run_because="a TrOCR model, and this build runs MLX builds only")
    got = places_it_can_run(stuck, this_mac_gb=16, hf_ready=True, clusters=["acenet"])
    assert got and not any(o["can"] for o in got)
    assert all("TrOCR" in o["why"] for o in got)


def test_a_cloud_reader_runs_at_its_provider_only():
    cloud = card(pin={"cloud": "anthropic", "model": "claude"}, runs_on="cloud:anthropic")
    got = places_it_can_run(cloud, this_mac_gb=16, hf_ready=True, clusters=["acenet"])
    assert [o["place"] for o in got] == ["provider", "huggingface-jobs"] and got[0]["can"]
    assert not got[1]["can"] and "provider" in got[1]["why"]  # listed with the reason, never hidden (#6406)


def test_the_candidate_list_carries_the_options():
    from fichero_server.api.routes.system.recipes import ModelCandidate

    assert "places" in ModelCandidate.model_fields


def test_no_option_says_a_size_or_memory_is_not_stated():
    """The owner's ruling: a figure the card does not have is left out, not printed as 'not stated'."""
    cards_with_no_figures = [
        card(pin={"kraken_hf": "a/b"}),
        card(pin={"hf": "mlx-community/x", "revision": "main"}),
        card(pin={"hf": "o/vlm", "revision": "main"}, runs_on=discovery.REMOTE_RUNS_ON),
    ]
    for c in cards_with_no_figures:
        for o in places_it_can_run(c, this_mac_gb=16, hf_ready=True, clusters=["acenet"]):
            assert "not stated" not in o["needs"] + o["why"], o


def test_every_reader_lists_hugging_face_jobs_and_a_place_it_cannot_use_says_why_and_what_to_do():
    """#6406: one rule, the same for every kind of reader: offered, or said in words why not and what to do."""
    kinds = {
        "kraken": card(pin={"kraken_hf": "a/b"}),
        "vlm": card(pin={"hf": "o/vlm", "revision": "main"}, runs_on=discovery.REMOTE_RUNS_ON),
        "mlx": card(pin={"hf": "mlx-community/x", "revision": "main"}),
        "trocr": card(pin={"trocr": "x/y"}),
        "cloud": card(pin={"cloud": "anthropic", "model": "claude"}, runs_on="cloud:anthropic"),
        "other": card(pin={}),
    }
    for kind, c in kinds.items():
        for ready in (True, False):
            hf = by_place(places_it_can_run(c, this_mac_gb=16, hf_ready=ready, clusters=[]))[("huggingface-jobs", "Hugging Face Jobs")]
            assert hf["can"] or hf["why"], (kind, ready)
            assert not (hf["can"] and hf["why"]), (kind, ready)
    mlx = by_place(places_it_can_run(kinds["mlx"], this_mac_gb=16, hf_ready=True, clusters=[]))[("huggingface-jobs", "Hugging Face Jobs")]
    assert "MLX" in mlx["why"] and "transformers" in mlx["why"]


def test_with_no_token_the_option_carries_the_set_up_link_and_with_a_token_it_does_not():
    kraken = card(pin={"kraken_hf": "a/b"})
    key = ("huggingface-jobs", "Hugging Face Jobs")
    assert by_place(places_it_can_run(kraken, this_mac_gb=16, hf_ready=False, clusters=[]))[key]["fix"] == "settings:ai"
    assert by_place(places_it_can_run(kraken, this_mac_gb=16, hf_ready=True, clusters=[]))[key]["fix"] == ""
    mlx = card(pin={"hf": "mlx-community/x", "revision": "main"})
    assert by_place(places_it_can_run(mlx, this_mac_gb=16, hf_ready=False, clusters=[]))[key]["fix"] == ""  # a token would not help
