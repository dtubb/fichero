"""The recipe-runner benchmark records what a setting did (#8214), tested with a fake reader: no model, no GPU."""
from __future__ import annotations

import importlib.util
import time
from pathlib import Path

_SPEC = importlib.util.spec_from_file_location("bench_recipe_runner", Path(__file__).parents[4] / "scripts" / "bench_recipe_runner.py")
bench = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(bench)


def test_measure_records_pages_per_minute_cpu_gpu_memory_and_swap_for_a_setting():
    pages = [Path(f"p{i}.png") for i in range(8)]
    read: list[Path] = []

    def read_page(path: Path) -> None:
        time.sleep(0.05)
        read.append(path)

    row = bench.measure(read_page, pages, 4, gpu=lambda: 40, interval=0.02)
    assert sorted(read) == sorted(pages) and row["pages"] == 8 and row["concurrency"] == 4
    assert row["pages_per_minute"] > 0 and row["p95_page_seconds"] >= row["p50_page_seconds"] >= 0.05
    assert row["gpu_mean_percent"] == 40 and row["gpu_peak_percent"] == 40
    assert row["cpu_percent"] is not None
    assert "engine_peak_rss_since_start_bytes" in row


def test_more_pages_at_once_finish_the_same_pages_sooner_when_the_reader_waits():
    pages = [Path(f"p{i}.png") for i in range(8)]
    one = bench.measure(lambda p: time.sleep(0.05), pages, 1, gpu=lambda: None, interval=0.02)
    four = bench.measure(lambda p: time.sleep(0.05), pages, 4, gpu=lambda: None, interval=0.02)
    assert four["wall_seconds"] < one["wall_seconds"] and one["gpu_mean_percent"] is None
