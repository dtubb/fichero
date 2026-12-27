"""The per-step recorder (`recipe_step_harness`, #8267): one run through the public routes leaves one row of numbers per
step, and the same measured block twice counts the same SQL, cloud calls and tokens."""
# ruff: noqa: F811 -- pytest fixtures imported from the sibling tests are named as test arguments
from __future__ import annotations

import perf_ratchet
import recipe_step_harness as harness

import fichero_server.llm as llm

from tests.unit.recipes.test_find_regions_inside_page import REGIONS
from tests.unit.recipes.test_prepare_answers_per_folder import PREP, SPLIT
from tests.unit.recipes.test_prepare_images_step import _faded_and_clear
from tests.unit.recipes.test_recipe_execution_to_spec import (  # noqa: F401  (fixtures)
    _finished,
    _recipe,
    _save,
    _start,
    engine,
    pages,
)

LINES = {"id": "lines", "job": "find-lines", "model": {"kraken": "blla", "kraken_version": "bundled"}}
LEAVE = {"id": "leave", "job": "leave-out", "model": {"builtin": "leave-out-rules"}}
STEPS = [SPLIT, PREP, REGIONS, LINES, LEAVE]
COUNTED = ("sql", "cloud_calls", "input_tokens", "output_tokens")


def _one_run(client, db, pages, tmp_path, monkeypatch, caplog) -> list[dict]:
    rows = harness.record_steps(monkeypatch)
    _faded_and_clear(db, pages, tmp_path)  # written pages: the 32 px fixture pages are hidden as blank
    _save(client, _recipe(tmp_path, *STEPS))
    run = _finished(client, _start(client))
    why = [(s["steps"], s["state"], str(s.get("why"))[:160]) for s in run["steps"]]
    failed = [r.getMessage()[:200] for r in caplog.records if " failed for " in r.getMessage()]  # the tools' own reasons
    assert run["state"] == "done", (failed, why)
    return rows


def test_harness_records_deterministic_metrics_for_prepare_split_regions_lines_leave_out(
        client, db, pages, tmp_path, engine, monkeypatch, with_material, caplog):
    first = _one_run(client, db, pages, tmp_path, monkeypatch, caplog)
    by_step = {row["step"]: row for row in first}
    assert {s["id"] for s in STEPS} <= set(by_step), sorted(by_step)
    for step in STEPS:
        row = by_step[step["id"]]
        assert set(harness.ROW_KEYS) <= set(row), row
        assert row["job"] == step["job"] and row["state"] == "done", row
        assert all(isinstance(row[k], int) and row[k] >= 0 for k in COUNTED), row
        assert row["wall_s"] >= 0 and row["cpu_s"] >= 0, row

    # The counted numbers are the run's own, not the clock's: the same block measured twice counts the same.
    def block():
        with perf_ratchet.step_metrics() as m:
            for _ in range(3):
                db.execute_fetchall("SELECT 1")
            llm._usage_collector.get().append({"provider": "openai", "input_tokens": 7, "output_tokens": 2})
            llm._usage_collector.get().append({"provider": "kraken", "input_tokens": 0, "output_tokens": 0})
        return {k: getattr(m, k) for k in COUNTED}

    once = block()
    assert once["sql"] >= 3 and (once["cloud_calls"], once["input_tokens"], once["output_tokens"]) == (1, 7, 2), once
    assert block() == once


def test_a_threaded_step_is_counted_on_its_own_cursor(db):
    """make-a-vector and find-regions run their statements on worker threads and cursors of their own; the recorder
    counts them without swapping `db.conn`."""
    import threading

    connection = db.conn
    with perf_ratchet.step_metrics() as m:
        worker = threading.Thread(target=lambda: db.conn.cursor().execute("SELECT 1").fetchall())
        worker.start()
        worker.join()
        db.execute_fetchall("SELECT 1")
    assert db.conn is connection and m.sql >= 2, m.sql
