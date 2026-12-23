"""A run records its per-run bench metrics on the step (`recipes-run.speed.perf-record`, #8263): SQL statements a page, the
seconds a page took (p50, p95), model loads and the process tree's memory. Under a stub step: no model, no GPU."""
from __future__ import annotations

import time
from types import SimpleNamespace

import duckdb

from fichero_server.execution import jobs
from fichero_server.recipes import done, runner, step_memory


def _batch(monkeypatch, db, pages, *, bench):
    monkeypatch.setattr(jobs, "save_detail", lambda *a, **k: None)
    monkeypatch.setattr(done, "note_page_finished", lambda *a, **k: None)
    monkeypatch.setattr(done, "fold_noted", lambda *a, **k: None)
    monkeypatch.setattr(runner, "_step_pages", lambda *a, **k: (pages, {}, {p: "page" for p in pages}))
    for name in ("_blocked", "_await_downloads", "_after_the_step", "_recount_on_the_folder", "_beside"):
        monkeypatch.setattr(runner, name, lambda *a, **k: None)
    monkeypatch.setattr(runner, "_stop_asked", lambda *a: False)
    monkeypatch.setattr(runner, "_wait_out_a_pause", lambda *a: None)
    monkeypatch.setattr(runner, "_let_go_after_the_last_served_step", lambda *a: None)
    if bench:
        monkeypatch.setenv(step_memory.BENCH_ENV, "1")
    else:
        monkeypatch.delenv(step_memory.BENCH_ENV, raising=False)

    def read_pages(*a, **k):
        for page in pages:
            time.sleep(0.01)
            db.conn.execute("SELECT 1")
            db.conn.execute("SELECT 2")
            done.NOTES["job"](page)
        return "child", "done", None

    monkeypatch.setattr(runner, "_run_card", read_pages)
    totals = iter([(0, 0), (1, 0)])
    real = step_memory.StepMemory
    monkeypatch.setattr(step_memory, "StepMemory", lambda: real(loads=lambda: next(totals)))
    detail = {"runs": [{"card": "workflow", "job": "leave-out", "steps": ["lines"]}], "steps": [{"state": "waiting"}],
              "batch_states": [None], "redo": []}
    runner._run_batch(db, "job", detail, {"units": pages, "folder": "f"}, {}, "test", final=True)
    return detail["steps"][0]


def _db():
    return SimpleNamespace(conn=duckdb.connect(), duck=None, _read_conn=None)


def test_a_five_page_stub_run_records_sql_per_page_p50_p95_model_loads_and_tree_rss(monkeypatch):
    step = _batch(monkeypatch, _db(), [f"p{i}" for i in range(5)], bench=True)
    bench = step["bench"]
    assert bench["pages"] == 5 and bench["sql_statements"] == 10 and bench["sql_per_page"] == 2
    assert 0 < bench["p50_s"] <= bench["p95_s"]
    assert step["memory"]["model_loads"] == 1
    assert step["memory"]["tree_rss_bytes"] > 0


def test_a_run_without_the_bench_switch_records_no_bench(monkeypatch):
    step = _batch(monkeypatch, _db(), ["p0", "p1"], bench=False)
    assert "bench" not in step and "tree_rss_bytes" not in step["memory"]
