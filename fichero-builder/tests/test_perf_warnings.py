"""The warnings digest carries the ranked top ten (#8713, perf-sweep.warnings.ranked-list-and-issues)."""
import json

from fichero_builder import perf_warnings as pw


def test_the_digest_carries_the_ten_worst_ranked(tmp_path):
    rows = [pw._row("ruff", "-", f"R{i:02d}", count) for i, count in enumerate([3, 40, 7, 1, 25, 9, 14, 2, 30, 11, 6, 18, 4])]
    pw.write_list(tmp_path, "r1", rows)
    pointer = json.loads((tmp_path / "perf" / "warnings-latest.json").read_text())
    top = pointer["top"]
    assert len(top) == 10
    assert [r["count"] for r in top] == sorted((r["count"] for r in rows), reverse=True)[:10]
    assert [r["kind"] for r in top] == [r["kind"] for r in pw.rank(rows)[:10]]
    assert set(top[0]) >= {"source", "platform", "kind", "count", "trend", "example"}
    assert pw.latest(tmp_path)["run"] == "r1"
