"""scripts/perf/engine_bench.py measures a fake engine, picks its ceiling, and skips an engine that is not here (#8275)."""
from __future__ import annotations

import importlib.util
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
_spec = importlib.util.spec_from_file_location("engine_bench", REPO_ROOT / "scripts" / "perf" / "engine_bench.py")
bench = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(bench)


def _fake():
    def prepare(settings):
        def run():
            time.sleep(settings["delay"])
            return 10.0

        return run

    return {"slow": {"delay": 0.02}, "fast": {"delay": 0.002}}, prepare


def _absent():
    raise bench.Skip("kraken is not importable")


def test_median_of_repeats_ceiling_and_profile():
    report = bench.run_all({"fake": _fake}, repeat=3)
    fake = report["engines"]["fake"]
    assert [len(v["runs"]) for v in fake["variants"].values()] == [3, 3]
    assert fake["ceiling"]["variant"] == "fast" and fake["ceiling"]["settings"] == {"delay": 0.002}
    assert fake["ceiling"]["speedup_vs_first"] > 2
    first = fake["variants"]["slow"]
    assert first["median_wall_s"] >= 0.02 and first["peak_rss_mb"] > 0 and len(first["profile_top20"]) > 0
    assert all("load_before" in r for r in first["runs"])


def test_an_absent_engine_is_skipped_with_its_reason_and_the_rest_still_run():
    def broken():
        raise RuntimeError("boom")

    report = bench.run_all({"missing": _absent, "fake": _fake, "broken": broken}, repeat=1, profile=False)
    assert report["engines"]["missing"] == {"skipped": "kraken is not importable"}
    assert report["engines"]["broken"] == {"failed": "RuntimeError: boom"}
    assert "ceiling" in report["engines"]["fake"]
    assert bench.ranked(report)[0][0] == "fake"


def test_only_runs_the_named_engines():
    assert list(bench.run_all({"a": _fake, "b": _fake}, repeat=1, only={"b"}, profile=False)["engines"]) == ["b"]
