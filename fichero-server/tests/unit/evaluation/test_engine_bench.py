"""The benchmark driver runs the five workloads and puts quality beside speed in every row (#8263)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from fichero_server.evaluation import engine_bench

_spec = importlib.util.spec_from_file_location("bench_corpus", Path(__file__).parents[3] / "scripts" / "bench_corpus.py")
corpus = importlib.util.module_from_spec(_spec)
sys.modules["bench_corpus"] = corpus
_spec.loader.exec_module(corpus)


class FakeEngine:
    """Answers every workload from the truth files; `degrade` garbles the text and drops the entities."""

    def __init__(self, corpus_dir: Path, degrade: bool = False):
        self.dir, self.degrade, self.seen = corpus_dir, degrade, []

    def run(self, workload: str, pages: list[int]) -> dict:
        self.seen.append(workload)
        truths = {n: json.loads((self.dir / "pages" / f"{n:03d}.json").read_text()) for n in pages}
        readings = {}
        for n, t in truths.items():
            text = "".join(reversed(t["text"])) if self.degrade else t["text"]
            entities = [] if self.degrade else [{"label": e["label"], "text": e["text"]} for e in t["entities"]]
            ranked = {q["query"]: ([] if self.degrade else [q["expects"]]) for q in t["queries"]}
            readings[n] = {"text": text, "entities": entities, "ranked": ranked}
        steps = [{"id": "step", "bench": {"sql_statements": 8 * len(pages), "pages": len(pages), "sql_per_page": 8.0, "p50_s": 0.1, "p95_s": 0.4},
                  "memory": {"model_loads": 1, "tree_rss_bytes": 512 * 2**20}}]
        usage = {"total_tokens": 100 * len(pages), "cost_usd": 0.01 * len(pages)} if workload == "cloud-replay" else None
        return {"seconds": 30.0, "status": {"steps": steps, **({"usage": usage} if usage else {})}, "readings": readings}


def _run(tmp_path, degrade=False):
    base = tmp_path / "base.json"
    base.write_text(json.dumps({"tolerances": TOL}))
    corpus.generate(tmp_path / "corpus", 4, 40)
    history = tmp_path / "bench-history.jsonl"
    out = []
    code = engine_bench.main(["--corpus", str(tmp_path / "corpus"), "--history", str(history), "--baseline", str(base)], engine=FakeEngine(tmp_path / "corpus", degrade), out=out.append)
    return code, out, history


def test_all_five_workloads_emit_a_row_with_the_schema(tmp_path):
    code, out, _ = _run(tmp_path)
    assert code == 0
    result = json.loads(out[-1].removeprefix("PERF-RESULT "))
    assert [r["workload"] for r in result["rows"]] == ["kraken", "mlx", "cloud-replay", "entities", "embed"]
    for row in result["rows"]:
        assert {"pages", "pages_per_min", "p50_s", "p95_s", "sql_per_page", "model_loads", "peak_rss_mb"} <= set(row)
        assert row["pages_per_min"] == pytest.approx(8.0)
        assert row["sql_per_page"] == 8.0 and row["model_loads"] == 1 and row["peak_rss_mb"] == 512
    by = {r["workload"]: r for r in result["rows"]}
    assert by["kraken"]["cer"] == 0 and by["entities"]["f1"] == 1 and by["embed"]["recall_at_5"] == 1
    assert by["cloud-replay"]["tokens_per_page"] == 100 and by["cloud-replay"]["usd_per_page"] == pytest.approx(0.01)


def test_a_degraded_reading_shows_beside_the_speed(tmp_path):
    _, out, _ = _run(tmp_path, degrade=True)
    by = {r["workload"]: r for r in json.loads(out[-1].removeprefix("PERF-RESULT "))["rows"]}
    assert by["kraken"]["cer"] > 0.5 and by["kraken"]["pages_per_min"] == pytest.approx(8.0)
    assert by["entities"]["f1"] == 0 and by["embed"]["recall_at_5"] == 0


def test_history_is_appended_and_perf_result_is_the_last_line(tmp_path):
    _, out, history = _run(tmp_path)
    base = tmp_path / "base.json"
    engine_bench.main(["--corpus", str(tmp_path / "corpus"), "--history", str(history), "--baseline", str(base)], engine=FakeEngine(tmp_path / "corpus"), out=out.append)
    lines = history.read_text().splitlines()
    assert len(lines) == 2
    record = json.loads(lines[0])
    assert {"sha", "hw_model", "thermal", "corpus_sha256", "rows"} <= set(record)
    assert record["corpus_sha256"] == json.loads((tmp_path / "corpus" / "manifest.json").read_text())["corpus_sha256"]
    assert out[-1].startswith("PERF-RESULT ")


def test_the_real_engine_has_no_readings_source_and_says_refused_never_a_regression(tmp_path):
    with pytest.raises(NotImplementedError):
        engine_bench.SoakEngine().run("kraken", [1])
    corpus.generate(tmp_path / "corpus", 2, 40)
    out = []
    assert engine_bench.main(["--corpus", str(tmp_path / "corpus"), "--history", str(tmp_path / "h"), "--baseline", str(tmp_path / "b.json")], engine=type("E", (), {"run": lambda self, w, p: (_ for _ in ()).throw(NotImplementedError("no readings source"))})(), out=out.append) == 0
    result = json.loads(out[-1].removeprefix("PERF-RESULT "))
    assert result["ok"] is False and result["reds"][0].startswith("REFUSED") and not (tmp_path / "h").exists()


ROW = {"workload": "kraken", "pages_per_min": 10.0, "p95_s": 1.0, "peak_rss_mb": 100.0, "sql_per_page": 8.0, "model_loads": 1, "cer": 0.1}
TOL = json.loads((Path(__file__).parents[3] / "scripts" / "bench_baseline.json").read_text())["tolerances"]
BASE = {"tolerances": TOL, "figures": {f"{k}|kraken|Mac": {"median": v} for k, v in engine_bench.figures(ROW).items()}}


def test_the_verdict_keys_ok_reds_void_come_from_the_baseline_and_the_idle_check():
    assert engine_bench.judge([ROW], BASE, "Mac", "nominal", True)["ok"] is True
    slow = engine_bench.judge([{**ROW, "pages_per_min": 9.0}], BASE, "Mac", "nominal", True)
    assert slow["ok"] is False and "seconds_per_page" in slow["reds"][0]
    worse = engine_bench.judge([{**ROW, "cer": 0.11}], BASE, "Mac", "nominal", True)
    assert worse["ok"] is False and "cer" in worse["reds"][0]
    busy = engine_bench.judge([{**ROW, "pages_per_min": 1.0}], BASE, "Mac", "nominal", False)
    assert busy["ok"] is True and busy["void"].startswith("VOID"), "a busy machine does not judge timed figures"
    hot = engine_bench.judge([{**ROW, "pages_per_min": 1.0}], BASE, "Mac", "serious", True)
    assert hot["ok"] is True and "serious" in hot["void"]
    counted = engine_bench.judge([{**ROW, "sql_per_page": 9.0, "pages_per_min": 1.0}], BASE, "Mac", "nominal", False)
    assert counted["ok"] is False and counted["void"] == "", "a counted regression is red on a busy machine"
    assert engine_bench.judge([ROW], BASE, "", "nominal", True)["reds"][0].startswith("REFUSED")
    assert engine_bench.judge([ROW], BASE, "Mac", None, True)["reds"][0].startswith("REFUSED")
    assert engine_bench.judge([ROW], {"figures": {}}, "Mac", "nominal", True)["reds"][0].startswith("REFUSED: no tolerance")


def test_a_first_measurement_is_recorded_in_the_baseline_and_never_red(tmp_path):
    first = engine_bench.judge([ROW], {"tolerances": TOL}, "Mac", "nominal", True)
    assert first["ok"] is True and first["recorded"]["seconds_per_page|kraken|Mac"] == {"median": 6.0}


def test_the_history_keeps_its_newest_records(tmp_path, monkeypatch):
    monkeypatch.setattr(engine_bench, "HISTORY_KEEP", 3)
    path = tmp_path / "h"
    path.write_text("".join(f"{i}\n" for i in range(5)))
    engine_bench._trim(path)
    assert path.read_text().splitlines() == ["2", "3", "4"]


def test_the_cold_run_is_discarded_and_each_figure_is_the_median_of_the_warm_runs(tmp_path):
    class Alternating(FakeEngine):
        def run(self, workload, pages):
            out = super().run(workload, pages)
            out["seconds"] = [600.0, 30.0, 60.0, 90.0][len(self.seen) % 4 - 1] if workload == "kraken" else 30.0
            return out

    corpus.generate(tmp_path / "corpus", 4, 40)
    base = tmp_path / "base.json"
    base.write_text(json.dumps({"tolerances": TOL}))
    engine = Alternating(tmp_path / "corpus")
    out = []
    engine_bench.main(["--corpus", str(tmp_path / "corpus"), "--history", str(tmp_path / "h"), "--baseline", str(base)], engine=engine, out=out.append)
    assert engine.seen.count("kraken") == 4, "1 cold + 3 warm"
    row = json.loads(out[-1].removeprefix("PERF-RESULT "))["rows"][0]
    assert row["pages_per_min"] == pytest.approx(4.0)  # 4 pages in the median warm run of 60 s; the 600 s cold run is not in it
    assert "seconds_per_page|kraken|" in "".join(json.loads(base.read_text())["figures"]), "recorded from the median"
