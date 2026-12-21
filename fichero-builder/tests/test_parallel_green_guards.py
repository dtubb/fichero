"""parallel-green-guards (#8279): green_runs fans out over free runners, the remote guard driver runs a worker pool, and the ladder runs
red-on-base and guards together when two or more runners are free. Fake rungs, no clock, no runner."""
import json
import subprocess
import sys
import threading
from dataclasses import replace

import pytest

from fichero_builder import check_tool, guard_driver

FILES = ["a/tests/test_x.py", "b/tests/test_y.py"]


def _cfg(*remotes):
    return replace(check_tool.Config(), remotes=tuple(remotes))


@pytest.fixture(autouse=True)
def _fresh(monkeypatch):
    monkeypatch.setattr(check_tool, "_DEAD", {})
    monkeypatch.setattr(check_tool, "out_of_hours", lambda *a, **k: "")


def _fake_runs(monkeypatch, red=(), barrier=None):
    seen = []

    def run(tree, fs, cfg, timeout_s, all_reds=False):
        seen.append(fs[0])
        if barrier:
            barrier.wait(timeout=5)  # both packages must be inside their run at once, or this raises
        return {"argv": fs, "exit_code": 1 if fs[0] in red else 0, "ok": fs[0] not in red, "seconds": 0, "stdout_tail": "", "stderr_tail": ""}
    monkeypatch.setattr(check_tool, "pytest_rung", run)
    return seen


def test_two_free_runners_run_the_packages_at_once(monkeypatch):
    seen = _fake_runs(monkeypatch, barrier=threading.Barrier(2))
    out = check_tool.green_runs(".", FILES, (), _cfg("a:~/g", "b:~/g"), 5)
    assert out["ok"] and out["complete"] and sorted(seen) == sorted(FILES)
    assert [r["argv"][0] for r in out["runs"]] == FILES, "rows keep the input order"


def test_one_runner_or_one_down_keeps_the_serial_order_and_stops_after_a_red(monkeypatch):
    seen = _fake_runs(monkeypatch, red=(FILES[0],))
    for cfg in (_cfg("a:~/g"), _cfg("a:~/g", "b:~/g")):
        seen.clear()
        check_tool._DEAD.clear()
        if len(cfg.remotes) == 2:
            check_tool._DEAD["b:~/g"] = __import__("time").time()
        out = check_tool.green_runs(".", FILES, (), cfg, 5)
        assert seen == [FILES[0]] and not out["ok"] and not out["complete"]


def test_a_red_package_in_a_fan_out_ends_the_rows_there_unless_all_reds(monkeypatch):
    _fake_runs(monkeypatch, red=(FILES[0],))
    cfg = _cfg("a:~/g", "b:~/g")
    out = check_tool.green_runs(".", FILES, (), cfg, 5)
    assert not out["ok"] and len(out["runs"]) == 1 and not out["complete"]
    out = check_tool.green_runs(".", FILES, (), cfg, 5, all_reds=True)
    assert len(out["runs"]) == 2 and out["complete"]


def test_together_needs_two_free_runners(monkeypatch):
    assert len(check_tool._free_runners(_cfg("a:~/g", "b:~/g"))) == 2
    assert len(check_tool._free_runners(_cfg("a:~/g"))) == 1
    check_tool._DEAD["a:~/g"] = __import__("time").time()
    assert len(check_tool._free_runners(_cfg("a:~/g", "b:~/g"))) == 1


def test_the_guard_driver_runs_its_jobs_in_a_pool_and_returns_each_result():
    barrier_py = ("import sys, threading, time, os\n"
                  "d = sys.argv[1]\nopen(os.path.join(d, sys.argv[2]), 'w').close()\n"
                  "t = time.time()\n"
                  "while len(os.listdir(d)) < 2 and time.time() - t < 10: time.sleep(0.05)\n"
                  "sys.exit(0 if len(os.listdir(d)) >= 2 else 3)\n")
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        jobs = [["g1", [sys.executable, "-c", barrier_py, d, "one"]], ["g2", [sys.executable, "-c", barrier_py, d, "two"]]]
        payload = {"jobs": jobs, "env": {}, "cwd": d, "timeout": 20, "bp": "", "workers": 2}
        r = subprocess.run([sys.executable, "-I", "-c", guard_driver.SOURCE], input=json.dumps(payload), capture_output=True, text=True, timeout=60)
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert out["g1"]["ok"] and out["g2"]["ok"], "each guard saw the other running: they ran at once"


def test_the_fan_out_threads_carry_the_ladders_slot_key_and_shipped_copies(monkeypatch):
    got = []

    def run(tree, fs, cfg, timeout_s, all_reds=False):
        got.append((fs[0], check_tool.SLOT[0], check_tool._KEY[0], check_tool._MINE_ROOTS()))
        return {"argv": fs, "exit_code": 0, "ok": True, "seconds": 0, "stdout_tail": "", "stderr_tail": ""}
    monkeypatch.setattr(check_tool, "pytest_rung", run)
    check_tool.SLOT[0], check_tool._KEY[0] = 3, "lane-key"
    try:
        check_tool.green_runs(".", FILES, (), _cfg("a:~/g", "b:~/g"), 5)
        mine = check_tool._MINE_ROOTS()
    finally:
        check_tool.SLOT[0], check_tool._KEY[0] = 0, ""
    assert sorted((f, slot) for f, slot, _k, _r in got) == [(FILES[0], 3), (FILES[1], 4)], "each job starts on its own runner"
    assert all(k == "lane-key" and r is mine for _f, _s, k, r in got), "the key and the shipped-copies set are the ladder's"
