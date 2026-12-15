"""local.throughput.before-after-report and local.throughput.a-train-row-says-why (#7762): the report on a fixture journal cut from
the builder Mac's journal, 2026-12-10 to 2026-12-14 21:27 (the rows the report reads, slimmed to the fields it reads)."""
from __future__ import annotations

import gzip
import json
import types
from pathlib import Path

import pytest

from fichero_builder import journal, throughput, train

FIX = Path(__file__).parent / "fixtures" / "throughput-20261210-14.jsonl.gz"


@pytest.fixture
def state(tmp_path, monkeypatch):
    st = tmp_path / "s"
    st.mkdir()
    monkeypatch.setattr(journal, "STATE", st)
    with gzip.open(FIX, "rt") as f:
        rows = [json.loads(x) for x in f]
    # one rotated day (local.lean.journal-is-small) and the rest in journal.jsonl: the report reads both
    (st / "journal-2026-12-10.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if r["ts"].startswith("2026-12-10")))
    (st / "journal.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows if not r["ts"].startswith("2026-12-10")))
    return st


def test_the_fixture_prints_the_baseline_column(state):
    c = throughput.window("2026-12-10", "2026-12-15")
    w = c["window"]
    assert w["landed"] == 26.8 and w["trains"] == 46.0 and w["green_pct"] == 44
    assert w["steps_per_train"] == 1.41, "164 of 230 carried one (the plan's 1.37 is a slip: the mean of its own formula is 1.41)"
    assert round(w["sends"], 1) == 3.4 and round(w["checks"], 1) == 2.6
    assert (w["restarts"], w["cut_checks"], w["drain_min"]) == (24, 9, 130), "the plan's restart cost"
    assert [c["days"][d]["landed"] for d in sorted(c["days"])] == [34, 21, 20, 36, 23]
    assert sum(c["results"].values()) == 230 and c["results"]["green"] == 102
    out = throughput.text(c)
    assert "window" in out and "26.8" in out and "arithmetic: 46.0 trains a day" in out


def test_against_prints_two_windows_and_the_change(state, capsys):
    a = types.SimpleNamespace(since="2026-12-10", until="2026-12-12", against=["2026-12-12", "2026-12-15"], json=False, issues=False)
    assert throughput.main(a) == 0
    out = capsys.readouterr().out
    assert "landed" in out and "change" in out
    a.json = True
    throughput.main(a)
    d = json.loads(capsys.readouterr().out)
    assert d["first"]["window"]["landed"] == 27.5 and set(d) == {"first", "second"}


def test_the_daily_row_carries_the_days_numbers(state):
    r = throughput.daily_row("2026-12-13")
    assert r["event"] == "throughput" and r["day"] == "2026-12-13" and r["landed"] == 36


@pytest.mark.parametrize("result,detail,want", [
    ("green", "", "green"), ("red", "", "new-red"), ("red", "flaky on a rerun", "flaky"), ("unresolved", "", "base-red"),
    ("cancelled", "no whole-tests dir or tree path holds test_security_rung.py", "base-red"), ("cancelled", "", "infra"),
    ("swift-held", "", "infra"), ("error", "", "infra"), ("conflict", "", "conflict"), ("timeout", "", "timeout"),
    ("interrupted", "", "restart"),
])
def test_a_train_row_says_why(result, detail, want):
    assert train.cause(result, detail) == want and want in train.CAUSES
