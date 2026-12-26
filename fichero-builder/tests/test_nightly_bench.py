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


def test_the_real_bench_runner_makes_the_corpus_chains_four_trials_and_keeps_its_history_outside_the_clone(monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(nightly, "_on", lambda machine, script, timeout, tail=2000: seen.append((script, timeout)) or (0, ""))
    monkeypatch.setattr(nightly.subprocess, "run", lambda *a, **k: type("P", (), {"returncode": 0, "stdout": "git@x:o/r.git\n", "stderr": ""})())
    cfg = nightly.Cfg((22, 0), (0, 0), "imac:~/fichero-nightly", "local", "local", "dev", 1)
    (tmp_path / "harness.toml").write_text('[check]\nremote = ["imac:~/gate1"]\n')
    nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").bench("c" * 40)
    script, timeout = seen[0]
    assert timeout == nightly.BENCH_S and "bench_corpus.py bench-corpus" in script
    assert script.count("fichero_server.evaluation.engine_bench") == nightly.BENCH_TRIALS and "; " not in script.split("bench_corpus.py")[1]
    assert '"$HOME"/fichero-bench/history.jsonl' in script and '"$HOME"/gate1/venv/bin/python' in script
    assert "[ -e \"$HOME\"/fichero-bench/baseline.json ] || cp fichero-server/scripts/bench_baseline.json" in script, "the baseline is seeded once, never overwritten"
    (tmp_path / "harness.toml").write_text('[check]\nremote = ["air:~/ga"]\n')
    seen.clear()
    rc, out = nightly.real_runners(tmp_path, cfg, "integration", tmp_path / "s").bench("c" * 40)
    assert seen == [] and bench_verdict_refused(out)


def bench_verdict_refused(out):
    return nightly.bench_verdict(out) == "refused"
