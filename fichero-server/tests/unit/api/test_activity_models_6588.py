"""The Models tree (`activity.window.models-tree`, `activity.resources.everything-measured`, #6588; the owner 2026-11-15:
"local/remote/cloud then provider then model … visualise if they're loaded or not, or active or not … how much RAM").

Acceptance: with Kraken reading and an embedder loaded idle, Kraken is active, the embedder loaded without being active,
with its resident size; a cloud model used this morning is listed, not loaded; a read on a cluster is remote."""
from __future__ import annotations

import json
import subprocess
import sys
from datetime import timedelta
from fichero_server.core.timeutil import utc_now
from fichero_server.execution import jobs
from fichero_server.workflows import activity_models
import httpx
import pytest
import threading
import types
from fichero_server.llm import model_run_settings as mrs
from fichero_server.workflows import model_hold
from fichero_server.workflows import provider_account
import pytest
from fichero_server.api.routes.ai import provider_models
from fichero_server.api.routes.ai.providers import get_app_database
from fichero_server.llm import provider_status, spend
from fichero_server.models import Provider, ProviderType


def _job(db, job_id, *, kind, model, state, detail=None, target=None, minutes_ago=5):
    started = (utc_now() - timedelta(minutes=minutes_ago)).replace(tzinfo=None)
    db.execute("INSERT INTO jobs (id, kind, subject, model, state, attempts, started_by, created_at, started_at, finished_at, "
               "detail, target) VALUES (?, ?, 's', ?, ?, 0, 'person', ?, ?, ?, ?, ?)",
               [job_id, kind, model, state, started, started,
                None if state == "running" else started + timedelta(seconds=30), detail, target])


def test_each_model_is_placed_loaded_active_and_measured(db, app_db):
    jobs._ensure(db)
    _job(db, "k1", kind="kraken-lines", model="kraken:blla", state="running")
    _job(db, "k0", kind="kraken-lines", model="kraken:blla", state="done", minutes_ago=10)
    call = {"provider": "anthropic", "model": "claude-sonnet", "place": "provider", "input_tokens": 10, "output_tokens": 5}
    _job(db, "c1", kind="describe", model="anthropic:claude-sonnet", state="done", detail=json.dumps({"usage": [call, call]}))
    _job(db, "r1", kind="read-at-scale", model="trocr", state="done", target="acenet")
    held = [{"name": "nomic-embed", "kind": "search embedder", "memory_bytes": 312_000_000}]

    found = {(m["place"], m["provider"], m["name"]): m for m in activity_models.models(db, held=held, installed=[])}

    kraken = found[("this-mac", "Kraken", "blla")]
    assert kraken["active"] and kraken["running"] == 1 and kraken["pages_today"] == 1
    embedder = found[("this-mac", "Embeddings", "nomic-embed")]
    assert embedder["loaded"] and not embedder["active"] and embedder["memory_bytes"] == 312_000_000
    cloud = found[("cloud", "Anthropic", "claude-sonnet")]
    assert cloud["calls_today"] == 2 and not cloud["loaded"] and cloud["memory_bytes"] is None
    assert ("remote", "acenet", "trocr") in found, "a read on a cluster of the person's is remote"


def test_the_tree_is_this_mac_then_remote_then_cloud():
    assert activity_models.PLACES == ("this-mac", "remote", "cloud")
    assert activity_models.place_and_provider("ollama:llama3") == ("this-mac", "Ollama", "llama3")
    assert activity_models.place_and_provider("openai:gpt-4o-mini") == ("cloud", "OpenAI", "gpt-4o-mini")
    assert activity_models.place_and_provider("apple-vision")[:2] == ("this-mac", "Apple")


def test_a_model_installed_and_not_held_is_listed_not_loaded(db):
    """WHY (owner 2026-11-16): the tree showed only what ran today, so a quiet project showed no models at all; every model
    installed on this Mac is listed, hollow until it is held, and one held is one row, loaded."""
    jobs._ensure(db)
    held = [{"name": "Kraken: blla", "kind": "Kraken", "memory_bytes": 1}]
    installed = [("Kraken", "blla"), ("Kraken", "catmus"), ("MLX", "Chandra-OCR")]

    found = {(m["place"], m["provider"], m["name"]): m
             for m in activity_models.models(db, held=held, installed=installed)}

    assert found[("this-mac", "Kraken", "blla")]["loaded"], "held and installed: one row, loaded"
    assert not found[("this-mac", "Kraken", "catmus")]["loaded"]
    assert not found[("this-mac", "MLX", "Chandra-OCR")]["loaded"]
    assert sum(1 for key in found if key[1] == "Kraken" and key[2] == "blla") == 1


def test_every_place_set_up_is_listed_used_or_not(app_db):
    """WHY (owner 2026-11-16): the places work can run (this Mac, another Mac, a cluster, the cloud) are in the tree
    before anything ran there: another Mac by its address, a cluster by its name, each cloud provider set up."""
    from fichero_server.models import Provider, ProviderType

    app_db.save_provider(Provider(id="p-remote", name="Studio", provider_type=ProviderType("ollama"),
                                  api_base="http://studio.example:11434"))
    app_db.save_provider(Provider(id="p-here", name="Here", provider_type=ProviderType("lmstudio"),
                                  api_base="http://127.0.0.1:1234"))
    app_db.save_provider(Provider(id="p-cloud", name="Claude", provider_type=ProviderType("anthropic")))
    app_db.set_setting("hpc.clusters", json.dumps({"acenet": {"cluster_id": "acenet", "name": "ACENET"}}))

    listed = [(p["place"], p["provider"]) for p in activity_models.places()]

    assert listed[0] == ("this-mac", "This Mac"), "this Mac first, always"
    assert ("remote", "studio.example") in listed, "another Mac by its address"
    assert ("remote", "ACENET") in listed, "a cluster by its name"
    assert ("cloud", "Anthropic") in listed
    assert not any(provider == "127.0.0.1" for _place, provider in listed), "a server on this Mac is not another Mac"
    order = [place for place, _provider in listed]
    assert order == sorted(order, key=activity_models.PLACES.index)


def test_the_route_answers_the_list(client, db, monkeypatch):
    monkeypatch.setattr(activity_models, "installed_on_this_mac", lambda: [])  # never what this Mac has installed
    jobs._ensure(db)
    _job(db, "k1", kind="kraken-lines", model="kraken:blla", state="running")
    answer = client.get("/api/activity/models")
    assert answer.status_code == 200, answer.text
    assert any(m["provider"] == "Kraken" for m in answer.json()["models"])
    assert answer.json()["places"][0] == {"place": "this-mac", "provider": "This Mac", "account": "ready", "egress": "this-mac",
                                              "calls_in_flight": None, "calls_cap": None, "credit": None, "probe": None}


def test_this_mac_is_measured_or_says_it_is_not(client, db, monkeypatch):
    """`activity.resources.everything-measured`: this Mac's memory used of its total, its processor's load and each lane's
    jobs running of its width; what nothing measures is null, never 0."""
    jobs._ensure(db)
    registered = next(kind for kind, k in jobs.KINDS.items() if k.lane == "network") if any(
        k.lane == "network" for k in jobs.KINDS.values()) else None
    if registered:
        _job(db, "n1", kind=registered, model="anthropic:claude", state="running")

    mac = activity_models.this_mac(db, memory=(16 * 2**30, 25), load=4.0)

    assert mac["memory_total_bytes"] == 16 * 2**30 and mac["memory_used_bytes"] == 12 * 2**30
    assert mac["processor_percent"] is not None and mac["processor_percent"] > 0
    lanes = {lane["lane"]: lane for lane in mac["lanes"]}
    assert lanes["network"]["width"] == jobs.LANES["network"]
    if registered:
        assert lanes["network"]["busy"] == 1
    import os

    def no_load():
        raise OSError("not measured here")

    monkeypatch.setattr(os, "getloadavg", no_load)
    unmeasured = activity_models.this_mac(db, memory=(None, None))
    assert unmeasured["memory_used_bytes"] is None and unmeasured["processor_percent"] is None

    monkeypatch.setattr(activity_models, "installed_on_this_mac", lambda: [])  # never what this Mac has installed
    answer = client.get("/api/activity/models")
    assert answer.status_code == 200, answer.text
    assert answer.json()["this_mac"]["lanes"], "the lanes and their widths are always known"


def test_a_request_with_many_remote_calls_reads_the_provider_list_once(db, app_db, monkeypatch):
    """`call_key` is handed the provider hosts; a listing never reads the provider list per remote call (#6588)."""
    jobs._ensure(db)
    call = {"provider": "ollama", "model": "llama", "place": "own_machine", "input_tokens": 1, "output_tokens": 1}
    for i in range(5):
        _job(db, f"rc{i}", kind="describe", model="ollama:llama", state="done", detail=json.dumps({"usage": [call, call]}))
    reads = []
    original = app_db.list_providers
    monkeypatch.setattr(app_db, "list_providers", lambda: reads.append(1) or original())

    found = activity_models.models(db, held=[], installed=[])

    assert sum(m["calls_today"] for m in found if m["place"] == "remote") == 10
    assert len(reads) == 1


def test_a_loaded_kraken_and_yolo_model_are_listed_loaded_6745(db, monkeypatch):
    """#6745: with Kraken blla and the YOLO layout model in memory, the engine's held list names both, and the Models
    answer lists each as loaded on this Mac."""
    import sys

    from fichero_server.execution import models_held
    from fichero_server.llm import kraken_runtime, yolo_runtime

    jobs._ensure(db)
    monkeypatch.setitem(kraken_runtime._RESIDENT, "segment", ("blla", object()))
    monkeypatch.setitem(yolo_runtime._LOADED, "yolo-doclaynet-11n", object())
    monkeypatch.setitem(sys.modules, "fichero_server.llm.yolo_runtime", yolo_runtime)
    held = models_held.models_held()
    assert {"Kraken", "YOLO layout"} <= {h["kind"] for h in held}

    found = {(m["provider"], m["name"]): m for m in activity_models.models(db, held=held, installed=[])}
    assert found[("Kraken", "blla")]["loaded"] and found[("Kraken", "blla")]["place"] == "this-mac"
    assert found[("YOLO layout", "yolo-doclaynet-11n")]["loaded"]


def test_a_places_account_comes_from_a_probe_and_the_key_a_call_uses(app_db, monkeypatch):
    """`models.row.account-from-a-probe` (#5369, #4303, #5367): another Mac reads Not reachable when its probe refuses,
    a cloud provider reads Ready with an app-supplied key and Needs key without one; a cluster nothing probes is None."""
    from fichero_server.models import Provider, ProviderType
    from fichero_server.security import provider_keys

    app_db.save_provider(Provider(id="p-remote", name="Studio", provider_type=ProviderType("ollama"),
                                  api_base="http://studio.example:11434"))
    app_db.save_provider(Provider(id="p-cloud", name="Claude", provider_type=ProviderType("anthropic")))
    app_db.set_setting("hpc.clusters", json.dumps({"acenet": {"cluster_id": "acenet", "name": "ACENET"}}))
    monkeypatch.setattr("fichero_server.llm.get_api_key", lambda provider: provider_keys.supplied_api_key(provider))
    seen = []

    def refusing(url):
        seen.append(url)
        return False

    def account(listed, provider):
        return next(p["account"] for p in listed if p["provider"] == provider)

    provider_keys.forget_api_key("anthropic")
    listed = activity_models.places(probe=refusing)
    assert account(listed, "studio.example") == "not-reachable" and seen == ["http://studio.example:11434"]
    assert account(listed, "Anthropic") == "needs-key"
    assert account(listed, "ACENET") is None, "what nothing probes is None, never Ready"
    assert account(listed, "This Mac") == "ready"
    provider_keys.supply_api_key("anthropic", "sk-ant-test")
    try:
        assert account(activity_models.places(probe=lambda url: True), "Anthropic") == "ready"
        assert account(activity_models.places(probe=lambda url: True), "studio.example") == "ready"
    finally:
        provider_keys.forget_api_key("anthropic")


def test_unload_idle_models_frees_the_idle_and_keeps_a_model_with_a_page_in_flight(client, db, monkeypatch):
    """`models.row.what-unloading-gives-back` (#4987, #4999): the route calls `release_idle_models`, answers what it freed by
    name, and a Kraken reader with a page in flight is kept."""
    import sys
    import threading
    import types

    released = []
    runtime = types.SimpleNamespace(_RESIDENT={"catmus": object()}, _INFERENCE_LOCK=threading.Lock(),
                                    release_resident_models=lambda reason: released.append(reason))
    embeddings = types.SimpleNamespace(release_idle_embedders=lambda idle_seconds, reason: ["nomic-embed"])
    monkeypatch.setitem(sys.modules, "fichero_server.llm.kraken_runtime", runtime)
    monkeypatch.setitem(sys.modules, "fichero_server.db.embeddings", embeddings)
    monkeypatch.setattr(jobs, "_kraken_pages_in_flight", lambda: True)

    busy = client.post("/api/activity/models/unload-idle")
    assert busy.status_code == 200, busy.text
    assert busy.json()["freed"] == ["nomic-embed"] and released == [], "the idle embedder goes, the reading Kraken stays"

    monkeypatch.setattr(jobs, "_kraken_pages_in_flight", lambda: False)
    idle = client.post("/api/activity/models/unload-idle")
    assert idle.json()["freed"] == ["Kraken", "nomic-embed"] and released == ["memory is tight"]


def test_a_poll_checks_each_remote_mac_at_once_and_keeps_the_answer_for_a_while(app_db, monkeypatch):
    """The Models poll (every ten seconds) never waits on one Mac after another, and never re-checks an address inside its
    cache window (review of window-1)."""
    import threading
    import time

    import httpx
    from fichero_server.models import Provider, ProviderType

    for n in range(3):
        app_db.save_provider(Provider(id=f"p{n}", name=f"Mac{n}", provider_type=ProviderType("ollama"),
                                      api_base=f"http://mac{n}.example:11434"))
    calls = []
    gate = threading.Barrier(3, timeout=5)

    def slow_get(url, timeout):
        calls.append(url)
        gate.wait()  # all three must be in flight together, else the barrier times out
        raise httpx.ConnectError("asleep")

    monkeypatch.setattr(httpx, "get", slow_get)
    activity_models._reach_cache.clear()
    started = time.monotonic()
    listed = activity_models.places()
    assert [p["account"] for p in listed if p["place"] == "remote"] == ["not-reachable"] * 3
    assert len(calls) == 3 and time.monotonic() - started < 4
    activity_models.places()
    assert len(calls) == 3, "the second poll reads the cached answers"
    activity_models._reach_cache.clear()


def _entry(model_id, *, disk=None, weights=0, licence=None):
    from fichero_server.llm.local_model_facts import LocalModelCatalogEntry

    return LocalModelCatalogEntry(provider_type="omlx", model_id=model_id, display_name=model_id, installed=True,
                                  disk_usage_bytes=disk, download_size_bytes=weights, license_label=licence)


def test_an_installed_model_says_its_size_licence_and_whether_it_fits_with_memory_injected(db):
    """`models.window.one-list`, `models.row.fits-here` (#6588, #5221, #4987): size on disk and licence from the catalogue
    entry; "yes" under the comfortable share of the injected memory, "no" over its ceiling naming the loaded model whose
    unloading frees memory; "—" (None) for what nothing measures."""
    jobs._ensure(db)
    gib = 2**30
    installed = [("MLX", "small", _entry("small", disk=gib, weights=gib, licence="Apache-2.0")),
                 ("MLX", "huge", _entry("huge", disk=40 * gib, weights=40 * gib)),
                 ("MLX", "unsized", _entry("unsized"))]
    held = [{"name": "nomic-embed", "kind": "search embedder", "memory_bytes": 3 * gib}]

    found = {m["name"]: m for m in activity_models.models(db, held=held, installed=installed, physical_memory=16 * gib)}

    assert found["small"]["size_bytes"] == gib and found["small"]["licence"] == "Apache-2.0"
    assert found["small"]["fits_here"] == "yes" and found["small"]["needs_bytes"] > gib
    assert found["huge"]["fits_here"] == "no" and found["huge"]["fits_note"]
    assert found["huge"]["unload_to_fit"] == ["nomic-embed"]
    assert found["unsized"]["fits_here"] is None and found["unsized"]["size_bytes"] is None
    assert found["nomic-embed"]["fits_here"] is None, "a model nothing sizes is not guessed"


def test_a_failure_today_and_the_work_in_flight_ride_on_the_model(db):
    """`models.row.using-now-and-last-failed` (#6588, #6354): the newest failed job's row words and its fix button sit on
    its model; the kinds of the jobs running on it are `using_now`; a model with neither says so with null and []."""
    jobs._ensure(db)
    _job(db, "f0", kind="kraken-lines", model="kraken:blla", state="failed", minutes_ago=30)
    _job(db, "f1", kind="kraken-lines", model="kraken:blla", state="failed", minutes_ago=10)
    db.execute("UPDATE jobs SET reason = 'No credit at the provider' WHERE id = 'f0'")
    db.execute("UPDATE jobs SET reason = ? WHERE id = 'f1'", ["Model failed to load"])
    _job(db, "r1", kind="describe", model="anthropic:claude-sonnet", state="running")

    found = {m["name"]: m for m in activity_models.models(db, held=[], installed=[])}

    failed = found["blla"]["last_failed"]
    assert failed["words"] == "Model failed to load", "the newest failure, not the first"
    assert set(failed) == {"words", "kind", "button", "at"}
    assert found["blla"]["using_now"] == []
    assert found["claude-sonnet"]["using_now"] == ["describe"] and found["claude-sonnet"]["last_failed"] is None


def test_a_cloud_model_carries_its_places_account(db):
    """`models.row.account-from-a-probe` (#6588): a cloud model's Account is its provider row's, from the one probe."""
    jobs._ensure(db)
    call = {"provider": "anthropic", "model": "claude-sonnet", "place": "provider", "input_tokens": 1, "output_tokens": 1}
    _job(db, "c1", kind="describe", model="anthropic:claude-sonnet", state="done", detail=json.dumps({"usage": [call]}))
    accounts = {("cloud", "Anthropic"): "needs-key"}

    found = {m["name"]: m for m in activity_models.models(db, held=[], installed=[], accounts=accounts)}
    assert found["claude-sonnet"]["account"] == "needs-key"
    plain = {m["name"]: m for m in activity_models.models(db, held=[], installed=[])}
    assert plain["claude-sonnet"]["account"] is None


def test_this_macs_load_is_capped_at_all_cores_and_fichero_share_is_measured(db, monkeypatch):
    """The load is the Mac's, as a share of all its cores, never above 100; `fichero_bytes` is the engine tree's own RSS."""
    from fichero_server.core import background_compute

    monkeypatch.setattr(background_compute, "host_cpu_count", lambda: 8)
    assert activity_models.this_mac(db, load=4.0, fichero=1)["processor_percent"] == 50.0
    over = activity_models.this_mac(db, load=18.8, fichero=5 * 2**20)  # 235% of 8 cores
    assert over["processor_percent"] == 100.0
    assert over["fichero_bytes"] == 5 * 2**20
    if sys.platform == "darwin":
        own = activity_models.fichero_resident_bytes()
        assert own is not None and own > 10 * 2**20, "a running engine holds more than 10 MB"
        child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            assert activity_models.fichero_resident_bytes() > own, "a child process is counted"
        finally:
            child.kill()
            child.wait()


def test_this_mac_names_its_gpu_or_says_it_is_not_measured(db):
    """`models.window.one-list`: This Mac's GPU, read once; None when nothing names it."""
    assert activity_models.this_mac(db, memory=(None, None), gpu="Apple M1 GPU")["gpu"] == "Apple M1 GPU"
    assert activity_models.this_mac(db, memory=(None, None), gpu="")["gpu"] is None


def test_the_route_answers_the_new_columns(client, db, monkeypatch):
    """The route's answer carries each new field (the schema keeps them), places' account reaching the model rows."""
    jobs._ensure(db)
    monkeypatch.setattr(activity_models, "installed_on_this_mac",
                        lambda: [("MLX", "small", _entry("small", disk=2**30, weights=2**30))])
    row = next(m for m in client.get("/api/activity/models").json()["models"] if m["name"] == "small")
    assert row["size_bytes"] == 2**30
    assert {"fits_here", "needs_bytes", "fits_note", "unload_to_fit", "account", "licence", "using_now",
            "last_failed"} <= set(row)
    assert "gpu" in client.get("/api/activity/models").json()["this_mac"]


def test_a_places_egress_comes_from_its_address_not_its_provider_type(app_db, monkeypatch):
    """`models.place.egress-from-the-address` (#5582): a server off this Mac is "your machine" whatever the runtime it
    speaks, a cloud provider is the provider's, a cluster the institution's, this Mac stays."""
    from fichero_server.models import Provider, ProviderType

    app_db.save_provider(Provider(id="p-remote", name="Studio", provider_type=ProviderType("ollama"),
                                  api_base="http://studio.example:11434"))
    app_db.save_provider(Provider(id="p-here", name="Local", provider_type=ProviderType("ollama"),
                                  api_base="http://localhost:11434"))
    app_db.save_provider(Provider(id="p-cloud", name="Claude", provider_type=ProviderType("anthropic")))
    app_db.set_setting("hpc.clusters", json.dumps({"acenet": {"cluster_id": "acenet", "name": "ACENET"}}))
    listed = activity_models.places(probe=lambda url: True)
    egress = {p["provider"]: p["egress"] for p in listed}
    assert egress["studio.example"] == "own-machine"
    assert egress["Anthropic"] == "provider"
    assert egress["ACENET"] == "institution"
    assert egress["This Mac"] == "this-mac"
    assert "Local" not in egress and "localhost" not in egress, "a server on this Mac is This Mac, not a place of its own"


def test_a_cloud_place_says_its_calls_in_flight_and_the_credit_a_failure_named(db, app_db, monkeypatch):
    """`models.row.credit-and-limits` (#6675): a cloud provider's place carries the calls in flight of its cap and, after a
    no-credit failure on one of its models today, that failure's words and fix button; a place with none says null."""
    from fichero_server.models import Provider, ProviderType
    from fichero_server.workflows import circuit_breaker

    app_db.save_provider(Provider(id="p-cloud", name="Claude", provider_type=ProviderType("anthropic")))
    app_db.save_provider(Provider(id="p-or", name="OR", provider_type=ProviderType("openrouter")))
    monkeypatch.setattr("fichero_server.llm.get_api_key", lambda provider: "key")
    monkeypatch.setattr(circuit_breaker, "calls_in_flight", lambda p: 2 if p == "anthropic" else 0)
    monkeypatch.setattr(circuit_breaker, "provider_cap", lambda p: 3)
    jobs._ensure(db)
    call = {"provider": "anthropic", "model": "claude-sonnet", "place": "provider", "input_tokens": 1, "output_tokens": 1}
    _job(db, "c1", kind="describe", model="anthropic:claude-sonnet", state="failed", detail=json.dumps({"usage": [call]}))
    db.execute("UPDATE jobs SET reason = 'Out of credit at Anthropic' WHERE id = 'c1'")

    listed = activity_models.places(probe=lambda url: True)
    activity_models.add_credit(listed, activity_models.models(db, held=[], installed=[]))
    place = {p["provider"]: p for p in listed}

    assert place["Anthropic"]["calls_in_flight"] == 2 and place["Anthropic"]["calls_cap"] == 3
    assert place["Anthropic"]["credit"]["kind"] == "no-credit" and place["Anthropic"]["credit"]["words"]
    assert place["OpenRouter"]["credit"] is None
    assert place["This Mac"]["calls_cap"] is None and place["This Mac"]["credit"] is None


def test_hugging_face_jobs_is_a_place_with_its_tokens_state(app_db, monkeypatch):
    """`models.place.hf-jobs` (#5398, #5740): Hugging Face Jobs is a cloud place whose account is its token's state."""
    monkeypatch.setattr("fichero_server.llm.get_api_key", lambda provider: "hf_x" if provider == "huggingface" else None)
    found = next(p for p in activity_models.places(probe=lambda url: True) if p["provider"] == "Hugging Face Jobs")
    assert (found["place"], found["account"], found["egress"]) == ("cloud", "ready", "provider")
    monkeypatch.setattr("fichero_server.llm.get_api_key", lambda provider: None)
    found = next(p for p in activity_models.places(probe=lambda url: True) if p["provider"] == "Hugging Face Jobs")
    assert found["account"] == "needs-key"


def test_a_trained_model_is_a_row_under_this_mac_with_its_ground_truth_counts(client, db, monkeypatch):
    """`models.trained.are-rows`, `models.ground-truth.counts` (#5439, #5119): a model trained in this project is a
    "Trained here" row of the answer with its held-out scores, where it can run and the ground truth it learned from; a
    set the card does not count says null, never 0."""
    node = {"id": "kraken-trained-j1", "name": "Letters", "kind": "kraken-reader", "trained_at": "2026-11-20T10:00:00Z",
            "trained_where": "this-mac", "scores": {"cer": {"strict": 0.04}, "pages": 12}, "size_bytes": 5,
            "runs_on": [{"build": "kraken", "runs_on": "this Mac", "here": True}], "may_publish": False,
            "training_set": {"pages": 40, "lines": 900, "lines_checked_by_a_person": 300, "held_out_pages": 8},
            "lives": "project"}
    bare = node | {"id": "fichero-trained/b", "name": "B", "training_set": None, "scores": None}
    monkeypatch.setattr("fichero_server.training.model_nodes.model_nodes", lambda database: [node, bare])
    monkeypatch.setattr(activity_models, "installed_on_this_mac", lambda: [])

    trained = {t["id"]: t for t in client.get("/api/activity/models").json()["trained"]}

    row = trained["kraken-trained-j1"]
    assert row["name"] == "Letters" and row["place"] == "this-mac" and row["section"] == "Trained here"
    assert row["scores"]["cer"] == {"strict": 0.04} and row["not_for_release"] is True
    assert row["ground_truth"] == {"pages": 40, "lines": 900, "lines_checked_by_a_person": 300, "held_out_pages": 8}
    assert trained["fichero-trained/b"]["ground_truth"] is None and trained["fichero-trained/b"]["scores"] is None


def test_the_trained_models_are_read_once_a_minute_not_on_every_poll(db, monkeypatch):
    """A poll every ten seconds must not read every trained card and walk every build each time: one library's trained
    rows are kept for a minute, and read again after it."""
    reads = []
    monkeypatch.setattr("fichero_server.training.model_nodes.model_nodes", lambda database: reads.append(1) or [])
    clock = [1000.0]
    monkeypatch.setattr(activity_models.time, "monotonic", lambda: clock[0])
    activity_models._trained_cache.clear()

    activity_models.trained_rows(db)
    clock[0] += 10
    activity_models.trained_rows(db)
    assert len(reads) == 1
    clock[0] += 61
    activity_models.trained_rows(db)
    assert len(reads) == 2


def test_an_installed_row_says_the_type_and_id_the_delete_and_download_routes_take_6588(db):
    """`models.manage.*` (#6588): the window addresses Delete on an installed row by the local-models routes' model_type and
    model_id; a row that is not installed (a cloud model) carries neither."""
    jobs._ensure(db)
    found = {(m["provider"], m["name"]): m for m in activity_models.models(
        db, held=[], installed=[("Kraken", "blla"), ("MLX", "Chandra-OCR")])}

    assert (found[("Kraken", "blla")]["model_type"], found[("Kraken", "blla")]["model_id"]) == ("kraken", "blla")
    assert (found[("MLX", "Chandra-OCR")]["model_type"], found[("MLX", "Chandra-OCR")]["model_id"]) == ("omlx", "Chandra-OCR")
    _job(db, "j1", kind="read-a-line", model="openai:gpt-x", state="done")
    cloud = [m for m in activity_models.models(db, held=[], installed=[]) if m["place"] == "cloud"]
    assert cloud and all(m["model_type"] is None and m["model_id"] is None for m in cloud)


def test_apple_intelligence_is_a_provider_and_a_model_on_a_mac_that_has_it(db):
    """`models.window.providers-and-models-in-the-sidebar` (#6588): the on-device model is a This Mac row under its own
    provider when the engine can run it, and no row when it cannot."""
    jobs._ensure(db)
    on = {(m["place"], m["provider"], m["name"]): m
          for m in activity_models.models(db, held=[], installed=[], apple_intelligence=True)}
    row = on[("this-mac", "Apple Intelligence", "Foundation Models")]
    assert not row["loaded"] and row["licence"] == "Apple" and row["account"] is None
    off = activity_models.models(db, held=[], installed=[], apple_intelligence=False)
    assert not [m for m in off if m["provider"] == "Apple Intelligence"]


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


# --- folded from test_models_window_engine_6588.py ---
# `models.manage.load-and-unload` (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): ONE model is
# loaded or unloaded by its id in the models answer, with the reason when it cannot be.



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


# --- folded from test_providers_models_window_6588.py ---
# The engine's side of the Models & Cluster window (#6588, docs/contributor_manual/specs/ui/models-and-compute-window.md): what the add sheet, the
# provider page and the sidebar read from `/api/providers`, `/api/providers/catalog` and the key route.



@pytest.fixture(autouse=True)
def use_test_app_db(app_db):
    from fichero_server.api.main import app

    app.dependency_overrides[get_app_database] = lambda: app_db
    provider_status._STATE.clear()
    yield
    app.dependency_overrides.pop(get_app_database, None)
    provider_status._STATE.clear()


def _catalog(client) -> dict:
    return {i["type"]: i for i in client.get("/api/providers/catalog").json()["items"]}


def test_local_servers_say_they_take_an_address_and_its_default(client):
    catalog = _catalog(client)
    assert catalog["ollama"]["takes_api_base"] is True
    assert catalog["ollama"]["default_api_base"] == "http://localhost:11434/v1"
    assert catalog["lmstudio"]["default_api_base"] == "http://localhost:1234/v1"
    assert catalog["omlx"]["takes_api_base"] is True
    assert catalog["openai"]["takes_api_base"] is False
    assert catalog["openai"]["default_api_base"] is None


def test_the_default_address_is_the_one_calls_use():
    from fichero_server.llm import _OPENAI_COMPATIBLE_BASE_URLS
    from fichero_server.llm.providers import PROVIDERS

    for ptype in (ProviderType.ollama, ProviderType.lmstudio, ProviderType.omlx):
        assert _OPENAI_COMPATIBLE_BASE_URLS[ptype.value] == PROVIDERS[ptype].default_api_base


def test_catalog_entries_carry_a_price_and_one_line_of_what_it_does(client):
    catalog = _catalog(client)
    for entry in catalog.values():
        assert entry["what_it_does"]
        assert "price_per_mtok_in" in entry and "price_per_mtok_out" in entry
    assert catalog["ollama"]["price_per_mtok_in"] is None  # local: no listed price
    priced = [e for e in catalog.values() if e["price_per_mtok_in"] is not None]
    assert priced, "a cloud provider's default model has a listed price"
    assert all(e["price_per_mtok_out"] is not None and e["price_per_mtok_in"] >= 0 for e in priced)


def test_the_single_catalog_entry_has_the_same_fields(client):
    one = client.get("/api/providers/catalog/ollama").json()
    assert one["takes_api_base"] is True and one["what_it_does"]


def test_key_route_declares_its_400_404_and_503_with_a_detail():
    from fichero_server.api.main import app

    responses = app.openapi()["paths"]["/api/providers/{provider_type}/api-key"]["post"]["responses"]
    for code in ("400", "404", "503"):
        schema = responses[code]["content"]["application/json"]["schema"]
        assert schema["$ref"].endswith("/ProviderKeyError"), code
    body = app.openapi()["components"]["schemas"]["ProviderKeyError"]
    assert body["required"] == ["detail"] and body["properties"]["detail"]["type"] == "string"


def test_a_bad_key_answers_400_with_detail_and_an_unknown_provider_404(client):
    assert "detail" in client.post("/api/providers/openai/api-key", json={"api_key": "x"}).json()
    r = client.post("/api/providers/no-such/api-key", json={"api_key": "x"})
    assert r.status_code == 404 and isinstance(r.json()["detail"], str)


def test_spend_is_booked_per_provider_and_survives_a_month(tmp_path):
    from datetime import datetime, timezone

    lib = str(tmp_path / "p.fichero")
    may, june = datetime(2026, 5, 3, tzinfo=timezone.utc), datetime(2026, 6, 3, tzinfo=timezone.utc)
    spend._book(lib, 1.5, may, provider="openai")
    spend._book(lib, 0.5, may, provider="anthropic")
    spend._book(lib, 2.0, june, provider="OpenAI")
    spend._book(lib, 0.25, june)  # no provider: the project's totals only
    assert spend._by_provider(lib, "openai", june) == (2.0, 3.5)
    assert spend._by_provider(lib, "anthropic", june) == (0.0, 0.5)
    assert spend._by_provider(lib, "groq", june) == (0.0, 0.0)
    assert spend.total_booked_usd(lib) == pytest.approx(4.25)


def test_providers_answer_carries_spend_and_the_cloud_flag(client, app_db, tmp_path, monkeypatch):
    app_db.save_provider(Provider(name="OpenAI", provider_type=ProviderType.openai, enabled=True))
    lib = str(tmp_path / "p.fichero")
    spend._book(lib, 1.25, provider="openai")
    monkeypatch.setattr("fichero_server.llm.egress.current_library", lambda: lib)
    monkeypatch.setattr("fichero_server.llm.egress.project_allows_leaving", lambda library: library == lib)

    body = client.get("/api/providers").json()
    row = next(i for i in body["items"] if i["provider_type"] == "openai")
    assert row["spend_usd_this_month"] == pytest.approx(1.25) and row["spend_usd_total"] == pytest.approx(1.25)
    assert body["cloud_allowed"] is True


def test_with_no_project_open_spend_and_the_cloud_flag_are_null(client, app_db, monkeypatch):
    monkeypatch.setattr("fichero_server.llm.egress.current_library", lambda: None)
    app_db.save_provider(Provider(name="OpenAI", provider_type=ProviderType.openai, enabled=True))
    body = client.get("/api/providers").json()
    row = next(i for i in body["items"] if i["provider_type"] == "openai")
    assert row["spend_usd_this_month"] is None and row["spend_usd_total"] is None
    assert body["cloud_allowed"] is None


def test_a_402_badges_needs_credit_a_429_over_limit_and_an_answer_clears_it(client, app_db):
    app_db.save_provider(Provider(name="OpenAI", provider_type=ProviderType.openai, enabled=True))
    app_db.save_provider(Provider(name="Groq", provider_type=ProviderType.groq, enabled=True))

    def flags(ptype):
        row = next(i for i in client.get("/api/providers").json()["items"] if i["provider_type"] == ptype)
        return row["needs_credit"], row["over_limit"]

    assert flags("openai") == (False, False)
    provider_status.note_refused("openai", 402, "Payment required")
    provider_status.note_refused("groq", 429, "Too many requests")
    assert flags("openai") == (True, False)
    assert flags("groq") == (False, True)
    provider_status.note_refused("groq", 400, "insufficient_quota: you exceeded your current quota")
    assert flags("groq") == (True, False)

    provider_status.note_answered("openai")
    assert flags("openai") == (False, False)


def test_a_quota_refusal_from_a_call_sets_the_state_and_a_recorded_answer_clears_it():
    from fichero_server.llm import LLMConfig, ProviderQuotaError, _raise_provider_quota_error, _record_usage

    class Refused(Exception):
        status_code = 402

    config = LLMConfig(provider="openrouter", model="m")
    with pytest.raises(ProviderQuotaError):
        _raise_provider_quota_error(config, Refused("out of credits"))
    assert provider_status.state_of("openrouter") == provider_status.NEEDS_CREDIT

    _record_usage("openrouter", "m", "chat", input_tokens=1, output_tokens=1, total_tokens=2)
    assert provider_status.state_of("openrouter") is None


def test_a_new_key_clears_the_badge():
    from fichero_server.security.provider_keys import forget_api_key, supply_api_key

    provider_status.note_refused("openai", 402, "")
    supply_api_key("openai", "sk-test-key-123456789012345678901234")
    try:
        assert provider_status.state_of("openai") is None
    finally:
        forget_api_key("openai")


@pytest.fixture
def lists(monkeypatch):
    calls = []

    def fetcher(provider, models):
        async def fetch():
            cached = provider_models._live_cache_get(provider)
            if cached is not None:
                return cached
            calls.append(provider)
            provider_models._live_cache_put(provider, models)
            return models
        return fetch

    monkeypatch.setattr(provider_models, "_LIVE_CATALOG_FETCHERS", {
        "openrouter": fetcher("openrouter", [{"model_id": "anthropic/claude-sonnet", "full_name": "Claude Sónnet"}]),
        "anthropic": fetcher("anthropic", [{"model_id": "claude-haiku", "full_name": "Claude Haiku", "supports_vision": True}]),
        "openai": fetcher("openai", [{"model_id": "gpt-x"}]),
    })
    monkeypatch.setattr(provider_models, "get_api_key", lambda p: "k" if p == "anthropic" else None)
    provider_models._live_catalog_cache.clear()
    yield calls
    provider_models._live_catalog_cache.clear()


def test_search_filters_every_word_ignoring_case_and_accents(client, lists):
    got = client.get("/api/providers/search/cloud-models", params={"q": "CLAUDE sonnet"}).json()
    assert [(h["provider_type"], h["model_id"]) for h in got["items"]] == [("openrouter", "anthropic/claude-sonnet")]
    both = client.get("/api/providers/search/cloud-models", params={"q": "claude"}).json()
    assert both["count"] == 2


def test_a_provider_with_no_key_is_skipped_by_name_and_a_failing_one_is_named(client, lists, monkeypatch):
    got = client.get("/api/providers/search/cloud-models").json()
    assert got["skipped"] == ["openai"] and got["errors"] == {}

    async def boom():
        raise RuntimeError("HTTP 500")

    monkeypatch.setitem(provider_models._LIVE_CATALOG_FETCHERS, "anthropic", boom)
    got = client.get("/api/providers/search/cloud-models").json()
    assert got["errors"] == {"anthropic": "RuntimeError: HTTP 500"} and got["count"] == 1


def test_the_lists_are_kept_until_a_refresh_asks_again(client, lists):
    client.get("/api/providers/search/cloud-models")
    client.get("/api/providers/search/cloud-models", params={"q": "x"})
    assert sorted(lists) == ["anthropic", "openrouter"]
    client.get("/api/providers/search/cloud-models", params={"refresh": "true"})
    assert sorted(lists) == ["anthropic", "anthropic", "openrouter", "openrouter"]
