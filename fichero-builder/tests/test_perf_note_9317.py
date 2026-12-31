"""#9317: the nightly "what got slower and why" note over already-collected perf rows, and py-spy's top functions per endpoint."""
from __future__ import annotations

import json

from fichero_builder import perf_note, perf_sweep


def _row(where, value, trend, **detail):
    return perf_sweep.make_row(run="r1", machine_model="m4", workload="W1", side="engine", where=where, kind="time", value=value, unit="ms",
                               source="py-spy", trend_pct=trend, detail=detail)


def test_the_note_lists_only_what_got_slower_beyond_the_noise_band_worst_first_with_range_and_top_stack():
    rows = [_row("search", 120, 40.0, top_stack="rank (fichero_server/search.py:88)"), _row("open", 50, 3.0), _row("scroll", 90, -30.0),
            _row("import", 300, 80.0)]
    note = perf_note.slower_note(rows, "aaa1111..bbb2222")
    lines = note.splitlines()
    assert lines[0] == "What got slower and why (aaa1111..bbb2222):"
    assert [ln.split(":")[0].strip("- ") for ln in lines[1:]] == ["import", "search"], "worst first; the noise-band and improved rows are left out"
    assert "+40%" in lines[2] and "rank (fichero_server/search.py:88)" in lines[2]
    assert "no top stack" in lines[1]


def test_a_night_with_nothing_slower_says_so():
    assert perf_note.slower_note([_row("open", 50, 1.0), _row("new", 5, None)], "a..b") == "Nothing got slower (a..b)."


def _doc(samples):
    frames = [{"name": "handler", "file": "fichero_server/api/routes/search.py", "line": 10},
              {"name": "rank", "file": "fichero_server/search.py", "line": 88},
              {"name": "sort", "file": "/usr/lib/python3.12/x.py", "line": 1},
              {"name": "other", "file": "fichero_server/api/routes/open.py", "line": 5}]
    return json.dumps({"shared": {"frames": frames}, "profiles": [{"type": "sampled", "unit": "milliseconds",
                       "samples": samples, "weights": [10.0] * len(samples)}]})


def test_py_spy_samples_group_by_the_endpoint_frame_and_name_the_top_own_functions():
    out = perf_note.top_by_endpoint(_doc([[0, 1], [0, 1], [0, 1, 2], [3]]))
    assert list(out) == ["handler (fichero_server/api/routes/search.py)", "other (fichero_server/api/routes/open.py)"]
    top = out["handler (fichero_server/api/routes/search.py)"]
    assert top[0]["where"].startswith("rank (fichero_server/search.py:88)") and top[0]["self_ms"] == 20.0
    assert out["other (fichero_server/api/routes/open.py)"][0]["self_ms"] == 10.0
