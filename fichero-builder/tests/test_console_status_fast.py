"""#8331: /api/status answers from cached state at once: no subprocess on the request path, a time budget over 40 lanes and a
100k-line journal, and no memory growth over repeated requests."""
from __future__ import annotations

import json
import subprocess
import threading
import time
import tracemalloc

import pytest

from fichero_builder import console, journal, queue


def _lane(i):
    return {"id": f"lane{i}", "worktree": f"/nonexistent/lane{i}", "cursor": 0, "paused": i % 7 == 0, "kind": "worker",
            "steps": [{"step": f"s{i}", "state": "sent", "issues": [i], "why": "", "brief": "/nonexistent/brief", "entered_at": time.time() - 90}]}


@pytest.fixture
def big(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    monkeypatch.setattr(console, "_STATUS", {"at": 0.0, "data": None})
    monkeypatch.setattr(queue, "load", lambda: [_lane(i) for i in range(40)])
    ts = time.strftime("%Y-%m-%dT%H:%M:%S")
    with (tmp_path / "journal.jsonl").open("w") as f:
        for n in range(100_000):
            f.write(json.dumps({"ts": ts, "event": "queue" if n % 25 == 0 else "check", "lane": f"lane{(n // 25) % 40}", "step": "s", "state": "landed" if n % 25 == 0 else "ok", "ok": True}) + "\n")
    return tmp_path


def _no_subprocess(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a subprocess on the /api/status request path")
    for name in ("run", "Popen", "check_output", "check_call", "call"):
        monkeypatch.setattr(subprocess, name, boom)


def test_the_first_status_request_is_the_light_answer_within_a_second_with_no_subprocess(big, monkeypatch):
    _no_subprocess(monkeypatch)
    gate = threading.Event()
    monkeypatch.setattr(console, "api_status", lambda *a, **k: gate.wait(10) or {"full": True})  # the full compute is still running
    console.rows_of(big)  # main() parses the journal once at start
    t = time.time()
    st = console.status_cached()
    assert time.time() - t < 1.0
    gate.set()
    assert st["partial"] is True and len(st["lanes"]) == 40
    one = st["lanes"][1]
    assert (one["state"], one["step"], one["why"]) == ("sent", "s1", "sent")
    assert 80 <= one["age_s"] <= 200, "the step's age from its entered_at"
    assert one["last_landed"]["step"] == "s", "the lane's last landing from the journal"
    assert st["lanes"][0]["why"] == "paused" and st["last_land"]


def test_the_full_answer_replaces_the_light_one_once_computed_and_requests_never_wait_for_it(big, monkeypatch):
    console.rows_of(big)  # main() parses the journal once at start
    monkeypatch.setattr(console, "api_status", lambda *a, **k: (time.sleep(0.5), {"full": True})[1])
    t = time.time()
    assert console.status_cached()["partial"] is True
    assert time.time() - t < 0.4, "the request did not wait for the compute"
    assert _wait(lambda: console._STATUS["data"])
    assert console.status_cached() == {"full": True}


def _wait(pred):
    for _ in range(200):
        if pred():
            return True
        time.sleep(0.05)
    return False


def test_repeated_requests_do_not_grow_memory(big, monkeypatch):
    _no_subprocess(monkeypatch)
    monkeypatch.setattr(console, "api_status", lambda *a, **k: {"full": True})
    console.status_cached()
    time.sleep(0.2)
    for _ in range(5):  # warm: the journal cache, the pages of the first answers
        console.status_cached()
    tracemalloc.start()
    try:
        before = tracemalloc.get_traced_memory()[0]
        for _ in range(300):
            console.status_cached()
        grown = tracemalloc.get_traced_memory()[0] - before
    finally:
        tracemalloc.stop()
    assert grown < 1_000_000, f"{grown} bytes held after 300 requests"


def test_the_light_answer_carries_every_field_the_page_reads_unguarded_and_the_page_says_it_is_partial(big):
    st = console.status_light(console.rows_of(big), queue.load())
    for k in ("alerts", "console", "open_alerts", "lanes_note", "spend_today_usd", "loop_on", "last_land_git", "closed_today_git"):
        assert k in st, k
    assert st["lanes"][1]["elapsed_s"] == st["lanes"][1]["age_s"]
    page = console.PAGE.read_text()
    assert "st.partial" in page and "l.last_landed" in page


def test_lane_why_is_one_formula_for_held_and_done_waiting():
    from fichero_builder import console_light as cl
    cur = {"state": "sent", "why": ""}
    assert cl.lane_why({"hold": True}, cur) == "held"
    assert cl.lane_why({}, {"state": "done", "why": " "}) == "done, waiting for the check"
    assert cl.lane_why({}, {"state": "red", "why": "a\nb"}) == "red: a"
    assert cl.lane_why({}, None) == "finished" and cl.lane_why({"paused": True}, cur) == "paused"


def test_a_compute_writes_the_state_it_was_started_for_not_one_swapped_in_after(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(console, "ROOT", tmp_path)
    monkeypatch.setattr(queue, "load", lambda: [])
    gate = threading.Event()
    monkeypatch.setattr(console, "api_status", lambda *a, **k: (gate.wait(10), {"full": True})[1])
    started = {"at": 0.0, "data": None}
    monkeypatch.setattr(console, "_STATUS", started)
    console.status_cached()
    later = {"at": 0.0, "data": None}
    monkeypatch.setattr(console, "_STATUS", later)  # the next test's fresh state, while this compute still runs
    gate.set()
    assert _wait(lambda: started["data"]), "the compute never landed in the state it was started for"
    assert later["data"] is None


def test_the_light_answer_reads_only_capped_journal_caches(big, monkeypatch):
    """#8331 review: the request thread's reads; an uncapped read_cached keeps every journal row for the life of the console (the #8550 4.7 GB cache)."""
    gate = threading.Event()
    monkeypatch.setattr(console, "api_status", lambda *a, **k: gate.wait(10) or {"full": True})
    calls = []
    real, me = journal.read_cached, threading.get_ident()
    monkeypatch.setattr(journal, "read_cached", lambda *a, **k: (threading.get_ident() == me and calls.append(k)) or real(*a, **k))
    st = console.status_cached()
    gate.set()
    assert st["partial"] is True and st["last_land"]
    assert calls and all(k.get("cap") is not None for k in calls), calls
