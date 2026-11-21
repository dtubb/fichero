"""W14 (#6896): save Activity events right after opening a library with past runs. 2,000 runs and 20,000 events by default
(`FICHERO_PERF_RUNS=10000` for the 100,000-event library of the review); built with the W5 driver's own builder, in the test's
temporary folder. Budget 10 ms p95 (`speed.engine.writes-do-not-wait-on-housekeeping`)."""

from __future__ import annotations

import importlib.util
import os
import statistics
import time
from datetime import datetime
from pathlib import Path

import pytest

import fichero_server.api.main  # noqa: F401  (the app's own import order; importing db first is circular)

pytestmark = [pytest.mark.timing, pytest.mark.slow]

RUNS = int(os.environ.get("FICHERO_PERF_RUNS", "2000"))
SAVES = 200
_DRIVER = Path(__file__).resolve().parents[3] / "scripts" / "perf_activity_store_5645.py"


@pytest.mark.xfail(strict=True, reason="#6902: a small write waits behind the run-history tidy's transactions")
def test_an_event_saves_within_budget_while_the_tidy_runs(tmp_path):
    spec = importlib.util.spec_from_file_location("perf_activity_store_5645", _DRIVER)
    driver = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(driver)
    package = tmp_path / "Big.fichero"
    package.mkdir()
    driver.build(package / "fichero.duckdb", RUNS)

    from fichero_server.db.manager import db_manager
    from fichero_server.workflows.activity import get_activity_tracker
    from fichero_server.workflows.activity_types import Activity, ActivityLevel, ActivityType

    db = db_manager.get_database(package)
    store = get_activity_tracker(str(db.path)).store
    times = []
    for n in range(SAVES):
        started = time.perf_counter()
        store.save_now(Activity(id=f"perf-{n}", type=ActivityType.NODE_COMPLETED, level=ActivityLevel.INFO,
                                timestamp=datetime.now(), message="perf"))
        times.append((time.perf_counter() - started) * 1000)
    times.sort()
    p95 = times[int(len(times) * 0.95) - 1]
    print(f"\n[perf] event save: mean {statistics.mean(times):.1f} ms, p95 {p95:.1f} ms over {RUNS} runs")
    assert p95 <= 10, f"p95 {p95:.1f} ms after opening a library of {RUNS} runs; budget 10 ms"
