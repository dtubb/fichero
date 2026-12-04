"""#6887 item 3: while this Mac's load is over 40, one row a minute names the top processes by CPU and by RSS (user, program, lane from
the cwd) in a state jsonl capped at 5 MB with one rotation; the console shows what drove the last peak."""
from __future__ import annotations

import json
import time

from fichero_builder import console, load_profile as lp

PS = """\
fichero-worker  101  250.0  900000 /Users/Shared/fichero-worker/venv/bin/python
fichero-worker  102   90.5 2000000 /usr/local/bin/claude
owner           103   50.0  100000 /Library/Application Support/Microsoft/Defender/wdavdaemon
root            104    1.0   10000 /usr/libexec/mdworker_shared
"""
CWDS = {101: "/Users/Shared/fichero-worker/wt-builder-fixes/fichero-builder", 102: "/Users/Shared/fichero-worker/wt-ux", 103: "/"}


def test_a_fixture_process_table_gives_the_row():
    t = lp.top(PS, CWDS, n=3)
    assert [r["pid"] for r in t["by_cpu"]] == [101, 102, 103]
    assert [r["pid"] for r in t["by_rss"]] == [102, 101, 103]
    first = t["by_cpu"][0]
    assert first == {"user": "fichero-worker", "pid": 101, "cpu": 250.0, "rss_mb": 878, "prog": "python", "lane": "builder-fixes"}
    assert t["by_cpu"][2]["prog"] == "wdavdaemon" and t["by_cpu"][2]["lane"] == ""


def test_no_row_at_or_under_load_40(tmp_path):
    f = tmp_path / "load-profile.jsonl"
    assert lp.sample(40.0, lp.top(PS, CWDS), f, now=1.0) is False
    assert not f.exists()
    assert lp.sample(41.5, lp.top(PS, CWDS), f, now=2.0) is True
    row = json.loads(f.read_text())
    assert row["load1"] == 41.5 and row["ts"] == 2.0 and row["by_cpu"][0]["pid"] == 101


def test_the_file_rotates_past_its_cap(tmp_path):
    f = tmp_path / "load-profile.jsonl"
    rows = lp.top(PS, CWDS)
    for i in range(5):
        lp.sample(50.0 + i, rows, f, now=float(i), max_bytes=1500)
    old = tmp_path / "load-profile.jsonl.1"
    assert old.exists() and f.stat().st_size <= 1500 + len(f.read_text().splitlines()[-1]) + 1
    assert json.loads(f.read_text().splitlines()[-1])["load1"] == 54.0


def test_the_console_shows_the_last_days_peak(tmp_path, monkeypatch):
    f = tmp_path / "load-profile.jsonl"
    now = time.time()
    rows = lp.top(PS, CWDS)
    lp.sample(150.0, rows, f, now=now - 2 * 86400)  # older than a day: not the peak
    lp.sample(80.0, rows, f, now=now - 3600)
    lp.sample(60.0, rows, f, now=now - 60)
    assert lp.peak(f, now)["load1"] == 80.0
    monkeypatch.setattr(console.journal, "STATE", tmp_path)
    st = console.api_status([], [], now=now, commit=lambda wt: ("", 0))
    assert st["load_peak"]["load1"] == 80.0 and st["load_peak"]["by_cpu"][0]["prog"] == "python"


def test_the_peak_is_parsed_once_until_the_file_changes(tmp_path, monkeypatch):
    f = tmp_path / "load-profile.jsonl"
    now = time.time()
    rows = lp.top(PS, CWDS)
    lp.sample(80.0, rows, f, now=now - 60)
    calls = []
    real = lp.json.loads
    monkeypatch.setattr(lp.json, "loads", lambda s: (calls.append(1), real(s))[1])
    assert lp.peak(f, now)["load1"] == 80.0
    assert lp.peak(f, now)["load1"] == 80.0
    assert len(calls) == 1, "an unchanged file is not parsed again"
    lp.sample(90.0, rows, f, now=now - 30)
    assert lp.peak(f, now)["load1"] == 90.0
