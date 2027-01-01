"""#9259: the nightly's perf figures as a time series, and a regression past the tolerance filed as one issue naming the metric, the merge
range and the likely commit."""
import json

from fichero_builder import journal, nightly, perf_series
from test_nightly import CFG, Night, state  # noqa: F401  (the fixture)

RES = {"ok": True, "figures": {"benchmarks": {"t::open": 100.0, "t::list": 50.0}, "peak_rss_mb": 800.0}}


def test_metrics_are_the_benchmark_medians_and_the_peak_rss():
    assert perf_series.metrics(RES) == {"bench:t::open": 100.0, "bench:t::list": 50.0, "peak_rss_mb": 800.0}
    assert perf_series.metrics({"ok": True}) == {} and perf_series.metrics(None) == {}


def test_a_figure_past_the_tolerance_of_the_median_of_the_last_nights_is_a_regression(tmp_path):
    p = tmp_path / "series.jsonl"
    for i, v in enumerate((100, 102, 98, 100)):
        perf_series.record(p, night=f"n{i}", sha=f"{i}" * 40, metrics={"bench:t::open": v, "peak_rss_mb": 800})
    assert len(perf_series.read(p)) == 4
    now = {"bench:t::open": 131.0, "peak_rss_mb": 830.0}
    found = perf_series.regressions(perf_series.read(p), now, tolerance=0.2)
    assert [(f["metric"], f["baseline"], f["value"], f["since"]) for f in found] == [("bench:t::open", 100.0, 131.0, "3" * 40)]
    assert perf_series.regressions(perf_series.read(p), {"bench:t::open": 119.0}, tolerance=0.2) == []
    assert perf_series.regressions([], now, tolerance=0.2) == [], "no history, no baseline: nothing to regress from"


def test_the_issue_names_the_metric_the_range_and_the_only_commit():
    f = {"metric": "bench:t::open", "baseline": 100.0, "value": 131.0, "since": "a" * 40}
    body = perf_series.issue_body(f, "2026-12-31", "b" * 40, ["bbbbbbb fix(x): one"])
    assert "bench:t::open" in body and "100" in body and "131" in body and "aaaaaaaaa..bbbbbbbbb" in body
    assert "Likely commit: bbbbbbb fix(x): one" in body
    many = perf_series.issue_body(f, "2026-12-31", "b" * 40, ["c1 x", "c2 y"])
    assert "Likely commit" not in many and "2 merges" in many and "c1 x" in many


def test_the_nightly_records_the_series_and_files_one_issue_per_regression(state, monkeypatch):  # noqa: F811
    filed = []
    monkeypatch.setattr(perf_series, "commits_between", lambda a, b: ["b1 fix: y"])
    monkeypatch.setattr(nightly, "_gh_filer", lambda: lambda *a: filed.append(a) or ("[]" if a[:2] == ("issue", "list") else "https://x/issues/7"))
    for night, v in (("2026-12-29", 100.0), ("2026-12-30", 100.0), ("2026-12-31", 140.0)):
        n = Night()
        res = {"ok": True, "figures": {"benchmarks": {"t::open": v}, "peak_rss_mb": 800.0}}
        n.runners.perf = lambda sha, res=res: (0, "PERF-RESULT " + json.dumps(res))
        assert nightly.run_night(CFG, n.runners, night[-2:] * 20, night, n.alerts.append)
    assert len(perf_series.read(perf_series.path())) == 3
    creates = [a for a in filed if a[:2] == ("issue", "create")]
    assert len(creates) == 1 and "bench:t::open" in creates[0][creates[0].index("--title") + 1]
    row = [r for r in journal.read() if r.get("state") == "perf-series"][-1]
    assert row["regressed"] == ["bench:t::open"]
