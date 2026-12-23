"""The benchmark driver runs the five workloads and puts quality beside speed in every row (#8263)."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

_SCRIPTS = Path(__file__).parents[3] / "scripts"
_SPECS = {}
for _name in ("bench_corpus", "bench_engine"):
    _spec = importlib.util.spec_from_file_location(_name, _SCRIPTS / f"{_name}.py")
    _mod = importlib.util.module_from_spec(_spec)
    sys.modules[_name] = _mod
    _spec.loader.exec_module(_mod)
    _SPECS[_name] = _mod
corpus, driver = _SPECS["bench_corpus"], _SPECS["bench_engine"]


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
    corpus.generate(tmp_path / "corpus", 4, 40)
    history = tmp_path / "bench-history.jsonl"
    out = []
    code = driver.main(["--corpus", str(tmp_path / "corpus"), "--history", str(history)], engine=FakeEngine(tmp_path / "corpus", degrade), out=out.append)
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
    driver.main(["--corpus", str(tmp_path / "corpus"), "--history", str(history)], engine=FakeEngine(tmp_path / "corpus"), out=out.append)
    lines = history.read_text().splitlines()
    assert len(lines) == 2
    record = json.loads(lines[0])
    assert {"sha", "hw_model", "thermal", "corpus_sha256", "rows"} <= set(record)
    assert record["corpus_sha256"] == json.loads((tmp_path / "corpus" / "manifest.json").read_text())["corpus_sha256"]
    assert out[-1].startswith("PERF-RESULT ")


def test_the_real_engine_has_no_readings_source_and_says_so(tmp_path):
    with pytest.raises(NotImplementedError):
        driver.SoakEngine(tmp_path).readings("kraken", [1])
