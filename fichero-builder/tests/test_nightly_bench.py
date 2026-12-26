"""bench-nightly (#8263): the nightly's bench part, 1 cold + 3 warm trials after the other parts. Fake runners; nothing runs."""
from __future__ import annotations

import json

import pytest
import test_nightly
from test_nightly import CFG, Night

from fichero_builder import journal, nightly


state = test_nightly.state  # the journal fixture, found by pytest under this name

def lines(*trials):
    return "".join("PERF-RESULT " + json.dumps({"ok": True, "reds": [], "void": "", **t}) + "\n" for t in trials)


def states():
    return [r["state"] for r in journal.read() if r["event"] == "nightly" and r["state"].startswith("bench-")]


def run(n, night="2026-11-18"):
    return nightly.run_night(CFG, n.runners, "a" * 40, night, n.alerts.append)


def test_bench_runs_last_after_the_parts_and_perf_and_a_green_run_does_not_alert(state):
    n = Night()
    n.runners.perf = lambda sha: n.calls.append(("perf", sha)) or (0, 'PERF-RESULT {"ok": true}')
    n.runners.bench = lambda sha: n.calls.append(("bench", sha)) or (0, lines({}, {}, {}, {}))
    assert run(n) and not n.alerts
    assert [c[0] for c in n.calls][-2:] == ["perf", "bench"] and states() == ["bench-green"]


def test_a_busy_machine_records_void_and_never_alerts(state):
    n = Night()
    n.runners.bench = lambda sha: (0, lines({}, {"void": "VOID: the machine was not idle"}, {}, {}))
    assert run(n) and not n.alerts and states() == ["bench-void"]


@pytest.mark.parametrize("worse", [{"reds": ["pages_per_min -12%"]}, {"reds": ["peak_rss_mb +9%"]}, {"reds": ["cer +0.02"]}])
def test_a_genuine_regression_alerts_once(state, worse):
    n = Night()
    n.runners.bench = lambda sha: (0, lines({}, {}, {"ok": False, **worse}, {}))
    assert run(n) and len(n.alerts) == 1 and "regression" in n.alerts[0] and states() == ["bench-red"]


@pytest.mark.parametrize("out", ["", lines({}, {}, {}), "PERF-RESULT {bad}\n", lines({}, {}, {}, {}, {})])
def test_a_run_without_four_trials_is_refused_not_green(state, out):
    n = Night()
    n.runners.bench = lambda sha: (0, out)
    assert run(n) and not n.alerts and states() == ["bench-refused"]


def test_a_failed_bench_run_is_a_red_row_and_never_a_red_night(state):
    n = Night()
    n.runners.bench = lambda sha: (1, "boom")
    assert run(n) and not n.alerts and states() == ["bench-red"]
