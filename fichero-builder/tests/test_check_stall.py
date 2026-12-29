"""2026-12-03 16:00-18:00: no check started while 30 steps sat at done, the runners idle and answering. Each cause has a case here:
a paused lane never landed the step a train cleared, and the alert's `resume` did not unpause it."""
from __future__ import annotations

import time

import pytest

from fichero_builder import journal, queue
from test_queue_verb import Fake


@pytest.fixture
def st(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "b1").write_text("brief 1")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n')
    queue.add("m1", "/w/m1", "1", str(tmp_path / "b1"), [7])
    return tmp_path


def _set(paused: bool, **step):
    lanes = queue.load()
    lanes[0]["paused"] = paused
    lanes[0]["steps"][0].update(step)
    queue.save(lanes)


def test_a_paused_lanes_train_cleared_step_lands_whatever_the_pause(st):
    """builder-fixes, search-correct-and-fast and burn-audited-action-layer sat paused with `cleared by train-...: lands next`."""
    _set(True, state="done", head="h1", why="cleared by train-1: lands next", train_cleared="train-1")
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert fake.landed_calls == [("h1", True)], "the train is the verdict: the pause holds new work, not a cleared landing"
    assert queue.load()[0]["steps"][0]["state"] == "landed"


def test_a_paused_lanes_done_step_that_no_train_cleared_still_waits(st):
    _set(True, state="done", head="h1")
    fake = Fake()
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    assert not fake.landed_calls and queue.load()[0]["steps"][0]["state"] == "done"


def test_the_alerts_resume_action_unpauses_the_lane(st):
    _set(True, state="done", head="h1")
    aid = queue.alert("m1", "1", "m1 is paused with a DONE head h1", "queue.json", ["resume", "park"])
    rc, out = queue.answer(aid, "resume")
    assert rc == 0, out
    assert queue.load()[0]["paused"] is False


def test_the_alerts_resume_does_what_queue_resume_does(st, monkeypatch):
    """The review: answering the alert with resume must requeue blocked steps, write the `queue` resume row and unlabel, as
    `builder queue resume` does."""
    calls = []
    monkeypatch.setattr(queue, "_gh_quiet", lambda gh, args, cwd=None: calls.append(args) or "")
    _set(True, state="blocked", rounds=3, why="stuck")
    aid = queue.alert("m1", "1", "m1 is paused", "queue.json", ["resume", "park"])
    rc, out = queue.answer(aid, "resume")
    assert rc == 0, out
    s = queue.load()[0]["steps"][0]
    assert (s["state"], s["rounds"], s["why"]) == ("queued", 0, "")
    assert any(r.get("event") == "queue" and r.get("lane") == "m1" and r.get("state") == "resume" for r in journal.read())
    assert calls == [["issue", "edit", "7", "--remove-label", "needs-your-decision"]]


@pytest.mark.parametrize("waiter", [{"since": 0.0, "busy": False}, {"since": 0.0, "busy": True, "stale": True}], ids=["clash", "stale"])
def test_a_chain_held_by_a_file_clash_with_a_slot_free_holds_no_other_chain(st, monkeypatch, waiter):
    """The stall: seg-x waited for a ladder slot because its batch shared a file with a running ladder, a slot free; every other ready
    chain waited behind it (`... already waits for a ladder slot`), and no check started for two hours."""
    from fichero_builder import __main__ as cli
    from fichero_builder import work
    queue.add("ext", "/w/ext", "1.1", str(st / "b1"), [7], kind="external")
    monkeypatch.setattr(cli, "_done_swift_gate", lambda root, sha, repo: None)  # no repo at /w/ext: the done's Swift gate (#8956) is not what this test checks
    assert cli.main(["done", "ext", "a" * 40, "--state", str(journal.STATE)]) == 0
    fake = Fake()
    fake.procs.chain = lambda lane_, step, stage: {"ok": True, "head": step["head"], "why": "", "findings": ""}
    chains = {"pool": queue.ThreadPoolExecutor(max_workers=9)}
    monkeypatch.setattr(work, "SLOT_WAITING", {"seg-x": waiter})  # stale: the check-stall watchdog dropped it from the gate
    try:
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert "ext" in chains, "a wait on a file clash is seg-x's own: ext takes the free slot's worker"
    finally:
        chains["pool"].shutdown(wait=True, cancel_futures=True)


def test_ladder_slot_says_its_wait_is_a_clash_while_a_slot_is_free(tmp_path, monkeypatch):
    import threading
    import time

    from fichero_builder import work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    monkeypatch.setattr(work, "SLOTS", [0])
    monkeypatch.setattr(work, "SLOT_WAITING", {})
    seen: list = []
    with work.ladder_slot("a", ["x.py"], 2):
        def second():
            with work.ladder_slot("b", ["x.py"], 2, sleep=lambda s: seen.append(dict(work.SLOT_WAITING["b"])) or time.sleep(0.05)):
                pass
        t = threading.Thread(target=second)
        t.start()
        while not seen:
            time.sleep(0.01)
        assert seen[0]["busy"] is False, "ladder-2 is free: b waits on its clash with a, not for a slot"
    t.join(5)
    assert work.SLOT_WAITING == {}


def test_a_runner_the_probe_finds_reachable_ends_its_outage_and_its_dead_mark(tmp_path, monkeypatch):
    """runners-down.json held 8 of 11 runners down while every Mac answered ssh: only a ladder's own run ended an outage."""
    import json

    from fichero_builder import check_tool, work
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    for k, v in (("RUNNERS", {}), ("PROBING", [None]), ("PROBED_AT", [0.0])):
        monkeypatch.setattr(queue, k, v)
    monkeypatch.setattr(work, "SLOTS", [0])
    monkeypatch.setattr(check_tool, "_DEAD", {"air:~/g": 1.0, "m4:~/g": 1.0})
    (tmp_path / "harness.toml").write_text('[check]\nparallel = 4\nremote = ["air:~/g", "m4:~/g"]\n')
    aid = queue.alert("check", "remote", "the check runner air:~/g is unreachable", "air:~/g", [])
    (tmp_path / "s" / "runners-down.json").write_text(json.dumps({"air:~/g": {"since": "x", "alert": aid}, "m4:~/g": {"since": "x", "alert": ""}}))
    probe = lambda n: {"runner": n, "reachable": False, "detail": "no route"} if n.startswith("m4") else {  # noqa: E731
        "runner": n, "reachable": True, "cores": 8, "load": 1.0, "free_ram_gb": 8.0, "free_gb": 50.0}
    queue.count_slots(tmp_path, probe=probe, now=1000.0)
    assert set(json.loads((tmp_path / "s" / "runners-down.json").read_text())) == {"m4:~/g"}, "air answered: its outage ends"
    assert set(check_tool._DEAD) == {"m4:~/g"}, "air is tried again at once; m4 stays marked"


@pytest.fixture
def stalled(st, monkeypatch):
    """m1's step done since t0, one chain waiting on a `busy` slot, the runner answering but marked dead with an open outage."""
    import json

    from fichero_builder import check_tool, work
    _set(False, state="done", head="h1", entered_at=1000.0)
    monkeypatch.setattr(queue, "RUNNERS", {"air:~/g": {"runner": "air:~/g", "reachable": True}, "m4:~/g": {"runner": "m4:~/g", "reachable": False}})
    monkeypatch.setattr(work, "SLOT_WAITING", {"seg-x": {"since": 0.0, "busy": True}})
    monkeypatch.setattr(check_tool, "_DEAD", {"air:~/g": 1.0})
    (journal.STATE / "runners-down.json").write_text(json.dumps({"air:~/g": {"since": "x", "alert": ""}}))
    return st


def test_no_check_for_half_an_hour_with_a_step_done_and_runners_answering_is_one_alert_and_a_self_heal(stalled):
    """2026-12-03 16:00-18:00: no check started for two hours, 30 steps done, the runners idle and answering; nothing said so."""
    import json

    from fichero_builder import check_tool, work
    assert queue.check_stall(now=1000.0 + queue.CHECK_STALL_S - 1) is None, "under half an hour: quiet"
    aid = queue.check_stall(now=1000.0 + queue.CHECK_STALL_S + 1)
    assert aid and [r["id"] for r in journal.read() if r["event"] == "alert"] == [aid]
    assert work.SLOT_WAITING["seg-x"].get("stale") is True, "the busy waiter no longer holds the other chains"
    assert check_tool._DEAD == {"air:~/g": 1.0} and json.loads((journal.STATE / "runners-down.json").read_text()) != {}, \
        "the runners are the probe's (count_slots): the self-heal leaves their marks alone"
    assert [r for r in journal.read() if r["event"] == "loop" and r.get("state") == "check-stall-healed"]
    assert queue.check_stall(now=1000.0 + 2 * queue.CHECK_STALL_S) is None, "one alert per silence"


def test_a_check_that_starts_ends_the_silence_and_answers_its_alert(stalled):
    aid = queue.check_stall(now=1000.0 + queue.CHECK_STALL_S + 1)
    journal.append("queue", lane="m1", step="1", state="checking", detail="")
    assert queue.check_stall(now=time.time() + 60) is None
    assert any(r["event"] == "alert-answer" and r["id"] == aid for r in journal.read())


def test_no_answering_runner_is_no_check_stall(stalled, monkeypatch):
    monkeypatch.setattr(queue, "RUNNERS", {"m4:~/g": {"runner": "m4:~/g", "reachable": False}})
    assert queue.check_stall(now=1000.0 + queue.CHECK_STALL_S + 1) is None, "every runner down is the runner-down alert's, not this one"


def test_with_no_checking_row_at_all_a_quiet_tick_answers_no_stall_alert(stalled):
    """No `checking` row in the journal: an open stall alert stays open while no check has started."""
    aid = queue.check_stall(now=1000.0 + queue.CHECK_STALL_S + 1)
    _set(False, state="landed")
    journal.append("alert-answer", id="other-1", action="dismiss", ok=True, detail="")  # any later row: the alert is not the last one
    assert queue.check_stall(now=1000.0 + 2 * queue.CHECK_STALL_S) is None
    assert not any(r["event"] == "alert-answer" and r["id"] == aid for r in journal.read()), "no check started: nothing to answer"


def test_a_paused_lanes_done_head_alone_raises_no_check_stall(stalled):
    """A paused lane is never checked: its done head waits for no check, so no silence starts from it (review of #6589)."""
    from fichero_builder import work
    _set(True, state="done", head="h1", entered_at=1000.0)
    assert queue.check_stall(now=1000.0 + queue.CHECK_STALL_S + 1) is None
    assert not [r for r in journal.read() if r["event"] == "alert"]
    assert "stale" not in work.SLOT_WAITING["seg-x"], "a busy slot waiter keeps its place in the gate"


def test_a_train_cleared_done_step_alone_raises_no_check_stall(stalled):
    """A step a train cleared lands without a check again: it waits for no check."""
    _set(False, state="done", head="h1", entered_at=1000.0, train_cleared="train-1")
    assert queue.check_stall(now=1000.0 + queue.CHECK_STALL_S + 1) is None
    assert not [r for r in journal.read() if r["event"] == "alert"]


def test_the_paused_done_alert_names_what_waits_behind_it(st):
    (st / "b2").write_text("brief 2")
    queue.add("m2", "/w/m2", "2", str(st / "b2"), [8])
    _set(True, state="done", head="h1")
    lanes = queue.load()
    lanes[1]["steps"][0].update(state="train", train_wait_land="train-x", train_after=["m1/1"])
    queue.save(lanes)
    fake = Fake()
    fake.procs.ahead_of_origin = lambda lane: True
    queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None)
    (a,) = [r for r in journal.read() if r["event"] == "alert" and "paused with a DONE head" in r["what"]]
    assert "m2/2 wait behind it" in a["what"]
