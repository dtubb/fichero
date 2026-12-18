"""builder-console.machines.*, builder-console.mcp.fast-reads: the Machines panel and the MCP's fast reads, from the journal's rows."""
from __future__ import annotations

import json
import time

import pytest

from fichero_builder import check_tool, console, fleet, journal, mcp_server


def _cfg(**kw):
    c = check_tool.Config()
    for k, v in {"remotes": ("imac:~/gate", "imac:~/gate2", "air:~/gate"), "slots_from_runners": True, "parallel": 6, "runner_max_load": 1.0,
                 "runner_min_free_ram_gb": 1.5, "remote_min_free_gb": 2.5, **kw}.items():
        object.__setattr__(c, k, v) if getattr(type(c), "__dataclass_params__", None) and type(c).__dataclass_params__.frozen else setattr(c, k, v)
    return c


def _row(t, runner, **kw):
    base = {"event": "runner", "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t)), "runner": runner, "host": runner.partition(":")[0]}
    return {**base, "reachable": True, "cores": 8, "load": 2.0, "free_ram_gb": 6.0, "free_gb": 40.0, "swap_used_gb": 0.5, "swap_mb": 512.0, **kw}


def test_machines_shows_each_host_up_or_down_since_when_with_its_numbers_and_why_a_slot_is_withheld():
    now = time.time()
    rs = [_row(now - 3600, "air:~/gate", reachable=False, detail="timed out"), _row(now - 60, "air:~/gate", reachable=False, detail="timed out"),
          _row(now - 3600, "imac:~/gate"), _row(now - 40, "imac:~/gate", load=12.0), _row(now - 40, "imac:~/gate2", free_ram_gb=0.4)]
    m = fleet.machines(rs, _cfg(), now)
    imac, air = m["hosts"]
    assert (imac["host"], imac["up"], imac["listed"], imac["in_use"]) == ("imac", True, 2, 0)
    assert imac["since"] == rs[2]["ts"], "up since its first row of this streak"
    g1, g2 = imac["slots"]
    assert (g1["cores"], g1["load_per_core"], g1["swap_used_gb"], g1["free_disk_gb"], g1["path"]) == (8, 1.5, 0.5, 40.0, "~/gate")
    assert "load 12" in g1["withheld"] and "free memory" in g2["withheld"] and not g1["counted"]
    assert (air["up"], air["since"], air["slots"][0]["withheld"].startswith("unreachable: timed out")) == (False, rs[0]["ts"], True)


def test_a_fit_runner_counts_and_a_held_ladder_slot_shows_its_lane_and_minutes(tmp_path, monkeypatch):
    now = time.time()
    monkeypatch.setattr(journal, "STATE", tmp_path)
    (tmp_path / "ladder.lock").write_text(f"{__import__('os').getpid()} check k1")
    (tmp_path / "ladder.files").write_text(json.dumps({"name": "k1"}))
    start = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now - 600))
    rs = [_row(now - 10, "imac:~/gate"), {"event": "activity", "ts": start, "kind": "check", "key": "k1", "lane": "ux", "state": "start"},
          {"event": "activity", "ts": start, "kind": "check", "key": "k1", "lane": "ux", "state": "rung-start", "rung": "pytest"}]
    m = fleet.machines(rs, _cfg(remotes=("imac:~/gate",)), now)
    s = m["hosts"][0]["slots"][0]
    assert s["counted"] and s["withheld"] == "" and m["hosts"][0]["in_use"] == 1
    assert (s["running"]["lane"], s["running"]["rung"], s["running"]["minutes"]) == ("ux", "pytest", 10.0)


def test_probe_reads_swap_used_when_the_runner_says_it(monkeypatch):
    out = b"8\n1.5\n6.0\n40\n2\n0.7\n"
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: type("R", (), {"stdout": out, "stderr": b""})())
    assert check_tool.probe_runner("imac:~/g")["swap_used_gb"] == 0.7
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: type("R", (), {"stdout": b"8\n1.5\n6.0\n40\n2\n", "stderr": b""})())
    assert check_tool.probe_runner("imac:~/g")["swap_used_gb"] is None


def _lane(i, states):
    return {"id": i, "kind": "worker", "paused": False, "cursor": 0, "worktree": "/x",
            "steps": [{"step": f"s{k}", "state": st, "issues": [], "why": f"why {st}", "entered_at": time.time() - 90} for k, st in enumerate(states)]}


def test_now_lane_and_why_waiting_read_the_queue_and_the_rows():
    t = time.mktime((2026, 11, 28, 12, 0, 0, 0, 0, -1))  # a fixed noon, never the real clock
    today = time.strftime("%Y-%m-%d", time.localtime(t))
    ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t - 120))
    rs = [{"event": "landed", "step": "done", "ts": ts, "issues": [5, 6], "left_open": [6]}, {"event": "landed", "step": "done", "ts": "2020-01-01T00:00:00"},
          {"event": "train", "ts": ts, "id": "t1", "steps": ["a/s0"], "result": "green"}, {"event": "alert", "id": "x", "ts": ts, "what": "red at pytest"},
          {"event": "alert", "id": "y", "ts": ts, "what": "red"}, {"event": "alert-answer", "id": "y", "ok": True},
          {"event": "queue", "ts": ts, "state": "drain-held", "lane": "a"}]
    lanes = [_lane("a", ["sent", "queued"]), _lane("b", ["blocked"])]
    n = fleet.now(rs, lanes, 3, today, t)
    assert n["landed_today"] == {"count": 1, "issues": [5]} and n["train"]["id"] == "t1" and 110 <= n["train"]["age_s"] <= 130
    assert n["steps_by_state"] == {"sent": 1, "queued": 1, "blocked": 1} and n["writers"] == {"in_use": 1, "limit": 3, "lanes": ["a"]}
    assert n["drain"]["state"] == "drain-held" and n["alerts_open"] == 1
    assert [(s["step"], s["state"], s["why"]) for s in fleet.lane(lanes, "a")["steps"]] == [("s0", "sent", "why sent"), ("s1", "queued", "why queued")]
    assert [w["lane"] for w in fleet.why_waiting(lanes)] == ["b"]
    with pytest.raises(ValueError, match="no lane 'zz'"):
        fleet.lane(lanes, "zz")
    assert fleet.landings_per_day(rs) == {"days": {"2020-01-01": 1, today: 1}, "total": 2}


def test_the_reads_answer_in_under_two_seconds_on_a_big_journal(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    now = time.time()
    noise = json.dumps({"event": "check", "ts": "2026-11-01T10:00:00", "state": "rung", "detail": "x" * 400, "rung": "pytest"}, sort_keys=True) + "\n"
    with (tmp_path / "journal.jsonl").open("w") as f:
        for i in range(120):  # ~120 MB of rows the reads skip, with the few they use among them
            f.write(noise * 2500)
            f.write(json.dumps(_row(now - 60, "imac:~/gate"), sort_keys=True) + "\n")
            f.write(json.dumps({"event": "landed", "step": "done", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "issues": [i]}, sort_keys=True) + "\n")
    assert (tmp_path / "journal.jsonl").stat().st_size > 120e6
    lanes = [_lane("a", ["queued"])]
    monkeypatch.setattr(mcp_server.queue, "load", lambda: lanes)
    monkeypatch.setattr(fleet, "machines_now", lambda root: fleet.machines(fleet.rows(), _cfg(remotes=("imac:~/gate",)), now))
    timings = {}
    for tool, args in (("now_summary", {}), ("machines", {}), ("lane", {"id": "a"})):
        t0 = time.time()
        res = mcp_server.call(tool, args)
        timings[tool] = round(time.time() - t0, 2)
        assert not res["isError"], res
    t0 = time.time()
    mcp_server.call("now_summary", {})
    assert time.time() - t0 < 0.5, "the second call parses only the new bytes"
    assert max(timings.values()) < 2.0, timings
    with capsys.disabled():
        print("timings on a", round((tmp_path / "journal.jsonl").stat().st_size / 1e6), "MB journal (s):", timings)


def test_the_page_has_a_machines_panel_on_the_main_view_and_the_console_serves_its_read():
    page, src = console.PAGE.read_text(), (console.PAGE.parent / "console.py").read_text()
    assert 'useApi("/api/machines"' in page and "<${Machines} st=${st} />" in page
    assert 'path == "/api/machines"' in src and "fleet.machines_now(ROOT)" in src


def test_the_runner_probe_script_has_balanced_double_quotes():
    """2026-12-03: a `"` right before the closing triple quote was eaten by Python; every runner read unreachable."""
    from fichero_builder import check_tool
    assert check_tool.PROBE.count('"') % 2 == 0


def test_machines_judges_a_row_by_the_loops_measured_tick_from_its_slots_row():
    """#7760: a row 120 s old after a 150 s tick counts in the panel as it does in the loop."""
    now = time.time()
    rs = [_row(now - 120, "imac:~/gate")]
    cfg = _cfg(remotes=("imac:~/gate",))
    assert fleet.machines(rs, cfg, now)["hosts"][0]["slots"][0]["withheld"] == "no row in three ticks", "no measured tick: the nominal 30 s"
    rs.append({"event": "slots", "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now - 5)), "slots": 1, "tick_s": 150.0})
    s = fleet.machines(rs, cfg, now)["hosts"][0]["slots"][0]
    assert s["counted"] and s["withheld"] == ""
