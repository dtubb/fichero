"""fichero-server/scripts/bench_kraken_stages.py (#8218): the resize, the projection back and the choice rule."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
import bench_kraken_stages as bench  # noqa: E402


def test_reduced_size_keeps_the_ratio_and_never_enlarges():
    assert bench.reduced_size(3000, 1500, 2000) == (2000, 1000)
    assert bench.reduced_size(1000, 800, 2048) == (1000, 800)
    assert bench.reduced_size(1000, 800, None) == (1000, 800)


def test_projecting_back_scales_baselines_and_polygons():
    line = {"baseline": [[10, 20], [30, 20]], "polygon": [[10, 10], [30, 30]]}
    out = bench.project_back([line], 1.5)[0]
    assert out["baseline"] == [[15.0, 30.0], [45.0, 30.0]] and out["polygon"] == [[15.0, 15.0], [45.0, 45.0]]


def test_same_lines_needs_the_same_count_and_nearby_baselines():
    a = [{"baseline": [[0, 0], [5, 0]]}, {"baseline": [[0, 50], [5, 50]]}]
    assert bench.same_lines(a, [{"baseline": [[1, 1], [5, 0]]}, {"baseline": [[0, 51], [5, 50]]}], 2)
    assert not bench.same_lines(a, a[:1], 2)
    assert not bench.same_lines(a, [{"baseline": [[9, 0], [5, 0]]}, a[1]], 2)


def test_the_fastest_variant_is_chosen_only_among_those_with_equal_output():
    v = {"cpu/native": {"segment_seconds": 10, "segment_equal": True},
         "gpu/native": {"segment_seconds": 4, "segment_equal": False},
         "cpu/1536": {"segment_seconds": 6, "segment_equal": True}}
    assert bench.fastest_equal(v, "segment") == "cpu/1536"
    assert bench.fastest_equal({"x": {"segment_seconds": 1, "segment_equal": False}}, "segment") is None
