"""`scripts/soak_run.py` figures for `builder worker-measure` (`local.worker.measure`, #7335): the engine tree's CPU % and the run's pages a minute."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[4] / "scripts" / "soak_run.py"
_SPEC = importlib.util.spec_from_file_location("soak_run", _SCRIPT)
assert _SPEC and _SPEC.loader
sr = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = sr
_SPEC.loader.exec_module(sr)  # type: ignore[attr-defined]



def _status(done, total=100, state="running", loads=0):
    return {"state": state, "steps": [{"account": {"pages_done": done, "pages_failed": 0, "pages_left": total - done, "pages_total": total},
                                       "failures_by_kind": {}, "model_loads": loads}]}


PS_CPU = "  1     0  1.0\n 10     1  80.5\n 11    10  120.0\n 12     1  50.0\n 13    11  10.5\n"


def test_tree_cpu_pct_sums_the_engine_and_its_children_only():
    assert sr.tree_cpu_pct(PS_CPU, 10) == 211.0


def test_figures_give_pages_a_minute_mean_cpu_while_running_loads_peak_rss_and_swap():
    samples, prev = [], None
    for i, (done, state, cpu, rss, swap) in enumerate([(0, "running", 100.0, 900, 0.0), (10, "running", 300.0, 1500, 4.0), (30, "done", 5.0, 1200, 2.0)]):
        prev = sr.reading(_status(done, 30, state=state, loads=2), minute=i * 1.5, rss_mb=rss, swap_mb=swap, previous=prev, cpu_pct=cpu)
        samples.append(prev)
    f = sr.figures({"samples": samples})
    assert f == {"pages": 30, "minutes": 3.0, "pages_per_min": 10.0, "cpu_pct": 200.0, "model_loads": 2, "peak_rss_mb": 1500, "swap_mb": 4.0}
