"""local.worker.measure: `builder worker-measure` runs scripts/soak_run.py on the base tree and the worker's tree on the runner, under its heavy lock,
and prints one table of per-step figures; a run that could not happen exits 2 and prints no figure."""
from __future__ import annotations

import json

from test_speed_tests import Fake

from fichero_builder import check_tool

CFG = check_tool.Config(worker_test_remote="imac:/g", measure_folder="/data/pages30")
HOST = "MEASURE-HOST Apple M4|10|17179869184"


def _step(step, ppm, cpu, loads=1, rss=2000.0, swap=0.0, rc=0):
    fig = {"pages": 30, "minutes": 30 / ppm, "pages_per_min": ppm, "cpu_pct": cpu, "model_loads": loads, "peak_rss_mb": rss, "swap_mb": swap}
    return f"MEASURE-STEP {step} {rc} {json.dumps(fig)}"


def _out(ppms, cpu=150.0):
    return "\n".join([HOST, *(_step(s, p, cpu) for s, p in ppms.items())])


def _export(monkeypatch):
    monkeypatch.setattr(check_tool, "_export_ref", lambda root, ref, dest: None)


def test_base_and_head_run_on_the_runner_under_its_heavy_lock_and_the_table_names_the_ratio_per_step(tmp_path, monkeypatch):
    _export(monkeypatch)
    fake = Fake(monkeypatch, tmp_path, [(0, _out({"regions": 2.0, "segment": 3.0, "read": 1.0})), (0, _out({"regions": 8.0, "segment": 3.0, "read": 4.0}, cpu=380.0))])
    rc, text = check_tool.worker_measure(tmp_path, CFG, ["regions", "segment", "read"], pages=30, wait_min=3)
    assert rc == 0
    assert [n for n, _s in fake.runs] == ["worker-measure-base", "worker-measure-head"], "base first, then the worker's tree"
    base, head = fake.runs[0][1], fake.runs[1][1]
    assert "/g/worker-measure-base" in base and "/g/worker-measure-head" in head
    for script in (base, head):
        assert "/g/heavy.lock" in script and "180" in script, "the runner's heavy lock, waited for at most wait_min"
        assert "scripts/soak_run.py" in script and "/data/pages30" in script and "--limit 30" in script
        assert all(f"--steps {s}" in script for s in ("regions", "segment", "read"))
        assert f"--every {check_tool.MEASURE_EVERY_S}" in script, "a reading every few seconds, not the soak's 60 s default"
    assert "x4.00" in text and "x1.00" in text, text  # regions 8/2 and read 4/1; segment unchanged
    assert "Apple M4" in text and "10 cores" in text and "16 GB" in text
    row = next(ln for ln in text.splitlines() if ln.startswith("| regions"))
    assert "380" in row and "150" in row and "2000" in row


def test_no_measure_folder_or_a_run_with_no_pages_exits_2_and_prints_no_figure(tmp_path, monkeypatch):
    _export(monkeypatch)
    assert check_tool.worker_measure(tmp_path, check_tool.Config(worker_test_remote="imac:/g"), ["read"])[0] == 2
    assert check_tool.worker_measure(tmp_path, CFG, ["nope"])[0] == 2
    empty = f"{HOST}\nMEASURE-STEP read 2 "
    Fake(monkeypatch, tmp_path, [(0, empty), (0, empty)])
    rc, text = check_tool.worker_measure(tmp_path, CFG, ["read"])
    assert rc == 2 and "NOT GREEN" in text and "pages/min" not in text
    assert "| read" not in text
    Fake(monkeypatch, tmp_path, [(check_tool.LOCK_BUSY, "")])
    rc, text = check_tool.worker_measure(tmp_path, CFG, ["read"], wait_min=2)
    assert rc == 2 and "WAITED 2 min" in text and "| read" not in text
