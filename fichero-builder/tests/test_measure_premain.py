"""`scripts/measure_premain.py` reads pre-main and first-paint from one launch's `LaunchProfile` stderr lines (#3980)."""
import importlib.util
import statistics
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("measure_premain", Path(__file__).resolve().parents[2] / "scripts" / "measure_premain.py")
measure = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(measure)

LOG = [
    "⏱ AppState.init entry @ 2610.4ms",
    "⏱ applicationWillFinishLaunching — engine connect starts @ 2700.0ms",
    "⏱ ContentView first-frame — main content visible @ 3400.5ms",
    "⏱ launch summary: first frame 3400/1500 ms OVER",
]


def test_pre_main_is_the_earliest_milestone_and_first_paint_is_the_first_frame():
    assert measure.read_launch(LOG) == {"pre_main_ms": 2610.4, "first_paint_ms": 3400.5}


def test_a_log_without_a_first_frame_is_an_error():
    try:
        measure.read_launch(LOG[:2])
    except ValueError as err:
        assert "first-frame" in str(err)
    else:
        raise AssertionError("a launch with no first frame must not produce a figure")


def test_summary_reports_median_and_max_per_figure():
    runs = [{"pre_main_ms": 100.0, "first_paint_ms": 900.0}, {"pre_main_ms": 300.0, "first_paint_ms": 700.0},
            {"pre_main_ms": 200.0, "first_paint_ms": 800.0}]
    got = measure.summarize(runs)
    assert got["runs"] == 3
    assert got["pre_main_ms"] == {"median": statistics.median([100.0, 300.0, 200.0]), "max": 300.0}
    assert got["first_paint_ms"] == {"median": 800.0, "max": 900.0}
