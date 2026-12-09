"""The embedder and Kraken are never loaded together (owner rule 2026-11-19): one releases the other, or the work waits."""
import pytest

from fichero_server.db import embed_process, embeddings
from fichero_server.execution.throttle import MemoryShortError
from fichero_server.llm import kraken_runtime


class _Embedder:
    closed = False

    def close(self):
        self.closed = True


@pytest.fixture
def clean(monkeypatch):
    monkeypatch.setattr(embeddings, "_EMBEDDER_CACHE", {})
    monkeypatch.setattr(embeddings, "_EMBEDDER_IN_USE", {})
    monkeypatch.setattr(embeddings, "_EMBEDDER_LAST_USE", {})
    monkeypatch.setattr(kraken_runtime, "_RESIDENT", {})
    monkeypatch.setattr(kraken_runtime, "_a_run_has_pages_in_flight", lambda: False)
    monkeypatch.setattr(embeddings, "_LOAD_FAILURES", {})
    monkeypatch.setattr(embed_process, "in_process", lambda: True)


def test_kraken_loading_releases_an_idle_embedder(clean):
    held = _Embedder()
    embeddings._EMBEDDER_CACHE["m"] = held
    kraken_runtime._resident_locked("segment", "blla", lambda: object())
    assert held.closed and "m" not in embeddings._EMBEDDER_CACHE


def test_kraken_loading_waits_while_an_embed_holds_the_embedder(clean, monkeypatch):
    monkeypatch.setattr(kraken_runtime, "EMBED_FINISH_WAIT_SECONDS", 0.0)
    held = _Embedder()
    embeddings._EMBEDDER_CACHE["m"] = held
    embeddings._EMBEDDER_IN_USE["m"] = 1
    with pytest.raises(MemoryShortError):
        kraken_runtime._resident_locked("segment", "blla", lambda: pytest.fail("loaded beside the embedder"))
    assert not held.closed and not kraken_runtime._RESIDENT


def test_the_embedder_loading_releases_resident_kraken(clean, monkeypatch):
    kraken_runtime._RESIDENT["segment"] = ("blla", object())
    loaded = []
    monkeypatch.setattr(embed_process, "load_text_embedding", lambda *a: loaded.append(not kraken_runtime._RESIDENT) or _Embedder())
    embeddings._get_shared_embedder("m", "/nowhere")
    assert loaded == [True]


def test_the_embedder_waits_while_a_kraken_page_runs(clean, monkeypatch):
    kraken_runtime._RESIDENT["segment"] = ("blla", object())
    monkeypatch.setattr(kraken_runtime, "_a_run_has_pages_in_flight", lambda: True)
    monkeypatch.setattr(embed_process, "load_text_embedding", lambda *a: pytest.fail("loaded beside Kraken"))
    with pytest.raises(MemoryShortError):
        embeddings._get_shared_embedder("m", "/nowhere")
    assert kraken_runtime._RESIDENT


def test_the_embedder_waits_while_the_page_gate_is_held(clean, monkeypatch):
    kraken_runtime._RESIDENT["segment"] = ("blla", object())
    monkeypatch.setattr(embed_process, "load_text_embedding", lambda *a: pytest.fail("loaded beside Kraken"))
    assert kraken_runtime._INFERENCE_LOCK.acquire(blocking=False)
    try:
        with pytest.raises(MemoryShortError):
            embeddings._get_shared_embedder("m", "/nowhere")
    finally:
        kraken_runtime._INFERENCE_LOCK.release()


def test_a_kraken_load_and_an_embedder_load_at_once_do_not_deadlock(clean, monkeypatch):
    """A holds the page gate and loads a Kraken model (releasing the idle embedder); B loads the embedder meanwhile.
    B only tries the gate without waiting, so it raises `MemoryShortError`; neither thread waits on the other."""
    import threading

    embeddings._EMBEDDER_CACHE["m"] = _Embedder()
    kraken_runtime._RESIDENT["recognize"] = ("other", object())  # B sees Kraken resident
    monkeypatch.setattr(embed_process, "load_text_embedding", lambda *a: pytest.fail("loaded beside Kraken"))
    in_load, b_done = threading.Event(), threading.Event()
    outcome: dict[str, object] = {}

    def kraken_side():
        with kraken_runtime._INFERENCE_LOCK:
            def load():
                in_load.set()
                b_done.wait(5)  # the gate is held while the embedder thread runs
                return object()

            kraken_runtime._resident_locked("segment", "blla", load)
        outcome["a"] = "done"

    def embedder_side():
        in_load.wait(5)
        try:
            embeddings._get_shared_embedder("m", "/nowhere")
        except MemoryShortError:
            outcome["b"] = "short"
        finally:
            b_done.set()

    threads = [threading.Thread(target=kraken_side), threading.Thread(target=embedder_side)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(5)
    assert not any(thread.is_alive() for thread in threads), "a thread is stuck: deadlock"
    assert outcome == {"a": "done", "b": "short"}


def test_a_recipe_run_between_pages_keeps_kraken_and_the_embedder_waits_7187(clean, monkeypatch):
    """No embedding during a recipe run (#7187): with no page inside the gate but a run going, the reader stays loaded, the
    embedder is never loaded; once the run ends the embedder loads once and Kraken is released once."""
    from fichero_server.execution import jobs, runner

    monkeypatch.setattr(kraken_runtime, "_a_run_has_pages_in_flight", jobs._kraken_pages_in_flight)
    monkeypatch.setattr(runner, "_running_workflows", {"run-1": {"status": "running"}})
    reader = object()
    kraken_runtime._RESIDENT["recognize"] = ("m", reader)
    loads = []
    monkeypatch.setattr(embed_process, "load_text_embedding", lambda *a: loads.append(1) or _Embedder())
    for _ in range(20):  # twenty pages' worth of embeds asked between pages
        with pytest.raises(MemoryShortError):
            embeddings._get_shared_embedder("m", "/nowhere")
    assert not loads and kraken_runtime._RESIDENT["recognize"][1] is reader
    runner._running_workflows["run-1"]["status"] = "completed"
    embeddings._get_shared_embedder("m", "/nowhere")
    embeddings._get_shared_embedder("m", "/nowhere")
    assert loads == [1] and not kraken_runtime._RESIDENT


def test_a_hand_started_embed_with_no_run_going_runs_at_once_7187(clean, monkeypatch):
    from fichero_server.execution import jobs, runner

    monkeypatch.setattr(kraken_runtime, "_a_run_has_pages_in_flight", jobs._kraken_pages_in_flight)
    monkeypatch.setattr(runner, "_running_workflows", {"old": {"status": "paused"}, "done": {"status": "completed"}})
    kraken_runtime._RESIDENT["recognize"] = ("m", object())
    monkeypatch.setattr(embed_process, "load_text_embedding", lambda *a: _Embedder())
    embeddings._get_shared_embedder("m", "/nowhere")
    assert not kraken_runtime._RESIDENT


def test_kraken_loads_the_moment_an_embed_lets_go_of_the_embedder_7208(clean):
    """A page does not wait for the lane's next look (5 s) behind an embed that ends in a moment: it loads at once."""
    import threading
    import time

    held = _Embedder()
    embeddings._EMBEDDER_CACHE["m"] = held
    embeddings._EMBEDDER_IN_USE["m"] = 1
    threading.Timer(0.2, lambda: embeddings._EMBEDDER_IN_USE.pop("m")).start()
    began = time.monotonic()
    kraken_runtime._resident_locked("segment", "blla", lambda: "reader")
    assert time.monotonic() - began < 2.0
    assert held.closed and kraken_runtime._RESIDENT["segment"][1] == "reader"
