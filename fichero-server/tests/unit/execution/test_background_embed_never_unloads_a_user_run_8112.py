"""`runner.memory.background-embed-never-unloads-a-user-run` (#8112): a fake Kraken and a fake embedder share the lane's release
path (a switch from one heavy model to the other frees the loaded one); a hand-started Kraken run's embeds never trigger it."""
from __future__ import annotations

import sys
import threading
import time
import types

from fichero_server.execution import jobs, runner
from fichero_server.importers.derivatives import EMBED_KIND
from fichero_server.importers.embed_hold import release_held_embeds

pytest_plugins = ["tests._embed_hold_8112"]  # the shared fixtures (a conftest is a pinned file)

KRAKEN = "kraken:fake"


class _Lock:
    """Kraken's inference lock as the lane uses it: a lock that also says whether a page runs beside the asker."""

    def __init__(self):
        self._lock = threading.RLock()
        self.acquire, self.release = self._lock.acquire, self._lock.release

    def __enter__(self):
        return self._lock.__enter__()

    def __exit__(self, *exc):
        return self._lock.__exit__(*exc)

    def held_beside(self, _queued):
        return False


def test_with_a_fake_kraken_and_a_fake_embedder_under_a_small_budget_kraken_loads_once_and_the_embeds_run_after(db, app_db, monkeypatch, save_page):
    monkeypatch.setattr(jobs, "_scheduler", jobs._Scheduler())
    jobs.set_mode("automatic")
    monkeypatch.setenv("FICHERO_JOB_THROTTLE", "0")
    log: list[str] = []
    resident: dict[str, object] = {}
    # The budget holds one heavy model: loading the embedder (any run of an embed job) evicts Kraken through the lane's release.
    def evict(reason):
        if resident.pop("kraken", None) is not None:
            log.append("kraken-evicted")
    runtime = types.SimpleNamespace(_RESIDENT=resident, _INFERENCE_LOCK=_Lock(), release_resident_models=evict,
                                    pages_at_once=lambda _fast: 1)
    monkeypatch.setitem(sys.modules, "fichero_server.llm.kraken_runtime", runtime)
    monkeypatch.setitem(sys.modules, "fichero_server.db.embeddings", None)
    run = "run-8112b"

    def read_page(job_db, doc):
        if "kraken" not in resident:
            resident["kraken"] = object()
            log.append("kraken-loaded")
        log.append(f"kraken:{doc}")
        save_page(job_db, doc, run)  # the page's save collects its embed under the live run
        time.sleep(0.5)  # the gap between two pages, when an embed used to get in

    def embed(_db, doc):
        if "kraken" in resident:  # the embedder's load takes the budget Kraken's reader holds
            evict("budget")
        log.append(f"embed:{doc}")

    monkeypatch.setitem(jobs.KINDS, "kraken-fake", jobs.Kind(run=read_page, model=KRAKEN, lane="local-ml", name="Kraken"))
    monkeypatch.setitem(jobs.KINDS, EMBED_KIND, jobs.Kind(run=embed, model="embedder", lane="embed", name="Embed for search"))
    runner._running_workflows[run] = {"status": "running", "workflow_name": "Transcribe (Kraken)"}
    try:
        for doc in ("p1", "p2", "p3"):
            jobs.enqueue(db, "kraken-fake", doc)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline and sum(e.startswith("kraken:") for e in log) < 3:
            time.sleep(0.05)
        time.sleep(1.0)
        assert [e for e in log if e.startswith("embed") or e == "kraken-evicted"] == []  # nothing took Kraken's memory during the run
        runner._running_workflows[run]["status"] = "completed"
        assert release_held_embeds(run) == 3
        while time.monotonic() < deadline and sum(e.startswith("embed:") for e in log) < 3:
            time.sleep(0.05)
    finally:
        runner._running_workflows.pop(run, None)
    assert log.count("kraken-loaded") == 1  # loaded once for the whole run
    assert [e for e in log if e.startswith("kraken:")] == ["kraken:p1", "kraken:p2", "kraken:p3"]
    assert sorted(e for e in log if e.startswith("embed:")) == ["embed:p1", "embed:p2", "embed:p3"]
    assert max(i for i, e in enumerate(log) if e.startswith("kraken:")) < min(i for i, e in enumerate(log) if e.startswith("embed:"))  # the embeds ran after
