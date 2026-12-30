"""dev-workflows.run.loop-alerts, owner 2026-11-04: alerts never hang around. An informational alert clears itself when its condition
clears (the loop ticks again), any alert can be dismissed, and the console lists the open ones and, collapsed, the last 7 days' resolved."""
from __future__ import annotations

import time

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import console, journal, queue


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _answers():
    return [(r["id"], r["action"]) for r in journal.read() if r["event"] == "alert-answer"]


def test_a_heartbeat_alert_is_answered_when_the_loop_ticks_again(state):
    journal.append("loop", state="tick")
    aid = queue.heartbeat_check(30, 3, now=time.time() + 200)
    assert aid and queue.heartbeat_check(30, 3, now=time.time() + 300) is None, "one alert per silence"
    journal.append("loop", state="tick")
    assert queue.heartbeat_check(30, 3) is None
    assert _answers() == [(aid, "loop-back")]
    assert queue.heartbeat_check(30, 3) is None and _answers() == [(aid, "loop-back")], "answered once"


def test_any_alert_can_be_dismissed_and_nothing_else_changes(state, capsys):
    queue.add("ext", "/w/ext", "1.1", str(state / "b"), [7], kind="external")
    aid = queue.alert("ext", "1.1", "a question", "/e", ["approve", "send-back"])
    before = queue.load()
    assert cli.main(["alert", aid, "dismiss", "--state", str(journal.STATE)]) == 0
    assert _answers() == [(aid, "dismiss")] and queue.load() == before, "dismissed, the step untouched"
    assert cli.main(["alert", "no-such", "dismiss", "--state", str(journal.STATE)]) == 1, "an unknown id is still refused"


def test_the_console_lists_open_alerts_and_the_last_seven_days_resolved_newest_first(state):
    day = time.strftime("%Y-%m-%d")
    old = time.strftime("%Y-%m-%d", time.localtime(time.time() - 9 * 86400))
    rows = [{"ts": f"{old}T10:00:00", "event": "alert", "id": "x-1", "what": "old"},
            {"ts": f"{old}T10:01:00", "event": "alert-answer", "id": "x-1", "action": "retry", "ok": True},
            {"ts": f"{day}T09:00:00", "event": "alert", "id": "x-2", "what": "runner down"},
            {"ts": f"{day}T09:05:00", "event": "alert-answer", "id": "x-2", "action": "runner-back", "ok": True},
            {"ts": f"{day}T09:10:00", "event": "alert", "id": "x-3", "what": "a question", "actions": ["approve"]},
            {"ts": f"{day}T09:20:00", "event": "alert", "id": "x-4", "what": "noise"},
            {"ts": f"{day}T09:21:00", "event": "alert-answer", "id": "x-4", "action": "dismiss", "ok": True}]
    st = console.status(rows, [], today=day)
    assert [a["id"] for a in st["open_alerts"]] == ["x-3"]
    assert [(a["id"], a["answer"]) for a in st["resolved_alerts"]] == [("x-4", "dismiss"), ("x-2", "runner-back")], "7 days, newest first"


def test_dismiss_through_the_console_clears_every_open_alert_of_the_same_kind_and_no_other(state, monkeypatch):
    """Owner 2026-11-05: Dismiss "did nothing": 75 identical runner alerts were open, and each click only showed the next. End to end through
    the console's own /api/action and the real `builder alert` it runs: one Dismiss answers every open alert of that kind; another kind stays."""
    import json
    import threading
    import urllib.request
    monkeypatch.setattr(console, "ROOT", state)
    ids = [queue.alert("check", "remote", f"the daily sync of imac failed; trying air: ssh port {22 + n}", "imac", [])
           for n in range(3)]
    other = queue.alert("check", "remote", "the daily sync of air failed; the tests ran here", "air", [])
    srv = console.server("127.0.0.1", 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        req = urllib.request.Request(url + "/api/action", data=json.dumps({"verb": "alert", "args": {"id": ids[1], "action": "dismiss"}}).encode(),
                                     method="POST", headers={"Content-Type": "application/json", "X-Builder-Token": console.TOKEN})
        assert json.loads(urllib.request.urlopen(req, timeout=60).read())["ok"]
        console._status_recompute()  # #8331: a first request is the light answer, which holds no alerts
        for _ in range(300):  # the verb runs in the console's thread: wait for it, as a person's refresh does
            st = json.loads(urllib.request.urlopen(url + "/api/status", timeout=10).read())
            if len(st["open_alerts"]) <= 1:
                break
            time.sleep(0.1)
        assert [a["id"] for a in st["open_alerts"]] == [other], "every imac alert answered by one click; the Air's stays"
    finally:
        srv.shutdown()
    assert sorted(i for i, act in _answers() if act == "dismiss") == sorted(ids)


def test_dismiss_all_answers_every_open_alert(state):
    ids = [queue.alert("l", str(n), f"kind {'abc'[n]}", "/e", []) for n in range(3)]
    queue.answer(ids[0], "dismiss")
    assert queue.answer("all", "dismiss") == (0, "dismissed 2 open alert(s)")
    assert console.status(journal.read(), [])["open_alerts"] == []
    assert queue.answer("all", "dismiss") == (0, "dismissed 0 open alert(s)")


def test_a_dead_waiters_lock_row_is_not_shown_as_a_wait(state):
    import os
    journal.append("lock", state="waiting", name="heavy", holder="1 x", what="dead", pid=2 ** 22 + 12345)
    journal.append("lock", state="waiting", name="guards", holder="2 y", what="alive", pid=os.getpid())
    st = console.api_status(journal.read(), [], commit=lambda *a, **k: ("", 0))
    assert [w["what"] for w in st["lock_waits"]] == ["alive"]


def test_a_rung_alert_has_an_id_says_itself_once_and_dismisses(state):
    """#6589: the perf and security rungs journalled id-less alerts; 69 sat on the console and no answer could reach them."""
    from fichero_builder import check_tool
    journal.path().parent.mkdir(parents=True, exist_ok=True)
    with journal.path().open("a") as f:  # pre-#6589 shape, written raw: journal.append refuses an id-less alert now
        f.write('{"event": "alert", "rung": "perf", "detail": "an old id-less row"}\n')
    check_tool._rung_alert("perf", "perf (report-only) would be red: REFUSED: no pinned version")
    check_tool._rung_alert("perf", "perf (report-only) would be red: REFUSED: no pinned version")
    open_ = console.status(journal.read(), [])["open_alerts"]
    assert [a["step"] for a in open_] == ["rung-perf"], "one open alert, the id-less row not listed"
    assert queue.answer(open_[0]["id"], "dismiss")[0] == 0
    assert console.status(journal.read(), [])["open_alerts"] == []


def test_ask_owner_on_an_alert_with_issues_and_no_queue_step_comments_on_those_issues(state, tmp_path):
    """A review's owner question has a lane id but no queue step: `ask-owner` goes to the issues the alert carries."""
    calls = tmp_path / "calls"
    gh = tmp_path / "gh"
    gh.write_text(f"#!/bin/sh\necho \"$*\" >> {calls}\n")
    gh.chmod(0o755)
    aid = queue.alert("review-x", "question-1", "Which unit?", "/r", ["ask-owner", "park"], issues=[5])
    assert queue.answer(aid, "ask-owner", gh=str(gh), cwd=str(tmp_path)) == (0, f"{aid}: ask-owner")
    assert "issue edit 5 --add-label needs-your-decision" in calls.read_text() and "Which unit?" in calls.read_text()
    bare = queue.alert("review-x", "question-2", "q", "/r", ["ask-owner"])
    assert queue.answer(bare, "ask-owner", gh=str(gh))[0] == 1, "no issues and no step: still refused"


def test_dismissing_a_blocked_steps_alert_parks_the_step_and_the_lane_goes_on(state):
    """2026-12-07 (run.loop-dismiss-parks), reverses #6466: Dismiss on a WAITING alert parked the step and moved it to the end.
    A dismissed alert closes the alert and leaves its BLOCKED step where it is; only a park parks."""
    queue.add("ext", "/w/ext", "batch-1", str(state / "b"), [7], kind="external")
    queue.add("ext", "/w/ext", "batch-2", str(state / "b"), [8])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", why="WAITING: a question")
    queue.save(lanes)
    aid = queue.alert("ext", "batch-1", "asked", "/e", ["retry", "park"])
    assert cli.main(["alert", aid, "dismiss", "--state", str(journal.STATE)]) == 0
    assert [(s["step"], s["state"]) for s in queue.load()[0]["steps"]] == [("batch-1", "blocked"), ("batch-2", "queued")]
    assert queue.reorder("ext", "batch-1", "park") == ""  # only a park parks
    assert [(s["step"], s["state"]) for s in queue.load()[0]["steps"]] == [("batch-2", "queued"), ("batch-1", "parked")]


def test_dismiss_all_parks_every_blocked_step_behind_its_alerts(state):
    """Reverses the old rule: dismiss-all closes every alert and parks none."""
    queue.add("a", "/w/a", "s1", str(state / "b"), [7], kind="external")
    queue.add("b", "/w/b", "s1", str(state / "b"), [8], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked")
    queue.save(lanes)
    queue.alert("a", "s1", "red", "/e", ["retry"]), queue.alert("b", "s1", "a note", "/e", [])
    assert cli.main(["alert", "all", "dismiss", "--state", str(journal.STATE)]) == 0
    assert [x["steps"][0]["state"] for x in queue.load()] == ["blocked", "queued"]


def test_a_parked_step_keeps_its_place_ahead_of_the_steps_that_wait_for_it(state):
    """2026-12-07: engine-startup-lifecycle 1.2 was parked to the end; 1.3 and 1.4 waited for it and waited forever. Its dependents (and theirs) go with it, behind it."""
    queue.add("m1", "/w/m1", "1.1", str(state / "b"), [1], alone=True)
    queue.add("m1", "/w/m1", "1.2", str(state / "b"), [2], alone=True)
    queue.add("m1", "/w/m1", "1.3", str(state / "b"), [3], waits=["1.2"], alone=True)
    queue.add("m1", "/w/m1", "1.4", str(state / "b"), [4], waits=["1.3"], alone=True)
    queue.add("m1", "/w/m1", "2.1", str(state / "b"), [5], alone=True)
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "landed"
    lanes[0]["cursor"] = 1
    queue.save(lanes)
    assert queue.reorder("m1", "1.2", "park") == ""
    assert [(s["step"], s["state"]) for s in queue.load()[0]["steps"]] == [("1.1", "landed"), ("2.1", "queued"), ("1.2", "parked"), ("1.3", "queued"), ("1.4", "queued")]


@pytest.mark.parametrize("step_state", ["sent", "fixing", "blocked"])
def test_dismissing_an_alert_leaves_a_step_whose_session_is_at_work_where_it_is(state, step_state):
    """local.dismiss-never-parks-in-flight (#8738): a step sent back, retried or blocked with a live session is not parked by Dismiss or Dismiss All."""
    queue.add("ext", "/w/ext", "batch-1", str(state / "b"), [7], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state=step_state, proc="proc-1", session="live")
    queue.save(lanes)
    a1 = queue.alert("ext", "batch-1", "red", "/e", ["retry", "park"])
    a2 = queue.alert("ext", "batch-1", "again", "/e", ["retry"])
    assert cli.main(["alert", a1, "dismiss", "--state", str(journal.STATE)]) == 0
    assert cli.main(["alert", "all", "dismiss", "--state", str(journal.STATE)]) == 0
    assert sorted(i for i, act in _answers() if act == "dismiss") == sorted([a1, a2])
    (s,) = queue.load()[0]["steps"]
    assert s["state"] == step_state and s["proc"] == "proc-1", "dismissed, the step still where it was"
