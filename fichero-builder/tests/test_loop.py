"""dev-workflows.run.loop (Steps 2.9-2.11): `builder loop` keeps every lane going with no person: DONE -> fetch -> check ->
review -> landed --push -> the next step; a red goes back to the worker; every tick a heartbeat row. Processes are fakes."""
from __future__ import annotations

import json
import os
import re
import signal
import time
from pathlib import Path

import pytest

from fichero_builder import __main__ as cli
from fichero_builder import console, done_range, journal, queue
from test_queue_verb import Fake, lane, steps


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    monkeypatch.setattr(cli, "_done_swift_gate", lambda root, sha, repo: None)  # lanes here sit at fake paths (/w/ext): the done's Swift gate (#8956) is tested in test_done_swift_gate.py
    for n in ("1.1", "1.2"):
        (tmp_path / f"b{n}").write_text(f"brief {n}")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[loop]\nlanes = 1\nrounds = 1\n')
    return tmp_path


def test_a_restart_mid_chain_resumes_the_step_and_never_lands_it_twice(state):
    """run.loop: killed between check and land, a fresh loop (new handles) picks the step up where the journal left it."""
    lane(state)
    fake = Fake()
    crashed = []

    def chain(lane_, step, stage):
        if not crashed:
            stage("checking")
            crashed.append(1)
            raise KeyboardInterrupt  # the process dies mid-chain
        return Fake.chain(fake, lane_, step, stage)
    fake.procs.chain = chain
    with pytest.raises(KeyboardInterrupt):
        queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "checking"
    assert queue.run(fake.procs, workers_n=1, push=True, heartbeat=True, out=lambda s: None) == 0
    assert fake.landed_calls == [("h1.1", True), ("h1.2", True)], "each step landed once"
    assert [r for r in journal.read() if r["event"] == "loop" and r.get("state") == "tick"], "a heartbeat row a tick"
    tick = [r for r in journal.read() if r["event"] == "loop" and r.get("state") == "tick"][-1]
    assert isinstance(tick["took"], float) and isinstance(tick["phases"], dict), "#7762: the tick row says how long the tick took and where"
    text = queue.path().read_text()
    assert text.count("\n") == len(queue.load()) + 2 and json.loads(text)["lanes"], "#7762: queue.json is one lane a line, by the C encoder"
    assert (journal.STATE / "loop.pid").read_text().strip() == str(os.getpid()), "the loop names itself for the watchdog"


def test_a_restart_mid_review_starts_the_review_again_and_lands_once(state):
    """local.restart-resumes-the-night (#8738): a review stage running at the crash starts again, never lands twice (the check stage: the test above)."""
    stage_at_crash = "reviewing"
    lane(state)
    fake = Fake()
    crashed = []

    def chain(lane_, step, stage):
        if not crashed:
            stage("checking"), stage(stage_at_crash)
            crashed.append(1)
            raise KeyboardInterrupt
        return Fake.chain(fake, lane_, step, stage)
    fake.procs.chain = chain
    with pytest.raises(KeyboardInterrupt):
        queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == stage_at_crash
    assert queue.run(fake.procs, workers_n=1, push=True, heartbeat=True, out=lambda s: None) == 0
    assert fake.landed_calls == [("h1.1", True), ("h1.2", True)], "each step landed once"


def test_a_red_with_no_live_session_starts_a_new_one_on_a_fix_brief_with_the_findings(state):
    """run.loop-fix-rounds / run.loop-tell: the findings went into the feed of a session that was gone; now a new session
    starts on the step's brief plus the findings."""
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "ladder red", "findings": "test_x failed"}]})
    started, base_chain, base_start = [], fake.procs.chain, fake.procs.start

    def chain(lane_, step, stage):
        if step["step"] == "1.1" and fake.chains.get("1.1"):
            fake.alive_now = False  # the session is gone by the time its first check is red
        return base_chain(lane_, step, stage)

    def start(lane_, step):
        started.append(step.get("resume_brief") or step["brief"])
        return base_start(lane_, step)
    fake.procs.chain, fake.procs.start = chain, start
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert len(started) >= 2 and started[0] == str(state / "b1.1"), started
    fix = open(started[1]).read()
    assert "test_x failed" in fix and "brief 1.1" in fix, "the new session gets the brief and the findings"
    assert fake.sent == ["brief 1.2"], "nothing was written into the dead session's feed"


def test_a_not_ready_review_goes_back_as_a_fix_and_the_next_round_ready_lands(state):
    """run.loop-fix-rounds: NOT READY -> the findings go back to the same worker -> the chain runs again -> READY lands."""
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "not-ready", "why": "NOT READY", "findings": "the review: x is wrong"}]})
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert "the review: x is wrong" in fake.sent[0], "the findings went into the live session"
    assert len(fake.starts) == 1 and fake.sent[1] == "brief 1.2"
    assert steps()["1.1"]["state"] == "landed" and steps()["1.1"]["rounds"] == 1 and not _alerts()


def test_three_reds_are_one_alert_the_lane_is_parked_and_the_other_lane_goes_on(state):
    """run.loop-fix-rounds: after the last round the lane parks with ONE alert; a parked lane never blocks the other lane."""
    for n in ("a.1", "b.1"):
        (state / f"b{n}").write_text(f"brief {n}")
    queue.add("ma", "/w/ma", "a.1", str(state / "ba.1"), [7])
    queue.add("mb", "/w/mb", "b.1", str(state / "bb.1"), [8])
    bad = {"ok": False, "kind": "red", "why": "ladder red", "findings": "test_x failed"}
    fake = Fake(chains={"a.1": [dict(bad), dict(bad), dict(bad)]})
    assert queue.run(fake.procs, workers_n=2, push=True, lanes_n=2, out=lambda s: None) == 0
    by = {x["id"]: {s["step"]: s for s in x["steps"]} for x in queue.load()}
    assert by["ma"]["a.1"]["state"] == "blocked" and by["ma"]["a.1"]["rounds"] == 2, "parked after the last round"
    assert by["mb"]["b.1"]["state"] == "landed", "the other lane went on"
    assert [h for h, _ in fake.landed_calls] == ["hb.1"], "the parked lane landed nothing"
    (a,) = _alerts()
    assert a["lane"] == "ma" and a["step"] == "a.1" and "ladder red" in a["what"]


def test_a_lane_with_no_open_step_left_rolls_on_to_the_next_milestone_and_builds_nothing(state):
    """run.loop-rolls-on: when a lane's milestone has no open step, the lane takes the first milestone no lane holds; the loop
    builds nothing at a milestone's end (run.nightly-build)."""
    fake = Fake()
    names = ["ma", "mb"]
    for n in names:
        (state / f"b{n}").write_text(f"brief {n}")
    taken_log = []

    def next_milestone(taken):
        n = next((x for x in names if x not in taken), None)
        if n is None:
            return None
        taken_log.append(n)
        return n, f"/w/{n}", [{"step": f"{n}.1", "brief": str(state / f"b{n}"), "issues": [1], "waits": []}]
    fake.procs.next_milestone = next_milestone
    assert queue.run(fake.procs, workers_n=1, push=True, lanes_n=1, out=lambda s: None) == 0
    assert taken_log == ["ma", "mb"] and [h for h, _ in fake.landed_calls] == ["hma.1", "hmb.1"]
    rows = [r["state"] for r in journal.read() if r["event"] == "queue"]
    assert rows.count("landed") == 2 and not {"built", "build-failed"} & set(rows), "a milestone's end builds nothing"


def test_rounds_come_from_the_loop_table(state, monkeypatch):
    calls = {}
    monkeypatch.setattr(queue, "ROUNDS", queue.ROUNDS)  # restored after: the verb sets the module's round count
    monkeypatch.setattr(queue, "real_procs", lambda root: Fake().procs)
    monkeypatch.setattr(queue, "run", lambda procs, **k: calls.update(k) or 0)
    assert cli.main(["loop", "--root", str(state), "--state", str(state / "s")]) == 0
    assert calls["push"] is True and calls["forever"] is True and calls["heartbeat"] is True and calls["lanes_n"] == 1
    assert queue.ROUNDS == 1, "[loop].rounds"


def test_tell_puts_a_finding_into_the_live_session_and_refuses_with_a_row_when_there_is_none(state, capsys):
    lane(state)
    feed = state / "feed"
    feed.mkdir()
    lanes = queue.load()
    lanes[0].update(feed=str(feed), seq=3)
    queue.save(lanes)
    assert cli.main(["queue", "tell", "--lane", "m1", "--text", "capability reference stale: run the generator", "--state", str(state / "s")]) == 0
    assert (feed / "msg-4.txt").read_text().startswith("capability reference stale") and queue.load()[0]["seq"] == 4
    lanes = queue.load()
    lanes[0]["feed"] = ""
    queue.save(lanes)
    assert cli.main(["queue", "tell", "--lane", "m1", "--text", "x", "--state", str(state / "s")]) == 1
    assert "no live session" in capsys.readouterr().out
    assert [r["state"] for r in journal.read() if r["event"] == "queue" and r.get("state") in ("told", "tell-refused")] == ["told", "tell-refused"]


def test_a_told_text_is_in_the_brief_and_the_retry_brief_a_restarted_session_reads(state):
    """#7166: a ruling sent by `queue tell` reached only the live session; the restart read the brief and asked again."""
    lane(state)
    feed = state / "feed"
    feed.mkdir()
    retry = state / "retry-1.1.txt"
    retry.write_text("brief 1.1\n\nretry note\n")
    lanes = queue.load()
    lanes[0].update(feed=str(feed), seq=0)
    lanes[0]["steps"][0]["resume_brief"] = str(retry)
    queue.save(lanes)
    assert cli.main(["queue", "tell", "--lane", "m1", "--text", "RULING: use the 1.2 format", "--state", str(state / "s")]) == 0
    assert "RULING: use the 1.2 format" in (state / "b1.1").read_text()
    assert "RULING: use the 1.2 format" in retry.read_text()
    assert "RULING: use the 1.2 format" in Path(queue.brief_of(queue.load()[0]["steps"][0])).read_text()
    assert "RULING" not in (state / "b1.2").read_text(), "only the step in hand"


def test_a_note_for_a_later_step_stays_queued_and_the_current_steps_message_holds_only_its_own_text(state):  # #8484
    lane(state)
    feed = state / "feed"
    feed.mkdir()
    lanes = queue.load()
    lanes[0].update(feed=str(feed), seq=0)
    queue.save(lanes)
    st = ["--state", str(state / "s")]
    assert cli.main(["queue", "tell", "--lane", "m1", "--step", "1.2", "--text", "NOTE-FOR-1.2", *st]) == 0
    assert not list(feed.glob("msg-*.txt")) and queue.load()[0]["seq"] == 0, "nothing reaches the session for another step"
    assert "NOTE-FOR-1.2" in (state / "b1.2").read_text() and "NOTE-FOR-1.2" not in (state / "b1.1").read_text()
    assert cli.main(["queue", "tell", "--lane", "m1", "--step", "1.1", "--text", "ANSWER-FOR-1.1", *st]) == 0
    msg = (feed / "msg-1.txt").read_text()
    assert "ANSWER-FOR-1.1" in msg and "NOTE-FOR-1.2" not in msg and "brief 1.2" not in msg
    assert [r["state"] for r in journal.read() if r["event"] == "queue" and r.get("state") in ("told", "tell-queued")] == ["tell-queued", "told"]


def test_a_note_for_a_later_step_is_queued_with_no_live_session_and_a_done_step_is_refused(state):  # #8484
    lane(state)
    st = ["--state", str(state / "s")]
    assert not queue.load()[0].get("feed")
    assert cli.main(["queue", "tell", "--lane", "m1", "--step", "1.2", "--text", "LATER-NOTE", *st]) == 0
    assert "LATER-NOTE" in (state / "b1.2").read_text()
    assert [r["state"] for r in journal.read() if r["event"] == "queue" and str(r.get("state", "")).startswith("tell")] == ["tell-queued"]
    lanes = queue.load()
    lanes[0]["cursor"] = 1
    queue.save(lanes)
    assert cli.main(["queue", "tell", "--lane", "m1", "--step", "1.1", "--text", "TOO-LATE", *st]) == 1
    assert "TOO-LATE" not in (state / "b1.1").read_text()


def _alerts():
    return [r for r in journal.read() if r["event"] == "alert"]


def test_every_stop_is_an_alert_with_evidence_and_actions_and_retry_lands_it(state, tmp_path):
    """run.loop-alerts: the manager reads one row (what, evidence, actions) and answers with one verb."""
    lane(state)
    could_not = {"ok": False, "kind": "error", "why": "the ladder could not start", "evidence": "/s/ladder-m1.json"}
    fake = Fake(chains={"1.1": [could_not, dict(could_not)]})  # #6893: the first error is retried at once by its rule; the second is the alert
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert a["lane"] == "m1" and a["step"] == "1.1" and "could not start" in a["what"] and a["evidence"] == "/s/ladder-m1.json"
    assert a["actions"] == ["retry", "park", "ask-owner"]
    assert cli.main(["alert", a["id"], "launch", "--state", str(state / "s")]) == 1, "an action the alert does not offer is refused"
    assert cli.main(["alert", a["id"], "retry", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "landed" and steps()["1.2"]["state"] == "landed"
    assert [(r["action"], r["ok"]) for r in journal.read() if r["event"] == "alert-answer"] == [("launch", False), ("retry", True)]


def test_needs_maintainer_is_an_alert_with_the_pinned_diff_and_approve_reruns_as_maintainer(state):
    """run.loop-needs-maintainer: a pinned file changed on purpose is the manager's call, not the worker's."""
    lane(state)
    seen = []
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "needs-maintainer", "why": "pinned-checks: scripts/verify_workflows.py changed",
                                 "evidence": "/s/pinned-m1.diff"}]})
    base_chain = fake.procs.chain
    fake.procs.chain = lambda lane_, step, stage: seen.append(bool(step.get("maintainer"))) or base_chain(lane_, step, stage)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert a["actions"] == ["approve", "send-back"] and a["evidence"] == "/s/pinned-m1.diff"
    assert steps()["1.1"]["rounds"] == 0, "never sent back to the worker on its own"
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert seen[:2] == [False, True] and steps()["1.1"]["state"] == "landed"


def test_send_back_and_ask_owner(state, tmp_path):
    calls = tmp_path / "calls"
    gh = tmp_path / "gh"
    gh.write_text(f'#!/bin/sh\necho "$*" >> {__import__("shlex").quote(str(calls))}\n')
    gh.chmod(0o755)
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "error", "why": "boom"}, {"ok": False, "kind": "error", "why": "boom again"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    first = _alerts()[-1]
    assert cli.main(["alert", first["id"], "ask-owner", "--state", str(state / "s"), "--gh", str(gh)]) == 0
    assert "issue edit 7 --add-label needs-your-decision" in calls.read_text()
    assert cli.main(["alert", first["id"], "send-back", "--state", str(state / "s")]) == 1, "not offered for an error"
    assert cli.main(["alert", first["id"], "park", "--state", str(state / "s")]) == 0
    assert steps()["1.1"]["state"] == "blocked"


def test_a_stale_heartbeat_is_one_alert_per_silence_and_a_fresh_one_is_none(state, capsys):
    """run.loop-alerts: the watchdog reads only the journal; no tick for more than three ticks is an alert, said once."""
    assert queue.heartbeat_check(30, 3) is not None, "no tick ever is stale"
    journal.append("loop", state="tick", lanes=[], busy=False)
    t = journal.read()[-1]["ts"]
    import time
    at = time.mktime(time.strptime(t, "%Y-%m-%dT%H:%M:%S"))
    assert queue.heartbeat_check(30, 3, now=at + 90) is None
    aid = queue.heartbeat_check(30, 3, now=at + 91)
    a = [r for r in journal.read() if r["event"] == "alert" and r["id"] == aid]
    assert a and a[0]["step"] == "heartbeat" and "91 s" in a[0]["what"] and a[0]["evidence"] == str(journal.path())
    assert queue.heartbeat_check(30, 3, now=at + 500) is None, "said once per silence"
    journal.append("loop", state="tick", lanes=[], busy=False)
    assert queue.heartbeat_check(30, 3) is None
    assert cli.main(["heartbeat", "--state", str(journal.STATE)]) == 0


def test_the_launch_agents_keep_the_loop_alive_and_run_the_watchdog_every_three_ticks(state):
    import plistlib
    paths = queue.launch_agents(state, state / "la", state=state / "s", tick_s=30, branch="main")
    loop, hb, _console, _release = (plistlib.loads(p.read_bytes()) for p in paths)
    assert loop["KeepAlive"] is True
    assert loop["ProgramArguments"][1:4] == ["-m", "fichero_builder", "loop"] and "--state" in loop["ProgramArguments"]
    assert hb["StartInterval"] == 90 and hb["ProgramArguments"][1:4] == ["-m", "fichero_builder", "heartbeat"] and "KeepAlive" not in hb


def test_a_one_lane_chain_runs_beside_the_ticks_so_the_heartbeat_keeps_beating(state):
    """run.loop-alerts: a 15-minute ladder inside the tick would make every check a stale heartbeat."""
    import threading
    lane(state)
    fake = Fake()
    go, sleeps = threading.Event(), []

    def chain(lane_, step, stage):
        assert go.wait(5), "the ticks never went on while the chain ran"
        return Fake.chain(fake, lane_, step, stage)

    def sleep(s):
        sleeps.append(s)
        if len(sleeps) == 3:
            go.set()
    fake.procs.chain, fake.procs.sleep = chain, sleep
    assert queue.run(fake.procs, workers_n=1, push=True, heartbeat=True, out=lambda s: None) == 0
    assert fake.landed_calls == [("h1.1", True), ("h1.2", True)]
    assert sum(1 for r in journal.read() if r["event"] == "loop" and r.get("state") == "tick") >= 3


def test_builder_done_on_an_external_lane_lands_it_and_no_worker_is_started(state, capsys):
    """run.loop-external-lane: a plain Claude Code lane lands through the loop; a red is an alert, never a fix round."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    queue.add("ext", "/w/ext", "1.2", str(state / "b1.2"), [8], waits=["1.1"])
    fake = Fake(chains={"1.2": [{"ok": False, "kind": "red", "why": "pytest red", "findings": "t1 failed", "evidence": "/l.json"}]})
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert fake.starts == [] and steps()["1.1"]["state"] == "queued", "no worker: it waits for its DONE"
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert fake.starts == [] and fake.landed_calls == [("h1.1", True)] and steps()["1.1"]["state"] == "landed"
    assert cli.main(["done", "ext", "def456", "--state", str(journal.STATE)]) == 0
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert steps()["1.2"]["state"] == "blocked" and fake.sent == [], "a red on an external lane is an alert, not a fix brief"
    assert [(r["lane"], r["evidence"]) for r in journal.read() if r["event"] == "alert"] == [("ext", "/l.json")]
    lane(state)
    assert cli.main(["done", "m1", "abc", "--state", str(journal.STATE)]) == 1 and "no external lane" in capsys.readouterr().out


def _dirs(tmp_path):
    out = []
    for n in ("jail-root", "m2"):
        (tmp_path / n).mkdir()
        out.append(str(tmp_path / n))
    return out


def test_a_step_that_moves_another_lanes_tree_or_the_jail_root_alerts(state, tmp_path):
    JR, W2 = _dirs(tmp_path)
    """run.loop-machine-checked: after a step's DONE the jail root and every quiet lane's worktree are unmoved and clean as
    they were when it started; a moved one is an alert naming it, and the step itself still lands."""
    lane(state)
    queue.add("m2", W2, "2.1", str(state / "b1.1"), [9])
    lanes = queue.load()
    lanes[1]["paused"] = True  # quiet: its own worker never starts
    queue.save(lanes)
    world = {JR: "r1 clean", W2: "a1 clean"}
    fake = Fake()
    fake.procs.jail_root, fake.procs.trees = JR, lambda paths: {p: world[p] for p in paths}
    base_start = fake.procs.start

    def start(lane_, step):  # m1's worker commits in m2's tree on its first step
        if step["step"] == "1.1":
            world[W2] = "a2 dirty 1234"
        return base_start(lane_, step)
    fake.procs.start = start
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    (a,) = _alerts()
    assert a["lane"] == "m1" and a["step"] == "1.1" and f"{W2}: a1 clean -> a2 dirty 1234" in a["what"] and JR not in a["what"]
    assert steps()["1.1"]["state"] == "landed" and steps()["1.2"]["state"] == "landed", "an alert, not a stop"
    assert "trees" not in steps()["1.1"], "the snapshot is spent at the check"


def test_a_tree_removed_during_the_step_did_not_move_by_a_stray_write(state, tmp_path):
    """#6589 2026-11-20: another lane's worktree removed while the step ran read 'clean -> unreadable clean' and alerted."""
    lane(state)
    gone = tmp_path / "wt-gone"
    gone.mkdir()
    queue.add("m2", str(gone), "2.1", str(state / "b1.1"), [9])
    lanes = queue.load()
    lanes[1]["paused"] = True
    queue.save(lanes)
    world = {str(gone): "a1 clean"}
    fake = Fake()
    fake.procs.trees = lambda paths: {p: world[p] if os.path.isdir(p) else "unreadable clean" for p in paths}
    base_start = fake.procs.start

    def start(lane_, step):
        if step["step"] == "1.1":
            gone.rmdir()
        return base_start(lane_, step)
    fake.procs.start = start
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert _alerts() == []


def test_a_landed_lanes_worktree_is_not_in_the_snapshot_list(state, tmp_path):
    lane(state)
    queue.add("m2", str(tmp_path), "2.1", str(state / "b1.1"), [9])
    lanes = queue.load()
    lanes[1]["steps"][0]["state"] = "landed"
    lanes[1]["cursor"] = 1
    queue.save(lanes)
    fake = Fake()
    assert str(tmp_path) not in queue._others(queue.load()[0], {}, fake.procs)
    lanes = queue.load()
    lanes[1]["steps"][0]["state"], lanes[1]["cursor"] = "queued", 0
    queue.save(lanes)
    assert str(tmp_path) in queue._others(queue.load()[0], {}, fake.procs), "a queued lane stays in"


def test_a_landing_meanwhile_excuses_the_jail_root_and_a_busy_lane_is_not_checked(state, tmp_path):
    JR, W2 = _dirs(tmp_path)
    lane(state)
    queue.add("m2", W2, "2.1", str(state / "b1.1"), [9])
    world = {JR: "r1 clean", W2: "a1 clean"}
    fake = Fake()
    fake.procs.jail_root, fake.procs.trees = JR, lambda paths: {p: world[p] for p in paths}

    def row(lane_):  # by the DONE, another landing has refreshed the root and m2's own worker has committed
        world[JR], world[W2] = "r2 clean", "a2 clean"
        journal.append("landed", sha="x" * 40, step="jail-root", ok=True, detail="root fast-forwarded")
        return {"moved": True} if lane_["seq"] in fake.seqs else None
    fake.procs.row = row
    queue.run(fake.procs, workers_n=2, push=False, out=lambda s: None)
    assert _alerts() == []


def test_stop_tells_the_worker_closes_its_session_after_the_grace_and_resume_starts_a_fresh_one_from_the_tree(state):
    """`queue stop` (manager 2026-11-02): pause = no new step is fed; stop = the worker is told to commit what is green, its
    session is closed after the grace, the tree is kept, and resume starts a fresh session on the same step from the tree."""
    lane(state)
    fake = Fake()
    working = fake.procs.row
    fake.procs.row = lambda lane_: None  # the worker is mid-step
    handles: dict = {}

    def tick():
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    tick()
    assert steps()["1.1"]["state"] == "sent" and "m1" in handles
    feed = state / "feed"
    feed.mkdir()
    lanes = queue.load()
    lanes[0]["feed"] = str(feed)
    queue.save(lanes)
    assert cli.main(["queue", "stop", "--lane", "m1", "--grace", "3600", "--state", str(state / "s")]) == 0
    assert max(feed.iterdir()).read_text().startswith("STOP (the owner): commit what is green now")
    tick()
    assert fake.stops == [] and "m1" in handles, "within the grace the session is kept"
    lanes = queue.load()
    lanes[0]["stop_at"] = 1  # the grace is over
    queue.save(lanes)
    tick()
    assert fake.stops == ["m1"] and "m1" not in handles and steps()["1.1"]["state"] == "queued"
    assert queue.load()[0]["paused"] and "stop_at" not in queue.load()[0]
    tick()
    assert len(fake.starts) == 1, "stopped: nothing starts until resume"
    assert cli.main(["queue", "resume", "--lane", "m1", "--state", str(state / "s")]) == 0
    fake.procs.row = working
    tick()
    assert len(fake.starts) == 2 and fake.starts[-1][1] == "1.1", "a fresh session on the same step"
    assert "Continue from the tree" in open(steps()["1.1"]["resume_brief"]).read()
    assert [r["state"] for r in journal.read() if r["event"] == "queue" and r.get("state") in ("stop", "stopped")] == ["stop", "stopped"]
    assert cli.main(["queue", "stop", "--lane", "nope", "--state", str(state / "s")]) == 1


def test_stop_on_an_idle_lane_closes_its_window_too(state):
    """2026-11-11: `queue stop` on a lane with no live handle (idle between steps, or a loop restarted since) left its tmux window
    open; the owner killed it by hand as the jail user. The grace path closes the lane's session whether the loop holds a handle."""
    lane(state)
    fake = Fake()
    assert cli.main(["queue", "stop", "--lane", "m1", "--grace", "0", "--state", str(state / "s")]) == 0
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert fake.stops == ["m1"] and "stop_at" not in queue.load()[0] and fake.starts == []


def test_weakened_tests_are_an_alert_with_the_test_diff_and_approve_reruns_recording_the_approval(state):
    """Manager 2026-11-02: weakened tests had no approve path. Now: the same alert as needs-maintainer (evidence the test
    files' diff, actions approve|send-back); approve re-runs the step's check with approve_weakened, not --maintainer."""
    lane(state)
    seen = []
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "weakened-tests", "why": "weakened tests at abc: test_old.py",
                                 "evidence": "/s/weakened-m1.diff"}]})
    base_chain = fake.procs.chain
    fake.procs.chain = lambda lane_, step, stage: seen.append((bool(step.get("approve_weakened")), bool(step.get("maintainer")))) or base_chain(lane_, step, stage)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert a["actions"] == ["approve", "send-back"] and a["evidence"] == "/s/weakened-m1.diff"
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert seen[:2] == [(False, False), (True, False)], "approve re-ran the check recording the approval, never as a maintainer batch"
    assert steps()["1.1"]["state"] == "landed"


def test_external_lanes_hold_their_milestone_but_are_not_the_loops_lanes_and_a_finished_lane_is_briefed_again(state, monkeypatch):
    """Soak 2026-11-02: two external lanes filled `lanes = 1`, so the loop took nothing; a lane that landed a batch kept its
    milestone forever, so its open issues were never briefed; re-briefing only landed steps must not loop."""
    monkeypatch.setattr(queue, "_SKIPPED", set())
    queue.add("lane-sharing", "/w/s", "2.3", str(state / "b1.1"), [], kind="external")
    queue.add("dev-workflows", "/w/h", "held", str(state / "b1.1"), [], kind="external")
    queue.add("image-enhancement", "/w/land-ie", "ie-batch2", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[2]["steps"][0]["state"] = "checking"  # the loop is landing ie-batch2: that uses its one lane
    queue.save(lanes)
    assert queue.feed(Fake().procs, 1, out=lambda s: None) is False
    lanes = queue.load()
    lanes[2]["steps"][0]["state"], lanes[2]["cursor"] = "landed", 1  # ie-batch2 landed through the chain
    queue.save(lanes)
    asked = []

    def nxt(taken):
        asked.append(set(taken))
        if "image-enhancement" not in taken:
            return "image-enhancement", "/jail/wt-image-enhancement", [{"step": "1.1", "brief": str(state / "b1.1"), "issues": [7]}]
        return None
    fake = Fake()
    fake.procs.next_milestone = nxt
    assert queue.feed(fake.procs, 1, out=lambda s: None) is True
    assert {"lane-sharing", "dev-workflows"} <= asked[0] and "image-enhancement" not in asked[0], "external lanes hold; a finished one frees"
    ie = next(x for x in queue.load() if x["id"] == "image-enhancement")
    assert ie["kind"] == "worker" and ie["worktree"] == "/jail/wt-image-enhancement" and [s["step"] for s in ie["steps"]] == ["ie-batch2", "1.1"]
    assert queue.feed(fake.procs, 1, out=lambda s: None) is False, "one worker lane busy: lanes = 1 is full"
    lanes = queue.load()
    lanes[2]["steps"][1]["state"], lanes[2]["cursor"] = "landed", 2
    queue.save(lanes)
    fake.procs.next_milestone = lambda taken: ("image-enhancement", "/jail/wt-image-enhancement", [{"step": "1.1", "brief": str(state / "b1.1"), "issues": [7]}]) if "image-enhancement" not in taken else None
    assert queue.feed(fake.procs, 1, out=lambda s: None) is False, "a finished worker lane keeps its milestone: never a loop"
    assert [s["step"] for s in next(x for x in queue.load() if x["id"] == "image-enhancement")["steps"]] == ["ie-batch2", "1.1"]


def test_a_red_on_base_refusal_is_an_alert_and_approve_reruns_with_approve_red(state):
    lane(state)
    seen = []
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red-on-base", "why": "red-on-base at abc: NOT RED ON BASE: test_x.py", "evidence": "/s/ladder.json"}]})
    base_chain = fake.procs.chain
    fake.procs.chain = lambda lane_, step, stage: seen.append(bool(step.get("approve_red"))) or base_chain(lane_, step, stage)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert a["actions"] == ["approve", "send-back"] and "NOT RED ON BASE" in a["what"]
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert seen[:2] == [False, True] and steps()["1.1"]["state"] == "landed"


def test_a_pinned_check_approval_alert_names_what_changed(state):
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red-on-base", "why": "red-on-base at abc: NOT RED ON BASE\n" + "ladder output line\n" * 40, "evidence": "/s/ladder.json",
                                 "findings": "tests/test_x.py: weakened"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert a["what"].startswith("[changed: tests/test_x.py] ") and len(a["what"]) <= 300


def test_the_loop_re_execs_itself_between_ticks_when_its_code_changes_and_nothing_is_in_flight(state, monkeypatch):
    """Manager 2026-11-02: restarting the loop by hand to pick up new code is a hand step. Between ticks, with no chain and no
    worker session, a changed source makes it exec itself with the same args, after one row."""
    marks = iter([("a",), ("a",), ("b",), ("b",)])
    monkeypatch.setattr(queue, "code_mark", lambda root="": next(marks, ("b",)))
    execs = []
    monkeypatch.setattr(queue, "reexec", lambda: execs.append(1))
    fake = Fake()
    n = []
    fake.procs.sleep = lambda s: (n.append(1), len(n) > 3 and (_ for _ in ()).throw(SystemExit))
    with pytest.raises(SystemExit):
        queue.run(fake.procs, workers_n=1, push=False, forever=True, heartbeat=True, out=lambda s: None)
    assert execs == [1], "one re-exec when the mark changed"
    (r,) = [r for r in journal.read() if r["event"] == "loop" and r.get("state") == "restarted"]
    assert r["detail"] == "loop restarted for new code" and r["pid"]


def test_a_new_file_under_a_pinned_path_is_an_alert_and_approve_reruns_with_approve_pinned_new(state):
    """Manager 2026-11-02: on a --maintainer batch a new file under a pinned path was a dead end (no flag, no answer)."""
    lane(state)
    seen = []
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "pinned-new", "why": "a new file under a pinned path at abc: scripts/x.py", "evidence": "/s/new.diff"}]})
    base_chain = fake.procs.chain
    fake.procs.chain = lambda lane_, step, stage: seen.append(bool(step.get("approve_pinned_new"))) or base_chain(lane_, step, stage)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert a["actions"] == ["approve", "send-back"] and a["evidence"] == "/s/new.diff"
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert seen[:2] == [False, True] and steps()["1.1"]["state"] == "landed"


def _ext_repo(tmp_path, commits=1, subject="feat: x (Step 1.2, a.b)"):
    import subprocess

    def g(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()
    seed = tmp_path / "seed"
    seed.mkdir()
    g(seed, "init", "-q", "-b", "integration"), (seed / "a").write_text("a"), g(seed, "add", "."), g(seed, "commit", "-qm", "base")
    g(tmp_path, "clone", "-q", "--bare", str(seed), "origin.git")
    wt = tmp_path / "lane-x"
    g(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(wt))
    for i in range(commits):
        (wt / f"f{i}").write_text(str(i))
        g(wt, "add", "."), g(wt, "commit", "-qm", subject if i == commits - 1 else f"wip {i}")
    return wt, g



def _piece_lane(state, tmp_path, *pieces_):
    """#8553's piece tests: an external lane whose worktree commits each (file, text) as one piece; the first piece's DONE is
    checking. (worktree, git, the pieces' heads, piece(name, text) for one more)."""
    wt, g = _ext_repo(tmp_path, commits=0)

    def piece(name, text):
        (wt / name).write_text(text)
        g(wt, "add", "."), g(wt, "commit", "-qm", f"{name} (#8553)")
        return g(wt, "rev-parse", "HEAD")
    heads = [piece(name, text) for name, text in pieces_]
    queue.add("ext", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    assert queue.done("ext", heads[0]) == ""
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "checking"
    queue.save(lanes)
    return wt, g, heads, piece

def test_done_snapshots_the_lanes_head_into_a_land_tree_and_a_red_tells_its_pane_and_a_re_done_re_takes(state, tmp_path):
    """dev-workflows.run.loop-external-intake: the lane's own tree is never touched; findings go to a file and its pane."""
    wt, g = _ext_repo(tmp_path)
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    head = g(wt, "rev-parse", "HEAD")
    assert queue.done("lane-x") == ""
    s = steps_of("lane-x")[0]
    land = tmp_path / "land-lane-x"
    assert s["state"] == "done" and s["head"] == head and s["land_tree"] == str(land.resolve()) and g(land, "rev-parse", "HEAD") == head
    assert g(wt, "rev-parse", "--abbrev-ref", "HEAD") != "land-lane-x" and g(wt, "status", "--porcelain") == "", "the lane's tree is untouched"
    told, swept = [], []
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "red", "why": "ruff on the changed Python", "findings": "x.py:1 F401"}]}, moves_integration=True)
    fake.procs.tell, fake.procs.after_land = (lambda lane, text: told.append((lane.get("pane"), text)) or ""), (lambda lane, step, head: swept.append(step["land_tree"]))
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps_of("lane-x")[0]["state"] == "blocked" and told and told[0][0] == "%7" and "FINDINGS" in told[0][1]
    (f,) = (state / "s").glob("findings-lane-x-*.txt")
    assert "ruff on the changed Python" in f.read_text()
    (wt / "fix").write_text("fixed")
    g(wt, "add", "."), g(wt, "commit", "-qm", "fix: the finding (Step 1.2)")
    assert queue.done("lane-x") == "", "the lane fixed it and ran done again"
    assert steps_of("lane-x")[0]["head"] == g(wt, "rev-parse", "HEAD")
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps_of("lane-x")[0]["state"] == "landed" and any("LANDED" in t for _p, t in told) and swept == [str(land.resolve())]
    assert "already on origin/integration" in queue.done("lane-x"), "the landed head is refused: nothing new to land (9ce7e5d0319)"
    (wt / "next").write_text("next")
    g(wt, "add", "."), g(wt, "commit", "-qm", "feat: the next piece (Step 1.3)")
    assert queue.done("lane-x") == "" and [x["step"] for x in steps_of("lane-x")] == ["batch-1", "batch-2"], "a finished lane gets its next batch"


def test_the_intake_takes_a_finished_step_past_its_thresholds_and_never_a_held_lane(state, tmp_path):
    wt, g = _ext_repo(tmp_path, commits=3)
    lane_ = {"id": "lane-x", "worktree": str(wt)}
    assert queue.intake_sha(lane_, "integration", 3, 99) == g(wt, "rev-parse", "HEAD"), "three commits, a finished step"
    assert queue.intake_sha(lane_, "integration", 8, 99) == "", "under the commit threshold and young"
    assert queue.intake_sha(lane_, "integration", 8, 0) != "", "old enough"
    (wt / "z").write_text("z")
    g(wt, "add", "."), g(wt, "commit", "-qm", "wip: half a step")
    assert queue.intake_sha(lane_, "integration", 1, 0) == "", "the HEAD is not a finished step"
    queue.add("held", str(wt), "held", str(state / "b1.1"), [], kind="external", hold=True)
    fake = Fake()
    fake.procs.intake = lambda lane: "f" * 40
    queue.run(fake.procs, workers_n=1, push=False, once=True, out=lambda s: None)
    assert steps_of("held")[0]["state"] == "queued", "a held lane is never taken"


def test_a_dropped_or_parked_steps_head_is_never_taken_again_by_the_intake_and_the_writers_next_head_is(state, tmp_path):
    """#8564: a step blocked on another lane's commits was parked and dropped; the loop's intake read the writer's unchanged HEAD and
    took the same snapshot as the next step, blocked again, seven times. A set-aside head is never re-taken; the writer's new one is."""
    wt, g = _ext_repo(tmp_path, commits=3)
    old = g(wt, "rev-parse", "HEAD")
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external")
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "refused", "why": "the head holds 3 commit(s) of another lane's unlanded step"}]})
    fake.procs.intake = lambda lane: queue.intake_sha(lane, "integration", 3, 99)

    def taken():
        said = []
        queue.run(fake.procs, workers_n=1, push=False, once=True, out=said.append)
        return [m.split(" at ")[1][:9] for m in said if m.startswith("lane-x: intake at")]
    assert taken() == [old[:9]], "the intake takes the writer's head"
    with journal.Lock("queue"):
        lanes = queue.load()
        lanes[0]["steps"][0]["state"] = "blocked"
        lanes[0]["steps"].append({**lanes[0]["steps"][0], "step": "2.1", "state": "queued", "head": "", "land_tree": "", "why": ""})
        queue.save(lanes)
    assert queue.reorder("lane-x", "batch-1", "park") == ""
    assert taken() == [] and steps_of("lane-x")[0]["state"] == "queued", "a parked step's head is not the next queued step's"
    assert queue.reorder("lane-x", "batch-1", "drop", why="a newer copy of the same work is on another lane") == ""
    assert taken() == [] and [x["state"] for x in steps_of("lane-x")] == ["queued"], "nor a dropped one"
    (wt / "n").write_text("n")
    g(wt, "add", "."), g(wt, "commit", "-qm", "feat: y (Step 1.3, a.b)")
    assert taken() == [g(wt, "rev-parse", "HEAD")[:9]], "the writer's next head is taken"


def steps_of(lane_id):
    return next(x for x in queue.load() if x["id"] == lane_id)["steps"]


def test_a_milestone_an_external_lane_owns_is_skipped_unplaced_issues_are_one_alert_and_external_retry_re_takes(state, monkeypatch):
    """Manager 2026-11-02: the loop planned Sharing (lane-sharing's spec) and raised 25 alerts, one per unplaced issue; a retry
    left ie-batch2 waiting for a done no one would run."""
    monkeypatch.setattr(queue, "_SKIPPED", set())
    brief = state / "brief-sharing.md"
    brief.write_text("LANE sharing. Spec: docs/contributor_manual/specs/source/sharing-two-macs.md\n")
    queue.add("lane-sharing", "/w/s", "2.3", str(brief), [], kind="external")
    assert queue.external_owner("source/sharing-two-macs.md") == "lane-sharing"
    assert queue.external_owner("source/image-enhancement.md") == ""
    for i in range(3):
        journal.append("alert", id=f"old-{i}", lane="gone", step="plan", what="#1 names no step", evidence="", actions=[])
    for i in range(3):
        assert cli.main(["alert", f"old-{i}", "park", "--state", str(state / "s")]) == 0, "a no-action alert of a gone lane parks"
    queue.add("ie", "/w/ie", "batch", str(brief), [], kind="external")
    queue.done("ie", "a" * 40)
    fake = Fake(chains={"batch": [{"ok": False, "kind": "not-ready", "why": "stale base"}]})
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    a = [x for x in _alerts() if x["lane"] == "ie"][0]
    assert cli.main(["alert", a["id"], "retry", "--state", str(state / "s")]) == 0
    assert steps_of("ie")[0]["state"] == "done", "an external retry re-takes the snapshot, never waits for a done"


def test_a_lane_paused_after_the_tick_loaded_it_never_starts_a_step(state):
    """Manager 2026-11-02: paused (then stopped) between the tick's load and the start, the lane still started step 0.3."""
    lane(state)
    stale = queue.load()[0]  # the tick's copy, taken before the pause
    assert cli.main(["queue", "pause", "--lane", "m1", "--state", str(state / "s")]) == 0
    fake = Fake()
    assert queue.tick_lane(stale, fake.procs, {}, 1, False, lambda s: None) is False
    assert fake.starts == [] and steps()["1.1"]["state"] == "queued"


def test_a_head_whose_every_commit_is_on_origin_by_patch_is_never_taken(state, tmp_path):
    """Manager 2026-11-02: the intake re-took land-ie's pre-rebase ie-batch2 (all 18 commits already landed by patch)."""
    wt, g = _ext_repo(tmp_path, commits=3)
    head = g(wt, "rev-parse", "HEAD")
    seed = tmp_path / "seed"
    (seed / "other").write_text("o")
    g(seed, "add", "."), g(seed, "commit", "-qm", "another landing first")  # so the picks get other shas
    g(seed, "fetch", "-q", str(wt), "HEAD")
    base = g(wt, "rev-parse", "origin/integration")
    g(seed, "cherry-pick", f"{base}..FETCH_HEAD")
    g(seed, "push", "-q", str(tmp_path / "origin.git"), "integration")
    g(wt, "fetch", "-q", "origin")
    assert queue.missing(str(wt)) == 0, "every commit is on origin by patch"
    lane_ = {"id": "lane-x", "worktree": str(wt)}
    assert queue.intake_sha(lane_, "integration", 1, 0) == ""
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external")
    assert "already on origin" in queue.done("lane-x", head)


def _origin_landing(fake, wt):
    fake.procs.origin_landing = lambda lane, step: done_range.origin_landing(lane["worktree"], "integration", step, [x.get("head") for x in lane["steps"] if x is not step])


def _queued_before(n=0):  # the lane's cursor step was queued at epoch `n`, before the commits the fixture made
    lanes = queue.load()
    lanes[0]["steps"][0]["queued_at"] = n
    queue.save(lanes)


def _record_head(sha):  # a writer's recorded head on the lane's cursor step
    lanes = queue.load()
    lanes[0]["steps"][0]["head"] = sha
    queue.save(lanes)


def test_a_new_step_for_an_issue_with_an_older_part_of_commit_on_origin_is_still_sent(state, tmp_path):
    """#8565 review: the tree is at origin's tip, whose commit says `Part of #8565`; a queued step with no recorded head is sent, not landed."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x\n\nPart of #8565")
    g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q", "origin")
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    fake = Fake()
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert fake.starts == [("lane-x", "1.1", 1)], "the step was sent to a writer"


def test_a_step_whose_work_is_already_on_origin_is_landed_on_the_next_tick_and_nothing_is_sent(state, tmp_path):
    """#8565: the lane's head is on origin/integration and a commit there cites the step's issue: the step is marked landed, its cursor
    moves on, and no session is started for it (no alert either)."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x (#8565)")
    g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q", "origin")
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    _record_head(g(wt, "rev-parse", "HEAD"))
    fake = Fake()
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert fake.starts == [] and fake.sent == [], "nothing was sent"
    assert lane_x["steps"][0]["state"] == "landed" and lane_x["cursor"] == 1
    assert _alerts() == []
    rows = [r for r in journal.read() if r.get("event") == "queue" and r.get("state") == "landed"]
    assert rows and g(wt, "rev-parse", "HEAD")[:9] in rows[-1]["detail"], "the journal row names the commit"


def test_a_writer_reporting_an_empty_branch_with_only_an_older_part_of_commit_on_origin_stays_blocked(state, tmp_path):
    """#8565 review: step 1 landed at the `Part of #8565` commit on origin; step 2 commits nothing and reports `already-landed` with the
    tree at origin's tip: that older commit is step 1's, so step 2 stays blocked with one alert."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x\n\nPart of #8565")
    first = g(wt, "rev-parse", "HEAD")
    g(wt, "commit", "-q", "--allow-empty", "-m", "chore: unrelated")  # origin's tip is past step 1's commit, so the tree's HEAD is not step 1's head
    g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q", "origin")
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    queue.add("lane-x", str(wt), "1.2", str(state / "b1.2"), [8565])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="landed", head=first)
    lanes[0]["cursor"] = 1
    queue.save(lanes)
    fake = Fake(chains={"1.2": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert lane_x["steps"][1]["state"] == "blocked" and len(_alerts()) == 1


def test_a_step_whose_recorded_head_is_not_on_origin_but_a_rebased_copy_is_landed_at_the_copy(state, tmp_path):
    """#8565 review: the writer's head was rebased by a train, so origin holds a cherry-picked copy (another sha, same patch) that cites
    the issue: the step lands at the copy's sha and nothing is sent."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x (#8565)")
    first = g(wt, "rev-parse", "HEAD")
    seed = tmp_path / "seed"
    (seed / "other").write_text("o")
    g(seed, "add", "."), g(seed, "commit", "-qm", "another landing first")
    g(seed, "fetch", "-q", str(wt), "HEAD")
    g(seed, "cherry-pick", "FETCH_HEAD")
    copy = g(seed, "rev-parse", "HEAD")
    g(seed, "push", "-q", str(tmp_path / "origin.git"), "integration")
    g(wt, "fetch", "-q", "origin")
    assert first != copy and g(wt, "merge-base", "origin/integration", first) != first, "the head is not on origin"
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    _record_head(first)
    fake = Fake()
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert fake.starts == [] and lane_x["steps"][0]["state"] == "landed" and lane_x["steps"][0]["head"] == copy


def test_a_writer_reporting_an_empty_branch_after_a_rebased_earlier_step_stays_blocked(state, tmp_path):
    """#8565 review: step 1's real head was rebased by a train onto another parent, so origin holds a copy with a different sha and the
    recorded head is not on origin. The tree is reset to origin's tip; step 2 commits nothing and reports `already-landed`: it stays
    blocked with one alert (the tree's HEAD never lands it)."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x (#8565)\n\nPart of #8565")
    first = g(wt, "rev-parse", "HEAD")
    seed = tmp_path / "seed"
    (seed / "other").write_text("o")
    g(seed, "add", "."), g(seed, "commit", "-qm", "another landing first")  # so the pick gets another parent and sha
    g(seed, "fetch", "-q", str(wt), "HEAD")
    g(seed, "cherry-pick", "FETCH_HEAD")
    g(seed, "push", "-q", str(tmp_path / "origin.git"), "integration")
    g(wt, "fetch", "-q", "origin")
    g(wt, "reset", "-q", "--hard", "origin/integration")
    assert g(wt, "rev-parse", "HEAD") != first
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    queue.add("lane-x", str(wt), "1.2", str(state / "b1.2"), [8565])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="landed", head=first)  # the pre-rebase head
    lanes[0]["cursor"] = 1
    queue.save(lanes)
    fake = Fake(chains={"1.2": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert lane_x["steps"][1]["state"] == "blocked" and len(_alerts()) == 1


def test_a_writer_reporting_an_empty_branch_for_a_two_issue_step_with_one_fixes_line_stays_blocked(state, tmp_path):
    """#8565 review: the step cites #8565 and #8566; origin has a `Fixes #8565` commit but none for #8566, so the step stays blocked."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x (#8565)\n\nFixes #8565")
    g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q", "origin")
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565, 8566])
    _queued_before()
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert lane_x["steps"][0]["state"] == "blocked" and len(_alerts()) == 1


def test_a_writer_reporting_an_empty_branch_whose_fix_is_older_than_the_step_stays_blocked(state, tmp_path):
    """#8565 review: a `Fixes #8565` commit made before the step was queued (a reopened issue) does not land it."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x (#8565)\n\nFixes #8565")
    g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q", "origin")
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    _queued_before(4_000_000_000)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert lane_x["steps"][0]["state"] == "blocked" and len(_alerts()) == 1


def test_a_writer_reporting_an_empty_branch_whose_work_is_on_origin_is_landed_not_blocked(state, tmp_path):
    """#8565: a writer's `already-landed` on a worker lane with its issue cited on origin lands the step; no alert."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x (#8565)\n\nFixes #8565")
    g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q", "origin")
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    _queued_before()
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert lane_x["steps"][0]["state"] == "landed" and _alerts() == []


def test_an_empty_branch_with_no_matching_commit_on_origin_still_alerts(state, tmp_path):
    """#8565: the writer reports an empty branch and origin holds no commit citing the step's issue: the block alert stays."""
    wt, g = _ext_repo(tmp_path, commits=1, subject="feat: x (#7)")
    g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q", "origin")
    queue.add("lane-x", str(wt), "1.1", str(state / "b1.1"), [8565])
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    _origin_landing(fake, wt)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (lane_x,) = [x for x in queue.load() if x["id"] == "lane-x"]
    assert lane_x["steps"][0]["state"] == "blocked" and len(_alerts()) == 1


def test_a_paused_external_lanes_done_is_recorded_and_waits_for_resume(state, capsys):
    """Manager 2026-11-02: lane-onboard was paused, ran `builder done`, and the loop checked it. A paused lane's DONE records
    the head and says it waits; the loop starts no check until `queue resume`."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    lanes = queue.load()
    lanes[0]["paused"] = True
    queue.save(lanes)
    fake = Fake()
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    assert "PAUSED" in capsys.readouterr().out
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert fake.landed_calls == [] and steps()["1.1"]["state"] == "done" and steps()["1.1"]["head"] == "abc123"
    assert cli.main(["queue", "resume", "--lane", "ext", "--state", str(journal.STATE)]) == 0
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert fake.landed_calls and steps()["1.1"]["state"] == "landed"


def test_run_check_fetches_the_lanes_head_and_runs_the_pinned_ladder_over_it_and_lands_nothing(state, tmp_path):
    """Owner 2026-11-02 (console 'Run check'): `builder check-lane <lane>` checks the lane's HEAD now, under its own fetch
    name, in a ladder slot; the result is printed; no review, no landing."""
    import contextlib
    import types
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/engine"\n[land]\nbranch = "integration"\n')
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    seen = []

    @contextlib.contextmanager
    def slot(name, files, n):
        seen.append(("slot", name, files))
        yield "ladder"
    w = types.SimpleNamespace(
        ensure_pinned=lambda root, brief, base: str(tmp_path),
        do_fetch=lambda a, repo, branch: (seen.append(("fetch", a.name)), "f" * 40)[1],
        _git=lambda repo, *args: types.SimpleNamespace(stdout="x.py\n"), r_since=lambda repo, branch: "b" * 40, ladder_slot=slot,
        do_check=lambda a, repo, branch, head, ladder: (seen.append(("check", a.name, head)), {"ok": False, "failed": "pytest"})[1])
    rc, msg = queue.check_head(tmp_path, "ext", w)
    assert rc == 1 and msg == "ext at fffffffff: RED at pytest"
    assert seen == [("fetch", "ext-check"), ("slot", "ext (Run check)", ["x.py"]), ("check", "ext", "f" * 40)]
    assert queue.check_head(tmp_path, "nope", w)[0] == 1
    assert "check-lane" in __import__("fichero_builder.console", fromlist=["VERBS"]).VERBS


def test_an_approve_binds_to_its_alerts_head_and_named_tests_and_a_new_head_clears_it(state):
    """Defect 2026-11-02: alert -36's approve_red (for one import-only test at 8a145781e) was still set when the lane's next
    head e4e23bbfb9 was checked. An approve records its head and the test files its alert named; the chain sees it only for
    that head, and a `builder done` at a new head carries none of it."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    assert queue.done("ext", "a" * 40) == ""
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", approve_kind="red-on-base", why="red-on-base at aaaaaaaaa: NOT RED ON BASE: fichero-builder/tests/test_x.py passes")
    queue.save(lanes)
    aid = queue.alert("ext", "1.1", "red-on-base at aaaaaaaaa: NOT RED ON BASE: fichero-builder/tests/test_x.py passes at b", "/l.json", ["approve", "send-back"])
    assert queue.answer(aid, "approve")[0] == 0
    s = steps()["1.1"]
    assert s["approved_head"] == "a" * 40 and s["approved_tests"] == ["fichero-builder/tests/test_x.py"]
    assert queue._approved(s, "approve_red")
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "blocked"
    queue.save(lanes)
    assert queue.done("ext", "c" * 40) == ""
    assert not queue._approved(steps()["1.1"], "approve_red"), "a new head clears the approve"


def test_approves_for_one_head_accumulate_and_survive_a_restart_and_a_new_head_starts_empty(state):
    """Defect 2026-11-03 (sharing bb3): alerts 160, 164, 167 at one head named test A, test B, then A again, because each approve
    replaced the files the one before had named."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    assert queue.done("ext", "a" * 40) == ""

    def red(test, head="a" * 40):
        lanes = queue.load()
        lanes[0]["steps"][0].update(state="blocked", approve_kind="red-on-base", why="")
        queue.save(lanes)
        aid = queue.alert("ext", "1.1", f"red-on-base at {head[:9]}: NOT RED ON BASE: {test} passes at b", "/l.json", ["approve", "send-back"])
        assert queue.answer(aid, "approve")[0] == 0
    red("fichero-server/tests/test_a.py")
    red("fichero-server/tests/test_b.py")
    s = queue.load()[0]["steps"][0]  # read back from the file, as a restarted loop reads it
    assert s["approved_tests"] == ["fichero-server/tests/test_a.py", "fichero-server/tests/test_b.py"] and queue._approved(s, "approve_red")
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "blocked"
    queue.save(lanes)
    assert queue.done("ext", "c" * 40) == ""
    red("fichero-server/tests/test_c.py", "c" * 40)
    assert steps()["1.1"]["approved_tests"] == ["fichero-server/tests/test_c.py"], "a new head keeps nothing of the old one's"








def test_a_new_head_or_a_landing_answers_the_steps_open_alerts_superseded_and_never_parks(state):
    """Manager defect 2026-11-02: alerts -37, -48, -49 stayed open on the console after the batch moved to a new head."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    queue.add("ext", "/w/ext", "1.2", str(state / "b1.2"), [8], waits=["1.1"])
    old = [queue.alert("ext", "1.1", f"red at {n}", "/l.json", ["retry", "park"]) for n in "ab"]
    other = queue.alert("ext", "1.2", "another step", "/l.json", ["retry"])
    assert queue.done("ext", "c" * 40) == ""
    answers = {r["id"]: r for r in journal.read() if r["event"] == "alert-answer"}
    assert set(answers) == set(old) and all(r["action"] == "superseded" and r["ok"] for r in answers.values())
    assert [a["id"] for a in console.status(journal.read(), queue.load())["open_alerts"]] == [other], "only this step's alerts closed"
    assert steps()["1.1"]["state"] == "done", "the live step was not parked"
    late = queue.alert("ext", "1.1", "red at the new head", "/l.json", ["retry"])
    assert queue.close_alerts("ext", "1.1", "the step landed") == [late]


def test_an_approve_on_a_worker_lane_whose_step_has_no_head_yet_still_counts(state):
    """Review 2026-11-02: a worker lane's step has head "" until a chain is green, so an approve recorded with head "" never counted.
    It holds while the step has no head and lapses when one is set (a new head clears it)."""
    queue.add("w", "/w/w", "1.1", str(state / "b1.1"), [7])
    step = {"state": "done", "head": "", "approve_red": True, "approved_head": ""}
    assert queue._approved(step, "approve_red")
    assert not queue._approved({**step, "head": "c" * 40}, "approve_red"), "a head set later clears it"
    assert not queue._approved({"state": "done", "head": "", "approve_red": True}, "approve_red"), "no recorded approve head: no approve"
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", approve_kind="red-on-base", why="red-on-base: NOT RED ON BASE: t/test_x.py passes")
    queue.save(lanes)
    aid = queue.alert("w", "1.1", "red-on-base: NOT RED ON BASE: t/test_x.py passes", "/l.json", ["approve", "send-back"])
    assert queue.answer(aid, "approve")[0] == 0
    assert queue._approved(steps()["1.1"], "approve_red"), "an approve through the real answer path on a headless worker step counts"


def test_a_send_back_or_fix_brief_reaches_a_live_session_not_the_original_brief(state):
    """Review 2026-11-02: with a session still alive the queued step re-sent the original brief and ignored `resume_brief`, so the
    manager's finding never reached the worker."""
    fake = Fake()
    queue.add("w", "/w/w", "1.1", str(state / "b1.1"), [7])
    (state / "fix.txt").write_text("FIX: the manager's finding")
    lanes = queue.load()
    lanes[0]["feed"] = str(state / "feed")
    lanes[0]["steps"][0].update(state="queued", resume_brief=str(state / "fix.txt"))
    queue.save(lanes)
    fake.procs.alive = lambda h: True
    queue.tick(fake.procs, {"w": object()}, workers_n=1, push=True, out=lambda s: None)
    assert fake.sent == ["FIX: the manager's finding"], fake.sent


def test_a_rewrite_of_the_batch_in_the_ladder_supersedes_it_and_a_descendant_or_unrelated_head_is_the_next_piece(state, tmp_path):
    """Manager 2026-11-02 (lane-onboard replaced its batch while it was checked: `done` refused): a head that rewrites the head in
    the ladder takes its place: the old check is cancelled (cancel-<head>), its approvals and alerts end, the step is `done` at the
    new head. dev-workflows.run.piece-by-piece-landing (#8553, manager ruling (a)): a descendant or an unrelated head is the next
    piece, queued behind it, never refused."""
    import subprocess as sp

    def g(*a, cwd=None):
        return sp.run(["git", "-c", "user.email=t@e", "-c", "user.name=t", *a], cwd=cwd or repo, capture_output=True, text=True, check=True).stdout.strip()
    repo = tmp_path / "ext"
    repo.mkdir()
    def commit(name, text):
        (repo / name).write_text(text)
        g("add", name), g("commit", "-q", "-m", name)
    g("init", "-q", "-b", "main"), commit("a", "1")
    old = g("rev-parse", "HEAD")
    commit("b", "2")
    child = g("rev-parse", "HEAD")
    g("checkout", "-q", "--orphan", "other"), commit("c", "3")
    stranger = g("rev-parse", "HEAD")
    g("checkout", "-q", "--orphan", "rw"), g("rm", "-q", "-r", "--cached", "."), (repo / "a").write_text("1"), g("add", "a"), g("commit", "-q", "-m", "a, reworded")
    rewrite = g("rev-parse", "HEAD")  # old's one patch, not descended from it
    queue.add("ext", str(repo), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="checking", head=old, approve_red=True, approved_head=old, approved_tests=["t.py"], approvals=["approve_red"])
    queue.save(lanes)
    aid = queue.alert("ext", "batch-1", "red-on-base at old", "/l.json", ["approve"])
    assert queue.done("ext", stranger) == "" and steps()["batch-1"]["head"] == old, "an unrelated head is queued, the batch stays"
    assert steps()["batch-2"]["head"] == stranger and steps()["batch-2"]["state"] == "done"
    assert queue.done("ext", child) == "" and steps()["batch-3"]["head"] == child, "a descendant is the next piece too"
    assert queue.done("ext", rewrite) == ""
    s = steps()["batch-1"]
    assert s["state"] == "done" and s["head"] == rewrite and not any(k in s for k in queue.APPROVALS)
    assert (journal.STATE / f"cancel-{old[:9]}").read_text() == rewrite
    assert any(r.get("event") == "alert-answer" and r["id"] == aid and r["action"] == "superseded" for r in journal.read())
    assert any(r.get("state") == "superseded" for r in journal.read() if r["event"] == "queue")


def test_a_guard_data_alert_is_approved_by_file_name_and_binds_to_the_head(state):
    """Manager 2026-11-02 (lane-onboard -79): guards red only because a guard's allowlist .json changed in the batch. The alert offers
    approve|send-back; the approve records `approve_guard_data` and the json file names it quoted, for that head only."""
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "guard-data", "approvals": ["approve_guard_data"], "evidence": "/s/gd.diff",
                                 "why": "guards red at abc with guard data changed by the batch: scripts/check_x_known_gaps.json; approve lays HEAD's copy"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert a["actions"] == ["approve", "send-back"] and a["evidence"] == "/s/gd.diff"
    lanes = queue.load()
    lanes[0]["steps"][0]["head"] = "a" * 40
    queue.save(lanes)
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    s = steps()["1.1"]
    assert s["approve_guard_data"] is True and s["approved_tests"] == ["scripts/check_x_known_gaps.json"] and s["approved_head"] == "a" * 40
    assert queue._approved(s, "approve_guard_data") and not queue._approved({**s, "head": "b" * 40}, "approve_guard_data")


def test_an_external_lanes_red_offers_send_back_retry_park_and_a_worker_lanes_keeps_its_own(state):
    """run.loop-external-lane: an external lane fixes its own reds, so it is never offered ask-owner; a worker lane is unchanged."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    red = {"ok": False, "kind": "red", "why": "pytest red", "findings": "t1 failed", "evidence": "/l.json"}
    fake = Fake(chains={"1.1": [red]})
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert [a["actions"] for a in _alerts()] == [["send-back", "retry", "park"]]


def test_send_back_on_an_external_lane_tells_its_pane_the_done_command_and_says_so_when_it_has_none(state, monkeypatch):
    """run.loop-external-lane: send-back and park put the finding and the exact `builder done` command into the lane's pane;
    a lane with no registered pane is a tell-refused row, never a silent send-back."""
    from fichero_builder import tell
    sent = []
    monkeypatch.setattr(tell, "send", lambda pane, msg, **k: sent.append((pane, msg)) or (0, "sent"))
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    journal.append("alert", id="ext-1.1-1", lane="ext", step="1.1", what="pytest red", evidence="/l.json", actions=["send-back", "retry", "park"])
    lanes = queue.load()
    lanes[0]["pane"] = "%77"
    queue.save(lanes)
    assert queue.answer("ext-1.1-1", "send-back")[0] == 0
    assert sent and sent[0][0] == "%77" and "SENT BACK (send-back) ext 1.1" in sent[0][1] and "fichero_builder done ext" in sent[0][1]
    lanes = queue.load()
    lanes[0]["pane"] = ""
    queue.save(lanes)
    assert queue.answer("ext-1.1-1", "park")[0] == 0 and len(sent) == 1
    assert [r["state"] for r in journal.read() if r["event"] == "queue" and r.get("state") in ("told", "tell-refused")] == ["told", "tell-refused"]



def test_a_chain_waiting_for_the_pools_one_worker_says_so_and_a_free_pool_says_nothing(state):
    """2026-11-05: batch-25 waited 40 min for the loop's one chain worker ([loop].lanes = 1) with no row; now one `waiting-for-worker`
    row names the lanes running, so the console's lane row shows it. A free worker writes no row."""
    from concurrent.futures import Future
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    fake = Fake(chains={})
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    pool = queue.ThreadPoolExecutor(max_workers=1)
    release = __import__("threading").Event()
    blocker = pool.submit(release.wait, 5)
    try:
        chains = {"pool": pool, "lane-ie": blocker}
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        (row,) = [r for r in journal.read() if r.get("state") == "waiting-for-worker"]
        assert row["lane"] == "ext" and row["detail"] == "waiting for a chain worker (1 running: lane-ie; [loop].lanes = 1)"
        assert "ext" not in chains, "#6506: held, never queued FIFO in the pool; the next free slot goes to the tick's first ready lane"
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert len([r for r in journal.read() if r.get("state") == "waiting-for-worker"]) == 1, "one row per head while it waits"
    finally:  # every thread joined: a chain left running writes into the NEXT test's queue (batch-26's ladder red)
        release.set()
        pool.shutdown(wait=True, cancel_futures=True)
    queue.add("ext2", "/w/ext2", "1.1", str(state / "b2.1"), [8], kind="external")
    assert cli.main(["done", "ext2", "abc124", "--state", str(journal.STATE)]) == 0
    free = queue.ThreadPoolExecutor(max_workers=3)  # ext is submitted again in this tick too: 2 running, 3 workers
    try:
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains={"pool": free, "x": Future()})
        assert [r["lane"] for r in journal.read() if r.get("state") == "waiting-for-worker"] == ["ext"], "a free worker: no row"
    finally:
        free.shutdown(wait=True)


def test_a_batch_that_builds_swift_waits_for_a_manual_hold_without_taking_a_worker_and_starts_once_it_ends(state, monkeypatch):
    """Owner 2026-11-06: under the owner's Xcode hold a Swift batch's build rung sat on the only chain worker for an hour and nothing else
    moved. Such a batch now waits before it takes a worker, with one `held` row per head, and starts by itself once the hold ends."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    fake = Fake(chains={})
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    hold = ["4242 heavy: sleep 86400"]
    monkeypatch.setattr(queue.journal, "manual_hold", lambda: hold[0])
    monkeypatch.setattr(queue, "touches_build", lambda lane, step, root: True)
    pool = queue.ThreadPoolExecutor(max_workers=1)
    try:
        chains = {"pool": pool}
        for _ in range(2):
            queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert set(chains) == {"pool"}, "no worker taken while the hold stands"
        assert [r["detail"][:29] for r in journal.read() if r.get("state") == "held"] == ["waits for the heavy-lock hold"], "one row per head"
        hold[0] = ""
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert "ext" in chains, "the hold ended: it starts by itself"
    finally:
        pool.shutdown(wait=True, cancel_futures=True)

def test_a_draining_loop_starts_no_new_chain_so_it_can_re_exec_between_chains(state):
    """Soak 2026-11-02: new code waits; while DRAIN is set no chain starts, and clearing it lets the same step run."""
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    fake = Fake(chains={})
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    chains = {"pool": queue.ThreadPoolExecutor(max_workers=1)}
    queue.DRAIN[0] = True
    try:
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert set(chains) == {"pool"} and steps()["1.1"]["state"] != "landed", "no chain was submitted"
        held = [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "drain-held"]
        assert len(held) == 1 and held[0]["lane"] == "ext", "the wait is one row (2026-11-11: ux's retry and done sat 5 h with no row)"
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert len([r for r in journal.read() if r.get("state") == "drain-held"]) == 1, "one row per head, not per tick"
        queue.DRAIN_SINCE[0] = time.time() - queue.DRAIN_MAX_S - 1  # a live worker session held the re-exec off past the cap
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert set(chains) == {"pool"}, "past the cap no chain starts either: the re-exec comes first"
        assert [r["state"] for r in journal.read() if r.get("state") in ("drain-held", "drain-expired")] == ["drain-held", "drain-expired"]
    finally:
        queue.DRAIN[0] = False
        queue.DRAIN_SINCE[0] = 0.0
        chains["pool"].shutdown()


def test_an_old_chains_stage_callback_never_writes_its_stale_step_over_a_newer_done(state, tmp_path):
    """Review 2026-11-02 (-92): `builder done` at a newer head between the old ladder's end and its `reviewing` stage was overwritten by
    the old chain's copy of the step (old head, cleared approvals), so the superseded head could still land."""
    import subprocess as sp

    def g(*a):
        return sp.run(["git", "-c", "user.email=t@e", "-c", "user.name=t", *a], cwd=repo, capture_output=True, text=True, check=True).stdout.strip()
    repo = tmp_path / "ext"
    repo.mkdir()
    (repo / "a").write_text("1")
    g("init", "-q", "-b", "main"), g("add", "a"), g("commit", "-q", "-m", "a")
    old = g("rev-parse", "HEAD")
    g("commit", "-q", "--amend", "-m", "a, reworded")  # a rewrite supersedes; a descendant would be the next piece (#8553)
    (repo / "b").write_text("2")
    g("add", "b"), g("commit", "-q", "-m", "b")
    child = g("rev-parse", "HEAD")
    queue.add("ext", str(repo), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head=old)
    queue.save(lanes)
    fake = Fake()

    def chain(lane_, step, stage):
        stage("checking")
        assert queue.done("ext", child) == "", "done at the newer head lands between the ladder and the review"
        stage("reviewing")  # the old chain's callback, with its stale copy of the step
        return {"ok": True, "head": old, "why": "", "findings": ""}
    fake.procs.chain = chain
    queue.run(fake.procs, workers_n=1, push=True, once=True, out=lambda s: None)
    assert fake.landed_calls == [], "the superseded head never lands"
    s = steps()["batch-1"]
    assert s["head"] == child and s["state"] == "done", "the newer done stands, untouched by the old chain"
    assert any(r.get("state") == "stale-result" for r in journal.read() if r["event"] == "queue")


def test_a_stale_chain_store_waits_for_the_queue_lock_and_then_checks_the_head_under_it(state, tmp_path):
    """Review 2026-11-02 (-94): the head check ran before the lock was taken; `builder done` holds the lock through its git work and
    saves last, so a check made first passed and the stale step was written over the new head. The check is inside `store`."""
    import threading
    import time

    queue.add("ext", "/w/ext", "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head="old")
    queue.save(lanes)
    stale = queue.load()[0]
    stale["steps"][0].update(state="reviewing")
    result = []
    with journal.Lock("queue"):  # `done` is mid-way through its git work
        t = threading.Thread(target=lambda: result.append(queue.store(stale, expect=("batch-1", "old"))))
        t.start()
        time.sleep(0.3)
        assert not result, "the stale write is waiting on the lock, its pre-lock check would have passed"
        lanes = queue.load()
        lanes[0]["steps"][0].update(state="done", head="new")  # `done` saves the new head last
        queue.save(lanes)
    t.join(10)
    assert result == [False] and steps()["batch-1"]["head"] == "new" and steps()["batch-1"]["state"] == "done", "the new head stands"
    assert queue.store(queue.load()[0], expect=("batch-1", "new")) is True, "a write at the head it expects still goes through"


def _two_commit_repo(tmp_path):
    import subprocess as sp

    def g(*a):
        return sp.run(["git", "-c", "user.email=t@e", "-c", "user.name=t", *a], cwd=tmp_path / "ext", capture_output=True, text=True, check=True).stdout.strip()
    (tmp_path / "ext").mkdir()
    (tmp_path / "ext" / "a").write_text("1")
    g("init", "-q", "-b", "main"), g("add", "a"), g("commit", "-q", "-m", "a")
    old = g("rev-parse", "HEAD")
    g("commit", "-q", "--amend", "-m", "a, reworded")  # the newer head rewrites old (#8553: only a rewrite supersedes; a descendant is the next piece)
    (tmp_path / "ext" / "b").write_text("2")
    g("add", "b"), g("commit", "-q", "-m", "b")
    return old, g("rev-parse", "HEAD")


def test_a_descendant_of_the_batch_in_the_ladder_is_queued_with_its_own_snapshot_and_starts_when_the_one_under_it_lands(state, tmp_path):
    """dev-workflows.run.piece-by-piece-landing (#8553): the writer hands piece 2 on top of piece 1 while piece 1 is checked; piece 2
    is `batch-2`, `done` at its head in `land-ext-2` (piece 1's `land-ext` stays at its head), a third piece queues after it, and when
    piece 1 lands the cursor is on piece 2."""
    import subprocess as sp
    _, old = _two_commit_repo(tmp_path)
    ext = tmp_path / "ext"

    def piece(name):
        (ext / name).write_text(name)
        sp.run(["git", "add", name], cwd=ext, check=True)
        sp.run(["git", "-c", "user.email=t@e", "-c", "user.name=t", "commit", "-qm", name], cwd=ext, check=True)
        return sp.run(["git", "rev-parse", "HEAD"], cwd=ext, capture_output=True, text=True).stdout.strip()
    child, third = piece("c"), piece("d")
    queue.add("ext", str(ext), "batch-1", str(state / "b1.1"), [], kind="external")
    assert queue.done("ext", old) == ""
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "checking"
    queue.save(lanes)
    assert queue.done("ext", child) == "" and queue.done("ext", third) == ""
    s = steps_of("ext")
    assert [(x["step"], x["state"], x["head"]) for x in s] == [("batch-1", "checking", old), ("batch-2", "done", child), ("batch-3", "done", third)]
    assert s[1]["land_tree"] != s[0]["land_tree"] != s[2]["land_tree"] != s[1]["land_tree"]
    for x in s:
        assert sp.run(["git", "-C", x["land_tree"], "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() == x["head"]
    assert not (journal.STATE / f"cancel-{old[:9]}").exists(), "piece 1's check goes on"
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "done"
    queue.save(lanes)
    queue.run(Fake().procs, workers_n=1, push=True, once=True, out=lambda s: None)
    lane_ = next(x for x in queue.load() if x["id"] == "ext")
    assert lane_["steps"][0]["state"] == "landed" and lane_["steps"][lane_["cursor"]]["step"] == "batch-2"


def test_a_step_added_with_no_head_behind_the_batch_in_the_ladder_takes_the_queued_head(state, tmp_path):
    """dev-workflows.run.piece-by-piece-landing (#8553): `builder order` adds its step, then runs done; behind a batch in the ladder
    that step is the queued piece, never a second `batch-N` beside a step with no head."""
    _, old = _two_commit_repo(tmp_path)
    queue.add("ext", str(tmp_path / "ext"), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="reviewing", head=old)
    queue.save(lanes)
    queue.add("ext", str(tmp_path / "ext"), "reorder-1", str(state / "b1.2"), [], kind="external")
    import subprocess as sp
    sp.run(["git", "-c", "user.email=t@e", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "order"], cwd=tmp_path / "ext", check=True)
    head = sp.run(["git", "rev-parse", "HEAD"], cwd=tmp_path / "ext", capture_output=True, text=True).stdout.strip()
    assert queue.done("ext", head) == ""
    assert [(x["step"], x["state"], x["head"]) for x in steps_of("ext")] == [("batch-1", "reviewing", old), ("reorder-1", "done", head)]


def test_a_bounced_piece_comes_back_alone_an_independent_later_piece_lands_and_a_dependent_one_waits_naming_it(state, tmp_path):
    """dev-workflows.run.piece-by-piece-landing (#8553): four pieces stacked in one lane; piece 2 is NOT READY. Pieces 1 and 3 (other
    files) land, piece 3 replanted onto the tip with only its own commits; piece 4 changes piece 2's file, so it waits and says so;
    the writer's fix of piece 2 re-takes piece 2 wherever the cursor stands."""
    wt, g, heads, piece = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"), ("p2", "4"))
    assert all(queue.done("ext", h) == "" for h in heads[1:])
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "done"
    queue.save(lanes)
    fake = Fake(chains={"batch-2": [{"ok": False, "kind": "not-ready", "why": "NOT READY: p2 is wrong", "findings": "p2 is wrong"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)  # piece 1 lands, piece 2 bounces
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)  # the next ticks: piece 3 goes on alone and lands
    by = {x["step"]: x for x in steps_of("ext")}
    assert [h for h, _ in fake.landed_calls] == ["hbatch-1", "hbatch-3"], "pieces 1 and 3 land; piece 2 does not"
    assert by["batch-2"]["state"] == "blocked" and by["batch-3"]["state"] == "landed"
    assert g(by["batch-3"]["land_tree"], "log", "--format=%s", f"{heads[0]}..HEAD").splitlines() == ["p3 (#8553)"], "piece 3 alone, on piece 1's tip (the fake landing moved origin/integration: fe74c56667)"
    assert by["batch-3"]["piece_head"] == heads[2]
    assert by["batch-4"]["state"] == "done" and by["batch-4"]["waits_on"] == "batch-2" and "touches p2" in by["batch-4"]["why"]
    rows = [r for r in journal.read() if r.get("state") in ("piece-waits", "piece-goes-on")]
    assert [(r["step"], r["state"]) for r in rows] == [("batch-3", "piece-goes-on"), ("batch-4", "piece-waits")], rows
    findings = [r for r in journal.read() if r.get("state") == "auto-send-back"]
    assert [r["step"] for r in findings] == ["batch-2"], "only the bounced piece's findings go back"
    fix = piece("p2", "2, fixed")
    assert queue.done("ext", fix) == ""
    by = {x["step"]: x for x in steps_of("ext")}
    assert by["batch-2"]["state"] == "done" and by["batch-2"]["head"] == fix and "batch-5" not in by, "the fix re-takes piece 2"


def test_a_done_while_the_batch_is_landing_is_refused_and_the_landing_keeps_its_step(state, tmp_path):
    """Review 2026-11-02 (-96): a `done` accepted while `procs.landed` ran was overwritten by the landing's own move/store, losing the
    new head. The step is claimed as landing before the landing starts and `done` refuses it until it ends."""
    old, child = _two_commit_repo(tmp_path)
    queue.add("ext", str(tmp_path / "ext"), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head=old)
    queue.save(lanes)
    fake = Fake()
    told = []
    orig = fake.landed

    def landed(lane_, head, push):
        told.append(queue.done("ext", child))  # the lane says DONE at a newer head while the landing runs
        return orig(lane_, head, push)
    fake.procs.landed = landed
    queue.run(fake.procs, workers_n=1, push=True, once=True, out=lambda s: None)
    assert told and "one at a time" in told[0], "done is refused while the batch is landing"
    assert steps()["batch-1"]["state"] == "landed" and "settling" not in steps()["batch-1"]



def test_a_new_land_tree_is_group_writable_so_another_user_of_the_repo_can_rebase_in_it(state, tmp_path):
    """dev-workflows.run.loop-external-land-writable (#8496): the land tree and its admin dir are made g+w, and the repo is shared by group."""
    import stat as _stat
    wt, g = _ext_repo(tmp_path)
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    assert queue.done("lane-x") == ""
    land = tmp_path / "land-lane-x"
    admin = Path(g(land, "rev-parse", "--git-dir")).resolve()
    assert admin.stat().st_mode & _stat.S_IWGRP and (admin / "HEAD").stat().st_mode & _stat.S_IWGRP, "the admin dir is group-writable"
    assert g(wt, "config", "core.sharedRepository") == "group"


def test_a_land_tree_another_user_made_is_refused_before_the_rebase_with_one_alert_naming_it(state, tmp_path, monkeypatch):
    """#8496: a land tree whose admin dir is 755 and owned by another user is refused by done (before the chain rebases in it),
    with one alert naming the path and the owner; the step is not taken."""
    wt, g = _ext_repo(tmp_path)
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    land = tmp_path / "land-lane-x"
    assert queue.land_tree(steps_lane("lane-x"), g(wt, "rev-parse", "HEAD"))[1] == ""
    admin = Path(g(land, "rev-parse", "--git-dir")).resolve()
    admin.chmod(0o755)
    uid = os.getuid()
    monkeypatch.setattr(queue.os, "getuid", lambda: uid + 1)  # the lane's tree is someone else's now
    why = queue.done("lane-x")
    assert str(admin) in why and "not writable by this user" in why and "owner" in why
    assert steps_of("lane-x")[0]["state"] == "queued" and "land_tree" not in steps_of("lane-x")[0]
    (alert,) = [r for r in journal.read() if r.get("event") == "alert"]
    assert str(admin) in alert["what"] and alert["lane"] == "lane-x"


def steps_lane(lane_id):
    return next(x for x in queue.load() if x["id"] == lane_id)


def test_a_done_the_land_tree_refuses_cancels_nothing_and_leaves_the_running_check(state, tmp_path, monkeypatch):
    """Review 2026-11-02 (-96): done wrote the cancel file and the superseded row before land_tree could refuse, so a refused done
    still killed the running check without taking the new head."""
    old, child = _two_commit_repo(tmp_path)
    queue.add("ext", str(tmp_path / "ext"), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="checking", head=old, approvals=["approve_red"])
    queue.save(lanes)
    monkeypatch.setattr(queue, "land_tree", lambda lane_, sha, n="": ("", "the land tree could not be made"))
    assert "land tree" in queue.done("ext", child)
    assert not (journal.STATE / f"cancel-{old[:9]}").exists() and steps()["batch-1"]["head"] == old and steps()["batch-1"]["state"] == "checking"
    assert not any(r.get("state") == "superseded" for r in journal.read() if r["event"] == "queue")


@pytest.mark.parametrize("result", [{"ok": True}, {"ok": False, "kind": "red", "why": "pytest red", "findings": "t1", "evidence": "/l.json"},
                                    {"ok": False, "kind": "needs-maintainer", "why": "pinned", "evidence": "/l.json"}])
@pytest.mark.parametrize("point", ["checking", "reviewing", "returned"])
def test_a_stale_chain_writes_nothing_at_any_stage_after_a_newer_done(state, tmp_path, point, result):
    """The race class (-92, -94, -96): a chain driven through every write it makes to the step (stage `checking`, stage `reviewing`,
    its result: landed, blocked, a fix brief) against a `builder done` at a newer head that lands at that point. Every write is a
    compare-and-set of (step, head) under the queue lock, so none of them touches the newer head, and nothing lands."""
    old, child = _two_commit_repo(tmp_path)
    queue.add("ext", str(tmp_path / "ext"), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head=old)
    queue.save(lanes)
    fake = Fake()
    fired = []

    def supersede():
        fired.append(queue.done("ext", child))
        assert fired[-1] == "", "the newer done is taken at this point"

    def chain(lane_, step, stage):
        for name in ("checking", "reviewing"):
            stage(name)
            if point == name:
                supersede()
        if point == "returned":
            supersede()
        return {"head": old, "why": "", "findings": "", **result}
    fake.procs.chain = chain
    queue.run(fake.procs, workers_n=1, push=True, once=True, out=lambda s: None)
    s = steps()["batch-1"]
    assert fired == [""] and fake.landed_calls == [], "the superseded head never lands"
    assert s["head"] == child and s["state"] == "done" and "settling" not in s and "why" in s, f"the newer done stands: {s}"
    assert not any(r["event"] == "alert" for r in journal.read()), "and a stale red raises no alert for the old head"


@pytest.mark.parametrize("staged", [True, False])
@pytest.mark.parametrize("result", [{"ok": True}, {"ok": False, "kind": "red", "why": "pytest red", "findings": "t1", "evidence": "/l.json"}])
def test_a_done_right_after_the_outcome_claim_is_refused_whatever_state_the_chain_left_the_step_in(state, tmp_path, monkeypatch, staged, result):
    """Review 2026-11-02 (-99): a chain that returns before its first stage (a rebase error, no patches, a failed fetch, an exception)
    leaves the step `done`; `settling` was refused only for checking/reviewing, so a done right after the claim took the new head and
    the outcome's own write put the old one back. `done` refuses a settling step in any state."""
    old, child = _two_commit_repo(tmp_path)
    queue.add("ext", str(tmp_path / "ext"), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head=old)
    queue.save(lanes)
    fake = Fake()
    def chain(lane_, step, stage):
        if staged:
            stage("checking"), stage("reviewing")
        return {"head": old, "why": "", "findings": "", **result}  # unstaged: returns before its first stage
    fake.procs.chain = chain
    fired = []
    orig_store = queue.store

    def store(lane_, expect=None):
        ok = orig_store(lane_, expect=expect)
        if expect and ok and any(x.get("settling") for x in lane_["steps"]) and not fired:
            fired.append(queue.done("ext", child))  # the lane says DONE right after the claim was won
        return ok
    monkeypatch.setattr(queue, "store", store)
    queue.run(fake.procs, workers_n=1, push=True, once=True, out=lambda s: None)
    assert fired and "one at a time" in fired[0], fired
    s = steps()["batch-1"]
    assert s["head"] != child and "settling" not in s, f"the outcome's own write stands, nothing lost to a refused done: {s}"


def test_the_landing_is_one_write_so_a_done_right_after_it_opens_the_next_batch_and_loses_nothing(state, tmp_path, monkeypatch):
    """Review 2026-11-02 (-101): the landed path wrote the step as landed, then advanced the cursor in a second store; a `builder done`
    between them reused the landed step and the second write put the old head back over it. One store ends the landing."""
    old, child = _two_commit_repo(tmp_path)
    queue.add("ext", str(tmp_path / "ext"), "batch-1", str(state / "b1.1"), [], kind="external")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head=old)
    queue.save(lanes)
    fake = Fake()
    fired = []
    orig_store = queue.store

    def store(lane_, expect=None):
        ok = orig_store(lane_, expect=expect)
        if not fired and any(x["state"] == "landed" for x in lane_["steps"]):
            fired.append(queue.done("ext", child))  # the lane says DONE the moment the landed write is in
        return ok
    monkeypatch.setattr(queue, "store", store)
    queue.run(fake.procs, workers_n=1, push=True, once=True, out=lambda s: None)
    assert fired == [""], fired
    st = steps()
    assert st["batch-1"]["state"] == "landed" and st["batch-1"]["head"] != child, "the landed step is untouched"
    assert st["batch-2"]["head"] == child and st["batch-2"]["state"] == "done", "the newer head is the next batch, not lost"



def _landed_external(state, tmp_path, product, lane_id):
    tmp_path.mkdir(parents=True, exist_ok=True)
    wt, g = _ext_repo(tmp_path)
    queue.add(lane_id, str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    assert queue.done(lane_id) == ""
    fake = Fake()
    fake.procs.touches_product = lambda lane, head: product
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    return steps_of(lane_id)[0]


def test_an_external_lanes_landing_records_product_and_builds_nothing(state, tmp_path):
    """run.nightly-build (#6665): no landing builds a dev DMG; `product` is still recorded on the step."""
    s = _landed_external(state, tmp_path / "a", product=False, lane_id="lane-h")
    assert s["state"] == "landed" and s["product"] is False
    s = _landed_external(state, tmp_path / "b", product=True, lane_id="lane-p")
    assert s["product"] is True
    assert not [r for r in journal.read() if r["event"] == "queue" and r.get("state") in ("built", "build-failed", "build-skipped")]


def test_an_external_lanes_red_is_sent_back_by_the_loop_three_times_a_batch_then_it_is_an_alert(state, tmp_path):
    """dev-workflows.run.loop-alerts (manager 2026-11-03; #6466): a red the manager would only send back goes to the lane's pane:
    one `auto-send-back` row says what was done, and an alert names it (superseded by the lane's next done); the fourth red in the
    batch is the plain alert as before; approve-kind refusals never."""
    wt, g = _ext_repo(tmp_path)
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    told = []
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "red", "why": "ruff on the changed Python", "findings": "x.py:1 F401"}] * 4})
    fake.procs.tell = lambda lane, text: told.append(text) or ""
    for i in range(4):
        assert queue.done("lane-x") == ""
        queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
        assert steps_of("lane-x")[0]["state"] == "blocked"
        assert len(_alerts()) == i + 1 and len(_open_alerts()) == 1, f"round {i + 1}"
        assert _alerts()[-1]["actions"] == (["send-back", "retry", "park"] if i < 3 else ["send-back", "retry", "park"])
        (wt / f"fix{i}").write_text("x")
        g(wt, "add", "."), g(wt, "commit", "-qm", f"fix {i} (Step 1.2)")
    rows = [r["detail"] for r in journal.read() if r.get("state") == "auto-send-back"]
    assert [d.split(":")[0] for d in rows] == [f"sent back automatically ({n} of 3)" for n in (1, 2, 3)], "one row per send-back (review 361)"
    assert all("findings in " in d and "findings-lane-x-" in d for d in rows), "the row names the findings file"
    assert len(told) == 4 and all("FINDINGS" in t for t in told)


def test_touches_build_reads_the_build_paths_and_diffs_the_batch_and_a_worker_lane_with_no_head_uses_its_worktree(tmp_path):
    """review 116: the hold decision itself, on real git: a Swift file in the batch is a build, a docs-only batch is not, and a
    worker lane's step (no head until a chain is green) is judged by its worktree's HEAD."""
    import subprocess

    def git(cwd, *a):
        return subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True, check=True).stdout.strip()
    origin, wt = tmp_path / "origin.git", tmp_path / "wt"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "integration", str(origin)], check=True)
    subprocess.run(["git", "clone", "-q", str(origin), str(wt)], check=True, capture_output=True)
    git(wt, "config", "user.email", "t@t"), git(wt, "config", "user.name", "t")
    (wt / "README.md").write_text("x\n")
    git(wt, "add", "-A"), git(wt, "commit", "-qm", "base"), git(wt, "push", "-q", "origin", "HEAD:integration")
    root = tmp_path / "root"
    root.mkdir()
    (root / "harness.toml").write_text('[check]\nbuild_paths = ["fichero/"]\n[land]\nbranch = "integration"\n')
    (wt / "docs.md").write_text("d\n")
    git(wt, "add", "-A"), git(wt, "commit", "-qm", "docs")
    docs = git(wt, "rev-parse", "HEAD")
    (wt / "fichero").mkdir()
    (wt / "fichero" / "A.swift").write_text("let a = 1\n")
    git(wt, "add", "-A"), git(wt, "commit", "-qm", "swift")
    swift = git(wt, "rev-parse", "HEAD")
    ln = {"id": "l", "worktree": str(wt)}
    assert queue.touches_build(ln, {"head": swift}, root) is True
    assert queue.touches_build(ln, {"head": docs}, root) is False, "a docs-only batch never waits on the hold"
    assert queue.touches_build(ln, {"head": ""}, root) is True, "a worker lane's step with no head: its worktree HEAD (the Swift commit)"
    assert queue.touches_build(ln, {"head": swift}, None) is False, "no root: unknown, never held"


def test_a_build_remote_means_the_owners_hold_here_holds_no_batch_back(tmp_path):
    (tmp_path / "harness.toml").write_text('[check]\nbuild_paths = ["fichero/"]\nbuild_remote = "air:~/fichero-gate"\n')
    assert queue.touches_build({"id": "l", "worktree": str(tmp_path)}, {"head": "x"}, tmp_path) is False


def test_a_pinned_copy_cut_short_is_made_again_and_two_chains_pinning_at_once_both_get_a_whole_one(tmp_path, monkeypatch):
    """#6381 (2026-11-07 14:05): a landing was making pinned-<sha> while two chains read pinned-<sha>/harness.toml: missing,
    so JailMissing on three batches. One maker at a time; a copy with no harness.toml is not a copy."""
    import subprocess
    import threading
    from pathlib import Path

    from fichero_builder import journal, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    (tmp_path / "state").mkdir()
    repo = tmp_path / "engine"
    subprocess.run(["git", "init", "-q", "-b", "integration", str(repo)], check=True)
    (repo / "harness.toml").write_text("[land]\nbranch = 'integration'\n")
    for a in (["add", "-A"], ["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "base"]):
        subprocess.run(["git", "-C", str(repo), *a], check=True, capture_output=True)
    sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    root, pins = tmp_path / "root", tmp_path / "pins"
    root.mkdir()
    (root / "harness.toml").write_text(f"[check]\nengine_repo = '{repo}'\n[land]\npinned_dir = '{pins}'\n")
    brief = tmp_path / "brief.md"
    brief.write_text(f"# step (base {sha})\n")
    (pins / f"pinned-{sha[:7]}").mkdir(parents=True)  # the half copy a killed `worktree add` left
    got = []
    ts = [threading.Thread(target=lambda: got.append(work.ensure_pinned(str(root), str(brief), ""))) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(got) == 2 and all((Path(g) / "harness.toml").is_file() for g in got), "both chains read a whole copy"


def _open_alerts():
    answered = {r.get("id") for r in journal.read() if r.get("event") == "alert-answer" and r.get("ok")}
    return [r for r in _alerts() if r["id"] not in answered]


def test_a_batch_whose_commits_are_already_on_origin_lands_without_a_chain_and_the_lane_goes_on(state):
    """#6466 (run.loop-already-landed): `the worktree has no commits over origin/integration` blocked lane-ie batch-46 and
    lane-sharing batch-55 for a day with queued batches frozen behind them. The batch IS landed: the step reads landed, the
    cursor moves on, nothing is pushed and no alert is raised."""
    queue.add("ext", "/w/ext", "batch-1", str(state / "b1.1"), [7], kind="external")
    queue.add("ext", "/w/ext", "batch-2", str(state / "b1.2"), [8])
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    s = steps_of("ext")[0]
    assert s["state"] == "landed" and "already" in s["why"] and fake.landed_calls == [] and _alerts() == []
    assert next(x for x in queue.load() if x["id"] == "ext")["cursor"] == 1


def test_a_step_blocked_longer_than_the_limit_is_retried_once_in_a_fresh_session_then_parked_behind_the_next_batch(state, monkeypatch):
    """#6466 (run.loop-blocked-watchdog): a blocked step never waits forever. After [loop].blocked_hours it is retried ONCE as a
    fresh session on its brief plus the question; blocked again that long, it is parked at the end of the lane with one alert,
    and the batch queued behind it runs."""
    lane(state)
    ls = queue.load()
    ls[0]["steps"][1]["waits"] = []  # the batch behind it is independent: one that waits for 1.1 goes with it (test_alerts_clear)
    queue.save(ls)
    clock = [1_000_000.0]
    monkeypatch.setattr(queue, "_now", lambda: clock[0])
    monkeypatch.setattr(queue, "BLOCKED_H", [4.0])
    monkeypatch.setattr(queue, "MAX_ROUNDS", [9])  # the watchdog's own path: spent fix rounds park by themselves (#6893)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "pytest red", "findings": "t1 failed"}] * 6})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked" and steps()["1.1"].get("blocked_at") == clock[0] and len(_open_alerts()) == 1
    clock[0] += 3 * 3600
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked", "under the limit: left alone"
    clock[0] += 2 * 3600
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    s = steps()["1.1"]
    assert s["state"] == "blocked" and s["block_retries"] == 1, "retried once (the fresh session was red again), blocked again"
    retry = [r for r in journal.read() if r.get("state") == "blocked-retry"]
    assert len(retry) == 1 and "pytest red" in open(s["resume_brief"]).read(), "the fresh session got the brief and the question"
    assert len(_open_alerts()) == 1, "the old alert was answered by the retry; the new block has one"
    clock[0] += 5 * 3600
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    order = [s["step"] for s in steps_of("m1")]
    assert order == ["1.2", "1.1"] and steps()["1.1"]["state"] == "parked" and steps()["1.2"]["state"] == "landed", "parked at the end; the next batch ran"
    parked = [a for a in _open_alerts() if "parked" in a["what"]]
    assert len(parked) == 1 and set(parked[0]["actions"]) == {"retry", "park"} and len(_open_alerts()) == 1


def test_an_auto_send_back_raises_an_alert_too(state, tmp_path):
    """#6466: a lane with no pane never saw its auto send-back (lane-onboard batch-28 sat a day with no open alert): the
    send-back is told AND an alert names it; the next done supersedes the alert as any."""
    wt, g = _ext_repo(tmp_path)
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "red", "why": "ruff on the changed Python", "findings": "x.py:1 F401"}]})
    fake.procs.tell = lambda lane, text: ""
    assert queue.done("lane-x") == ""
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps_of("lane-x")[0]["state"] == "blocked" and steps_of("lane-x")[0]["auto_sb"] == 1
    assert [(a["lane"], a["actions"]) for a in _open_alerts()] == [("lane-x", ["send-back", "retry", "park"])]


def test_a_dispatched_external_lane_is_managed_by_the_loop_one_fresh_worker_per_batch(state, monkeypatch):
    """#6466 (run.loop-dispatch): the loop itself runs an external lane named in [loop].dispatch: the lane becomes a managed
    worker lane in <workroot>/wt-<lane> (its own tree remembered), a fresh session per batch, closed when the batch lands."""
    queue.add("ext", "/w/ext", "batch-1", str(state / "b1.1"), [7], kind="external", pane="%9")
    queue.add("ext", "/w/ext", "batch-2", str(state / "b1.2"), [8])
    monkeypatch.setattr(queue, "DISPATCH", [("ext",)])
    fake = Fake()
    fake.procs.workroot = str(state / "wr")
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    x = next(x for x in queue.load() if x["id"] == "ext")
    assert x["kind"] == "worker" and x["worktree"] == str(state / "wr" / "wt-ext") and x["own_tree"] == "/w/ext" and "pane" not in x and x.get("fresh")
    assert [s["state"] for s in x["steps"]] == ["landed", "landed"] and fake.landed_calls == [("hbatch-1", True), ("hbatch-2", True)]
    assert fake.starts == [("ext", "batch-1", 1), ("ext", "batch-2", 2)], "a fresh session per batch, never a send into the old one"
    assert fake.sent == [] and fake.stops[:1] == ["ext"], "the first batch's worker was closed when it landed"
    assert [r["detail"] for r in journal.read() if r.get("state") == "managed"] == ["dispatched by the loop: a managed worker in " + str(state / "wr" / "wt-ext") + " (own tree /w/ext)"]


def test_an_external_lane_outside_dispatch_still_waits_for_its_done(state, monkeypatch):
    queue.add("ext", "/w/ext", "batch-1", str(state / "b1.1"), [7], kind="external")
    monkeypatch.setattr(queue, "DISPATCH", [("other",)])
    fake = Fake()
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert fake.starts == [] and next(x for x in queue.load() if x["id"] == "ext")["kind"] == "external"


def test_the_loop_verb_reads_dispatch_and_blocked_hours_from_the_loop_table(state, monkeypatch):
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[loop]\ndispatch = ["a", "b"]\nblocked_hours = 2.5\n[loop.approved_pinned]\n"scripts/x.py" = "abc"\n')
    monkeypatch.setattr(queue, "DISPATCH", [()])
    monkeypatch.setattr(queue, "BLOCKED_H", [4.0])
    monkeypatch.setattr(queue, "real_procs", lambda root: Fake().procs)
    monkeypatch.setattr(queue, "run", lambda procs, **k: 0)
    assert cli.main(["loop", "--root", str(state), "--state", str(state / "s")]) == 0
    assert queue.DISPATCH[0] == ("a", "b") and queue.BLOCKED_H[0] == 2.5 and queue.APPROVED_PINNED[0] == {"scripts/x.py": "abc"}


def test_a_maintainer_lanes_pinned_diff_is_approved_by_itself_only_when_every_blob_matches_the_approved_list(state, monkeypatch, tmp_path):
    """#6466 (run.loop-auto-approve-pinned): the owner approved the pinned-file diffs of the harness fix. A maintainer lane whose
    pinned-checks refusal names only files whose blob at the checked head equals [loop.approved_pinned] is approved by itself
    (state done again, maintainer set, one `auto-approve` row, no alert); any other file or blob is the alert as before."""
    diff = tmp_path / "pinned.diff"
    diff.write_text("diff --git a/scripts/harness_start.py b/scripts/harness_start.py\n--- a\n+++ b\n")
    monkeypatch.setattr(queue, "APPROVED_PINNED", [{"scripts/harness_start.py": "a" * 40}])
    for lane_id, blob, maint, want in (("m1", "a" * 40, True, "landed"), ("m2", "b" * 40, True, "blocked"), ("m3", "a" * 40, False, "blocked")):
        queue.add(lane_id, f"/w/{lane_id}", "1.1", str(state / "b1.1"), [7], maintainer=maint or None)
        fake = Fake(chains={"1.1": [{"ok": False, "kind": "needs-maintainer", "why": "pinned-checks: scripts/harness_start.py: a pinned check file was changed", "evidence": str(diff)}]})
        fake.procs.blob = lambda lane_, step, path, blob=blob: blob if path == "scripts/harness_start.py" else ""
        queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
        s = steps_of(lane_id)[0]
        assert s["state"] == want, lane_id
        if want == "landed":
            assert s.get("maintainer") and [r["lane"] for r in journal.read() if r.get("state") == "auto-approve"] == ["m1"]
    assert sorted(a["lane"] for a in _alerts()) == ["m2", "m3"], "a wrong blob or a lane without maintainer is the manager's call"
    diff.write_text("diff --git a/scripts/harness_start.py b/scripts/harness_start.py\ndiff --git a/scripts/other.py b/scripts/other.py\n")
    queue.add("m4", "/w/m4", "1.1", str(state / "b1.1"), [7], maintainer=True)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "needs-maintainer", "why": "pinned", "evidence": str(diff)}]})
    fake.procs.blob = lambda lane_, step, path: "a" * 40
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps_of("m4")[0]["state"] == "blocked", "a file not in the approved list blocks, whatever its blob"


def test_a_brief_a_managed_worker_cannot_carry_out_is_refused_before_a_session_is_spent_and_retry_never_resends_it(state):
    """#6495 (run.loop-brief-preflight): a brief naming the owner's home, a gh command or the lane's own `done` never starts a
    session: the step is blocked with one alert that says what to change; `retry` on that alert refuses it again, unchanged."""
    (state / "bad").write_text("Read ~/Desktop/crash/crash.txt as the owner's user.\nRun gh issue view 6447.\nSubmit with done m1\n")
    queue.add("m1", "/w/m1", "1.1", str(state / "bad"), [7])
    fake = Fake()
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert fake.starts == [], "no session was spent on it"
    assert steps()["1.1"]["state"] == "blocked"
    a = [r for r in journal.read() if r["event"] == "alert"]
    assert len(a) == 1 and a[0]["actions"] == ["retry", "park"]
    assert "gh issue view" in a[0]["what"] and "paste" in a[0]["what"], "the alert says what to put in the brief instead"
    # alert 544: the owner path and the done line are no longer the alert's: rewritten before the preflight (the file is not there: said so)
    text = (state / "bad").read_text()
    assert "~/Desktop" not in a[0]["what"] and "done m1" not in a[0]["what"]
    assert ("<an owner path" in text or "crash.txt (an owner file" in text) and "done m1" not in text, text
    assert queue.answer(a[0]["id"], "retry")[0] == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert fake.starts == [] and steps()["1.1"]["state"] == "blocked", "the same brief is never re-sent"
    assert queue.brief_preflight("brief 1.1: fix scripts/x.py; see /Users/Shared/fichero-worker/notes.txt", "m1") == []
    assert queue.brief_preflight("read ~/x", "m1") and queue.brief_preflight("gh pr list", "m1") and queue.brief_preflight("builder done m1 now", "m1")
    assert queue.brief_preflight("gh issue view 7", "m1", gh_ok=True) == [], "[jail].gh = true: the jail has a token"


def test_a_fix_brief_cuts_quoted_owner_paths_and_a_boundary_refusal_says_rewrite_the_commit():
    """Alert 528: a review finding quoted an owner path; copied into the fix brief, brief_preflight refused the whole brief. And a
    boundary hit is per COMMIT (history is pushed): the brief says so, not 'remove the line'."""
    home = "/Users/" + "someone"
    t = queue.fix_text("1.2", "review", f"NOT READY: see {home}/notes.txt and ~/Desktop/x.md; fix scripts/x.py")
    assert "someone" not in t and "~/Desktop" not in t and "scripts/x.py" in t and "<a path outside the jail>" in t, t
    assert queue.brief_preflight(t, "m1") == []
    t = queue.fix_text("1.2", "refused", "the land gate refused: REFUSED (boundary):\n  abcdef1234 docs/a.md: pattern 0\n  abcdef1234 message: pattern 1")
    assert t.count(queue.REWRITE) == 2 and "commit abcdef1234, docs/a.md: rewrite that commit" in t, t
    assert queue.REWRITE not in queue.fix_text("1.2", "red", "pytest: 1 failed")


def test_intake_any_takes_an_owner_branch_on_count_or_age_alone(tmp_path):
    """#6501: the owner's own branch (ux: 63 commits, none with `(Step ` or a Behaviour trailer) never met the intake rule.
    A lane named in [loop].intake_any is taken on its commit count or age alone."""
    wt, g = _ext_repo(tmp_path, commits=3)
    (wt / "z").write_text("z")
    g(wt, "add", "."), g(wt, "commit", "-qm", "wip: half a step")
    lane_ = {"id": "ux", "worktree": str(wt)}
    assert queue.intake_sha(lane_, "integration", 1, 0) == "", "not a finished step"
    assert queue.intake_sha(lane_, "integration", 1, 0, any_subject=True) == g(wt, "rev-parse", "HEAD")
    assert queue.intake_sha(lane_, "integration", 9, 99, any_subject=True) == "", "the thresholds still hold"


def test_chain_slots_go_green_first_a_fresh_done_before_an_alert_retry_and_a_full_pool_holds_the_batch_instead_of_queueing_it(state):
    """#6506: two retried reds took both chain slots while the first green managed batch waited behind them. A batch is submitted
    only when a slot is free (held with one `waiting-for-worker` row, never queued FIFO in the pool), lanes with a fresh `done`
    go before a step an alert retried, and a retry of an unchanged head says so in its row."""
    import threading
    queue.add("old", "/w/old", "1.1", str(state / "b1.1"), [7], kind="external")
    queue.add("fresh", "/w/fresh", "1.1", str(state / "b1.2"), [8], kind="external")
    assert cli.main(["done", "old", "a" * 40, "--state", str(journal.STATE)]) == 0
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "ladder red", "findings": "t"}] * 4})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)  # old: red, sent back thrice, then an alert
    a = [r for r in journal.read() if r["event"] == "alert" and r["lane"] == "old"][-1]
    assert queue.answer(a["id"], "retry")[0] == 0
    retry_row = [r for r in journal.read() if r.get("state") == "retry" and r.get("lane") == "old"][-1]
    assert "same head" in retry_row["detail"] and "same rules" in retry_row["detail"], retry_row
    assert cli.main(["done", "fresh", "b" * 40, "--state", str(journal.STATE)]) == 0
    release = threading.Event()
    fake.procs.chain = lambda lane_, step, stage: release.wait(5) and {"ok": True, "head": step["head"], "why": "", "findings": ""}
    pool = queue.ThreadPoolExecutor(max_workers=1)
    chains = {"pool": pool}
    try:
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert "fresh" in chains and "old" not in chains, "the fresh done took the one slot; the retried head holds, not queued in the pool"
        (row,) = [r for r in journal.read() if r.get("state") == "waiting-for-worker"]
        assert row["lane"] == "old"
    finally:
        release.set()
        pool.shutdown(wait=True, cancel_futures=True)


def test_a_done_with_no_new_commit_this_session_still_counts_when_the_tree_is_ahead_of_origin(state):
    """#6507: a retried managed batch starts a fresh session on a tree that already holds the batch's commits; the worker's DONE
    then says moved=false (HEAD equals the session's start head) and the step was blocked 'DONE with no commit'. The tree being
    ahead of origin/<branch> is what counts; a tree with nothing past origin is still the block."""
    lane(state)
    fake = Fake(moved=False)
    fake.procs.ahead_of_origin = lambda lane_: True
    assert queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None) == 0
    assert steps()["1.1"]["state"] == "landed" and fake.landed_calls[:1] == [("h1.1", True)]
    queue.add("m2", "/w/m2", "1.1", str(state / "b1.1"), [9])
    fake.procs.ahead_of_origin = lambda lane_: False
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert next(x for x in queue.load() if x["id"] == "m2")["steps"][0]["state"] == "blocked"


def test_a_pinned_diff_approved_once_is_approved_by_itself_at_a_later_head_with_the_same_diff_and_a_changed_diff_still_alerts(state, tmp_path):
    """Alerts 539/543 (2026-11-11): the same nine-file pinned diff re-alerted at every new head of the ux lane. An approve binds to
    the diff's content (git patch-id), not the head: a later refusal whose diff has the same patch-id is approved by itself with an
    `auto-approve` row and no alert; a diff that changed is the alert as before."""
    lane(state)
    diff, other = tmp_path / "pinned-m1.diff", tmp_path / "pinned-m1-other.diff"
    diff.write_text("diff --git a/scripts/x.py b/scripts/x.py\nindex 1111111..2222222 100644\n--- a/scripts/x.py\n+++ b/scripts/x.py\n@@ -1 +1 @@\n-a\n+b\n")
    other.write_text("diff --git a/scripts/x.py b/scripts/x.py\nindex 1111111..3333333 100644\n--- a/scripts/x.py\n+++ b/scripts/x.py\n@@ -1 +1 @@\n-a\n+c\n")
    refusal = {"ok": False, "kind": "needs-maintainer", "why": "pinned-checks at abc1234ef: scripts/x.py: a pinned check file was changed", "approvals": ["maintainer"]}
    fake = Fake(chains={"1.1": [{**refusal, "evidence": str(diff)}, {**refusal, "evidence": str(diff), "head": "h1.1b"}],
                        "1.2": [{**refusal, "evidence": str(other)}]})
    seen = []
    base_chain = fake.procs.chain
    fake.procs.chain = lambda lane_, step, stage: seen.append((step["step"], bool(step.get("maintainer")))) or base_chain(lane_, step, stage)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "landed" and seen[:3] == [("1.1", False), ("1.1", True), ("1.1", True)], "the second refusal (same diff, another head) ran again as the maintainer by itself"
    assert [r["detail"] for r in journal.read() if r.get("state") == "auto-approve"] == ["the pinned diff is the one approved at abc1234ef (same patch-id): approved by itself"]
    assert len(_alerts()) == 2 and _alerts()[-1]["step"] == "1.2", "a different pinned diff is still the manager's call"


def test_a_guard_data_approval_is_bound_to_the_known_gaps_files_content_and_holds_at_a_later_head_with_the_same_content(state, tmp_path):
    """Alert 541 (2026-11-11): the guard-data approve was bound to the old head, so the next head asked again and the presubmit refused
    'NOT READY' with the approval in hand. The approve records each named .json file's blob; a later head whose blobs are the same gets
    HEAD's copies under the pinned guards by itself (an `auto` row); a changed file is the manager's call again."""
    wt, g = _ext_repo(tmp_path, commits=1)
    (wt / "scripts").mkdir()
    (wt / "scripts" / "check_x_known_gaps.json").write_text('{"gaps": ["a"]}')
    g(wt, "add", "."), g(wt, "commit", "-qm", "gaps")
    head_a = g(wt, "rev-parse", "HEAD")
    queue.add("ext", str(wt), "batch-1", str(state / "b1.1"), [7], kind="external")
    assert cli.main(["done", "ext", head_a, "--state", str(state / "s")]) == 0
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "guard-data", "approvals": ["approve_guard_data"], "evidence": "/s/gd.diff",
                                     "why": f"guards red at {head_a[:9]} with guard data changed by the batch: scripts/check_x_known_gaps.json; approve lays HEAD's copy"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    s = next(x for x in queue.load() if x["id"] == "ext")["steps"][0]
    blob = g(wt, "rev-parse", f"{head_a}:scripts/check_x_known_gaps.json")
    assert s["approved_guard_blobs"] == {"scripts/check_x_known_gaps.json": blob}
    (wt / "other").write_text("o")
    g(wt, "add", "."), g(wt, "commit", "-qm", "later, same gaps")
    head_b = g(wt, "rev-parse", "HEAD")
    assert queue.guard_data_for({**s, "head": head_b, "approved_head": head_a}, str(wt)) == ("scripts/check_x_known_gaps.json",), "same content at a later head: approved by itself"
    assert [r["rule"] for r in journal.read() if r["event"] == "auto"] == ["guard-data-same-content"]
    (wt / "scripts" / "check_x_known_gaps.json").write_text('{"gaps": ["a", "b"]}')
    g(wt, "add", "."), g(wt, "commit", "-qm", "more gaps")
    assert queue.guard_data_for({**s, "head": g(wt, "rev-parse", "HEAD"), "approved_head": head_a}, str(wt)) == (), "changed content: the manager's call again"


def test_a_red_on_base_approve_is_bound_to_the_test_files_blob_and_holds_at_every_later_head_while_it_is_unchanged(state, tmp_path):
    """2026-11-14: a red-on-base approve was lost at every new head (a newer `done` clears the head's approvals) though the flagged test
    file never changed. The approve records each named test file's blob; any later head where they match is approved by itself (one
    `auto` row `approve-same-test-content`), only for those files; a changed test file is the manager's call again."""
    wt, g = _ext_repo(tmp_path, commits=1)
    (wt / "tests").mkdir()
    (wt / "tests" / "test_x.py").write_text("def test_x():\n    assert True\n")
    g(wt, "add", "."), g(wt, "commit", "-qm", "a test that passes on base")
    head_a = g(wt, "rev-parse", "HEAD")
    queue.add("ext", str(wt), "batch-1", str(state / "b1.1"), [7], kind="external")
    assert cli.main(["done", "ext", head_a, "--state", str(state / "s")]) == 0
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "red-on-base", "approvals": ["approve_red"], "evidence": "/s/ladder.json",
                                     "why": f"red-on-base at {head_a[:9]}: NOT RED ON BASE: tests/test_x.py passes at abc123456"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    lanes = queue.load()
    s = lanes[0]["steps"][0]
    assert s["approved_test_blobs"] == {"tests/test_x.py": {"base": "", "head": g(wt, "rev-parse", f"{head_a}:tests/test_x.py"), "kind": "approve_red"}}
    s["state"] = "checking"  # the chain is running when the lane's next done arrives: the new head rewrites it, so supersedes it (#8553)
    queue.save(lanes)
    g(wt, "commit", "--amend", "-qm", "a test that passes on base, reworded")
    (wt / "other").write_text("o")
    g(wt, "add", "."), g(wt, "commit", "-qm", "later, same test")
    head_b = g(wt, "rev-parse", "HEAD")
    assert cli.main(["done", "ext", head_b, "--state", str(state / "s")]) == 0
    s = queue.load()[0]["steps"][0]
    assert "approve_red" not in s and s["head"] == head_b, "the head's own approvals ended with the superseded check"
    assert queue.content_approvals(s, str(wt)) == {"approve_red": ("tests/test_x.py",), "approve_weakened": False}, "same blob: approved by itself"
    assert [r["rule"] for r in journal.read() if r["event"] == "auto"] == ["approve-same-test-content"]
    (wt / "tests" / "test_x.py").write_text("def test_x():\n    assert 1\n")
    g(wt, "add", "."), g(wt, "commit", "-qm", "the test changed")
    assert queue.content_approvals({**s, "head": g(wt, "rev-parse", "HEAD")}, str(wt))["approve_red"] is False, "changed test: asked again"


def test_a_weakened_tests_approve_never_rides_a_head_whose_base_changed_the_file_and_never_covers_a_file_it_did_not_name(state, tmp_path):
    """Review of 916d5422d4: bound to head's blob alone, an approve at H1 rode a later head whose base had added tests to the file while
    the lane kept its copy, deleting base's new tests silently. The fingerprint is the blob at the base AND at head, per file and kind;
    the head is the one the alert judged, never a newer step head; a weakened file the approve did not name is never excused."""
    wt, g = _ext_repo(tmp_path, commits=0)
    (wt / "tests").mkdir()
    (wt / "tests" / "test_w.py").write_text("def test_a():\n    assert 1\n\ndef test_b():\n    assert 2\n")
    (wt / "tests" / "test_y.py").write_text("def test_y():\n    assert 1\n")
    g(wt, "add", "."), g(wt, "commit", "-qm", "tests"), g(wt, "push", "-q", "origin", "HEAD:integration"), g(wt, "fetch", "-q")
    (wt / "tests" / "test_w.py").write_text("def test_a():\n    assert 1\n")
    g(wt, "commit", "-qam", "drop test_b (an owner ruling)")
    head_a = g(wt, "rev-parse", "HEAD")
    queue.add("ext", str(wt), "batch-1", str(state / "b1.1"), [7], kind="external")
    assert cli.main(["done", "ext", head_a, "--state", str(state / "s")]) == 0
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "weakened-tests", "approvals": ["approve_weakened"], "evidence": "",
                                     "why": f"pinned-checks at {head_a[:9]}: the diff deletes or weakens existing tests (tests/test_w.py)"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    (wt / "f").write_text("later"), g(wt, "add", "."), g(wt, "commit", "-qm", "later")
    lanes = queue.load()
    lanes[0]["steps"][0]["head"] = g(wt, "rev-parse", "HEAD")  # the step moved on before the manager answered
    queue.save(lanes)
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    s = queue.load()[0]["steps"][0]
    fp = s["approved_test_blobs"]["tests/test_w.py"]
    assert fp["head"] == g(wt, "rev-parse", f"{head_a}:tests/test_w.py") and fp["kind"] == "approve_weakened", "bound at the head the alert judged"
    (wt / "tests" / "test_y.py").write_text("def other():\n    pass\n")
    g(wt, "commit", "-qam", "weaken another file")
    got = queue.content_approvals({**s, "head": g(wt, "rev-parse", "HEAD"), "approved_head": head_a}, str(wt))
    assert got == {"approve_red": False, "approve_weakened": ("tests/test_w.py",)}, "only the file it named, never test_y.py"
    other = tmp_path / "other"  # upstream adds a test to the same file; the lane keeps its own copy over the new base
    g(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(other))
    (other / "tests" / "test_w.py").write_text("def test_a():\n    assert 1\n\ndef test_b():\n    assert 2\n\ndef test_c():\n    assert 3\n")
    g(other, "commit", "-qam", "base adds test_c"), g(other, "push", "-q", "origin", "HEAD:integration")
    g(wt, "fetch", "-q"), g(wt, "merge", "-q", "-s", "ours", "-m", "keep mine", "origin/integration")
    assert g(wt, "rev-parse", "HEAD:tests/test_w.py") == fp["head"], "the lane's copy is unchanged"
    got = queue.content_approvals({**s, "head": g(wt, "rev-parse", "HEAD"), "approved_head": head_a}, str(wt))
    assert got["approve_weakened"] is False, "the base changed the file: base's new test would be lost, so the manager is asked again"
    assert "tests/test_w.py" not in s["approved_test_blobs"], "the stale binding is dropped"
    stale_ref = g(wt, "rev-parse", "origin/integration~1")  # the lane repo's ref, before the base moved
    new_base = g(wt, "rev-parse", "origin/integration")
    s2 = {**s, "approved_test_blobs": {"tests/test_w.py": fp, "tests/old.py": "a0ff4ca4"}, "head": g(wt, "rev-parse", "HEAD"), "approved_head": head_a}
    assert queue.content_approvals(s2, str(wt), stale_ref)["approve_weakened"] == ("tests/test_w.py",), "a stale base matches the old blob"
    assert queue.content_approvals(s2, str(wt), new_base)["approve_weakened"] is False, "the ladder's own base commit does not; an old-format entry never raises"


def test_a_retry_keeps_the_steps_head_and_reruns_the_check_from_the_failed_rung_instead_of_a_fresh_session(state):
    """2026-11-11: `retry` on lane-ie's blocked step re-queued it 'at no head' (a worker lane's step records a head only when green):
    a fresh session on the tree, the finished green work judged from scratch. A retry of a step whose check ran keeps that head, goes
    to `done` (the chain again, green rungs reused: `retry_rungs`), and starts no session; a step with no check behind it is still re-queued."""
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "ladder red", "findings": "t", "head": "h1.1"}] * (queue.ROUNDS + 1)})
    seen = []
    base_chain = fake.procs.chain
    fake.procs.chain = lambda lane_, step, stage: seen.append(bool(step.get("retry_rungs"))) or base_chain(lane_, step, stage)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)  # red, every fix round, red again: blocked
    assert steps()["1.1"]["state"] == "blocked" and len(fake.starts) == 1
    a = _alerts()[-1]
    lanes_ = queue.load()
    lanes_[0]["steps"][0].update(train_red_head="h1.1", train_finding="red at check_x", train_finding_guards=["check_x"])
    queue.save(lanes_)
    assert queue.answer(a["id"], "retry")[0] == 0
    s = steps()["1.1"]
    assert s["state"] == "done" and s["head"] == "h1.1" and s["retry_rungs"] is True
    assert not {"train_red_head", "train_finding", "train_finding_guards"} & set(s), "the retry clears the train's finding with its guards"
    assert [r["detail"] for r in journal.read() if r.get("state") == "retry"][-1].startswith("same head (h1.1)"), "the row names the head, never 'no head'"
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert seen[queue.ROUNDS + 1] is True and steps()["1.1"]["state"] == "landed", "the chain again, the green rungs reusable"
    assert [s for s in fake.starts if s[1] == "1.1"] == [("m1", "1.1", 1)], "no new session for the retried step"
    queue.add("m2", "/w/m2", "1.1", str(state / "bad"), [9])
    (state / "bad").write_text("gh issue view 1\n")
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)  # blocked before any check: the brief preflight
    assert queue.answer(_alerts()[-1]["id"], "retry")[0] == 0
    assert next(x for x in queue.load() if x["id"] == "m2")["steps"][0]["state"] == "queued", "no check behind it: re-queued as before"


def test_a_retry_note_quoting_the_preflight_refusal_is_not_refused_again_but_the_managers_new_text_is_scanned(state):
    """gains-auto item 15 (masterplan-1, alerts 2878/2879, a loop): the retry note quotes the refusal `gh (gh issue list) ...` and
    the preflight refused the retry on that quote. It scans the owner's brief and the manager's `Note:`, never the quoted lines."""
    (state / "b").write_text("Run gh issue list for the milestone.\n")
    queue.add("m1", "/w/m1", "1.1", str(state / "b"), [7])
    fake = Fake()
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    a = [r for r in journal.read() if r["event"] == "alert"]
    assert fake.starts == [] and len(a) == 1 and "gh issue list" in a[0]["what"]
    (state / "b").write_text("The milestone's issues: #7 the import, #8 the export.\n")  # the owner pasted the issue text in
    assert queue.answer(a[0]["id"], "retry", text="the issue text is pasted in")[0] == 0
    assert "gh issue list" in Path(steps()["1.1"]["resume_brief"]).read_text(), "the note quotes the refusal"
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert len(fake.starts) == 1, "the quoted refusal is not refused again"
    t = f"brief\n\n{queue.RETRY_NOTE} the brief asks for what a managed worker cannot do; gh (gh issue list): paste\nNote: run gh pr list\n"
    assert any("gh pr list" in x for x in queue.brief_preflight(t, "m1")), "the manager's new text is scanned"
    assert not any("gh issue list" in x for x in queue.brief_preflight(t, "m1"))


def test_a_brief_written_before_dispatch_is_made_worker_safe_before_the_preflight_so_an_owner_file_no_longer_blocks(state, tmp_path):
    """Alert 544: lane-ie's brief was written for the owner's session before the lane was dispatched. Before the preflight the brief is
    rewritten in place for the worker (the owner file inlined, the lane's done line cut): one `brief-inlined` row, the session starts."""
    crash = tmp_path / "owner-Desktop" / "crash.txt"
    crash.parent.mkdir()
    crash.write_text("it crashed here\n")
    brief = state / "b-ie"
    brief.write_text("Read ~/Desktop/crash.txt as the owner.\nFix it.\nSubmit with done m1\n")
    queue.add("m1", "/w/m1", "1.1", str(brief), [7])
    fake = Fake()
    fake.procs.inline_paths = (str(crash.parent),)  # the owner's allowlist: the hand-written brief may inline from here
    import fichero_builder.brief_tool as bt
    real = bt.for_worker
    bt.for_worker = lambda text, lane_id, **k: real(text.replace("~/Desktop/crash.txt", str(crash)), lane_id, owner_paths=re.compile(rf"(?<![\w/])(?:~/[\w./-]+|{re.escape(str(tmp_path))}/[\w./-]+)"), allow=k.get("allow", ()))
    try:
        queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    finally:
        bt.for_worker = real
    assert fake.starts == [("m1", "1.1", 1)], "the session started: nothing left for the preflight to refuse"
    assert "it crashed here" in brief.read_text() and "done m1" not in brief.read_text(), "rewritten in place, so a fix round carries the same text"
    (row,) = [r for r in journal.read() if r.get("state") == "brief-inlined"]
    assert "inlined crash.txt" in row["detail"] and "cut 1 `done m1`" in row["detail"]
    assert _alerts() == []


def test_a_fix_brief_built_from_findings_never_inlines_an_owner_file_even_under_the_allowlist(state, tmp_path):
    """Security (2026-11-11): a fix brief carries the worker's own failing-test output; a path in it must never be read by the loop,
    allowlisted folder or not. Only the owner's hand-written brief (the step's own `brief`) is inlined from."""
    home = tmp_path / "home"
    (home / "Desktop" / "crash").mkdir(parents=True)
    (home / "Desktop" / "crash" / "a.crash").write_text("owner crash text")
    brief = state / "b-own"
    brief.write_text("do the step\n")
    queue.add("m1", "/w/m1", "1.1", str(brief), [7])
    fix = state / "fix-m1-1.1-1.txt"
    fix.write_text(f"do the step\n\nFIX round 1: the test printed {home}/Desktop/crash/a.crash\n")
    lanes = queue.load()
    lanes[0]["steps"][0]["resume_brief"] = str(fix)
    queue.save(lanes)
    fake = Fake()
    fake.procs.inline_paths = (str(home / "Desktop" / "crash"),)
    import fichero_builder.brief_tool as bt
    rx = re.compile(rf"(?<![\w/])(?:~/[\w./-]+|{re.escape(str(home))}/[\w./-]+)")
    real = bt.for_worker
    bt.for_worker = lambda text, lane_id, **k: real(text, lane_id, owner_paths=rx, **k)
    try:
        queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    finally:
        bt.for_worker = real
    assert "owner crash text" not in fix.read_text() and "not readable by workers" in fix.read_text()
    assert fake.starts == [("m1", "1.1", 1)]


def _cleanup_world(state, tmp_path, merged=True, steps_left=False):
    """#6589 item 16: an origin, a repo, the worker tree wt-w1 on branch w1 with a commit (on origin/integration when `merged`), the
    snapshot land-w1 at the same head, and lane w1 with its one step landed (or one more queued)."""
    import subprocess

    def g(cwd, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=str(cwd), check=True, capture_output=True, text=True).stdout.strip()
    seed = tmp_path / "seed"
    seed.mkdir()
    g(seed, "init", "-q", "-b", "integration"), (seed / "a").write_text("a"), g(seed, "add", "."), g(seed, "commit", "-qm", "base")
    g(tmp_path, "clone", "-q", "--bare", str(seed), "origin.git")
    repo = tmp_path / "repo"
    g(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(repo))
    wt, land = tmp_path / "wt-w1", tmp_path / "land-w1"
    g(repo, "worktree", "add", "-q", "-b", "w1", str(wt))
    (wt / "f").write_text("f"), g(wt, "add", "."), g(wt, "commit", "-qm", "feat: f (Step 1.1)")
    head = g(wt, "rev-parse", "HEAD")
    g(repo, "worktree", "add", "-q", "-b", "land-w1", str(land), head)
    if merged:
        g(wt, "push", "-q", str(tmp_path / "origin.git"), "HEAD:integration")
    g(repo, "fetch", "-q", "origin")
    queue.add("w1", str(wt), "1.1", str(state / "b1.1"), [])
    if steps_left:
        queue.add("w1", str(wt), "1.2", str(state / "b1.2"), [])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="landed", head=head, land_tree=str(land))
    lanes[0]["cursor"] = 1
    queue.save(lanes)
    fake = Fake()
    fake.procs.cleanup_ref = "origin/integration"
    return fake, wt, land, repo, g


def _cleanup_rows():
    return [r for r in journal.read() if r.get("event") == "cleanup"]


def test_a_landed_lanes_snapshot_and_a_finished_worker_lanes_tree_and_merged_branch_are_removed_each_a_row(state, tmp_path):
    """dev-workflows.run.loop-cleanup: the loop removes what a landing leaves behind."""
    fake, wt, land, repo, g = _cleanup_world(state, tmp_path)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert not land.exists() and not wt.exists()
    assert "w1" not in g(repo, "branch", "--format=%(refname:short)").split(), "the merged lane branch goes with its tree"
    rows = _cleanup_rows()
    assert any(str(land) in r.get("detail", "") + r.get("path", "") for r in rows) and any(str(wt) in r.get("detail", "") + r.get("path", "") for r in rows)


def test_a_dirty_snapshot_stays_with_a_row_that_says_why(state, tmp_path):
    fake, wt, land, repo, g = _cleanup_world(state, tmp_path, steps_left=True)
    (land / "scratch").write_text("not committed")
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert land.exists() and (land / "scratch").exists()
    rows = _cleanup_rows()
    assert rows and rows[-1]["state"] == "kept" and "uncommitted" in rows[-1]["detail"] and str(land) in rows[-1]["detail"]
    n = len(rows)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert len(_cleanup_rows()) == n, "the same reason is not a row every tick"


def test_a_lane_with_steps_left_keeps_its_tree_and_branch(state, tmp_path):
    fake, wt, land, repo, g = _cleanup_world(state, tmp_path, steps_left=True)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert not land.exists(), "the landed step's snapshot goes"
    assert wt.exists() and "w1" in g(repo, "branch", "--format=%(refname:short)").split()


def test_an_unmerged_lane_branch_is_kept(state, tmp_path):
    fake, wt, land, repo, g = _cleanup_world(state, tmp_path, merged=False)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert land.exists(), "its head is not on origin/integration: not landed, nothing removed"
    assert wt.exists() and "w1" in g(repo, "branch", "--format=%(refname:short)").split()


def test_a_snapshot_a_later_batch_is_using_is_not_removed(state, tmp_path):
    fake, wt, land, repo, g = _cleanup_world(state, tmp_path, steps_left=True)
    lanes = queue.load()
    lanes[0]["steps"][1].update(state="done", head=g(wt, "rev-parse", "HEAD"), land_tree=str(land))
    queue.save(lanes)
    queue.clean_up(queue.load()[0], "origin/integration")
    assert land.exists(), "batch 2 shares land-w1 and is not landed"
    lanes = queue.load()
    lanes[0]["steps"][1].update(state="landed")
    lanes[0]["steps"][0]["head"] = lanes[0]["steps"][1]["head"] = "0" * 40
    queue.save(lanes)
    queue.clean_up(queue.load()[0], "origin/integration")
    assert land.exists(), "the tree no longer holds this step's head"


def test_a_worker_step_with_no_commits_over_origin_is_blocked_never_landed(state):
    """#6589 2026-11-20: catalogue-1 was marked landed with nothing done. `already-landed` is for an external lane's
    batch whose commits are on origin; a worker lane's step with no commits is a block."""
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked" and fake.landed_calls == [] and queue.load()[0]["cursor"] == 0
    assert "no commits" in steps()["1.1"]["why"]


def test_an_approved_red_on_base_is_remembered_for_its_head_and_the_same_head_is_not_blocked_again(state):
    """#6589 2026-11-20: runner-soak was blocked 3x at one head for the same red-on-base. After an approve, the same head and
    the same kind go on by themselves, once; the alert is not raised again."""
    lane(state)
    full = "ab12cd34e" + "5" * 31  # the real refusal carries no "head" key: the ladder's head is "judged", the alert names its first 9
    red = {"ok": False, "kind": "red-on-base", "why": f"red-on-base at {full[:9]}: NOT RED ON BASE: fichero-builder/tests/test_x.py passes", "judged": full}
    fake = Fake(chains={"1.1": [dict(red), dict(red)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert queue.answer(a["id"], "approve")[0] == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "landed" and len(_alerts()) == 1, "the second red at the same head raised no alert"
    assert [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "auto-approve"]


def test_a_new_lane_does_not_start_under_the_disk_floor_and_the_row_says_why(state, monkeypatch):
    """#6589 2026-11-20 item 5: the Mac filled up under new lanes; under [loop].disk_floor_gb nothing new starts."""
    lane(state)
    fake = Fake()
    fake.procs.free_gb = lambda: 12.0
    monkeypatch.setattr(queue, "DISK_FLOOR_GB", [30.0])
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert fake.starts == [] and steps()["1.1"]["state"] == "queued"
    rows = [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "disk-hold"]
    assert len(rows) == 1 and "12" in rows[0]["detail"] and "30" in rows[0]["detail"]
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert len([r for r in journal.read() if r.get("state") == "disk-hold"]) == 1, "one row per reason, not a row a tick"
    fake.procs.free_gb = lambda: 80.0
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert fake.starts, "above the floor it starts"


def _thin_setup(state, monkeypatch, after):
    lane(state)
    fake = Fake()
    free, asked = [12.0], []
    fake.procs.free_gb = lambda: free[0]

    def thin(nbytes):
        asked.append(nbytes)
        free[0] = after
        return ""
    fake.procs.thin = thin
    monkeypatch.setattr(queue, "DISK_FLOOR_GB", [30.0])
    monkeypatch.setattr(queue, "THINNED_AT", [0.0])
    monkeypatch.setattr(queue, "THIN_EPISODE", [False])
    return fake, free, asked


def test_a_thin_that_frees_space_starts_the_lane_with_one_disk_thinned_row(state, monkeypatch):
    fake, free, asked = _thin_setup(state, monkeypatch, 40.0)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert fake.starts and asked == [8_000_000_000]
    (r,) = [r for r in journal.read() if r.get("state") == "disk-thinned"]
    assert "12 GB free before, 40 GB after" in r["detail"] and not [r for r in journal.read() if r.get("state") == "disk-hold"]


def test_a_thin_that_frees_nothing_holds_and_the_same_low_disk_episode_never_thins_again(state, monkeypatch):
    fake, free, asked = _thin_setup(state, monkeypatch, 12.0)
    tick = lambda: queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)  # noqa: E731
    tick()
    tick()
    assert fake.starts == [] and len(asked) == 1
    assert len([r for r in journal.read() if r.get("state") == "disk-thinned"]) == 1 and len([r for r in journal.read() if r.get("state") == "disk-hold"]) == 1
    later = time.time() + 3601
    monkeypatch.setattr(queue, "_now", lambda: later)
    tick()
    assert len(asked) == 1, "an hour on, the same episode does not thin again"
    free[0] = 80.0  # the floor is met: the episode ends
    tick()
    free[0] = 12.0
    queue.add("m2", "/w/m2", "2.1", str(state / "b1.1"), [9])
    monkeypatch.setattr(queue, "THINNED_AT", [later - 60])  # a thin a minute ago, in the earlier episode
    tick()
    assert len(asked) == 1, "a new episode within the hour of the last thin waits"
    monkeypatch.setattr(queue, "_now", lambda: later + 3600)
    tick()
    assert len(asked) == 2, "a new episode an hour on thins"


def test_a_thin_that_fails_is_a_row_and_the_hold_goes_on(state, monkeypatch):
    fake, free, asked = _thin_setup(state, monkeypatch, 12.0)
    fake.procs.thin = lambda nbytes: "tmutil: not found"
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    (r,) = [r for r in journal.read() if r.get("state") == "disk-thinned"]
    assert "thinning failed: tmutil: not found" in r["detail"] and fake.starts == []


def test_a_falling_disk_holds_every_lane_with_one_alert_and_clearing_raises_one_more(state, monkeypatch):
    """#6852: the figure moving under the floor is no new reason: one hold row a lane, one alert for the loop, one when it clears."""
    lane(state)
    queue.add("m2", "/w/m2", "2.1", str(state / "b1.1"), [9])
    fake = Fake()
    free = [12.0]
    fake.procs.free_gb = lambda: free[0]
    monkeypatch.setattr(queue, "DISK_FLOOR_GB", [30.0])
    tick = lambda: queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)  # noqa: E731
    for gb in (12.0, 11.0, 10.0):  # three ticks, the figure falling each time
        free[0] = gb
        tick()
    holds = [r for r in journal.read() if r.get("state") == "disk-hold"]
    assert fake.starts == [] and sorted(r["lane"] for r in holds) == ["m1", "m2"], "one row a lane, not a row a figure"
    (a,) = _alerts()
    assert "m1" in a["what"] and "m2" in a["what"] and "30" in a["what"]
    free[0] = 80.0
    tick()
    tick()
    assert fake.starts, "over the floor the lanes start"
    cleared = _alerts()[1:]
    assert len(cleared) == 1 and "over the floor" in cleared[0]["what"]
    assert not (journal.STATE / queue.DISK_FLOOR_MARK).exists()


def test_the_disk_floor_check_reads_no_journal_while_nothing_is_held(state, monkeypatch):
    """#6852: the tick checks one marker file; it never parses the journal for the floor's state."""
    fake = Fake()
    monkeypatch.setattr(journal, "read", lambda *a, **k: pytest.fail("the journal was read"))
    queue.disk_floor_alerts(fake.procs)


def test_a_park_stops_a_window_and_never_the_tmux_server():
    """#6851: a cap park ends one worker's window; no code path of the loop or a run kills the server."""
    import pathlib

    for f in pathlib.Path(queue.__file__).parent.glob("*.py"):
        assert "kill-server" not in f.read_text(), f.name


def test_a_cap_that_parks_two_workers_is_one_alert_listing_both_lanes(state):
    """#6851: the day cap parks every live worker in one tick; the manager reads one alert, not one a lane."""
    lane(state)
    queue.add("m2", "/w/m2", "2.1", str(state / "b1.1"), [9])
    fake = Fake()
    fake.end = "parked"
    queue.tick(fake.procs, {}, workers_n=2, push=False, out=lambda s: None)
    handles = {"m1": "p1", "m2": "p2"}
    fake.alive_now = False
    queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    (a,) = [r for r in _alerts() if r["step"] == "cap-park"]
    assert "m1" in a["what"] and "m2" in a["what"]
    assert not [r for r in _alerts() if r["step"] != "cap-park"], "no alert a lane"


def _waiting(state):
    """A worker whose end message is `WAITING: <question>`: the step row the run writes carries it."""
    lane(state)
    fake = Fake()
    fake.procs.row = lambda ln: {"moved": False, "waiting": "which cap does the day cap replace?"} if ln["seq"] in fake.seqs else None
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    return fake


def test_a_worker_that_ends_with_waiting_is_one_ask_alert_with_the_question_and_the_step_waits(state):
    """#6855: no DONE, no unsaid commit: the question, the lane and the step in one alert, and the step is blocked behind it."""
    fake = _waiting(state)
    (a,) = _alerts()
    assert "which cap does the day cap replace?" in a["what"] and a["lane"] == "m1" and a["step"] == "1.1" and "send-back" in a["actions"]
    assert steps()["1.1"]["state"] == "blocked" and steps()["1.2"]["state"] == "queued" and fake.landed_calls == []
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert len(_alerts()) == 1, "the waiting step raises no second alert"


def test_a_worker_that_ends_with_blocked_is_set_aside_with_no_alert_and_its_lane_goes_on(state):
    """local.speed.blocked-is-set-aside (#7762): `BLOCKED: <step or issue>: <what is missing>` names work that has not landed, not a
    question: the step is parked as `_park` parks any step (behind the lane's steps that do not wait for it; the hourly parked sweep
    takes it up) and no ask alert is raised."""
    lane(state)
    fake = Fake()
    fake.procs.row = lambda ln: ({"moved": False, "waiting": "BLOCKED: m0/0.9: the route it extends has not landed"} if ln["seq"] in fake.seqs and len(fake.seqs) == 1 else None)
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert _alerts() == [], "no question for a person"
    st = steps()
    assert st["1.1"]["state"] == "parked" and st["1.1"]["why"].startswith("BLOCKED: m0/0.9")
    assert st["1.2"]["state"] == "queued" and fake.landed_calls == []
    (row,) = [r for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "blocked-parks"]
    assert row["step"] == "1.1"


def _kind_row(state, text):
    lane(state)
    fake = Fake()
    fake.procs.row = lambda ln: ({"moved": False, "waiting": text} if ln["seq"] in fake.seqs else None)
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    return fake


def test_a_waiting_of_kind_dependency_is_set_aside_like_blocked_with_no_alert(state):
    """#8259: `WAITING: dependency: <what>` is work that has not landed: parked, no ask alert."""
    _kind_row(state, "dependency: m0/0.9: the route has not landed")
    assert _alerts() == []
    assert steps()["1.1"]["state"] == "parked" and steps()["1.1"]["why"].startswith("BLOCKED: m0/0.9")
    assert [r for r in journal.read() if r.get("rule") == "blocked-parks"]


def test_a_waiting_of_kind_tool_is_one_quiet_retry_then_an_ask(state):
    """#8259: a transient tool failure is blocked with no alert and due for the blocked watchdog's one fresh-session retry."""
    fake = _kind_row(state, "tool: the test runner crashed")
    assert [r for r in journal.read() if r.get("rule") == "waiting-tool-retries"]
    assert len(fake.seqs) == 2, "one fresh session"
    assert len(_alerts()) == 1, "the same line again is asked, once"


def test_a_waiting_of_kind_tool_after_the_block_retry_is_spent_is_asked_and_leaves_no_due_flag():
    """#8259: the one retry is the blocked watchdog's block retry; when it is spent a tool line is asked at once and sets no `tool_due`."""
    s = {"step": "1.1"}
    from fichero_builder import waiting
    assert waiting.tool_retry({"waiting": "tool: x"}, {**s, "block_retries": 1}, "m1") is False
    live = dict(s)
    assert waiting.tool_retry({"waiting": "tool: x"}, live, "m1") is True and live["tool_due"]


def test_a_kind_word_followed_by_a_hyphen_is_a_question_not_a_kind():
    """#8259: only `kind:` names a kind; `dependency-injection or a protocol?` stays an ask."""
    from fichero_builder import waiting
    for text in ("dependency-injection or a protocol here?", "tool-use budget: raise it?"):
        assert waiting.split(text) == ("", text)
        assert waiting.is_blocked({"waiting": text}) is False


@pytest.mark.parametrize("text", ["owner: which cap stays?", "brief: the step contradicts its spec", "which cap stays?"])
def test_a_waiting_of_kind_owner_or_brief_or_none_is_asked(state, text):
    _kind_row(state, text)
    assert len(_alerts()) == 1


def test_a_send_back_of_a_question_with_no_answer_is_refused_and_with_one_the_answer_reaches_the_session(state):
    _waiting(state)
    (a,) = _alerts()
    rc, msg = queue.answer(a["id"], "send-back")
    assert rc == 1 and "answer" in msg and steps()["1.1"]["state"] == "blocked"
    rc, _ = queue.answer(a["id"], "send-back", text="the session cap goes; the day cap stays")
    assert rc == 0 and steps()["1.1"]["state"] == "queued"
    assert "the day cap stays" in open(steps()["1.1"]["resume_brief"]).read()


def test_a_retry_of_a_question_clears_it_so_a_later_send_back_of_another_alert_needs_no_answer(state):
    _waiting(state)
    (a,) = _alerts()
    assert queue.answer(a["id"], "retry")[0] == 0
    assert "waiting" not in steps()["1.1"]
    b = queue.alert("m1", "1.1", "a review's red rung", "ev", ["send-back", "retry"])
    assert queue.answer(b, "send-back")[0] == 0, "the old question is not asked again"
    assert console.status(journal.read(), queue.load(), today=time.strftime("%Y-%m-%d"))["open_questions"] == []


def test_the_console_lists_each_open_question_with_its_lane_and_step(state):
    _waiting(state)
    st = console.status(journal.read(), queue.load(), today=time.strftime("%Y-%m-%d"))
    assert st["open_questions"] == [{"lane": "m1", "step": "1.1", "question": "which cap does the day cap replace?"}]
    (a,) = _alerts()
    queue.answer(a["id"], "send-back", text="the session cap goes")
    assert console.status(journal.read(), queue.load(), today=time.strftime("%Y-%m-%d"))["open_questions"] == [], "answered: not open"


def test_removing_a_lanes_tree_drops_its_jcodemunch_index(state, tmp_path):
    fake, wt, land, repo, g = _cleanup_world(state, tmp_path)
    dropped = []
    fake.procs.drop_index = dropped.append
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert not wt.exists() and dropped == [str(land), str(wt)]


def test_the_workers_uv_cache_is_pruned_once_a_week(state):
    fake = Fake()
    calls = []
    fake.procs.uv_prune = lambda: calls.append(1) or (0, "pruned")
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert len(calls) == 1 and [r["state"] for r in journal.read() if r["event"] == "uv-prune"] == ["done"]
    (journal.STATE / queue.UV_PRUNE).write_text(f"{time.time() - 8 * 86400}\n")
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert len(calls) == 2


def test_a_step_red_only_on_the_file_bound_gets_a_split_brief_and_its_rest_is_a_queued_step_on_a_pushed_branch(state):
    """#6589 2026-11-20 item 6, #6849: a batch over the file bound is not blocked: the worker keeps the core (<= the bound) on the lane
    branch and the rest on <lane>-part2; the loop pushes part2 and queues it as the next step of the lane, with a brief naming it."""
    lane(state)
    over = {"ok": False, "kind": "red", "why": "the check is red at h1 (failed: diff-bound)", "findings": "failed rung: diff-bound\ndiff bound: 40 files, over 25"}
    fake = Fake(chains={"1.1": [over]})
    pushed = []
    fake.procs.push_part2 = lambda the_lane, branch: (pushed.append(branch), (0, "abc1234 the rest of the files"))[1]
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    split = fake.sent[0]
    assert "40 files" in split and "at most 25 files" in split and "m1-part2" in split and "git branch -f m1-part2 HEAD" in split
    assert pushed == ["m1-part2"], "part2 is pushed to origin before the core lands"
    assert list(steps()) == ["1.1", "1.1-part2", "1.2"] and _alerts() == []
    part2 = steps()["1.1-part2"]
    assert part2["state"] == "landed", "the queued rest runs and lands as a step of the same lane"
    brief = open(part2["brief"]).read()
    assert "m1-part2" in brief and "abc1234 the rest of the files" in brief and "pushed to origin" in brief
    assert "Step 1.1-part2" in fake.sent[1] and "brief 1.2" in fake.sent[2], "the rest is the next step of the lane, before 1.2"


def test_a_step_red_only_on_the_line_bound_gets_the_split_brief_in_lines(state):
    """#6589 idea 7: the line bound splits like the file bound, and the brief counts lines."""
    lane(state)
    over = {"ok": False, "kind": "red", "why": "red", "findings": "failed rung: diff-bound\ndiff bound: 3000 lines, over 2500"}
    fake = Fake(chains={"1.1": [over]})
    fake.procs.push_part2 = lambda the_lane, branch: (0, "abc1234 the rest")
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    split = fake.sent[0]
    assert "3000 lines" in split and "at most 2500 lines" in split and "m1-part2" in split


def test_a_split_whose_part2_cannot_be_pushed_blocks_the_step_before_it_lands(state):
    lane(state)
    over = {"ok": False, "kind": "red", "why": "red", "findings": "failed rung: diff-bound\ndiff bound: 40 files, over 25"}
    fake = Fake(chains={"1.1": [over]})
    fake.procs.push_part2 = lambda the_lane, branch: (1, "the branch m1-part2 does not exist")
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked" and "m1-part2 was not pushed" in steps()["1.1"]["why"] and fake.landed_calls == []


def test_any_other_red_still_gets_the_plain_fix_brief(state):
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "pytest red", "findings": "failed rung: pytest\nt1 failed"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert "part2" not in fake.sent[0] and "t1 failed" in fake.sent[0]


def test_the_same_head_going_on_by_itself_after_an_approve_runs_the_recheck_with_the_approval_for_the_named_files(state):
    """#6589 2026-11-21 (perf-1): `auto-approve` said the same head goes on, and the re-check refused red-on-base again: the approve
    was recorded at head "" and the step's head was set later, so the flag stood but _approved was false."""
    lane(state)
    full = "ab12cd34e" + "5" * 31
    red = {"ok": False, "kind": "red-on-base", "why": f"red-on-base at {full[:9]}: NOT RED ON BASE: t/test_x.py passes", "judged": full}
    fake = Fake(chains={"1.1": [dict(red), dict(red)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    lanes = queue.load()
    lanes[0]["steps"][0]["head"] = ""  # the approve is recorded while the step has no head
    queue.save(lanes)
    assert queue.answer(a["id"], "approve")[0] == 0
    lanes = queue.load()
    lanes[0]["steps"][0]["head"] = full  # a head set later: the stored approve lapses
    queue.save(lanes)
    assert not queue._approved(steps()["1.1"], "approve_red")
    seen, base_chain = [], fake.procs.chain

    def chain(lane_, step, stage):  # what the re-check's ladder is handed
        seen.append((queue._approved(step, "approve_red"), queue.content_approvals(step, str(state))["approve_red"]))
        return base_chain(lane_, step, stage)
    fake.procs.chain = chain
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "auto-approve"]
    assert seen[1] == (True, ("t/test_x.py",)), "the re-check of the same head runs with the approval for the named file"


def test_a_red_on_base_approve_binds_the_test_the_ladder_file_names_when_the_alert_line_names_none(state, tmp_path):
    """#6589 (app-bugs bug-7084, 13 rounds): the alert's one line was the end of the base run's output and named no test file, so the
    approve bound to no file and was asked again after every rebase. The red rung's text in the ladder file names it: that is bound."""
    wt, g = _ext_repo(tmp_path, commits=1)
    (wt / "tests").mkdir()
    (wt / "tests" / "test_x.py").write_text("def test_x():\n    assert True\n")
    g(wt, "add", "."), g(wt, "commit", "-qm", "a test that passes on base")
    head_a = g(wt, "rev-parse", "HEAD")
    ladder = tmp_path / "ladder-ext.json"
    ladder.write_text(json.dumps({"ok": False, "failed": "red-on-base", "rungs": [
        {"name": "pinned-checks", "ok": True, "stderr_tail": "tests/other_ok.py"},
        {"name": "red-on-base", "ok": False, "stderr_tail": "NOT RED ON BASE: tests/test_x.py passes at abc123456, so it proves nothing\n.html | 11 pass"}]}))
    queue.add("ext", str(wt), "batch-1", str(state / "b1.1"), [7], kind="external")
    assert cli.main(["done", "ext", head_a, "--state", str(state / "s")]) == 0
    fake = Fake(chains={"batch-1": [{"ok": False, "kind": "red-on-base", "approvals": ["approve_red"], "evidence": str(ladder),
                                     "why": f"red-on-base at {head_a[:9]}: .html | ===== KNOWN BROKEN ===== | 11 pass"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    s = queue.load()[0]["steps"][0]
    assert list(s["approved_test_blobs"]) == ["tests/test_x.py"], "the green rung's text binds nothing"
    (wt / "other").write_text("o")
    g(wt, "add", "."), g(wt, "commit", "-qm", "a rebase brought more")
    assert queue.content_approvals({**s, "head": g(wt, "rev-parse", "HEAD")}, str(wt))["approve_red"] == ("tests/test_x.py",)


def test_a_pinned_approve_holds_when_only_files_the_refusal_does_not_name_changed(state, tmp_path):
    """#6589: the pinned diff an approve binds to carries every test file of the batch too, so a rebase or a new test changed its
    patch-id and the same pinned file was asked about again. Each file the refusal names, with its own diff, is what is compared."""
    lane(state)
    diff, later, changed = tmp_path / "pinned-m1.diff", tmp_path / "pinned-m1-later.diff", tmp_path / "pinned-m1-changed.diff"
    pinned = "diff --git a/scripts/x.py b/scripts/x.py\nindex 1111111..2222222 100644\n--- a/scripts/x.py\n+++ b/scripts/x.py\n@@ -1 +1 @@\n-a\n+b\n"
    test = "diff --git a/tests/test_y.py b/tests/test_y.py\nindex 4444444..{0} 100644\n--- a/tests/test_y.py\n+++ b/tests/test_y.py\n@@ -1 +1 @@\n-x\n+{1}\n"
    diff.write_text(pinned + test.format("5555555", "y"))
    later.write_text(pinned.replace("@@ -1 +1 @@", "@@ -3 +3 @@") + test.format("6666666", "z"))
    changed.write_text(pinned.replace("+b", "+c") + test.format("5555555", "y"))
    why = "pinned-checks at abc1234ef: scripts/x.py: a pinned check file was changed"
    refusal = {"ok": False, "kind": "needs-maintainer", "why": why, "findings": "scripts/x.py: a pinned check file was changed\nneeds-maintainer", "approvals": ["maintainer"]}
    fake = Fake(chains={"1.1": [{**refusal, "evidence": str(diff)}, {**refusal, "evidence": str(later), "head": "h1.1b"}],
                        "1.2": [{**refusal, "evidence": str(changed)}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert cli.main(["alert", a["id"], "approve", "--state", str(state / "s")]) == 0
    assert set(next(s for s in queue.load()[0]["steps"] if s["step"] == "1.1")["approved_diff_files"]) == {"scripts/x.py", "tests/test_y.py"}
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "landed", "another test file changed and the pinned file's own diff did not: approved by itself"
    assert len(_alerts()) == 2 and _alerts()[-1]["step"] == "1.2", "the pinned file's own diff changed: the manager's call"


def test_refused_files_reads_every_named_path():
    t = "scripts/x.py: a pinned check file was changed\nfichero/a.json: a pinned check file was deleted\nthe diff deletes or weakens existing tests (tests/a.py, tests/b.py)\nneeds-maintainer"
    assert queue.refused_files(t) == ["scripts/x.py", "fichero/a.json", "tests/a.py", "tests/b.py"]


def _jail_root_moves(state, tmp_path, to, fast_forward=lambda p, old, new: False, record=False):
    JR = _dirs(tmp_path)[0]
    lane(state)
    world = {JR: "r1 clean"}
    fake = Fake()
    fake.procs.jail_root, fake.procs.trees, fake.procs.fast_forward = JR, lambda paths: {p: world[p] for p in paths}, fast_forward
    base_start = fake.procs.start

    def start(lane_, step):
        if step["step"] == "1.1":
            world[JR] = to
            if record:
                assert queue.record_move(JR, "refreshed by hand after a pushed rules change", fake.procs.trees) == ""
        return base_start(lane_, step)
    fake.procs.start = start
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    return _alerts()


def test_a_jail_root_fast_forwarded_to_origins_tip_and_clean_raises_nothing(state, tmp_path):
    """local.run.recorded-move-is-not-a-stray-write (Step 2.13): on 2026-11-21 one clean hand refresh raised seven alerts."""
    seen = []
    assert _jail_root_moves(state, tmp_path, "r2 clean", fast_forward=lambda p, old, new: seen.append((p, old, new)) or True) == []
    assert seen == [(str(tmp_path / "jail-root"), "r1", "r2")]


def test_a_dirty_or_off_origin_jail_root_still_alerts(state, tmp_path):
    assert len(_jail_root_moves(state, tmp_path, "r2 dirty 1234", fast_forward=lambda p, old, new: True)) == 1, "dirty: never a refresh"


def test_a_tree_moved_row_excuses_its_tree_at_the_state_it_recorded(state, tmp_path):
    JR = str(tmp_path / "jail-root")
    assert _jail_root_moves(state, tmp_path, "r2 dirty 1234", record=True) == []
    assert [r["to"] for r in journal.read() if r["event"] == "tree-moved"] == ["r2 dirty 1234"]
    assert queue.record_move(JR, "", lambda paths: {JR: "r2 clean"}) == "moved needs --text: why the tree was moved"


def test_a_move_that_still_alerts_is_one_alert_for_every_step_that_saw_it(state):
    JR = "/w/jail-root"
    moved = [f"{JR}: r1 clean -> r9 dirty 1"]
    ids = {queue.stray_alert("m1", s, moved) for s in ("1.1", "1.2", "2.1")}
    assert len(ids) == 1 and len(_alerts()) == 1
    assert [r["step"] for r in journal.read() if r.get("state") == "stray-write-seen"] == ["1.2", "2.1"]
    queue.stray_alert("m1", "3.1", [f"{JR}: r9 dirty 1 -> r10 clean"])
    assert len(_alerts()) == 2, "another move is another alert"


CONFLICT = {"ok": False, "kind": "conflict", "why": "rebase onto origin/integration stopped on a conflict in .github/workflows/tests.yml",
            "findings": "Conflicting files:\n- .github/workflows/tests.yml\nCommits on origin/integration since your branch's base that touched them:\n"
                        "- ea876c50e ci: lane and integration pushes run the tests\nRebase onto origin/integration yourself ... keeping BOTH sides"}


def test_a_rebase_conflict_is_one_fix_round_for_the_lanes_worker_then_an_alert(state):
    """run.rebase-conflict-fix-round: 2026-11-25 builder-batch ci-actions-1 blocked twice, seg-tools hands-5161 and seg-finish seg-4
    once each, on "conflict left to a person". The worker gets the files and the commits that touched them; a second conflict alerts."""
    lane(state)
    fake = Fake(chains={"1.1": [dict(CONFLICT), dict(CONFLICT)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    told = [t for t in fake.sent if "Conflicting files" in t]
    assert len(told) == 1 and "ea876c50e ci: lane and integration pushes run the tests" in told[0] and "BOTH sides" in told[0]
    assert "DONE" in told[0], "the fix brief ends on the DONE line"
    (a,) = _alerts()
    assert a["step"] == "1.1" and "conflict" in a["what"], "the worker's round also ended in a conflict: now the manager's call"


def test_a_conflict_with_no_live_session_starts_one_for_the_round(state):
    lane(state)
    fake = Fake(chains={"1.1": [dict(CONFLICT)]})
    started, base_chain, base_start = [], fake.procs.chain, fake.procs.start

    def chain(lane_, step, stage):
        if step["step"] == "1.1" and fake.chains.get("1.1"):
            fake.alive_now = False
        return base_chain(lane_, step, stage)

    def start(lane_, step):
        started.append(step.get("resume_brief") or step["brief"])
        return base_start(lane_, step)
    fake.procs.chain, fake.procs.start = chain, start
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    fix = open(started[1]).read()
    assert "brief 1.1" in fix and "Conflicting files" in fix and "ea876c50e" in fix
    assert steps()["1.1"]["state"] == "landed" and _alerts() == [], "the round resolved it: no alert"
    (row,) = [r for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "rebase-conflict-to-worker"]
    assert row["step"] == "1.1" and row["detail"].endswith(".github/workflows/tests.yml"), "#6893: one auto row names the rule and the conflict files"


def test_a_conflict_the_round_resolved_resets_so_a_later_one_gets_its_own_round(state):
    lane(state)
    fake = Fake(chains={"1.1": [dict(CONFLICT), {"ok": False, "kind": "red", "why": "pytest red", "findings": "t1 failed"}, dict(CONFLICT)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert len([t for t in fake.sent if "Conflicting files" in t]) == 2 and _alerts() == []


def test_a_conflict_when_the_next_step_is_sent_goes_to_the_live_session_not_a_block(state):
    """procs.rebase before a step is sent into a kept session: the step goes with the conflict to resolve first."""
    from fichero_builder import work
    lane(state)
    fake = Fake(rebase="rebase onto origin/integration stopped on a conflict in f" + work.REBASE_CONFLICT + "Conflicting files:\n- f")
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert any(t.startswith("brief 1.2") and "Conflicting files" in t for t in fake.sent), fake.sent
    assert _alerts() == [] and [r for r in journal.read() if r.get("state") == "conflict-told"]


APP_BUGS_TEST = "fichero-server/tests/unit/execution/test_a_failed_jobs_reason_is_its_kinds_words_6597.py"
APP_BUGS_WHAT = ("red-on-base at {h}: .html | ====================== KNOWN BROKEN, SPECIFIED, NOT FIXED ====================== | 9 tests "
                 "describe behaviour the code does not have yet. | Open: #4395, #4420, #5113, #5134, #5794 | Listed in tests/known_specification_failures.txt "
                 "— this is debt, not a pass. | 1 pas")


def test_a_worker_lanes_red_on_base_approve_holds_at_the_same_head_from_the_ladders_file_names(state, tmp_path):
    """2026-11-25, app-bugs nightly-green-1: approved at 11:37:32 (alert -1863, red-on-base at f8dd07262, the test passes on base), asked
    AGAIN at 12:33 (alert -1869) at the SAME head. The alert's text named only ".html"; the test file was in the ladder alone; and a
    worker lane's step has no head, so the content binding was never read. The approve now names the ladder's files and binds on the
    tree's HEAD."""
    wt, g = _ext_repo(tmp_path, commits=0)
    (wt / APP_BUGS_TEST).parent.mkdir(parents=True)
    (wt / APP_BUGS_TEST).write_text("def test_words():\n    assert True\n")
    g(wt, "add", "."), g(wt, "commit", "-qm", "a test that passes on base")
    head = g(wt, "rev-parse", "HEAD")
    queue.add("app-bugs", str(wt), "nightly-green-1", str(state / "b1.1"), [])
    ladder = state / "ladder-app-bugs.json"
    ladder.write_text(json.dumps({"ok": False, "rungs": [{"name": "red-on-base", "ok": False, "reason": "NOT RED ON BASE",
                                                         "stdout_tail": f"{APP_BUGS_TEST} passes on base\n1 passed, 77 warnings in 1.01s"}]}))
    red = {"ok": False, "kind": "red-on-base", "approvals": ["approve_red"], "evidence": str(ladder), "why": APP_BUGS_WHAT.format(h=head[:9])}
    fake = Fake(chains={"nightly-green-1": [dict(red)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert cli.main(["alert", a["id"], "approve", "--state", str(journal.STATE)]) == 0
    s = next(x for x in queue.load() if x["id"] == "app-bugs")["steps"][0]
    assert s["head"] == "" and APP_BUGS_TEST in s["approved_tests"], "the ladder's file, at its full path"
    assert s["approved_test_blobs"][APP_BUGS_TEST]["head"] == g(wt, "rev-parse", f"{head}:{APP_BUGS_TEST}")
    assert APP_BUGS_TEST in queue.content_approvals(s, str(wt), "origin/integration")["approve_red"]
    s2 = {**s, "approve_red": False}  # the head's own flag spent (the 11:52 re-check): the content binding alone still holds
    assert queue.content_approvals(s2, str(wt), "origin/integration")["approve_red"] == (APP_BUGS_TEST,)


def test_named_files_drop_a_cut_off_copy_of_a_longer_name():
    said = "weakens existing tests (...chero-server/tests/unit/jobs/test_a.py"
    ladder = "fichero-server/tests/unit/jobs/test_a.py: 2 asserts fewer"
    assert queue.named_files(said, ladder, r"\.py") == ["fichero-server/tests/unit/jobs/test_a.py"]


PINS_TEST = "fichero-server/tests/unit/execution/test_activity_engine_pins.py"
PINS_LINE = (f"NOT RED ON BASE: {PINS_TEST} passes at a40008b70, so it proves nothing (base ran on imac, tree "
             "/Users/Shared/fichero-worker/check-base-tree-2_g_nx_g: s.html | ====================== KNOWN BROKEN, SPECIFIED, NOT FIXED "
             "====================== | 9 tests describe behaviour the code does not have yet. | Open: #4395, #4420, #5113, #5134, #5794 | "
             "Listed in tests/known_specification_failures.txt — this is debt, not a pass. | 5 passed, 77 warnings in 0.70s)\nneeds-approval")


def test_an_approve_reads_the_not_red_on_base_line_and_drops_stale_entries(state, tmp_path):
    """2026-11-25, app-bugs nightly-green-1 at 1b42f9abc (alerts 1888, 1891): the red-on-base rung's stderr_tail named the file; the
    step still held a cut-off "chero-server/..." name bound to no blob. The approve binds the line's file and drops both stale entries."""
    wt, g = _ext_repo(tmp_path, commits=0)
    (wt / PINS_TEST).parent.mkdir(parents=True)
    (wt / PINS_TEST).write_text("def test_pins():\n    assert True\n")
    g(wt, "add", "."), g(wt, "commit", "-qm", "a test that passes on base")
    head = g(wt, "rev-parse", "HEAD")
    queue.add("app-bugs", str(wt), "nightly-green-1", str(state / "b1.1"), [])
    stale = "chero-server/tests/unit/jobs/test_a_failed_jobs_reason_is_its_kinds_words_6597.py"
    lanes = queue.load()
    lanes[0]["steps"][0].update(approved_head="", approved_tests=[stale], approved_test_blobs={stale: {"base": "", "head": "", "kind": "approve_weakened"}})
    queue.save(lanes)
    ladder = state / "ladder-app-bugs.json"
    ladder.write_text(json.dumps({"ok": False, "rungs": [{"name": "red-on-base", "argv": [], "exit_code": 1, "ok": False, "timed_out": False,
                                                         "seconds": 0, "stdout_tail": "", "stderr_tail": PINS_LINE}]}))
    red = {"ok": False, "kind": "red-on-base", "approvals": ["approve_red"], "evidence": str(ladder), "why": APP_BUGS_WHAT.format(h=head[:9])}
    queue.run(Fake(chains={"nightly-green-1": [dict(red)]}).procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert cli.main(["alert", a["id"], "approve", "--state", str(journal.STATE)]) == 0
    s = next(x for x in queue.load() if x["id"] == "app-bugs")["steps"][0]
    assert PINS_TEST in s["approved_tests"] and stale not in s["approved_tests"]
    assert set(s["approved_test_blobs"]) == {PINS_TEST}, "the cut-off name bound to no blob is gone"
    assert PINS_TEST in queue.content_approvals({**s, "approve_red": False}, str(wt), "origin/integration")["approve_red"]


def test_a_fix_round_and_a_send_back_name_the_interpreter_that_has_pytest(state, monkeypatch):
    """local.run.worker-knows-its-test-python: 2026-11-25 13:55, builder-fixes reliab-1 said WAITING: no interpreter in its worktree had
    pytest (no .venv, no uv). [check].python has it; every fix round and send-back says so."""
    (state / "harness.toml").write_text('[check]\nengine_repo = "/e"\npython = "/Users/Shared/w/venv/bin/python"\n[land]\nbranch = "integration"\n')
    monkeypatch.setattr(queue, "TEST_PYTHON", [""])
    queue.load_cfg(state)
    assert "Check with `builder-try --tests <files>`, not local pytest" in queue.fix_text("1.1", "red", "t1 failed") and "`/Users/Shared/w/venv/bin/python -m pytest <node ids> --maxfail=1 -q`" in queue.fix_text("1.1", "red", "t1 failed")
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "pytest red", "findings": "t1 failed"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert any("/Users/Shared/w/venv/bin/python -m pytest" in t for t in fake.sent)
    monkeypatch.setattr(queue, "TEST_PYTHON", [""])
    assert "builder-try" not in queue.fix_text("1.1", "red", "x"), "no [check].python: nothing is said"


def _quiet_sent(state, session_live, monkeypatch=None):
    """A lane whose step is `sent`, whose watcher lives and which has no row yet; `session_live` is the window check. With
    `monkeypatch` the clock then stands past the start-up grace (queue.START_GRACE_S), so a missing window counts."""
    queue.add("m1", "/w/m1", "1.1", str(state / "b1.1"), [7])
    fake = Fake()
    fake.procs.session_live = session_live
    handles = {}
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)  # sent
    fake.seqs.clear()  # the worker has said nothing
    if monkeypatch is not None:
        later = queue._now() + queue.START_GRACE_S + 1
        monkeypatch.setattr(queue, "_now", lambda: later)
    return fake, handles


def test_a_young_sent_step_whose_run_is_still_opening_its_window_is_never_stopped(state, monkeypatch):
    """2026-11-27 spec-retag: the run opened its window ~2 min after the send; two misses had already stopped it, six times."""
    fake, handles = _quiet_sent(state, lambda lane: False)
    for _ in range(4):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "sent" and not fake.stops and not [r for r in journal.read() if r.get("state") == "sent-no-session"]
    later = queue._now() + queue.START_GRACE_S + 1
    monkeypatch.setattr(queue, "_now", lambda: later)
    for _ in range(2):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "queued" and "m1" in fake.stops, "past the grace a window that never came is no session"


def test_a_sent_step_whose_window_runs_a_shell_is_queued_again_after_two_ticks_with_one_row(state, monkeypatch):
    fake, handles = _quiet_sent(state, lambda lane: False, monkeypatch)
    tick = lambda: queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)  # noqa: E731
    tick()
    assert steps()["1.1"]["state"] == "sent", "one failed check is not enough"
    tick()
    assert [r["state"] for r in journal.read() if r.get("state") == "sent-no-session"] == ["sent-no-session"]
    assert steps()["1.1"]["state"] == "queued" and steps()["1.1"]["restarts"] == 1 and "m1" in fake.stops


def test_a_sent_step_with_a_live_session_is_never_queued_again_and_a_check_that_passes_resets_the_count(state):
    live = [False]
    fake, handles = _quiet_sent(state, lambda lane: live[0])
    tick = lambda: queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)  # noqa: E731
    tick()
    live[0] = True
    tick()
    live[0] = False
    tick()
    assert steps()["1.1"]["state"] == "sent" and not [r for r in journal.read() if r.get("state") == "sent-no-session"]


def test_a_failed_check_of_one_step_is_not_carried_to_the_next_time_a_step_is_sent(state, monkeypatch):
    fake, handles = _quiet_sent(state, lambda lane: False, monkeypatch)
    tick = lambda: queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)  # noqa: E731
    tick()
    (lane,) = queue.load()
    assert lane["sent_misses"] == 1
    lane["steps"][lane["cursor"]]["state"] = "queued"  # the step left `sent` some other way
    queue.store(lane)
    tick()
    assert steps()["1.1"]["state"] == "sent" and "sent_misses" not in queue.load()[0]


def test_a_quiet_sent_step_past_the_hours_limit_alerts_once_with_retry_and_park(state, monkeypatch):
    fake, handles = _quiet_sent(state, lambda lane: True)
    now = time.time() + 3 * 3600 + 60
    monkeypatch.setattr(queue, "_now", lambda: now)
    for _ in range(3):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    assert a["actions"] == ["retry", "park"] and "m1" in a["lane"] and steps()["1.1"]["state"] == "sent"


def test_a_sent_step_whose_run_is_silent_past_the_minutes_has_its_run_killed_and_restarts_with_one_row(state, monkeypatch):
    """local.run.silent-run-restarts (2026-12-06 uds-path-fits): sent for 2 h, the run log one shell-init line, the run alive."""
    fake, handles = _quiet_sent(state, lambda lane: True)
    killed = []
    fake.procs.silent_run = lambda lane, silent_s: f"silent for {silent_s:.0f} s"
    fake.procs.kill_run = lambda lane: killed.append(lane["id"])
    lines = []
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lines.append)
    assert steps()["1.1"]["state"] == "sent" and not killed, "a young step is never judged silent"
    later = queue._now() + queue.SILENT_MIN[0] * 60 + 1
    monkeypatch.setattr(queue, "_now", lambda: later)
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lines.append)
    (r,) = [r for r in journal.read() if r.get("state") == "silent-run"]
    assert "silent for 1800 s" in r["detail"] and killed == ["m1"] and "m1" in fake.stops
    assert steps()["1.1"]["state"] == "queued" and steps()["1.1"]["restarts"] == 1 and "'gone'" in steps()["1.1"]["why"]
    assert any("silent" in ln for ln in lines)


def test_a_sent_step_whose_run_is_not_silent_or_with_the_key_at_zero_is_left_alone(state, monkeypatch):
    fake, handles = _quiet_sent(state, lambda lane: True)
    fake.procs.silent_run = lambda lane, silent_s: ""
    fake.procs.kill_run = lambda lane: pytest.fail("killed a run that was not silent")
    later = queue._now() + 3600
    monkeypatch.setattr(queue, "_now", lambda: later)
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    fake.procs.silent_run = lambda lane, silent_s: "silent"
    monkeypatch.setattr(queue, "SILENT_MIN", [0.0])
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "sent"


def test_silent_run_needs_a_live_run_a_quiet_log_and_a_quiet_pane(tmp_path, monkeypatch):
    class J:
        user, sudo, workroot = "w", "sudo", str(tmp_path)
    lane_ = {"id": "m1", "feed": "/f"}
    log = tmp_path / "run-m1.log"
    log.write_text("shell-init: error retrieving current directory\n")
    os.utime(log, (1000, 1000))
    monkeypatch.setattr(queue, "_now", lambda: 1000 + 1801)
    alive, acts = [True], [""]
    monkeypatch.setattr(queue, "run_alive", lambda j, feed: alive[0])
    # real tmux reads a bare "=name" as a SESSION and prints "" (rc 0); only "<session>:=<name>" names the window
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: acts[0] if a[a.index("-t") + 1] == "harness:=m1" else "")
    assert "no output for ever" in queue.silent_run(J, lane_, 1800), "no window, a quiet log, a live run"
    acts[0] = str(1000 + 1000)
    assert queue.silent_run(J, lane_, 1800) == "", "a pane with output in the last 30 min is a worker at work"
    acts[0] = ""
    os.utime(log, (2000, 2000))
    assert queue.silent_run(J, lane_, 1800) == "", "a log written in the last 30 min"
    os.utime(log, (1000, 1000))
    alive[0] = False
    assert queue.silent_run(J, lane_, 1800) == "", "no live run: the existing gone path owns it"
    assert queue.silent_run(None, lane_, 1800) == ""


def test_a_loop_cfg_reads_silent_minutes_each_tick(monkeypatch):
    monkeypatch.setattr(queue, "SILENT_MIN", [30.0])
    queue.apply_loop_cfg({"silent_minutes": 12})
    assert queue.SILENT_MIN[0] == 12.0 and "silent_minutes" in queue.PER_TICK_KEYS
    queue.apply_loop_cfg({})
    assert queue.SILENT_MIN[0] == 12.0


def test_a_window_list_that_could_not_be_read_is_unknown_and_never_ends_a_live_session(state, monkeypatch):
    class J:
        user, sudo = "w", "sudo"
    lane = {"id": "m1"}
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: "")  # sudo refused, timeout, or non-zero exit
    assert queue.session_live(J, lane) is None and queue.session_live(None, lane) is None
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: "@1\tm1\tzsh\n@2\tother\tnode\n")
    assert queue.session_live(J, lane) is False
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: "@1\tm1\tnode\n")
    assert queue.session_live(J, lane) is True
    fake, handles = _quiet_sent(state, lambda lane: None)
    for _ in range(4):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "sent" and not fake.stops and not [r for r in journal.read() if r.get("state") == "sent-no-session"]


def test_a_landed_lanes_branch_fully_on_the_land_branch_is_deleted_on_origin_and_one_with_its_own_commit_stays(state, tmp_path):
    """local.landed.prune-branch (2026-11-26: 54 merged branches on origin): the lane's branch on origin goes once `git cherry` shows
    no '+' against the land branch (a rebased copy counts); one with a commit of its own stays, with a row."""
    fake, wt, land, repo, g = _cleanup_world(state, tmp_path)
    g(wt, "push", "-q", "origin", "w1")
    g(repo, "branch", "-q", "w2", "origin/integration")
    (repo / "x").write_text("x")
    g(repo, "checkout", "-q", "w2"), g(repo, "add", "."), g(repo, "commit", "-qm", "own"), g(repo, "push", "-q", "origin", "w2"), g(repo, "checkout", "-q", "--detach")
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    heads = g(tmp_path / "origin.git", "branch", "--format=%(refname:short)").split()
    assert "w1" not in heads and "w2" in heads and not wt.exists()
    assert any(r["state"] == "removed" and r["path"] == "origin/w1" for r in _cleanup_rows())
    queue.prune_remote({"id": "w2"}, str(repo / ".git"), "origin/integration", "w2")
    assert "w2" in g(tmp_path / "origin.git", "branch", "--format=%(refname:short)").split()
    assert _cleanup_rows()[-1]["state"] == "kept" and "not on origin/integration" in _cleanup_rows()[-1]["detail"]
    queue.prune_remote({"id": "w3"}, str(repo / ".git"), "origin/integration", "nope")  # not on origin: nothing, no row
    assert _cleanup_rows()[-1]["path"] == "origin/w2"


def _review_world(tmp_path, replies):
    """A repo with one commit over landbr, a fake reviewer that answers `replies` in turn and keeps each prompt, and the state dir."""
    import os
    import subprocess
    import sys
    from pathlib import Path as P
    script = P(__file__).resolve().parents[1] / "fichero_builder" / "scripts" / "harness_review.py"
    r = tmp_path / "r"
    r.mkdir()

    def g(*a):
        return subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout
    (r / "a.py").write_text("x = 1\n")
    g("init", "-q", "-b", "main"), g("add", "."), g("commit", "-q", "-m", "base"), g("branch", "landbr")
    (r / "a.py").write_text("x = 2\n")
    g("commit", "-qam", "change")
    (tmp_path / "replies").write_text("\n".join(replies) + "\n")
    b = tmp_path / "bin"
    b.mkdir()
    (b / "claude").write_text(f"#!/bin/sh\nn=$(($(cat {tmp_path}/calls 2>/dev/null || echo 0) + 1)); echo $n > {tmp_path}/calls\n"
                              f"cat > {tmp_path}/prompt$n\nsed -n ${{n}}p {tmp_path}/replies\n")
    (b / "claude").chmod(0o755)
    (tmp_path / "p").mkdir()
    (tmp_path / "p" / "harness.toml").write_text('[land]\nbranch = "landbr"\n[models]\nproviders = ["claude-code"]\n'
                                                 'reviewer = { provider = "claude-code", model = "opus", context = 200000 }\n')
    (tmp_path / "own").mkdir(mode=0o700)
    state = tmp_path / "st"
    state.mkdir()
    env = {**os.environ, "PATH": f"{b}:{os.environ['PATH']}", "FICHERO_BUILDER_STATE": str(state)}

    def review():
        return subprocess.run([sys.executable, str(script), str(r), "HEAD", "--pinned", str(tmp_path / "p"), "--verdicts", str(tmp_path / "own" / "v.json")],
                              env=env, capture_output=True, text=True)
    return g, review, state


def test_a_fix_round_review_gets_the_earlier_findings_and_only_the_fix_diff(tmp_path):
    """local.review.fix-round-reads-the-fix: the second review gets the first one's finding and the diff since the reviewed head
    only, and must answer each earlier finding FIXED or NOT FIXED; READY needs every one fixed."""
    g, review, _state = _review_world(tmp_path, ["NOT READY: x must be 3", "READY"])
    assert review().returncode == 1
    (tmp_path / "r" / "b.py").write_text("y = 3\n")
    g("add", "."), g("commit", "-q", "-m", "fix: x is 3")
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    p = (tmp_path / "prompt2").read_text()
    assert "x must be 3" in p and "`FIXED: <finding>` or `NOT FIXED: <finding>`" in p and "READY needs every earlier finding FIXED" in p
    diff = p.split("DIFF:", 1)[1]
    assert "+y = 3" in diff and "+x = 2" not in diff, "only the fix diff"


def test_a_rebased_head_is_reviewed_whole_with_a_row(tmp_path):
    g, review, state = _review_world(tmp_path, ["NOT READY: x must be 3", "READY"])
    assert review().returncode == 1
    (tmp_path / "r" / "a.py").write_text("x = 3\n")
    g("commit", "-q", "-a", "--amend", "-m", "change, amended")
    assert review().returncode == 0
    p = (tmp_path / "prompt2").read_text()
    assert "DELTA REVIEW" not in p and "+x = 3" in p.split("DIFF:", 1)[1]
    rows = [json.loads(x) for x in (state / "journal.jsonl").read_text().splitlines()]
    assert [x["state"] for x in rows if x.get("event") == "review"] == ["whole-again"]


def _rebase_over_a_moved_base(tmp_path, g):
    """Land one more commit on landbr and rebase the step's commit onto it: the same patch, a new sha, a moved base."""
    g("checkout", "-q", "-b", "other", "landbr")
    (tmp_path / "r" / "landed.txt").write_text("l\n")
    g("add", "."), g("commit", "-q", "-m", "chore: landed since")
    g("branch", "-f", "landbr", "HEAD")
    g("checkout", "-q", "main")
    g("rebase", "-q", "landbr")


def test_a_rebased_head_with_the_same_patches_gets_the_range_diff_not_the_whole_diff_and_no_whole_again_row(tmp_path):
    """local.review.round-two-checks-the-list: a rebase keeps the patch-ids, so it is not a new diff."""
    g, review, state = _review_world(tmp_path, ["NOT READY: 1. a.py:1 x must be 3: set it to 3", "READY"])
    assert review().returncode == 1
    _rebase_over_a_moved_base(tmp_path, g)
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    p = (tmp_path / "prompt2").read_text()
    assert "x must be 3" in p and "RANGE-DIFF" in p and "+x = 2" not in p.split("DIFF:", 1)[1]
    journal = state / "journal.jsonl"  # no row written means no file
    rows = [json.loads(x) for x in journal.read_text().splitlines()] if journal.exists() else []
    assert [x["state"] for x in rows if x.get("event") == "review"] == []


def test_a_reblocked_range_diff_round_saves_its_findings_once(tmp_path):
    g, review, _state = _review_world(tmp_path, ["NOT READY: x must be 3", "NOT READY: x must be 3", "READY"])
    assert review().returncode == 1
    _rebase_over_a_moved_base(tmp_path, g)
    assert review().returncode == 1
    saved = json.loads((tmp_path / "own" / "v.json.groups").read_text())
    assert len(list(saved.values())[-1]["groups"]) == 1  # the newest base: one blocked group, not two


def test_a_recorded_head_git_no_longer_has_is_reviewed_whole_with_a_row_not_a_crash(tmp_path):
    g, review, state = _review_world(tmp_path, ["NOT READY: x must be 3", "READY"])
    assert review().returncode == 1
    side = tmp_path / "own" / "v.json.groups"
    rec = json.loads(side.read_text())
    for v in rec.values():
        v["head"] = "0" * 40
    side.write_text(json.dumps(rec))
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    rows = [json.loads(x) for x in (state / "journal.jsonl").read_text().splitlines()]
    assert [x["state"] for x in rows if x.get("event") == "review"] == ["whole-again"]


def test_a_round_two_note_on_an_unchanged_line_is_recorded_and_the_verdict_stays_ready(tmp_path):
    g, review, state = _review_world(tmp_path, ["NOT READY: x must be 3", "x"])
    claude = tmp_path / "bin" / "claude"  # the fake answers a call from a multi-line file `reply<n>` when there is one
    claude.write_text(claude.read_text().replace("sed -n", f"[ -f {tmp_path}/reply$n ] && cat {tmp_path}/reply$n || sed -n"))
    (tmp_path / "reply2").write_text("FIXED: x must be 3\nNOTE: a.py:1 a new thing in an unchanged line\nREADY\n")
    assert review().returncode == 1
    (tmp_path / "r" / "b.py").write_text("y = 3\n")
    g("add", "."), g("commit", "-q", "-m", "fix: x is 3")
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    p = (tmp_path / "prompt2").read_text()
    assert "NOTE: <file:line>" in p
    rows = [json.loads(x) for x in (state / "journal.jsonl").read_text().splitlines()]
    notes = [x for x in rows if x.get("event") == "review" and x.get("state") == "note"]
    assert len(notes) == 1 and "a new thing in an unchanged line" in notes[0]["detail"]


def test_round_one_asks_for_every_blocker_numbered_with_file_line_and_fix(tmp_path):
    _g, review, _state = _review_world(tmp_path, ["READY"])
    assert review().returncode == 0
    p = (tmp_path / "prompt1").read_text()
    assert "EVERY blocking finding" in p and "numbered" in p and "file:line" in p and "`NOTE:`" in p


def test_a_review_after_a_rebase_judges_only_the_steps_commits_not_what_landed_on_origin_since(tmp_path):
    """#7322: a commit with a wrong trailer landed on origin/<land branch> after the step started; the engine repo's local branch lags it.
    The step, rebased onto origin's tip, is reviewed without that commit; its own bad trailer is still in what the reviewer reads."""
    g, review, _state = _review_world(tmp_path, ["READY"])
    g("checkout", "-q", "-b", "other", "landbr")
    (tmp_path / "r" / "landed.txt").write_text("l\n")
    g("add", "."), g("commit", "-q", "-m", "chore: landed since\n\nWritten-By: WRONG-LANDED-TRAILER")
    g("update-ref", "refs/remotes/origin/landbr", "HEAD")
    g("checkout", "-q", "main")
    g("rebase", "-q", "--onto", "origin/landbr", "landbr")
    (tmp_path / "r" / "own.txt").write_text("o\n")
    g("add", "."), g("commit", "-q", "-m", "fix: own\n\nWritten-By: WRONG-OWN-TRAILER")
    r = review()
    assert r.returncode == 0, r.stdout + r.stderr
    p = (tmp_path / "prompt1").read_text()
    log = p.split("LOG:", 1)[1].split("DIFF:", 1)[0]
    assert "WRONG-LANDED-TRAILER" not in p and "landed since" not in log
    assert "WRONG-OWN-TRAILER" in log and "change" in log


def test_a_red_with_a_class_fix_is_checked_again_with_no_message_to_the_worker_and_the_same_red_at_that_head_goes_to_the_worker(state):
    """local.autofix.loop-applies-the-printed-fix: the loop's fix is a commit, the step goes back to the check, nothing is sent; a class
    is tried once for a head (the head it made counts), an external lane is never committed to."""
    lane(state)
    red = {"ok": False, "kind": "red", "why": "ladder red", "findings": "FAIL: scripts/x.py"}
    fake = Fake(chains={"1.1": [dict(red), dict(red)]})
    heads, calls = ["h0", "h1", "h1"], []

    def autofix(lane_, step, findings, skip):
        calls.append(skip)
        return {"rows": [{"class": "known-gaps-now-clean"}] if "known-gaps-now-clean" not in skip else [], "ask": False}
    fake.procs.autofix, fake.procs.head_of = autofix, lambda lane_: heads.pop(0) if len(heads) > 1 else heads[0]
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert calls[:2] == [(), ("known-gaps-now-clean",)], "the second red at the fixed head skips the class"
    assert "1.1" not in [s for s in fake.sent if s.startswith("fix")] and steps()["1.1"]["rounds"] == 1, "the second red went to the worker"
    assert any("autofix known-gaps-now-clean" in r.get("detail", "") for r in journal.read() if r["event"] == "queue")


def test_a_red_whose_fix_needs_a_question_is_a_block_alert_and_no_fix_brief_goes_to_the_worker(state):
    """local.autofix.classes: a class that asks (`ask: True`) skips the fix brief; the step blocks with an alert."""
    lane(state)
    red = {"ok": False, "kind": "red", "why": "ladder red", "findings": "FAIL: scripts/x.py"}
    fake = Fake(chains={"1.1": [dict(red)]})
    fake.procs.autofix, fake.procs.head_of = (lambda *a: {"rows": [], "ask": True}), (lambda lane_: "h0")
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked" and steps()["1.1"]["rounds"] == 0
    assert not [m for m in fake.sent if m.startswith("fix")]
    assert [r for r in journal.read() if r["event"] == "alert"], "the manager is asked"


def test_an_external_lane_is_never_autofixed(state):
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    asked = []
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "pytest red", "findings": "FAIL: scripts/x.py", "evidence": "/l.json"}]})
    fake.procs.autofix = lambda *a: asked.append(a) or {"rows": [{"class": "x"}], "ask": False}
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert asked == [] and steps()["1.1"]["state"] == "blocked"


def test_a_retry_takes_the_worktrees_head_now_never_the_stale_stored_sha(state, monkeypatch):
    """2026-11-26: `retry` on a rebase-conflict alert said "retried at a84451832 from the failed rung" (the stale stored sha) and
    replayed the same conflict within a second. The tree moved since: its head is judged, as a new head, the whole chain."""
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": "ladder red", "findings": "t", "head": "a84451832"}] * (queue.ROUNDS + 1)})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked"
    monkeypatch.setattr(queue, "tree_head", lambda ln: "c0ffee1234" + "0" * 30)
    assert queue.answer(_alerts()[-1]["id"], "retry")[0] == 0
    s = steps()["1.1"]
    assert s["state"] == "done" and s["head"].startswith("c0ffee1234") and "retry_rungs" not in s
    assert "the tree's head c0ffee123 (the stored a84451832 is stale)" in [r["detail"] for r in journal.read() if r.get("state") == "retry"][-1]
    monkeypatch.setattr(queue, "tree_head", lambda ln: "a84451832" + "0" * 31)
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", head="a84451832")
    queue.save(lanes)
    journal.append("alert", id="m1-1.1-x", lane="m1", step="1.1", what="x", actions=["retry"])
    assert queue.answer("m1-1.1-x", "retry")[0] == 0 and steps()["1.1"].get("retry_rungs") is True, "an unmoved tree: from the failed rung, as before"


def test_a_session_whose_start_was_refused_blocks_at_once_with_its_output_and_every_lost_session_row_carries_the_last_lines(state, tmp_path, monkeypatch):
    """2026-11-27 09:20-09:49: code-audit, perf-optimize and spec-windows (role maintainer-fable) went sent, 'no session', 'gone',
    three times each, then blocked, with nothing said. Their run logs held the cause: `builder run refuses: harness.toml
    [spend].prices has no price for 'claude-fable-5-2[1m]'`. The refusal now blocks at once, naming it; rows carry the tail."""
    out = "--- run log ---\nm1: step 3 sent\nbuilder run refuses: harness.toml [spend].prices has no price for 'claude-fable-5-2[1m]': unknown price, no start"
    fake, handles = _quiet_sent(state, lambda lane: False, monkeypatch)
    fake.procs.last_output = lambda lane: out
    tick = lambda: queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)  # noqa: E731
    tick()
    tick()
    s = steps()["1.1"]
    assert s["state"] == "blocked" and s["restarts"] == 0 and "claude-fable-5-2[1m]" in s["why"] and "start was refused" in s["why"]
    row = next(r for r in journal.read() if r.get("state") == "sent-no-session")
    assert row["tail"] == out
    import types
    j = types.SimpleNamespace(workroot=str(tmp_path))
    (tmp_path / "run-m1.log").write_text("shell-init: error retrieving current directory\n" + "\n".join(f"line {i}" for i in range(30)) + "\n")
    monkeypatch.setattr(queue, "worker_windows", lambda j, name: ["@1"])
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: "pane text\n")
    tail = queue.session_output(j, {"id": "m1", "seq": 4})
    assert tail.splitlines()[-1] == "line 29" and len(tail.splitlines()) == 20 and "shell-init" not in tail
    saved = (journal.STATE / "session-m1-4.log").read_text()
    assert "--- pane @1 ---\npane text" in saved and "line 0" in saved


def test_a_context_suffixed_model_takes_its_base_models_price():
    import types

    from fichero_builder import watcher
    s = types.SimpleNamespace(prices={"claude-fable-5-2": [15, 75], "claude-fable-5-1": [10, 50]})
    assert watcher.price_for("claude-fable-5-2[1m]", s) == [15, 75] and watcher.price_for("claude-fable-5-3[1m]", s) is None


def test_a_missing_price_is_one_alert_per_key_at_the_start_and_when_lanes_meet_it(state, tmp_path, monkeypatch):
    from fichero_builder import watcher
    (tmp_path / "harness.toml").write_text('[spend]\nday_usd = 10\nprices = { sonnet = [3, 15] }\n[models]\nproviders = ["claude-code"]\n'
                                           'builder = { provider = "claude-code", model = "sonnet" }\n'
                                           'maintainer-fable = { provider = "claude-code", model = "claude-fable-5-2[1m]" }\n')
    probs = watcher.price_problems(tmp_path)
    assert [m for m, _ in probs] == ["claude-fable-5-2[1m]"] and "add `claude-fable-5-2 = [<in>, <out>]`" in probs[0][1]
    monkeypatch.setattr(queue, "PRICE_ALERTED", set())
    out = "builder run refuses: harness.toml [spend].prices has no price for 'claude-fable-5-2[1m]': unknown price, no start"
    for name in ("m1", "m2"):
        queue.add(name, f"/w/{name}", "1.1", str(state / "b1.1"), [7])
    fake = Fake()
    fake.procs.session_live = lambda lane: False
    fake.procs.last_output = lambda lane: out
    handles = {}
    queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)  # both sent
    fake.seqs.clear()  # neither session says a word: their starts were refused
    for _ in range(2):
        queue.tick(fake.procs, handles, workers_n=2, push=False, out=lambda s: None)
    assert {x["id"]: x["steps"][0]["state"] for x in queue.load()} == {"m1": "blocked", "m2": "blocked"}
    alerts = [r for r in journal.read() if r.get("event") == "alert"]
    assert len(alerts) == 1 and "claude-fable-5-2 = [<in>, <out>]" in __import__("json").dumps(alerts[0])
    queue.price_alert("claude-fable-5-2")
    assert len([r for r in journal.read() if r.get("event") == "alert"]) == 1, "the same key: no second alert"


def test_the_session_output_reads_only_this_starts_lines_so_an_old_park_or_refusal_never_counts(state, tmp_path, monkeypatch):
    """2026-11-27: run-app-bugs.log held every run of the day, undated; its 11:37 "reached the cap 300.00" park sat in the 17:26 session
    log and read as a 300 cap that no longer existed. spawn dates each start; session_output reads from the last mark."""
    import types
    j = types.SimpleNamespace(workroot=str(tmp_path))
    old = ("app-bugs: park: today's spend 300.47 USD reached the cap 300.00\n"
           "builder run refuses: harness.toml [spend].prices has no price for 'claude-fable-5-2[1m]': unknown price, no start\n")
    (tmp_path / "run-m1.log").write_text(f"{queue.START_MARK}2026-11-27 11:30:00 m1 message 3 ---\n{old}"
                                         f"{queue.START_MARK}2026-11-27 17:26:00 m1 message 4 ---\nm1: step 4 sent\n")
    monkeypatch.setattr(queue, "worker_windows", lambda j, name: [])
    tail = queue.session_output(j, {"id": "m1", "seq": 4})
    assert "17:26:00" in tail and "300.47" not in tail and queue._refusal(tail) == ""
    (tmp_path / "run-m1.log").write_text(old)  # a log from before the marks: read whole, as before
    assert "300.47" in queue.session_output(j, {"id": "m1", "seq": 5})


def test_the_lane_that_waited_longest_for_a_chain_worker_takes_the_next_free_one(state, monkeypatch):
    """2026-11-27: canvas-organize, code-audit, console and perf-optimize waited 1-2 h for a chain worker while lanes ready later took
    each freed one; and after the re-execs no row said they waited (the old head's row was kept in the queue file)."""
    import threading
    for name, sha in (("early", "a" * 40), ("late", "b" * 40)):
        queue.add(name, f"/w/{name}", "1.1", str(state / "b1.1"), [7], kind="external")
    assert cli.main(["done", "early", "a" * 40, "--state", str(journal.STATE)]) == 0
    fake = Fake()
    release = threading.Event()
    fake.procs.chain = lambda lane_, step, stage: release.wait(5) and {"ok": True, "head": step["head"], "why": "", "findings": ""}
    pool = queue.ThreadPoolExecutor(max_workers=1)
    blocker = pool.submit(release.wait, 5)
    chains = {"pool": pool, "other": blocker}
    try:
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)  # early waits
        assert [r["lane"] for r in journal.read() if r.get("state") == "waiting-for-worker"] == ["early"]
        assert cli.main(["done", "late", "b" * 40, "--state", str(journal.STATE)]) == 0
        monkeypatch.setattr(queue, "_green_first", lambda ln: (0 if ln["id"] == "late" else 1, ln["id"]))  # late sorts first in the tick
        del chains["other"]  # the worker is free now
        release.set()
        blocker.result()
        release.clear()
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert "early" in chains and "late" not in chains, "the lane that waited longest went first, whatever the tick's order"
        late = next(r for r in journal.read() if r.get("state") == "waiting-for-worker" and r["lane"] == "late")
        assert "1 waited longer: early" in late["detail"] or "running: early" in late["detail"]
        queue.WAIT_TOLD.clear()  # a restarted loop: the wait is said again
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert len([r for r in journal.read() if r.get("state") == "waiting-for-worker" and r["lane"] == "late"]) == 2
    finally:
        release.set()
        pool.shutdown(wait=True, cancel_futures=True)


def test_a_ready_chain_takes_no_worker_while_another_chain_waits_for_a_ladder_slot(state, monkeypatch):
    """Owner 2026-11-27 (lanes stay 9): 9 chain workers sat on 4 ladder slots, up to 5 of them pinned in the slot wait. A ready check
    now waits in the queue (waiting_since order) while any chain already waits for a slot, and starts once none does."""
    from fichero_builder import work
    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    assert cli.main(["done", "ext", "a" * 40, "--state", str(journal.STATE)]) == 0
    fake = Fake()
    fake.procs.chain = lambda lane_, step, stage: {"ok": True, "head": step["head"], "why": "", "findings": ""}
    pool = queue.ThreadPoolExecutor(max_workers=9)
    chains = {"pool": pool}
    monkeypatch.setattr(work, "SLOT_WAITING", {"seg-tools": {"since": 0.0, "busy": True}})
    try:
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert "ext" not in chains, "eight workers free, but a chain already waits for a slot: held"
        (row,) = [r for r in journal.read() if r.get("state") == "waiting-for-worker"]
        assert "seg-tools already waits for a ladder slot" in row["detail"]
        work.SLOT_WAITING.clear()
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert "ext" in chains, "no chain waits for a slot: it takes a worker"
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def test_ladder_slot_lists_a_chain_while_it_waits_and_drops_it_once_it_holds_a_slot(tmp_path, monkeypatch):
    import threading

    from fichero_builder import work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "SLOTS", [0])
    monkeypatch.setattr(work, "SLOT_WAITING", {})
    seen = []
    with work.ladder_slot("a", ["x.py"], 1, by_file=False):
        assert work.SLOT_WAITING == {}, "holding a slot is not waiting"

        def second():
            with work.ladder_slot("b", ["y.py"], 1, sleep=lambda s: seen.append(list(work.SLOT_WAITING)) or __import__("time").sleep(0.05), by_file=False):
                pass
        t = threading.Thread(target=second)
        t.start()
        while not seen:
            __import__("time").sleep(0.01)
        assert seen[0] == ["b"], "b waits for the one slot: listed"
    t.join(5)
    assert work.SLOT_WAITING == {}


def test_a_session_parked_at_a_day_cap_that_no_longer_holds_never_blocks_its_step(state):
    """2026-11-28 08:29: canvas-organize's session parked at the 300 cap at 07:53; after the cap went to 800 its step blocked as
    parked when its train sent it back. A cleared cap park is a `park-cleared` row, and the step goes on to a fresh session."""
    lane(state)
    fake = Fake()
    fake.end = "parked"
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    fake.alive_now = False
    fake.procs.park_cleared = lambda ln: True
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    assert [r["state"] for r in journal.read() if r.get("state") in ("park-cleared", "blocked")] == ["park-cleared"]
    assert not [r for r in _alerts() if r["step"] == "cap-park"]


def test_a_session_that_ends_gone_starts_again_after_a_backoff_that_doubles_with_each_restart(state, monkeypatch):
    """#6589 gains-auto: a worker start that fails (tmux, session gone) is retried with backoff, 60 s then 120 s, one `recover` row
    (rule start-backoff) each; past RESTARTS the step blocks as before."""
    lane(state)
    clock = [1_000_000.0]
    monkeypatch.setattr(queue, "_now", lambda: clock[0])
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    for wait in (60, 120):
        starts = len(fake.starts)
        fake.alive_now = False
        queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
        assert steps()["1.1"]["state"] == "queued"
        clock[0] += wait - 1
        queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
        assert len(fake.starts) == starts, f"no start before {wait} s"
        clock[0] += 1
        queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
        assert len(fake.starts) == starts + 1, f"started again at {wait} s"
    rows = [r for r in journal.read() if r.get("event") == "recover" and r.get("rule") == "start-backoff"]
    assert [r["wait_s"] for r in rows] == [60, 120]


def test_a_retry_with_text_puts_the_text_in_the_next_brief_and_a_retry_without_text_leaves_the_brief_alone(state):
    """2026-11-27 23:03: `builder alert <id> retry --text "..."` dropped the text; activity's next message repeated its brief unchanged."""
    _waiting(state)
    (a,) = _alerts()
    assert queue.answer(a["id"], "retry", text="use the 800 cap; skip the Fable probe")[0] == 0
    brief = open(queue.brief_of(steps()["1.1"])).read()
    assert brief.startswith("brief 1.1") and "Retried by the manager:" in brief and "Note: use the 800 cap; skip the Fable probe" in brief
    assert [r.get("text") for r in journal.read() if r.get("event") == "alert-answer" and r["id"] == a["id"]] == ["use the 800 cap; skip the Fable probe"]
    b = queue.alert("m1", "1.1", "another red", "ev", ["retry"])
    before = steps()["1.1"].get("resume_brief")
    assert queue.answer(b, "retry")[0] == 0 and steps()["1.1"].get("resume_brief") == before, "no text: the brief is not touched"


def test_a_sent_step_whose_start_is_still_building_its_index_is_never_stopped_until_the_slow_cap(state, monkeypatch):
    """2026-11-28 spec-view-choosers: the start runs the code index before `builder run`, which took over 8 min at load 120. The
    300 s grace stopped it as "no session" three times, and each restart added another indexer. While the start's own process
    lives, no window yet is a slow start, up to START_SLOW_S; then a missing window is no session again."""
    fake, handles = _quiet_sent(state, lambda lane: False, monkeypatch)
    alive = [None]
    handles["m1"] = type("P", (), {"poll": lambda self: alive[0]})()
    for _ in range(4):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "sent" and not fake.stops, "past the 300 s grace, but its start still runs"
    later = queue._now() + queue.START_SLOW_S
    monkeypatch.setattr(queue, "_now", lambda: later)
    for _ in range(2):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "queued" and "m1" in fake.stops, "past the slow cap a window that never came is no session"


def test_a_given_up_start_has_its_own_process_group_ended(state, monkeypatch):
    """2026-11-28: seven given-up starts' index builds ran on at load 120; a start the loop gives up now has its group ended."""
    fake, handles = _quiet_sent(state, lambda lane: False, monkeypatch)
    ended = []
    fake.procs.end_start = ended.append
    h = type("P", (), {"poll": lambda self: 0})()  # its start process ended: no slow start, so the misses count
    handles["m1"] = h
    for _ in range(2):
        queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "queued" and ended == [h] and "m1" not in handles


def test_ending_a_start_kills_every_process_in_its_group():
    import subprocess
    import time

    from fichero_builder import check_tool
    p = subprocess.Popen(["sh", "-c", "sleep 60 & sleep 60; wait"], start_new_session=True)
    time.sleep(0.3)
    check_tool._kill_group(p, None)
    p.wait(timeout=10)
    time.sleep(0.2)
    assert subprocess.run(["pgrep", "-g", str(p.pid)], capture_output=True).returncode == 1, "nothing of the group is left"


def test_a_refused_killpg_on_our_own_child_kills_it_instead_of_ending_the_train(monkeypatch):
    """macOS refuses killpg on a group left with only zombies: a manager-run command at its deadline is killed directly, never an error."""
    import subprocess

    from fichero_builder import check_tool
    p = subprocess.Popen(["sleep", "60"], start_new_session=True)

    def refuse(pid, sig):
        raise PermissionError(1, "Operation not permitted")
    monkeypatch.setattr(check_tool.os, "killpg", refuse)
    check_tool._kill_group(p, None)
    assert p.wait(timeout=10) is not None


def test_a_step_red_over_two_sessions_is_sent_max_rounds_times_then_parked_with_every_finding_in_one_alert(state, monkeypatch):
    """local.speed.rounds-are-capped-per-step: the round count is the step's, kept across a manager's retry; the fourth send never happens."""
    lane(state)
    monkeypatch.setattr(queue, "ROUNDS", 2)  # per send, as the default
    assert queue.MAX_ROUNDS[0] == 3, "[loop].max_rounds defaults to 3"
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": f"red {n}", "findings": f"finding-{n} failed", "evidence": "/x/ladder.log"} for n in range(1, 8)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert len(fake.sent) == 2 and steps()["1.1"]["state"] == "blocked", "two rounds in the first session, the per-send limit"
    (a,) = _open_alerts()
    assert cli.main(["alert", a["id"], "retry", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    fixes = [t for t in fake.sent if "finding-" in t]
    assert len(fixes) + len([s for s in fake.starts if s[1] == "1.1"]) >= 3
    s = steps()["1.1"]
    assert s["state"] == "parked" and s["fix_rounds"] == 3, "the third round counted on the step, then no fourth: parked"
    (b,) = _open_alerts()
    assert [r["step"] for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "fix-rounds-spent-parks"] == ["1.1"], "#6893: one auto row names the rule"
    assert b["evidence"].endswith("question-m1-1.1.txt"), "the question file, not the last ladder log, is the alert's evidence"
    text = open(b["evidence"]).read()
    assert "/x/ladder.log" in text
    assert "fix rounds spent (3" in b["what"] and [f"finding-{n}" in text for n in (1, 2, 4, 5)] == [True] * 4, "one alert that carries the findings of the three rounds and the last red"
    assert cli.main(["alert", b["id"], "retry", "--state", str(state / "s")]) == 0
    assert "fix_rounds" not in steps()["1.1"] and steps()["1.1"]["state"] != "parked", "the manager's answer is what sends the parked step again"
    assert len([r for r in journal.read() if r.get("state") == "sent" and "fix brief" in r.get("detail", "")]) + len(
        [r for r in journal.read() if r.get("state") == "queued" and "fix brief" in r.get("detail", "")]) == 3, "three fix briefs in all"


def test_a_repeat_waiting_naming_the_same_blocker_is_parked_with_the_first_alert_and_no_retry_session_starts(state, monkeypatch):
    """local.speed.repeat-waiting-is-not-retried: the blocked-hours retry meets the same wall; its second WAITING adds its text to the first
    alert's evidence and parks the step, with no second alert."""
    lane(state)
    clock = [1_000_000.0]
    monkeypatch.setattr(queue, "_now", lambda: clock[0])
    monkeypatch.setattr(queue, "BLOCKED_H", [4.0])
    fake = Fake()
    asked = ["the base step 1.0 is not landed: commit abc1234 is not on origin (#7000)", "commit abc1234 is still not on origin; #7000 stays open"]
    ask = lambda ln: {"moved": False, "waiting": asked[0 if len(_alerts()) == 0 else 1]} if steps()["1.1"]["state"] != "parked" else {"moved": True}  # noqa: E731
    fake.procs.row = lambda ln: ask(ln) if ln["seq"] in fake.seqs else None
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    (a,) = _alerts()
    assert steps()["1.1"]["state"] == "blocked" and "abc1234" in a["what"]
    clock[0] += 5 * 3600
    starts = len(fake.starts)
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)  # the retry's fresh session asks the same thing
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "parked" and len(_alerts()) == 1, "parked, and no second alert"
    assert "still not on origin" in open(a["evidence"]).read() and "is not landed" in open(a["evidence"]).read(), "the repeat's text is added to the first alert's file"
    assert len(fake.starts) == starts + 1, "the one retry session is all there is"
    assert [r["step"] for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "waiting-repeat-parks"] == ["1.1"], "#6589: one auto row names the rule"
    clock[0] += 9 * 3600
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert len(fake.starts) == starts + 1 and len(_alerts()) == 1, "a parked step is not retried"


def test_a_waiting_that_names_another_blocker_is_not_a_repeat():
    assert queue.same_blocker("base #7000 is not landed", "the design call for #7001") is False
    assert queue.same_blocker("base #7000 is not landed", "still waiting on #7000") is True
    assert queue.same_blocker("pinned scripts/release-all.sh needs approval", "scripts/release-all.sh again") is True
    assert queue.same_blocker("local.speed.cap-parks-at-a-step-boundary is unclear", "what does local.speed.cap-parks-at-a-step-boundary mean?") is True
    assert queue.same_blocker("use and/or here", "and/or there") is False and queue.same_blocker("it defaced the page", "defaced again") is False
    assert queue.same_blocker("edit docs/a/spec.md first", "docs/a/spec.md still wrong") is True
    assert queue.same_blocker("which cap?", "which cap?") is False, "no number, commit, file or behaviour id: not named"


from test_dry_run import HEALTHY, TOML, _ended_run  # noqa: E402  (the run's fakes: a worker turn that ends with no DONE)


@pytest.fixture
def dry_root(tmp_path, monkeypatch):
    (tmp_path / "harness.toml").write_text(TOML)
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    return tmp_path


def test_a_turn_that_ends_on_a_command_still_running_is_nudged_once_with_no_alert_and_a_second_such_turn_is_an_alert(dry_root):
    """local.speed.waiting-on-a-running-command-is-nudged: the first such end is one message to run it in the foreground and finish; no alert."""
    from fichero_builder import run
    wait = {**HEALTHY, "idle": True, "turns": 2, "last_text": "I started the generator and the full test run; the tests are still running, so I am waiting for them."}
    told, steps_, watch = _ended_run(dry_root, [HEALTHY, wait, wait, wait, wait, wait])
    assert told == [run.RUNNING_NUDGE.format(sha="aaaa111")] and "foreground" in told[0]
    assert steps_ == [] and watch == [], "no alert and no turn-ended row for the first one"
    assert [r["rule"] for r in journal.read() if r.get("event") == "auto"] == ["waiting-still-running-nudged"], "#6589: one auto row names the rule"


def test_a_second_turn_that_ends_on_a_command_still_running_is_the_alert_of_today(dry_root):
    from fichero_builder import run
    wait = {**HEALTHY, "idle": True, "turns": 2, "last_text": "I started the generator and the full test run; the tests are still running, so I am waiting for them."}
    again = {**HEALTHY, "idle": True, "turns": 3, "last_text": "The generator is still running in the background; nothing else yet."}
    told, steps_, watch = _ended_run(dry_root, [HEALTHY, wait, HEALTHY, again, again, again, again])
    assert len(told) == 2 and told[0] == run.RUNNING_NUDGE.format(sha="aaaa111") and told[1].startswith("Your turn ended without the DONE line")
    assert len(steps_) == 1 and "no DONE" in steps_[0]["waiting"] and len(watch) == 1, "the second such turn is the alert of today"


# local.speed.one-review-per-stage (#7175)
class StageFake(Fake):
    """A chain that holds a step green on the cheap rungs when [review].per_stage is on, and a recorder for the one stage review."""

    def __init__(self, verdicts=(), **k):
        super().__init__(**k)
        self.stage_calls, self.verdicts = [], list(verdicts)
        self.files = {}
        self.procs.stage_review = self.stage_review
        self.procs.step_files = lambda lane, step: self.files.get(step["step"], [])

    def chain(self, lane, step, stage):
        r = super().chain(lane, step, stage)
        return {**r, "held": True} if queue.PER_STAGE[0] else r

    def stage_review(self, lane, held):
        self.stage_calls.append([s["step"] for s in held])
        return self.verdicts.pop(0) if self.verdicts else {"ok": True, "text": "READY"}


def stage_lane(state, per_stage):
    (state / "b1.3").write_text("brief 1.3")
    (state / "harness.toml").write_text(state.joinpath("harness.toml").read_text() + f"[review]\nper_stage = {str(per_stage).lower()}\n")
    queue.load_cfg(state)
    for n in ("1.1", "1.2", "1.3"):
        queue.add("m1", "/w/m1", n, str(state / f"b{n}"), [7])


def test_a_stage_of_three_steps_has_one_review_and_lands_in_order(state):
    stage_lane(state, True)
    fake = StageFake()
    assert queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None) == 0
    assert fake.stage_calls == [["1.1", "1.2", "1.3"]], "one review for the three steps"
    assert fake.landed_calls == [("h1.1", False), ("h1.2", False), ("h1.3", False)]
    assert {s["state"] for s in queue.load()[0]["steps"]} == {"landed"}


def test_a_not_ready_stage_review_sends_only_the_step_that_owns_the_named_file(state):
    stage_lane(state, True)
    fake = StageFake(verdicts=[{"ok": False, "text": "src/b.py: a bug in the second step"}])
    fake.files = {"1.1": ["src/a.py"], "1.2": ["src/b.py"], "1.3": ["src/c.py"]}
    assert queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None) == 0
    fixes = [t for t in fake.sent if "stage review" in t]
    assert len(fixes) == 1 and "src/b.py" in fixes[0] and "Step 1.2" in fixes[0]
    assert fake.stage_calls == [["1.1", "1.2", "1.3"], ["1.1", "1.2", "1.3"]], "the stage is reviewed again after the fix"
    assert [h for h, _ in fake.landed_calls] == ["h1.1", "h1.2"], "the fix round's head (h1.2) carries step 1.3, so it lands once"
    assert {s["state"] for s in queue.load()[0]["steps"]} == {"landed"}


def test_a_split_step_is_not_held_and_lands_with_its_part2_pushed_and_queued(state):
    """#6849: the rest of a split goes to origin and becomes the next step; a held landing would skip both."""
    stage_lane(state, True)
    lanes = queue.load()
    lanes[0]["steps"][1]["part2"] = "m1-part2"
    lanes[0]["steps"][0]["issues"] = [7001]
    queue.save(lanes)
    fake = StageFake()
    reconciled = []
    fake.procs.reconcile = lambda lane, step, head: (reconciled.append((step["step"], step["issues"], head)) or [])
    pushed = []
    fake.procs.push_part2 = lambda lane, branch: (pushed.append(branch) or 0, "abc1234 the rest")
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert pushed == ["m1-part2"]
    assert "1.2-part2" in [s["step"] for s in queue.load()[0]["steps"]]
    steps_ = queue.load()[0]["steps"]
    assert {s["state"] for s in steps_ if s["step"] in ("1.1", "1.2")} == {"landed"}, "the held sibling lands with the split step"
    assert [h for h, _ in fake.landed_calls if h == "h1.1"] == [], "h1.1 is never landed after h1.2 carried it"
    assert ("1.1", [7001], "h1.2") in reconciled, "the held sibling's issues are reconciled when it lands with the split step"


def test_a_split_step_lands_only_the_held_steps_of_its_own_stage(state):
    """local.speed.one-review-per-stage: 2.1 is held (its stage waits for 2.2) while 1.2 splits; 1.2's head carries 1.1 only."""
    (state / "b1.3").write_text("brief 1.3")
    (state / "harness.toml").write_text(state.joinpath("harness.toml").read_text() + "[review]\nper_stage = true\n")
    queue.load_cfg(state)
    for n in ("2.1", "1.1", "1.2", "2.2"):
        (state / f"b{n}").write_text(f"brief {n}")
        queue.add("m1", "/w/m1", n, str(state / f"b{n}"), [7])
    lanes = queue.load()
    lanes[0]["steps"][2]["part2"] = "m1-part2"
    queue.save(lanes)
    fake = StageFake()
    reconciled = []
    fake.procs.reconcile = lambda lane, step, head: (reconciled.append((step["step"], head)) or [])
    fake.procs.push_part2 = lambda lane, branch: (0, "abc1234 the rest")
    def stuck(*_):
        raise AssertionError("the loop did not settle")

    signal.signal(signal.SIGALRM, stuck)  # a wrong landing must fail, not spin
    signal.alarm(20)
    try:
        queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    finally:
        signal.alarm(0)
    assert ("1.1", "h1.2") in reconciled, "the split step lands its own stage's held step"
    assert ("2.1", "h1.2") not in reconciled, "a held step of another stage is not landed with the split step"
    assert fake.stage_calls[0] == ["2.1", "2.2"], "stage 2 is reviewed once, after its own last step"


def test_per_stage_off_reviews_no_stage_and_lands_each_step(state):
    stage_lane(state, False)
    fake = StageFake()
    assert queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None) == 0
    assert fake.stage_calls == []
    assert fake.landed_calls == [("h1.1", False), ("h1.2", False), ("h1.3", False)]


def _mid_step_lane(state, verdict):
    """Stage 1 (1.1-1.3) held, the lane's session writing 2.1 (`sent`, the cursor on it), the stage's review done with `verdict`."""
    from concurrent.futures import Future
    stage_lane(state, True)
    queue.add("m1", "/w/m1", "2.1", str(state / "b1.1"), [7])
    lanes = queue.load()
    lane_ = lanes[0]
    for s in lane_["steps"]:
        s["head"] = "h" + s["step"]
        s["state"] = "held" if s["step"] != "2.1" else "sent"
    lane_["cursor"] = 3
    fut = Future()
    fut.set_result(verdict)
    fut.heads = ("h1.1", "h1.2", "h1.3")
    fake = StageFake()
    fake.files = {"1.1": ["src/a.py"], "1.2": ["src/b.py"], "1.3": ["src/c.py"]}
    return lane_, fake, {"m1#stage": fut, "pool": None}, {"m1": "live"}


def _tick(lane_, fake, chains, handles):
    def move(s, st, d="", only_head=None):
        s["state"] = st
    return queue._stage_tick(lane_, fake.procs, handles, chains, False, move, lambda s, why, red=False: s.update(state="blocked"))


def test_a_ready_stage_review_lands_the_stage_and_leaves_the_session_writing_the_next_stage(state):
    lane_, fake, chains, handles = _mid_step_lane(state, {"ok": True, "text": "READY"})
    fake.procs.reconcile = None
    assert _tick(lane_, fake, chains, handles)
    assert [s["state"] for s in lane_["steps"]] == ["landed", "landed", "landed", "sent"]
    assert fake.stops == [] and handles == {"m1": "live"} and lane_["cursor"] == 3, "the session writing 2.1 is not stopped"


def test_a_not_ready_stage_review_waits_while_the_session_writes_the_next_stage(state):
    lane_, fake, chains, handles = _mid_step_lane(state, {"ok": False, "text": "src/b.py: a bug"})
    assert not _tick(lane_, fake, chains, handles)
    assert fake.sent == [] and lane_["cursor"] == 3 and lane_["steps"][3]["state"] == "sent" and "m1#stage" in chains
    lane_["steps"][3]["state"] = "queued"  # the lane is quiet: the verdict is routed to the one step that owns src/b.py
    assert _tick(lane_, fake, chains, handles)
    assert len(fake.sent) == 1 and "src/b.py" in fake.sent[0] and lane_["cursor"] == 1 and lane_["steps"][1]["state"] == "sent"


def test_a_refused_landing_after_a_ready_stage_review_leaves_the_cursor_on_the_step_being_written(state):
    lane_, fake, chains, handles = _mid_step_lane(state, {"ok": True, "text": "READY"})
    fake.procs.reconcile = None
    fake.landed_rc = 1
    assert _tick(lane_, fake, chains, handles)
    assert lane_["steps"][0]["state"] == "blocked" and lane_["cursor"] == 3 and lane_["steps"][3]["state"] == "sent"


def test_a_not_ready_stage_review_blocks_while_a_later_stage_is_held(state):
    lane_, fake, chains, handles = _mid_step_lane(state, {"ok": False, "text": "src/b.py: a bug"})
    lane_["steps"][3]["state"] = "held"  # 2.1 finished too: its commits sit on top of stage 1's
    lane_["cursor"] = 4 if len(lane_["steps"]) > 4 else 3
    assert _tick(lane_, fake, chains, handles)
    assert fake.sent == [] and lane_["steps"][2]["state"] == "blocked", "no fix brief that would put its commits under 2.1's head"


def test_a_fix_rounds_head_is_carried_only_to_held_steps_of_its_own_stage(state):
    lane_, fake, chains, handles = _mid_step_lane(state, {"ok": True, "text": "READY"})
    s = lane_["steps"]
    s[1]["head"], s[2]["state"], s[3]["state"] = "fixed", "held", "held"  # 1.2 was fixed; 1.3 (its stage) and 2.1 (the next) are held
    queue.carry_head(lane_["steps"], 1)
    assert s[2]["head"] == "fixed" and s[3]["head"] == "h2.1"


def test_an_environment_red_is_retried_once_at_once_with_a_row_and_no_alert(state):
    """local.scale.builder-answers-what-a-rule-can (#6893): a check that could not run (the runner's environment or the network) is run
    once more at once, by the rule `environment-red-retries`; the same error again at that head is an alert, as before."""
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "error", "why": "the check could not run: ssh: connect to host imac timed out"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert steps()["1.1"]["state"] == "landed" and _alerts() == [], "the second run was green: nobody was asked"
    assert [r["step"] for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "environment-red-retries"] == ["1.1"]


def test_an_environment_red_twice_at_one_head_is_one_alert(state):
    lane(state)
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "error", "why": "the check could not run: a"}, {"ok": False, "kind": "error", "why": "the check could not run: b"}]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _alerts()
    assert "could not run: b" in a["what"] and steps()["1.1"]["state"] == "blocked"
    assert len([r for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "environment-red-retries"]) == 1, "one retry, not two"


def test_a_red_again_at_the_head_a_retry_judged_goes_to_the_worker_with_a_row_and_no_alert(state):
    """local.scale.builder-answers-what-a-rule-can (#6893): a retried head that is red again is the worker's: its findings go back
    in a fix round, by the rule `repeat-red-to-worker`, and no new alert is raised."""
    lane(state)  # reds 1 and 2 go back in fix rounds, red 3 is the per-session ROUNDS alert, red 4 is the retried head's
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": f"red {n}", "findings": f"finding-{n} failed"} for n in range(1, 5)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    (a,) = _open_alerts()
    head = steps()["1.1"]["red_head"]
    assert head, "the red recorded its head"
    assert cli.main(["alert", a["id"], "retry", "--state", str(state / "s")]) == 0
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    assert any("finding-4" in t for t in fake.sent + [open(x).read() for x in [steps()["1.1"].get("resume_brief")] if x]), "the repeat's finding went to the worker"
    assert len(_alerts()) == 1 and steps()["1.1"]["state"] == "landed"
    (row,) = [r for r in journal.read() if r.get("event") == "auto" and r.get("rule") == "repeat-red-to-worker"]
    assert row["step"] == "1.1" and head[:9] in row["detail"]


def test_the_land_gate_reads_the_range_its_review_read_when_the_local_land_branch_lags_origin(tmp_path):
    """2026-12-07: a step reviewed READY from origin's tip (#7322) was refused at the land gate, which took the lagging local branch as
    its base ("no READY verdict for this exact range of 26 commit(s)")."""
    import subprocess as sp
    from fichero_builder import land_tool
    r = tmp_path / "r"
    r.mkdir()

    def g(*a):
        return sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q", "-b", "landbr")
    (r / "a").write_text("a\n"), g("add", "."), g("commit", "-q", "-m", "base")
    (r / "b").write_text("b\n"), g("add", "."), g("commit", "-q", "-m", "landed since")
    g("update-ref", "refs/remotes/origin/landbr", "HEAD")
    g("reset", "-q", "--hard", "HEAD~1")  # the local land branch lags origin's
    g("checkout", "-q", "-b", "step", "origin/landbr")
    (r / "c").write_text("c\n"), g("add", "."), g("commit", "-q", "-m", "own")
    head = g("rev-parse", "HEAD")
    store = tmp_path / "verdicts.json"
    store.write_text("{}")
    land_tool.write_verdict(store, r, land_tool.review_base(r, "landbr", head), head)
    assert land_tool.unreviewed(r, "landbr", head, store) == []


def test_with_a_train_a_head_the_tip_moved_past_is_reviewed_and_gated_from_its_merge_base_never_not_an_ancestor(tmp_path):
    """local.train.no-rebase-before-review (12-18: research 3.1 and app-bugs were refused "integration is not an ancestor"): with
    [train].enabled the review and the land gate read merge-base..head; with it off the refusal stays."""
    import subprocess as sp
    from fichero_builder import land_tool
    r = tmp_path / "r"
    r.mkdir()

    def g(*a):
        return sp.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", *a], check=True, capture_output=True, text=True).stdout.strip()
    g("init", "-q", "-b", "landbr")
    (r / "a").write_text("a\n"), g("add", "."), g("commit", "-q", "-m", "base")
    fork = g("rev-parse", "HEAD")
    g("checkout", "-q", "-b", "step")
    (r / "c").write_text("c\n"), g("add", "."), g("commit", "-q", "-m", "own")
    head = g("rev-parse", "HEAD")
    g("checkout", "-q", "landbr")
    (r / "b").write_text("b\n"), g("add", "."), g("commit", "-q", "-m", "landed after the step left")  # the tip moved past the step's base
    store = tmp_path / "verdicts.json"
    store.write_text("{}")
    assert "is not an ancestor" in land_tool.unreviewed(r, "landbr", head, store)[0], "no train: the refusal stays"
    assert land_tool.review_base(r, "landbr", head, trained=True) == fork
    land_tool.write_verdict(store, r, land_tool.review_base(r, "landbr", head, trained=True), head)
    assert land_tool.unreviewed(r, "landbr", head, store, "", True) == [], "the trained step's own range has its READY"
    pin = tmp_path / "pin"
    pin.mkdir()
    (pin / "harness.toml").write_text('[land]\nbranch = "landbr"\n[train]\nenabled = true\n')
    assert land_tool.train_on(pin) is True
    (pin / "harness.toml").write_text('[land]\nbranch = "landbr"\n[train]\nenabled = false\n')
    assert land_tool.train_on(pin) is False and land_tool.train_on(tmp_path / "none") is False


def test_a_kill_run_leaves_no_window_of_the_lane_and_a_gone_session_is_reaped_before_its_restart(monkeypatch):
    """local.run.one-pane-per-lane: a restart leaves exactly one window for the lane (2026-12-09: 51 windows for ~14 lanes)."""
    class J:
        user, sudo = "w", "sudo"
    wins = {"@1": "m1", "@2": "m1", "@3": "other"}
    calls = []

    def tmux(j, *a):
        calls.append(a)
        if a[0] == "list-windows":
            return "\n".join(f"{w}\t{n}\tclaude" for w, n in wins.items())
        if a[0] == "kill-window":
            wins.pop(a[a.index("-t") + 1])
        return ""
    monkeypatch.setattr(queue, "tmux_as_worker", tmux)
    monkeypatch.setattr(queue, "kill_pids", lambda j, pids: None)
    queue.kill_run(J, {"id": "m1", "feed": ""})
    assert wins == {"@3": "other"}, "both windows of the lane are closed, another lane's is not"


def test_with_max_rounds_2_round_3_is_not_sent_and_the_lanes_next_step_starts_in_the_same_tick(state, monkeypatch):
    """local.rework.two-rounds-then-set-aside (#7762): the committed rules carry [loop].max_rounds = 2; past it the step is parked with
    one alert and its lane goes on."""
    queue.add("m1", "/w/m1", "1.1", str(state / "b1.1"), [7])
    queue.add("m1", "/w/m1", "1.2", str(state / "b1.2"), [8])
    monkeypatch.setattr(queue, "MAX_ROUNDS", [2])
    fake = Fake(chains={"1.1": [{"ok": False, "kind": "red", "why": f"red {n}", "findings": f"finding-{n} failed"} for n in range(1, 8)]})
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None)
    s = steps()["1.1"]
    assert s["state"] == "parked" and s["fix_rounds"] == 2, "two rounds, then parked: no third"
    assert len([t for t in fake.sent if "finding-" in t]) <= 2
    assert steps()["1.2"]["state"] == "landed", "the lane went on to its next step"


def test_a_train_send_back_that_only_an_autofix_class_explains_is_one_commit_and_one_check_never_a_round(state):
    """local.rework.mechanical-fix-is-not-a-round (#7762): a red a train sent back goes through the same autofix as a check's red: one
    autofix commit, the check again, fix_rounds unchanged, no `sent` row."""
    lane(state)
    fake = Fake()
    with journal.Lock("queue"):
        lanes = queue.load()
        st = lanes[0]["steps"][0]
        st.update(state="train", head="h0", train_back={"ok": False, "kind": "red", "why": "the merge train sent it back: guards",
                                                        "findings": "FAIL: scripts/check_x.py\nstale entry: no longer occur"})
        queue.save(lanes)
    heads = ["h0", "h1"]
    fake.procs.autofix = lambda lane_, step, findings, skip: {"rows": [{"class": "known-gaps-now-clean"}] if not skip else [], "ask": False}
    fake.procs.head_of = lambda lane_: heads.pop(0) if len(heads) > 1 else heads[0]
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    s = steps()["1.1"]
    assert s["state"] == "done" and not s.get("fix_rounds"), "back to its check, no round counted"
    assert not [r for r in journal.read() if r.get("event") == "queue" and r.get("state") == "sent"], "nothing sent to the worker"


def test_a_queued_lane_that_cannot_start_snaps_no_trees_and_a_lane_with_nothing_to_clean_runs_no_clean_up(state, monkeypatch):
    """#8256: the git storm: the snapshot of every quiet tree came before the slot gate; clean_up ran git for every lane."""
    lane(state)
    fake = Fake()
    snapped, cleaned = [], []
    fake.procs.jail_root, fake.procs.trees = "/jr", lambda paths: snapped.append(paths) or {}
    fake.procs.cleanup_ref = "origin/integration"
    monkeypatch.setattr(queue, "clean_up", lambda *a, **k: cleaned.append(a))
    handles = {"x": object(), "y": object()}  # two live workers: the slot gate holds
    monkeypatch.setattr(queue, "_working", lambda h: 2)
    queue.tick(fake.procs, handles, workers_n=1, push=False, out=lambda s: None)
    assert snapped == [] and steps()["1.1"]["state"] == "queued", "no slot: no git call"
    assert cleaned == [], "a lane with no landed step and no finished tree is not cleaned"


def test_the_tmux_window_list_is_read_once_for_every_sent_lane_of_a_tick(monkeypatch):
    import types
    calls = []
    monkeypatch.setattr(queue, "tmux_as_worker", lambda j, *a: calls.append(a) or "@1\tm1\tnode\n@2\tm2\tnode\n")
    j = types.SimpleNamespace(user="w", sudo="sudo")
    queue.remote_lane.WINDOWS.clear()
    queue.remote_lane.WINDOWS["on"] = True
    assert queue.session_live(j, {"id": "m1"}) and queue.session_live(j, {"id": "m2"}) and queue.session_live(j, {"id": "zz"}) is False
    assert len(calls) == 1
    queue.remote_lane.WINDOWS.clear()
    queue.session_live(j, {"id": "m1"})
    queue.session_live(j, {"id": "m1"})
    assert len(calls) == 3, "outside a tick nothing is cached"


def test_the_worker_journal_is_parsed_once_and_only_its_new_rows_after(tmp_path, monkeypatch):
    import types
    from fichero_builder import work
    monkeypatch.setattr(work, "shared_state", lambda a: tmp_path)
    (tmp_path / "journal.jsonl").write_text('{"event": "step", "n": 1}\nnot json\n')
    assert [r["n"] for r in work._shared_rows(types.SimpleNamespace())] == [1]
    with (tmp_path / "journal.jsonl").open("a") as f:
        f.write('{"event": "step", "n": 2}\n')
    assert [r["n"] for r in work._shared_rows(types.SimpleNamespace())] == [1, 2]


def _ticks_every(gap_s, n=6):
    """n tick rows `gap_s` apart written straight to the journal; returns the last one's epoch seconds."""
    import time
    base = int(time.time()) - n * gap_s
    p = journal.path()
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a") as f:
        for k in range(n):
            ts = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(base + k * gap_s))
            f.write(json.dumps({"ts": ts, "event": "loop", "state": "tick", "lanes": [], "busy": False}) + "\n")
    return base + (n - 1) * gap_s


@pytest.mark.parametrize("gap, limit", [(10, 90), (120, 360), (500, 600)])
def test_the_heartbeat_limit_is_three_measured_ticks_between_90_s_and_10_min(state, gap, limit):
    """#8259: a loop whose tick is work + sleep = `gap` s is silent only past max(3 x gap, 90 s), never past 10 min."""
    last = _ticks_every(gap)
    assert queue.heartbeat_check(30, 3, now=last + limit) is None
    assert queue.heartbeat_check(30, 3, now=last + limit + 1) is not None


def test_park_rows_name_a_reason_and_the_earliest_resume_and_only_a_clock_ends_one(monkeypatch):
    """#8259: a day cap resumes at the next midnight, a week cap the next Monday, a quota refusal an hour on; a provider error, a
    generation limit or a handoff loop has no resume time and stays a person's call."""
    import datetime
    from fichero_builder import watcher
    now = datetime.datetime(2026, 12, 23, 10, 0).timestamp()  # a Wednesday
    day = watcher.park_resume("park: today's spend 9.00 USD reached the cap 8.00", now)
    assert day["reason"] == "day-cap" and datetime.datetime.fromtimestamp(day["resume_at"]) == datetime.datetime(2026, 12, 24)
    week = watcher.park_resume("park: this week's claude spend 9.00 USD reached the cap 8.00", now)
    assert week["reason"] == "week-cap" and datetime.datetime.fromtimestamp(week["resume_at"]) == datetime.datetime(2026, 12, 28)
    assert watcher.park_resume("park: the provider refused for quota or credit", now) == {"reason": "provider-quota", "resume_at": now + 3600}
    for hard in ("park: provider error: boom", "park: 5 generations, the cap", "alert: 3 handoffs"):
        assert "resume_at" not in watcher.park_resume(hard, now), hard
    rows = [{"event": "watch", "task": "c", "what": "park: the provider refused for quota or credit", "reason": "provider-quota", "resume_at": 100.0}]
    monkeypatch.setattr(queue.time, "time", lambda: 99.0)
    assert not queue.day_cap_park_cleared(rows, "c", 800.0)
    monkeypatch.setattr(queue.time, "time", lambda: 100.0)
    assert queue.day_cap_park_cleared(rows, "c", 800.0) and not queue.day_cap_park_cleared(rows, "other", 800.0)
    assert not queue.day_cap_park_cleared([{**rows[0], "resume_at": None}], "c", 800.0), "no resume time: a person's call"


def test_a_step_blocked_by_a_cap_park_goes_to_a_fresh_session_once_its_reset_has_come_and_spends_no_retry(state, monkeypatch):
    """#8259: the blocked watchdog waits 4 h; a cap park whose resume time has come waits for nothing and needs no `queue resume`."""
    lane(state)
    ls = queue.load()
    ls[0]["steps"][0].update(state="blocked", why="the worker was parked (a cap or a provider refusal); read the journal, then `builder queue resume`", blocked_at=1_000_000.0)
    queue.save(ls)
    monkeypatch.setattr(queue, "_now", lambda: 1_000_060.0)
    fake = Fake()
    cleared = [False]
    fake.procs.park_cleared = lambda ln: cleared[0]
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"]["state"] == "blocked", "the reset has not come: left alone"
    cleared[0] = True
    queue.run(fake.procs, workers_n=1, push=False, out=lambda s: None)
    assert steps()["1.1"].get("block_retries", 0) == 0 and steps()["1.1"]["state"] != "blocked"
    assert [r["state"] for r in journal.read() if r.get("state") in ("park-cleared", "blocked-retry")] == ["park-cleared"]


def test_range_state_names_a_dirty_tree_an_integrated_branch_and_an_empty_one_against_real_git(tmp_path):
    """#8259 (done-range-check): the origin-range predicate on a real repo."""
    import subprocess
    from fichero_builder import done_range
    def git(cwd, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(cwd), *a], check=True, capture_output=True)
    origin, wt = tmp_path / "origin", tmp_path / "wt"
    origin.mkdir()
    git(origin, "init", "-q", "-b", "main")
    (origin / "a").write_text("1\n")
    git(origin, "add", "a")
    git(origin, "commit", "-qm", "a")
    subprocess.run(["git", "clone", "-q", str(origin), str(wt)], check=True, capture_output=True)
    assert done_range.range_state(str(wt), "main") == "empty"
    (wt / "b").write_text("x\n")
    assert done_range.range_state(str(wt), "main") == "uncommitted"
    git(wt, "add", "b")
    git(wt, "commit", "-qm", "b")
    assert done_range.range_state(str(wt), "main") == "integrated", "commits over origin: not this class's to name, the caller asks missing() first"
    assert done_range.range_state(str(tmp_path / "nowhere"), "main") == "", "git cannot say"


def test_a_done_over_an_empty_origin_range_goes_back_to_the_same_session_once_then_is_the_plain_block(state):
    """#8259: the first classified DONE is told back (an auto send-back row and a `done-range` row naming the class); the second is the old block."""
    lane(state)
    fake = Fake(moved=False)
    fake.procs.range_state = lambda lane_: ("uncommitted", "integration")
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    rows = journal.read()
    assert [r["detail"] for r in rows if r.get("state") == "done-range"] == ["uncommitted"]
    assert [r for r in rows if r.get("state") == "auto-send-back"] and steps()["1.1"]["state"] == "blocked"
    assert steps()["1.1"]["done_told"] == "uncommitted"
    ls = queue.load()
    ls[0]["steps"][0]["state"] = "sent"
    queue.save(ls)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    assert len([r for r in journal.read() if r.get("state") == "done-range"]) == 1, "told once"
    assert "said DONE with no commit" in (journal.STATE / "question-m1-1.1.txt").read_text()


def test_a_bounced_piece_moved_on_from_a_stale_tick_copy_keeps_a_concurrent_dones_head(state, tmp_path):
    """#8553 review: go_on rebased a land tree and rewrote heads from the tick's unlocked copy. A `builder done` between the tick's
    load and go_on (the writer's fix re-takes the bounced piece) must stand: go_on acts under the queue lock on the file's lane, only
    while its cursor piece is still the bounced one the tick saw."""
    from fichero_builder import pieces
    wt, g, heads, piece = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"))
    assert all(queue.done("ext", h) == "" for h in heads[1:])
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["steps"][1]["state"], lanes[0]["cursor"] = "landed", "blocked", 1
    queue.save(lanes)
    tick_copy = queue.load()[0]  # the tick's copy: batch-2 bounced
    fix = piece("p2", "2, fixed")
    assert queue.done("ext", fix) == ""  # the writer's fix re-takes batch-2 before go_on runs
    s = pieces.go_on(tick_copy, tick_copy["steps"][1], queue)
    by = {x["step"]: x for x in steps_of("ext")}
    assert by["batch-2"]["state"] == "done" and by["batch-2"]["head"] == fix, "the concurrent done's head stands"
    assert [x["step"] for x in steps_of("ext")] == ["batch-1", "batch-2", "batch-3"] and by["batch-3"]["head"] == heads[2], "nothing moved"
    assert g(by["batch-3"]["land_tree"], "rev-parse", "HEAD") == heads[2], "batch-3's snapshot was not replanted"
    assert s["step"] == "batch-2" and not [r for r in journal.read() if r.get("state") == "piece-goes-on"]


def test_a_done_while_the_cursor_piece_waits_with_pieces_behind_it_queues_the_head_and_keeps_every_piece(state, tmp_path):
    """#8553 review: with the cursor's piece waiting in `done` (the one under it landed) and a piece queued behind it, a `builder done`
    overwrote the cursor piece's head. The new head queues after the newest piece; every piece keeps its own head."""
    wt, g, heads, piece = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"), ("p4", "4"))
    assert queue.done("ext", heads[1]) == "" and queue.done("ext", heads[2]) == ""
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["cursor"] = "landed", 1  # piece 1 landed: piece 2 waits at the cursor, piece 3 behind it
    queue.save(lanes)
    assert queue.done("ext", heads[3]) == ""
    by = {x["step"]: x for x in steps_of("ext")}
    assert [by[f"batch-{i}"]["head"] for i in (2, 3, 4)] == heads[1:], {k: v["head"][:7] for k, v in by.items()}
    assert by["batch-4"]["state"] == "done"


def test_a_done_behind_a_moved_on_piece_in_the_ladder_queues_and_never_supersedes_it(state, tmp_path):
    """#8553 review: a piece that went on alone checks at its replanted head (`head`) while `piece_head` keeps the lane's commit.
    A `builder done` at the lane's next head compared that head against the replanted one, read a rewrite, and cancelled the
    piece's check and reset its land tree. The new head queues behind it; the piece keeps its heads and its state."""
    wt, g, heads, _ = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"))
    branch = g(wt, "rev-parse", "--abbrev-ref", "HEAD")
    g(wt, "checkout", "-q", "-b", "tip", f"{heads[0]}~1")
    (wt / "other").write_text("landed meanwhile"), g(wt, "add", "."), g(wt, "commit", "-qm", "the tip moved (#1)")
    g(wt, "cherry-pick", heads[0])
    replanted = g(wt, "rev-parse", "HEAD")  # piece 1's own commit rebased onto the moved tip, as _replant makes it
    g(wt, "checkout", "-q", branch)
    lanes = queue.load()
    lanes[0]["steps"][0].update(head=replanted, piece_head=heads[0])
    queue.save(lanes)
    assert queue.done("ext", heads[1]) == ""
    by = {x["step"]: x for x in steps_of("ext")}
    assert by["batch-1"]["state"] == "checking" and by["batch-1"]["head"] == replanted and by["batch-1"]["piece_head"] == heads[0], by["batch-1"]
    assert by["batch-2"]["state"] == "done" and by["batch-2"]["head"] == heads[1], {k: (v["state"], v["head"][:7]) for k, v in by.items()}


def test_a_rewrite_of_a_moved_on_piece_in_the_ladder_supersedes_that_piece_not_the_bounced_one_behind_it(state, tmp_path):
    """#8553 review: piece 2 bounced and piece 3 went on alone; it checks at its replanted head. The writer rewrites piece 3 (its
    patch, a new sha): done took the bounced piece 2 (an ancestor of the rewrite) for the head and the stale check ran on. The
    rewrite supersedes piece 3, its check is cancelled, and piece 2 keeps its head."""
    from fichero_builder import check_tool
    wt, g, heads, _ = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"))
    assert all(queue.done("ext", h) == "" for h in heads[1:])
    replanted = g(wt, "commit-tree", f"{heads[2]}^{{tree}}", "-m", "p3, replanted onto the tip")
    lanes = queue.load()
    steps = lanes[0]["steps"]
    steps[0]["state"] = "landed"
    steps[1]["state"] = "blocked"
    steps[2].update(state="checking", head=replanted, piece_head=heads[2])
    steps[1], steps[2] = steps[2], steps[1]  # go_on put piece 3 at the cursor, the bounced piece behind it
    lanes[0]["cursor"] = 1
    queue.save(lanes)
    g(wt, "commit", "-q", "--amend", "-m", "p3, reworded (#8553)")
    rewrite = g(wt, "rev-parse", "HEAD")
    assert queue.done("ext", rewrite) == ""
    by = {x["step"]: x for x in steps_of("ext")}
    assert by["batch-3"]["state"] == "done" and by["batch-3"]["head"] == rewrite, by["batch-3"]
    assert by["batch-2"]["state"] == "blocked" and by["batch-2"]["head"] == heads[1], by["batch-2"]
    assert check_tool.cancel_file(replanted).read_text() == rewrite, "the stale check is cancelled"


def test_a_rewritten_moved_on_piece_is_replanted_and_the_next_piece_never_supersedes_it(state, tmp_path):
    """#8553 review #5: piece 2 bounced and piece 3 went on alone, replanted; the writer rewrote piece 3. done kept the old piece_head and
    took the rewrite unreplanted, so (1) its head brought back piece 2's commit and (2) the writer's next piece, which holds the rewrite's
    patch, read as a rewrite of the stale piece_head: it superseded piece 3 and cancelled its check. The rewrite is replanted with its
    own piece_head; the next piece re-takes the bounced piece, never piece 3."""
    from fichero_builder import check_tool, pieces
    wt, g, heads, piece = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"))
    assert all(queue.done("ext", h) == "" for h in heads[1:])
    g(wt, "push", "-q", "origin", f"{heads[0]}:integration"), g(wt, "fetch", "-q", "origin")
    for tree in {x["land_tree"] for x in steps_of("ext")}:
        g(tree, "fetch", "-q", "origin")
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["steps"][1]["state"], lanes[0]["cursor"] = "landed", "blocked", 1
    queue.save(lanes)
    lane_ = queue.load()[0]
    assert pieces.go_on(lane_, lane_["steps"][1], queue)["step"] == "batch-3", "piece 3 goes on alone"
    lanes = queue.load()
    lanes[0]["steps"][1]["state"] = "checking"
    queue.save(lanes)
    g(wt, "commit", "-q", "--amend", "-m", "p3, reworded (#8553)")
    rewrite = g(wt, "rev-parse", "HEAD")
    assert queue.done("ext", rewrite) == ""
    p3 = {x["step"]: x for x in steps_of("ext")}["batch-3"]
    assert p3["piece_head"] == rewrite and p3["head"] != rewrite, p3
    assert "p2" not in g(p3["land_tree"], "ls-tree", "--name-only", p3["head"]).split(), "the rewrite comes without the bounced piece"
    assert g(p3["land_tree"], "rev-parse", "HEAD") == p3["head"]
    lanes = queue.load()
    lanes[0]["steps"][1]["state"] = "checking"
    queue.save(lanes)
    p4 = piece("p4", "4")
    assert queue.done("ext", p4) == ""
    by = {x["step"]: x for x in steps_of("ext")}
    assert by["batch-3"]["state"] == "checking" and by["batch-3"]["head"] == p3["head"], "piece 3 is not superseded"
    assert by["batch-2"]["state"] == "done" and by["batch-2"]["head"] == p4, "it is the writer's next head over the bounced piece 2"
    assert not check_tool.cancel_file(p3["head"]).exists(), "its check runs on"


@pytest.mark.parametrize("cursor_state", ["done", "blocked", "checking", "reviewing"])
def test_a_rewrite_of_the_cursor_piece_re_takes_it_in_every_state_never_the_bounced_piece_behind_it(state, tmp_path, cursor_state):
    """#8553 review #7: with the cursor piece done or blocked and pieces behind it, done went to pieces.stack, which asked bounced()
    first: a rewrite of the piece that went on alone (still on top of the bounced piece) re-took the bounced piece, and the cursor
    piece was never re-taken. The rewrite of the cursor piece is looked for first, in every state."""
    from fichero_builder import pieces
    wt, g, heads, _ = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"))
    assert all(queue.done("ext", h) == "" for h in heads[1:])
    g(wt, "push", "-q", "origin", f"{heads[0]}:integration"), g(wt, "fetch", "-q", "origin")
    for tree in {x["land_tree"] for x in steps_of("ext")}:
        g(tree, "fetch", "-q", "origin")
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["steps"][1]["state"], lanes[0]["cursor"] = "landed", "blocked", 1
    queue.save(lanes)
    lane_ = queue.load()[0]
    assert pieces.go_on(lane_, lane_["steps"][1], queue)["step"] == "batch-3", "piece 3 goes on alone, piece 2 bounced behind it"
    lanes = queue.load()
    lanes[0]["steps"][1]["state"] = cursor_state
    queue.save(lanes)
    g(wt, "commit", "-q", "--amend", "-m", "p3, reworded (#8553)")
    rewrite = g(wt, "rev-parse", "HEAD")
    assert queue.done("ext", rewrite) == ""
    by = {x["step"]: x for x in steps_of("ext")}
    assert sorted(by) == ["batch-1", "batch-2", "batch-3"], "no new batch"
    assert by["batch-3"]["state"] == "done" and by["batch-3"]["piece_head"] == rewrite, by["batch-3"]
    assert "p2" not in g(by["batch-3"]["land_tree"], "ls-tree", "--name-only", by["batch-3"]["head"]).split(), "replanted, without piece 2"
    assert by["batch-2"]["state"] == "blocked" and by["batch-2"]["head"] == heads[1], "the bounced piece keeps its head"


@pytest.mark.parametrize("cursor_state", ["done", "blocked"])
def test_a_rewrite_that_re_takes_the_cursor_piece_drops_what_its_train_and_retry_said_of_the_old_head(state, tmp_path, cursor_state):
    """#8553 review #8: stack re-took the cursor piece without done's new-head reset, so a piece a train had cleared kept
    `train_cleared` and its unchecked rewrite landed on the next tick. Both re-take paths share `pieces.fresh_head`."""
    wt, g, heads, _ = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"))
    assert all(queue.done("ext", h) == "" for h in heads[1:])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state=cursor_state, train_cleared=heads[0], train_id="t-1", retry_of=heads[0], rounds=3, restarts=2)
    queue.save(lanes)
    g(wt, "checkout", "-q", heads[0])
    g(wt, "commit", "-q", "--amend", "-m", "p1, reworded (#8553)")
    rewrite = g(wt, "rev-parse", "HEAD")
    assert queue.done("ext", rewrite) == ""
    cur = steps_of("ext")[0]
    assert cur["head"] == rewrite and cur["state"] == "done", cur
    assert not {"train_cleared", "train_id", "retry_of"} & set(cur), cur
    assert (cur["rounds"], cur["restarts"]) == (0, 0)


def test_every_landed_pieces_own_land_tree_is_cleaned_up_not_only_land_lane(state, tmp_path):
    """#8553 review #5: each stacked piece adds a `land-<lane>-<n>` worktree; once its piece lands, the clean-up removes it as it does
    `land-<lane>`, so the lane's trees do not grow with every piece."""
    wt, g, heads, _ = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p3", "3"))
    assert all(queue.done("ext", h) == "" for h in heads[1:])
    trees = [x["land_tree"] for x in steps_of("ext")]
    assert len(set(trees)) == 3 and all(Path(t).is_dir() for t in trees)
    g(wt, "checkout", "-qb", "landing", "origin/integration")
    for h, t in zip(heads, trees):  # each piece lands as the chain lands it: its snapshot rebased (new shas), the step keeps its own head
        g(wt, "cherry-pick", "-x", h)
        g(wt, "push", "-q", "origin", "HEAD:integration")
        g(t, "fetch", "-q", "origin"), g(t, "checkout", "-q", "-f", "-B", Path(t).name, "origin/integration")
    lanes = queue.load()
    for x in lanes[0]["steps"]:
        x["state"] = "landed"
    lanes[0]["cursor"] = 3
    queue.save(lanes)
    assert all(g(t, "rev-parse", "HEAD") != h for h, t in zip(heads, trees))
    queue.clean_up(queue.load()[0], "origin/integration")
    assert [t for t in trees if Path(t).is_dir()] == [], "every landed piece's tree is removed"


def test_the_writers_fix_of_a_stacked_piece_is_taken_in_that_pieces_own_land_tree_and_leaves_none_behind(state, tmp_path):
    """#8553 review: the fix of a bounced piece reset `land-<lane>` (the first piece's tree) and left the piece's own
    `land-<lane>-<n>` on disk, named by no step, for good. The fix is taken in the piece's own tree; every land tree on disk is a step's."""
    wt, g, heads, piece = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"))
    assert queue.done("ext", heads[1]) == ""
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["steps"][1]["state"], lanes[0]["cursor"] = "landed", "blocked", 1
    queue.save(lanes)
    first, own = (x["land_tree"] for x in queue.load()[0]["steps"])
    fix = piece("p2", "2, fixed")
    assert queue.done("ext", fix) == ""
    by = {x["step"]: x for x in steps_of("ext")}
    assert by["batch-2"]["land_tree"] == own and g(own, "rev-parse", "HEAD") == fix, by["batch-2"]
    assert g(first, "rev-parse", "HEAD") == heads[0], "the first piece's tree is left as it landed"
    trees = {str(p) for p in Path(wt).resolve().parent.glob("land-ext*")}
    assert trees <= {x["land_tree"] for x in by.values()}, trees


def test_go_on_does_its_git_work_once_per_change_not_on_every_tick(state, tmp_path, monkeypatch):
    """#8553 review: go_on re-ran its diffs and rebase attempts on every tick while a bounced piece and a dependent one stood still.
    A second tick with the same heads runs no git; a new head behind the cursor is looked at again."""
    from fichero_builder import pieces
    wt, g, heads, piece = _piece_lane(state, tmp_path, ("p1", "1"), ("p2", "2"), ("p2", "3"))  # piece 3 changes piece 2's file: it waits
    assert queue.done("ext", heads[1]) == "" and queue.done("ext", heads[2]) == ""
    lanes = queue.load()
    lanes[0]["steps"][0]["state"], lanes[0]["steps"][1]["state"], lanes[0]["cursor"] = "landed", "blocked", 1
    queue.save(lanes)
    calls, real = [], pieces._git
    monkeypatch.setattr(pieces, "_git", lambda tree, *a: calls.append(a) or real(tree, *a))
    lane = queue.load()[0]
    assert pieces.go_on(lane, lane["steps"][1], queue)["step"] == "batch-2" and calls, "the first look runs git"
    calls.clear()
    lane = queue.load()[0]
    assert pieces.go_on(lane, lane["steps"][1], queue)["step"] == "batch-2" and not calls, "nothing changed: no git"
    assert len([r for r in journal.read() if r.get("state") == "piece-waits"]) == 1


def test_a_sigterm_mid_tick_sends_no_new_step_and_starts_no_check_and_exits_when_in_flight_ends(state):
    """#8562 local.loop.stop-starts-nothing: after SIGTERM the loop sends no step and starts no check; it waits for the check in
    flight, then exits (SystemExit) with the second step never sent."""
    lane(state)
    fake = Fake()
    base_chain = fake.procs.chain
    calls, signalled = [], []

    def chain(lane_, step, stage):
        calls.append(step["step"])
        out = base_chain(lane_, step, stage)  # the check in flight when the signal comes
        if not signalled:
            signalled.append(len(fake.sent))
            os.kill(os.getpid(), signal.SIGTERM)
            time.sleep(0.5)  # the stop runs while this check is still in flight
        return out
    fake.procs.chain = chain
    before = signal.signal(signal.SIGTERM, lambda *_: None)  # a run that does not stop must fail, not kill pytest
    try:
        with pytest.raises(SystemExit):
            queue.run(fake.procs, workers_n=1, push=False, heartbeat=True, out=lambda s: None)
    finally:
        signal.signal(signal.SIGTERM, before)
    assert signalled, "the check ran and sent the signal"
    assert calls == ["1.1"], "after SIGTERM no check starts: the second step's check never ran"
    assert fake.sent == [] and fake.starts == [("m1", "1.1", 1)], "after SIGTERM no step is sent and no session starts"
    rows = [r for r in journal.read() if r.get("event") == "loop" and r.get("state") == "stopping"]
    assert len(rows) == 1 and "check" in rows[0]["detail"], "one stopping row naming the check in flight"


def test_a_stop_cancels_a_check_queued_in_the_pool_and_waits_only_for_the_running_one():
    """#8562 local.loop.stop-starts-nothing: a stage check queued behind a busy worker is cancelled, not started after SIGTERM."""
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from fichero_builder import loop_stop
    pool, go, started = ThreadPoolExecutor(max_workers=1), threading.Event(), []
    running = pool.submit(go.wait)
    queued = pool.submit(lambda: started.append("queued"))
    chains = {"pool": pool, "a": running, "b": queued}
    threading.Timer(0.3, go.set).start()
    loop_stop.wait(lambda: (), chains)
    assert queued.cancelled() and started == [] and running.done(), "the queued check never ran; the running one was waited for"



def test_a_land_written_step_with_nothing_over_origin_completes_as_done_empty_not_blocked(state):
    """#8649: a land-written lane whose branch holds 0 commits over origin by patch lands nothing: a landed-nothing row, no block, the cursor moves on."""
    queue.add("m1", "/w/m1", "land-written", str(state / "b1.1"), [7])
    fake = Fake(moved=False)
    fake.procs.nothing_to_land = lambda lane_: True
    queue.tick(fake.procs, {}, workers_n=1, push=False, out=lambda s: None)
    queue.tick(fake.procs, {"m1": "p1"}, workers_n=1, push=False, out=lambda s: None)
    s = queue.load()[0]["steps"][0]
    assert s["state"] == "landed" and s["outcome"] == "done-empty" and queue.load()[0]["cursor"] == 1
    rows = journal.read()
    assert [r for r in rows if r.get("state") == "landed-nothing"] and not [r for r in rows if r.get("state") in ("done-range", "auto-send-back")]
    assert fake.landed_calls == [], "nothing was landed"


def test_nothing_to_land_counts_commits_over_origin_by_patch_against_real_git(tmp_path):
    """#8649: the predicate: 0 over origin (or only a patch origin has) is True, a new commit is False, git unable to say is False."""
    import subprocess
    from fichero_builder import done_range
    def git(cwd, *a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(cwd), *a], check=True, capture_output=True)
    origin, wt = tmp_path / "origin", tmp_path / "wt"
    origin.mkdir()
    git(origin, "init", "-q", "-b", "main")
    (origin / "a").write_text("1\n")
    git(origin, "add", "a"), git(origin, "commit", "-qm", "a")
    subprocess.run(["git", "clone", "-q", str(origin), str(wt)], check=True, capture_output=True)
    assert done_range.nothing_to_land(str(wt), "main")
    (wt / "b").write_text("x\n")
    git(wt, "add", "b"), git(wt, "commit", "-qm", "b")
    assert not done_range.nothing_to_land(str(wt), "main")
    assert not done_range.nothing_to_land(str(tmp_path / "nowhere"), "main")


def test_a_drain_holds_no_check_start_while_a_train_runs_9189(monkeypatch):
    """#9189: the re-exec waits for the running train, so a drain held every check start 30-55 min (2026-12-29): while a train runs the
    drain holds only new trains; with none running it holds checks as before."""
    from fichero_builder import work
    monkeypatch.setattr(queue, "DRAIN", [True])
    monkeypatch.setattr(queue, "train_running", lambda: False)
    assert queue.check_drain() is True and work.DRAINING[0]() is True
    monkeypatch.setattr(queue, "train_running", lambda: True)
    assert queue.check_drain() is False and work.DRAINING[0]() is False, "a running train: checks start"
    monkeypatch.setattr(queue, "DRAIN", [False])
    assert queue.check_drain() is False
