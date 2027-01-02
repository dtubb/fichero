"""dev-workflows.run.loop-survives (manager 2026-11-03): one lane's exception is that lane's error row, never the loop's
death, and the loop's own detached tree follows origin after each landing so its code is never behind the rules it reads."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import journal, queue, roadmap
from test_queue_verb import Fake, lane, run, steps


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    for n in ("1.1", "1.2"):
        (tmp_path / f"b{n}").write_text(f"brief {n}")
    return tmp_path


def _rows(state_):
    return [r for r in journal.read() if r.get("state") == "lane-error"]


def test_a_chain_that_raises_any_exception_is_an_error_alert_and_the_loop_goes_on(state):
    lane(state)
    fake = Fake()

    def chain(lane_, step, stage):
        raise AttributeError("'list' object has no attribute 'partition'")
    fake.procs.chain = chain
    assert run(fake) == 0, "the loop returned; nothing propagated"
    (row,) = _rows(state)
    assert row["lane"] == "m1" and row["step"] == "1.1" and "AttributeError" in row["detail"] and "Traceback" in row["detail"]
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    assert "AttributeError" in a["what"] and steps()["1.1"]["state"] == "blocked"


def test_a_lane_whose_tick_raises_is_a_row_and_the_other_lanes_still_tick(state, monkeypatch):
    lane(state)
    queue.add("m2", "/w/m2", "2.1", str(state / "b1.1"), [9])
    real, seen = queue.tick_lane, []

    def tick_lane(ln, *a, **k):
        seen.append(ln["id"])
        if ln["id"] == "m1":
            raise TypeError("a bug in this lane's tick")
        return real(ln, *a, **k)
    monkeypatch.setattr(queue, "tick_lane", tick_lane)
    fake, said = Fake(), []
    queue.tick(fake.procs, {}, workers_n=2, push=False, out=said.append)
    assert seen == ["m1", "m2"] and [r["lane"] for r in _rows(state)] == ["m1"] and "TypeError" in _rows(state)[0]["detail"]
    assert any("m1: lane error" in s for s in said) and ("m2", "2.1", 0) in [(x[0], x[1], 0) for x in fake.starts], "m2 started"


RUN_HELPERS = ("reload_rules", "follow_capacity", "check_stall", "machines_tick", "publish_all")
TICK_HELPERS = ("tip_tick", "idle_alert", "park_alert", "held_alert", "disk_floor_alerts", "train_when_due", "daily_when_due", "nightly_when_due",
                "reconcile_when_due", "train_overdue", "uv_prune_when_due", "worker_cli_when_due", "deps_when_due", "gh_watch_when_due", "verify_when_idle")


@pytest.mark.parametrize("name", RUN_HELPERS + TICK_HELPERS)
def test_any_per_tick_helper_that_raises_writes_one_row_and_the_tick_goes_on(state, monkeypatch, name):
    """local.reliable.tick-helpers-are-guarded (#7308; 23 tracebacks and 107 loop exits in loop.log the week to 2026-12-06): a helper
    `run` or `tick` calls outside the per-lane guard that raises writes one row naming it, and the tick still reaches the rest."""
    import inspect

    from fichero_builder import scratch
    assert name in inspect.getsource(queue.run if name in RUN_HELPERS else queue._tick), "the helper is one the loop calls"
    called = []
    for h in RUN_HELPERS + TICK_HELPERS:
        def fake(*a, _h=h, **k):
            called.append(_h)
            if _h == name:
                raise RuntimeError(f"boom in {_h}")
        fake.__name__ = h
        monkeypatch.setattr(queue, h, fake)
    monkeypatch.setattr(scratch, "daily", lambda *a, **k: None)
    monkeypatch.setattr(scratch, "when_idle", lambda *a, **k: None)
    monkeypatch.setattr(roadmap, "order_tick", lambda *a, **k: None)  # no milestones.txt on this tmp root: the build order (#8700) is not what this test checks
    f = Fake()
    f.procs.root = str(state)
    assert queue.run(f.procs, workers_n=1, push=False, once=True, out=lambda s: None, feed_milestones=False) == 0, "the loop returned"
    assert "gh_watch_when_due" in called and "train_when_due" in called, "the tick reached the rest"
    (row,) = [r for r in journal.read() if r.get("state") == "helper-error"]
    assert row["helper"] == name and "boom in" in row["detail"]


def test_the_same_helper_error_three_ticks_running_is_one_alert(state, monkeypatch):
    """local.reliable.tick-helpers-are-guarded: the same exception from the same helper on three ticks in a row is one alert."""
    def idle_alert(*a, **k):
        raise KeyError("paused")
    monkeypatch.setattr(queue, "idle_alert", idle_alert)
    f = Fake()
    for _ in range(4):
        queue.tick(f.procs, {}, workers_n=1, push=False, out=lambda s: None)
    assert len([r for r in journal.read() if r.get("state") == "helper-error"]) == 4
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    assert "idle_alert" in a["what"] and "KeyError" in a["what"]


def _git(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def test_the_loops_detached_clean_tree_follows_origin_and_a_branch_or_a_dirty_tree_is_left(state):
    origin, seed, live = state / "origin.git", state / "seed", state / "live"
    _git(state, "init", "-q", "--bare", "-b", "integration", str(origin))
    _git(state, "clone", "-q", str(origin), str(seed))
    (seed / "f").write_text("1\n")
    _git(seed, "add", "f"), _git(seed, "commit", "-qm", "one"), _git(seed, "push", "-q", "origin", "HEAD:integration")
    _git(state, "clone", "-q", str(origin), str(live))
    _git(live, "checkout", "-q", "--detach")
    (seed / "f").write_text("2\n")
    _git(seed, "commit", "-qam", "two"), _git(seed, "push", "-q", "origin", "HEAD:integration")
    new = _git(seed, "rev-parse", "HEAD")
    git = ["git", "-C", str(live)]
    assert queue.refresh_live(live, "integration", git=git) == f"moved to {new[:9]}" and _git(live, "rev-parse", "HEAD") == new
    assert queue.DRAIN[0] is True, "no chain starts on the old code before the re-exec (2026-11-04)"
    queue.DRAIN[0] = False
    assert [r["state"] for r in journal.read() if r["event"] == "loop"] == ["live-tree"]
    (seed / "g").write_text("g\n")  # a hot patch of f rides a landing that leaves f alone (manager 2026-11-07 21:37)
    _git(seed, "add", "g"), _git(seed, "commit", "-qm", "three"), _git(seed, "push", "-q", "origin", "HEAD:integration")
    (live / "f").write_text("local\n")
    three = _git(seed, "rev-parse", "HEAD")
    assert queue.refresh_live(live, "integration", git=git) == f"moved to {three[:9]}, carrying the hot patch of f"
    assert (live / "g").read_text() == "g\n" and (live / "f").read_text() == "local\n", "the new data is there, the patch kept"
    queue.DRAIN[0] = False
    (seed / "f").write_text("4\n")  # a landing that changes the patched file: left, said
    _git(seed, "commit", "-qam", "four"), _git(seed, "push", "-q", "origin", "HEAD:integration")
    assert queue.refresh_live(live, "integration", git=git) == "dirty: left" and _git(live, "rev-parse", "HEAD") == three
    assert "changes the hot-patched f" in [r for r in journal.read() if r["event"] == "loop"][-1]["detail"]
    _git(live, "checkout", "-q", "--", "f"), _git(live, "checkout", "-q", "-b", "mine")
    assert queue.refresh_live(live, "integration", git=git) == "on a branch: left"



def test_a_step_blocked_by_rules_newer_than_its_code_is_retried_once_when_the_loop_starts_current(state):
    """Manager 2026-11-04 (10:16-10:50): three chains started on the old code after a landing added harness.toml keys, blocked on
    'unknown keys', and stayed blocked after the re-exec until a person retried them."""
    queue.add("ext", "/w/ext", "b1", str(state / "b1.1"), [7], kind="external")
    queue.add("w1", "/w/w1", "1.1", str(state / "b1.1"), [8])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", head="a" * 40, why="ValueError: harness.toml [check]: unknown keys ['generated']")
    lanes[1]["steps"][0].update(state="blocked", why="red at pytest")
    queue.save(lanes)
    assert queue.retry_rules_blocked(lambda s: None) == ["ext"]
    rows = [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "rules-retry"]
    assert [r["lane"] for r in rows] == ["ext"], "only the rules-newer block, never a real red"
    assert queue.load()[0]["steps"][0]["state"] == "done" and queue.load()[1]["steps"][0]["state"] == "blocked"
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", why="the check could not run: rules file refused: harness.toml: unknown keys")
    queue.save(lanes)
    assert queue.retry_rules_blocked(lambda s: None) == [], "once per head: a second block on the same head stays"
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", head="b" * 40, why="REFUSED: the rules file cannot run the loop: x")
    queue.save(lanes)
    assert queue.retry_rules_blocked(lambda s: None) == [], "only the two spec'd reasons (review -89)"



def test_the_loop_retries_rules_blocked_steps_when_it_starts(state, monkeypatch):
    called = []
    monkeypatch.setattr(queue, "retry_rules_blocked", lambda out=print: called.append(True) or [])
    (state / "s").mkdir(parents=True, exist_ok=True)
    queue.run(Fake().procs, workers_n=1, push=False, once=True, heartbeat=True, out=lambda s: None)
    assert called == [True], "a heartbeat loop (the verb, a re-exec included) retries them at its start"



def test_the_loop_records_its_own_checkout_as_the_live_root_when_it_starts(state, monkeypatch):
    """Review -92: presubmit's pinned copy is <state>/live-root; the loop writes it at its start."""
    monkeypatch.setattr(queue, "retry_rules_blocked", lambda out=print: [])
    (state / "s").mkdir(parents=True, exist_ok=True)
    procs = Fake().procs
    procs.root = str(state)
    queue.run(procs, workers_n=1, push=False, once=True, heartbeat=True, out=lambda s: None)
    assert (journal.STATE / "live-root").read_text().strip() == str(state.resolve())


def test_a_rules_edit_changes_the_rules_mark_and_never_the_code_mark(state):
    """#6466, narrowed by #6589, then #7762: a rule the loop reads once (here `[check]`) is in the rules mark, so its edit makes the
    loop read the rules again in place; the code mark, the only one that re-execs, ignores harness.toml."""
    (state / "harness.toml").write_text("[check]\nauto = false\n")
    before, code = queue.rules_mark(state), queue.code_mark(state)
    assert before == queue.rules_mark(state), "a stable mark between ticks"
    (state / "harness.toml").write_text("[check]\nauto = true\n")
    assert queue.rules_mark(state) != before
    assert queue.code_mark(state) == code, "a rules edit alone is no code change"
    assert queue.code_mark() == queue.code_mark(), "no root: the package alone, as before"


def test_an_edit_to_the_per_tick_loop_keys_leaves_the_rules_mark_alone(state):
    """#6589: `only`, `dispatch`, `rounds`, `blocked_hours`, `approved_pinned` are read at every tick, so editing them re-reads nothing
    more; `[loop].tell` is read once, so it changes the rules mark."""
    (state / "harness.toml").write_text("[loop]\nonly = []\ntell = 'a'\n")
    before = queue.rules_mark(state)
    (state / "harness.toml").write_text("[loop]\nonly = ['x']\ndispatch = ['y']\ntell = 'a'\n")
    assert queue.rules_mark(state) == before
    (state / "harness.toml").write_text("[loop]\nonly = ['x']\ntell = 'b'\n")
    assert queue.rules_mark(state) != before


def test_a_rules_only_edit_starts_no_drain_and_no_re_exec_and_the_rules_are_read_again(state, monkeypatch):
    """#7762 (2026-12-15: a harness.toml edit drained the loop for 793 s behind live sessions): the edit is read in place."""
    (state / "harness.toml").write_text("[check]\nparallel = 1\n")
    fake = Fake()
    fake.procs.root = str(state)
    execs, reread, drains = [], [], []
    monkeypatch.setattr(queue, "reexec", lambda: execs.append(1))
    monkeypatch.setattr(queue, "reread_rules", lambda procs, root: reread.append(root))
    monkeypatch.setattr(queue, "follow_due", lambda: False)
    from fichero_builder import builder_suite  # its threads ran the real suite on this tmp root and journaled after the teardown
    monkeypatch.setattr(builder_suite, "tick", lambda root: None)
    monkeypatch.setattr(roadmap, "order_tick", lambda *a, **k: None)  # no milestones.txt on this tmp root: the build order (#8700) is not what this test checks
    n = []

    def sleep(s):
        n.append(1)
        drains.append(queue.DRAIN[0])
        if len(n) == 1:
            (state / "harness.toml").write_text("[check]\nparallel = 2\n")
        if len(n) > 3:
            raise SystemExit
    fake.procs.sleep = sleep
    with pytest.raises(SystemExit):
        queue.run(fake.procs, workers_n=1, push=False, forever=True, heartbeat=True, out=lambda s: None)
    assert reread == [str(state)] and execs == [] and not any(drains), "read again once, no drain, no re-exec"
    assert [r["helper"] for r in journal.read() if r.get("state") == "helper-error"] == [], "no helper ran the real suite on this tmp root"


def test_reread_rules_swaps_the_procs_fields_and_a_bad_file_keeps_them(state, monkeypatch):
    fake = Fake()
    old_start = fake.procs.start
    new = Fake().procs
    new.workroot = "/new/work"
    monkeypatch.setattr(queue, "real_procs", lambda root: new)
    queue.reread_rules(fake.procs, state)
    assert fake.procs.workroot == "/new/work" and fake.procs.start is new.start and fake.procs.start is not old_start

    def bad(root):
        raise ValueError("[check] does not load")
    monkeypatch.setattr(queue, "real_procs", bad)
    queue.reread_rules(fake.procs, state)
    assert fake.procs.workroot == "/new/work"
    assert [r["state"] for r in journal.read() if r["event"] == "loop"] == ["rules-reread", "rules-reread-refused"]


def test_a_code_change_with_a_live_session_re_execs_within_the_grace_not_after_it_ends(state, monkeypatch):
    """#7762: with [loop].drain_grace_s the drain past the grace re-execs although a worker session and a running chain are live."""
    import time
    import types
    busy = types.SimpleNamespace(done=lambda: False)
    marks = iter([("a",), ("a",)])
    monkeypatch.setattr(queue, "code_mark", lambda root="": next(marks, ("b",)))
    monkeypatch.setattr(queue, "follow_due", lambda: False)
    monkeypatch.setattr(queue, "DRAIN_GRACE_S", [0.0])
    monkeypatch.setattr(queue, "DRAIN_SINCE", [0.0])
    execs = []
    monkeypatch.setattr(queue, "reexec", lambda: execs.append(1))
    lane(state)
    fake = Fake()
    fake.procs.sleep = lambda s: (_ for _ in ()).throw(SystemExit) if execs else None
    chains_seen = []
    real_tick = queue.tick

    def tick(procs, handles, **kw):
        handles["m1"] = types.SimpleNamespace(poll=lambda: None)  # a live worker session
        kw["chains"]["m1"] = busy  # and a chain that never ends
        chains_seen.append(1)
        return real_tick(procs, handles, **kw)
    monkeypatch.setattr(queue, "tick", tick)
    with pytest.raises(SystemExit):
        queue.run(fake.procs, workers_n=1, push=False, forever=True, heartbeat=True, out=lambda s: None)
    assert execs == [1] and time.time() - queue.DRAIN_SINCE[0] < 60
    (r,) = [r for r in journal.read() if r["event"] == "loop" and r.get("state") == "restarted"]
    assert r["cut"] == ["m1"]


def test_ten_ticks_past_the_drain_limit_write_one_row_a_lane_and_head_and_the_loop_re_execs_after_the_running_chain(state, monkeypatch):
    """#6589 local.run.drain-expired-one-row: past DRAIN_MAX_S no chain starts, one `drain-expired` row a lane and head, and
    restart_due is true at the first tick with no chain running while a second batch still waits."""
    import time
    from concurrent.futures import ThreadPoolExecutor

    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    queue.add("ext2", "/w/ext2", "1.2", str(state / "b1.2"), [8], kind="external")
    fake = Fake()
    from fichero_builder import __main__ as cli
    monkeypatch.setattr(cli, "_done_swift_gate", lambda root, sha, repo: None)  # no repo at /w/ext: the done's Swift gate (#8956) is not what this test checks
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    assert cli.main(["done", "ext2", "def456", "--state", str(journal.STATE)]) == 0
    pool = ThreadPoolExecutor(max_workers=2)
    running = pool.submit(time.sleep, 30)  # a chain of another lane is in flight
    chains = {"pool": pool, "other": running}
    queue.DRAIN[0] = True
    queue.DRAIN_SINCE[0] = time.time() - queue.DRAIN_MAX_S - 1
    try:
        for _ in range(10):
            queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert set(chains) == {"pool", "other"}, "no chain started on the old code"
        rows = [(r["lane"], r["step"]) for r in journal.read() if r.get("state") == "drain-expired"]
        assert sorted(rows) == [("ext", "1.1"), ("ext2", "1.2")], "one row a lane and head, not one a tick"
        mark = ("old",)
        assert not queue.restart_due(mark, state, chains), "the running chain holds the re-exec"
        running.cancel()
        chains["other"] = type("Done", (), {"done": lambda self: True})()
        assert queue.restart_due(mark, state, chains), "the first tick with no chain running re-execs"
    finally:
        queue.DRAIN[0] = False
        queue.DRAIN_SINCE[0] = 0.0
        pool.shutdown(wait=False, cancel_futures=True)


def test_a_drain_past_the_limit_raises_one_alert_naming_what_is_alive_and_a_second_tick_raises_no_second(state, monkeypatch):
    """A rules or code edit that holds every check for DRAIN_MAX_S is seen as an alert (2026-12-04: 106 minutes of journal rows only)."""
    import time
    from concurrent.futures import ThreadPoolExecutor

    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    fake = Fake()
    from fichero_builder import __main__ as cli
    monkeypatch.setattr(cli, "_done_swift_gate", lambda root, sha, repo: None)  # no repo at /w/ext: the done's Swift gate (#8956) is not what this test checks
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    pool = ThreadPoolExecutor(max_workers=2)
    chains = {"pool": pool, "other": pool.submit(time.sleep, 30)}
    queue.DRAIN[0] = True
    queue.DRAIN_SINCE[0] = time.time() - queue.DRAIN_MAX_S - 1
    try:
        for _ in range(3):
            queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        alerts = [r for r in journal.read() if r.get("event") == "alert" and r.get("step") == "drain-stalled"]
        assert len(alerts) == 1, "one alert for the drain spell, not one a tick"
        assert "other" in alerts[0]["what"] and "re-exec" in alerts[0]["what"]
    finally:
        queue.DRAIN[0] = False
        queue.DRAIN_SINCE[0] = 0.0
        pool.shutdown(wait=False, cancel_futures=True)


def test_a_drain_past_its_bound_with_a_train_running_re_execs_and_the_train_is_cut(state, monkeypatch):
    """#8719 local.reliable.drain-is-bounded: a `[check]` edit with a train running re-execs once the drain is past DRAIN_MAX_S,
    and the running train is cut (INTERRUPT: it ends `interrupted`, and its record resumes after the restart)."""
    import threading
    import time
    from fichero_builder import train
    stop = threading.Event()
    t = threading.Thread(target=stop.wait)
    t.start()
    monkeypatch.setattr(queue, "TRAIN_THREAD", [t])
    monkeypatch.setattr(train, "INTERRUPT", threading.Event())
    try:
        queue.DRAIN_SINCE[0] = time.time() - queue.DRAIN_MAX_S + 60
        assert not queue.restart_due(("old",), state, {}), "under the bound the running train holds the re-exec"
        queue.DRAIN_SINCE[0] = time.time() - queue.DRAIN_MAX_S - 1
        assert queue.restart_due(("old",), state, {}), "past the bound the re-exec does not wait for the train"
        queue.reexec_wait.cut_train(queue.DRAIN_SINCE[0], queue.DRAIN_MAX_S, queue.train_running())
        assert train.INTERRUPT.is_set(), "the running train is cut: it ends interrupted"
    finally:
        stop.set()
        t.join()
        queue.DRAIN_SINCE[0] = 0.0


def test_no_second_train_starts_during_a_drain_while_one_runs_and_the_re_exec_is_due_after_it_ends(state, monkeypatch):
    import threading
    stop = threading.Event()
    t = threading.Thread(target=stop.wait)
    t.start()
    monkeypatch.setattr(queue, "TRAIN_THREAD", [t])
    monkeypatch.setattr(queue, "DRAIN", [True])
    monkeypatch.setattr(queue, "train_on", lambda procs: True)
    monkeypatch.setattr(queue, "_train_memory", lambda: pytest.fail("a train start was tried during a drain"))
    try:
        queue.train_when_due(Fake().procs, None)
        assert not queue.restart_due(("old",), state, {}), "the running train holds the re-exec"
    finally:
        stop.set()
        t.join()
    assert queue.restart_due(("old",), state, {}), "after the train ends the re-exec is due"


def test_a_retry_of_a_done_step_with_no_check_behind_it_during_a_drain_is_not_sent_to_a_session(state, monkeypatch):
    from test_loop import lane as mk_lane
    mk_lane(state)
    lanes = queue.load()
    s = lanes[0]["steps"][0]
    s.update(state="done", head="")
    s.pop("checked_head", None)
    queue.save(lanes)
    aid = queue.alert("m1", s["step"], "no check behind it", "/e", ["retry"])
    monkeypatch.setattr(queue, "DRAIN", [True])
    assert queue.answer(aid, "retry")[0] == 0
    assert queue.load()[0]["steps"][0]["state"] == "done", "no session while the drain starts no check"
    assert "draining" in [r for r in journal.read() if r.get("state") == "retry"][-1]["detail"]
    monkeypatch.setattr(queue, "DRAIN", [False])
    aid = queue.alert("m1", s["step"], "no check behind it", "/e", ["retry"])
    assert queue.answer(aid, "retry")[0] == 0
    assert queue.load()[0]["steps"][0]["state"] == "queued", "without a drain the old path stands"


def test_a_send_back_of_a_done_step_during_a_drain_still_goes_to_a_session(state, monkeypatch):
    from test_loop import lane as mk_lane
    mk_lane(state)
    lanes = queue.load()
    s = lanes[0]["steps"][0]
    s.update(state="done", head="")
    s.pop("checked_head", None)
    queue.save(lanes)
    aid = queue.alert("m1", s["step"], "the manager wants it changed", "/e", ["send-back"])
    monkeypatch.setattr(queue, "DRAIN", [True])
    assert queue.answer(aid, "send-back", text="change it")[0] == 0
    assert queue.load()[0]["steps"][0]["state"] == "queued", "only a retry stays done during a drain"


NEWER = ("harness.toml [check]: unknown keys ['runner_hours', 'slots_min']: a NEWER builder knows them (the package beside these rules, "
         "/p/fichero_builder, declares them), so this process runs older code than its pinned rules")


def test_follow_before_refuse_a_chain_that_reads_newer_rules_follows_and_the_step_keeps_its_state(state, monkeypatch):
    """local.safe.follow-before-refuse (#7762; 2026-12-14 20:3x: 15 lane-error rows, 8 steps blocked for a minute): with the key on,
    a check that meets rules the landed code knows follows once and refuses nothing: no lane-error, no block, no alert; the step waits
    in `done` for the new process, which checks it."""
    lane(state)
    fake = Fake()
    fake.procs.root = str(state)
    real, calls, follows = fake.procs.chain, [], []

    def chain(lane_, step, stage):
        calls.append(step["step"])
        if len(calls) == 1:
            stage("checking")
            raise ValueError(NEWER)
        return real(lane_, step, stage)
    fake.procs.chain = chain
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [True])
    monkeypatch.setattr(queue, "FOLLOWED", [False])
    monkeypatch.setattr(queue, "_follow_now", lambda root, why="": follows.append(why) or "followed abc1234")
    monkeypatch.setattr(queue, "count_slots", lambda *a, **k: 0)
    monkeypatch.setattr(roadmap, "order_tick", lambda *a, **k: None)  # no milestones.txt on this tmp root: the build order (#8700) is not what this test checks
    assert run(fake) == 0
    assert follows == ["rules-newer"], "one follow, at once"
    assert not _rows(state) and not [r for r in journal.read() if r["event"] == "alert"], "no lane-error, no alert"
    assert "blocked" not in [r.get("state") for r in journal.read() if r["event"] == "queue"], "no blocked step"
    assert calls[:2] == ["1.1", "1.1"], "the same step is checked again (here by the same process; live, by the re-exec'd one)"


def test_follow_before_refuse_off_or_a_key_no_code_knows_refuses_as_today(state, monkeypatch):
    monkeypatch.setattr(queue, "FOLLOWED", [False])
    monkeypatch.setattr(queue, "_follow_now", lambda root, why="": "followed abc1234")
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [False])
    assert not queue.rules_newer_follow(ValueError(NEWER), str(state)), "the key unset: today"
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [True])
    assert not queue.rules_newer_follow(ValueError("harness.toml [check]: unknown keys ['nobody_knows']"), str(state)), "a real error"
    assert queue.rules_newer_follow(ValueError(NEWER), str(state))
    monkeypatch.setattr(queue, "_follow_now", lambda root, why="": "")
    monkeypatch.setattr(queue, "FOLLOWED", [False])
    assert not queue.rules_newer_follow(ValueError(NEWER), str(state)), "no follow happened (follow_landed off, a dirty checkout): refuse as today"


def test_follow_before_refuse_keeps_the_slot_count_and_writes_no_slots_row(state, monkeypatch):
    from fichero_builder import check_tool, work

    def load(root):
        raise ValueError(NEWER)
    monkeypatch.setattr(check_tool, "pinned_root", lambda r: r)
    monkeypatch.setattr(check_tool, "load", load)
    monkeypatch.setattr(work, "SLOTS", [3])
    monkeypatch.setattr(queue, "SLOT_WHY", [None])
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [True])
    monkeypatch.setattr(queue, "FOLLOWED", [True])
    assert queue.count_slots(str(state)) == 3
    assert not [r for r in journal.read() if r["event"] == "slots"], "no slots-cfg-refused row"
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [False])
    assert queue.count_slots(str(state)) == 3
    assert [r["state"] for r in journal.read() if r["event"] == "slots"] == ["slots-cfg-refused"], "the key off: today's row"


def test_drain_grace_the_re_exec_comes_at_the_grace_with_chains_that_never_all_end(state, monkeypatch):
    """local.safe.drain-has-a-short-clock: with [loop].drain_grace_s, running chains hold the re-exec only until the grace; unset,
    they hold it as today (the 900 s cap only stops new chains)."""
    import time
    import types
    busy = types.SimpleNamespace(done=lambda: False)
    chains = {"pool": object(), "a": busy, "b": busy}
    mark = ("old",)
    monkeypatch.setattr(queue, "DRAIN_SINCE", [time.time() - 121])
    monkeypatch.setattr(queue, "DRAIN_GRACE_S", [None])
    assert not queue.restart_due(mark, state, chains), "unset: today's wait for no chain running"
    monkeypatch.setattr(queue, "DRAIN_GRACE_S", [120.0])
    assert queue.restart_due(mark, state, chains), "past the grace: at once, two chains cut"
    monkeypatch.setattr(queue, "DRAIN_SINCE", [time.time() - 30])
    assert not queue.restart_due(mark, state, chains), "under the grace: the chains hold it"
    apply = dict(drain_grace_s=120)
    queue.apply_loop_cfg(apply)
    assert queue.DRAIN_GRACE_S[0] == 120.0
    queue.apply_loop_cfg({})
    assert queue.DRAIN_GRACE_S[0] is None


def test_drain_grace_under_the_grace_a_queued_check_still_starts(state, monkeypatch):
    import time
    from concurrent.futures import ThreadPoolExecutor

    queue.add("ext", "/w/ext", "1.1", str(state / "b1.1"), [7], kind="external")
    fake = Fake()
    from fichero_builder import __main__ as cli
    monkeypatch.setattr(cli, "_done_swift_gate", lambda root, sha, repo: None)  # no repo at /w/ext: the done's Swift gate (#8956) is not what this test checks
    assert cli.main(["done", "ext", "abc123", "--state", str(journal.STATE)]) == 0
    pool = ThreadPoolExecutor(max_workers=2)
    chains = {"pool": pool}
    monkeypatch.setattr(queue, "DRAIN", [True])
    monkeypatch.setattr(queue, "DRAIN_GRACE_S", [120.0])
    monkeypatch.setattr(queue, "DRAIN_SINCE", [time.time() - 10])
    try:
        queue.tick(fake.procs, {}, workers_n=1, push=True, out=lambda s: None, chains=chains)
        assert "ext" in chains, "under the grace the queued check starts"
        assert not [r for r in journal.read() if r.get("state") in ("drain-held", "drain-expired")]
    finally:
        pool.shutdown(wait=True, cancel_futures=True)


def test_the_jail_window_nudge_retries_enter_while_a_collapsed_paste_is_unsent(state, monkeypatch):
    """#8014: queue.nudge on the jail-window path used to send the text and one Enter with no check."""
    import types
    calls, boxes = [], iter(["❯ [Pasted text #2 +12 lines]", "❯ "])
    j = types.SimpleNamespace(user="w", sudo="sudo")

    def tmux(jail_, *a):
        calls.append(a)
        if a[0] == "list-windows":
            return "@1\tlane-x\tclaude\n"
        return next(boxes) if a[0] == "capture-pane" else ""
    monkeypatch.setattr(queue.jail, "load", lambda root: j)
    monkeypatch.setattr(queue, "tmux_as_worker", tmux)
    monkeypatch.setattr(queue.time, "sleep", lambda s: None)
    from fichero_builder import watchdog
    got = {}
    monkeypatch.setattr(watchdog, "check", lambda lanes, rows, now, **kw: got.update(kw) or [])
    queue.real_watchdog(state, lambda lane: None, lambda lane, text: "")([])
    assert got["nudge"]({"id": "lane-x"}, "go on") == ""
    assert [c[-1] for c in calls if c[0] == "send-keys"] == ["go on", "Enter", "Enter"], "Enter again while the paste is unsent"


def test_a_check_held_for_the_drain_keeps_its_place_and_its_fix_round(state, monkeypatch):
    """#8091 (manager 2026-12-18): a chain that waited for a ladder slot into a drain starts no ladder on the old code. Its step goes
    back to `done` and is checked again on the new code: no round counted, no red, no block, no alert."""
    lane(state)
    lanes = queue.load()
    lanes[0]["steps"][0]["rounds"] = 1
    queue.save(lanes)
    fake = Fake()
    real, calls = fake.procs.chain, []

    def chain(lane_, step, stage):
        calls.append(step["step"])
        if len(calls) == 1:
            stage("checking")
            return {"ok": False, "kind": "drain-held", "why": "new code on disk: the check waits for the loop's re-exec", "findings": "", "evidence": ""}
        return real(lane_, step, stage)
    fake.procs.chain = chain
    monkeypatch.setattr(queue, "count_slots", lambda *a, **k: 0)
    assert run(fake) == 0
    assert calls[:2] == ["1.1", "1.1"], "the same step is checked again"
    assert queue.load()[0]["steps"][0].get("rounds") == 1, "the held check is no fix round"
    assert not _rows(state) and not [r for r in journal.read() if r["event"] == "alert"]
    assert "blocked" not in [r.get("state") for r in journal.read() if r["event"] == "queue"]


def test_a_ladder_does_not_start_while_the_loop_drains(monkeypatch):
    from fichero_builder import work
    monkeypatch.setattr(queue, "DRAIN", [True])
    assert work.DRAINING[0]() is True
    monkeypatch.setattr(queue, "DRAIN", [False])
    assert work.DRAINING[0]() is False


def test_a_workers_change_in_harness_toml_is_used_by_the_next_tick_without_a_restart(state, monkeypatch):
    """#8702: [queue].workers was read once at loop start, so raising it cost a graceful stop of up to 600 s. Each tick reads it again."""
    (state / "harness.toml").write_text("[queue]\nworkers = 2\n")
    seen = []

    def tick(procs, handles, *, workers_n, push, out=print, chains=None):
        seen.append(workers_n)
        if len(seen) == 1:  # the owner raises the count while the first tick runs
            (state / "harness.toml").write_text("[queue]\nworkers = 5\n")
            return True
        return False
    monkeypatch.setattr(queue, "tick", tick)
    fake = Fake()
    fake.procs.root = str(state)
    queue.run(fake.procs, workers_n=2, push=False, out=lambda s: None)
    assert seen == [2, 5], "the second tick runs with the count the file now holds"


def _lanes_run(state, monkeypatch, start, then):
    """Runs two ticks; the owner edits [loop].lanes during the first. Returns (lanes the pool held, slots) per tick."""
    (state / "harness.toml").write_text(f"[loop]\nlanes = {start}\n")
    seen = []

    def tick(procs, handles, *, workers_n, push, out=print, chains=None):
        seen.append((chains["pool"]._max_workers, workers_n))
        if len(seen) == 1:
            (state / "harness.toml").write_text(f"[loop]\nlanes = {then}\n")
            return True
        return False
    monkeypatch.setattr(queue, "tick", tick)
    fake = Fake()
    fake.procs.root = str(state)
    queue.run(fake.procs, workers_n=start, push=False, lanes_n=start, out=lambda s: None)
    return seen


def test_raising_loop_lanes_grows_the_pool_at_the_next_tick(state, monkeypatch):
    """#8702 owner ruling: [loop].lanes resizes the pool mid-run; growing starts new slots at the next tick."""
    assert _lanes_run(state, monkeypatch, 2, 4) == [(2, 2), (4, 4)]


def test_lowering_loop_lanes_starts_nothing_above_the_cap_and_leaves_running_steps(state, monkeypatch):
    """Shrinking lets the running chains finish: the cap drops, the chain gate (`free = cap - running`) starts no new one above it."""
    assert _lanes_run(state, monkeypatch, 4, 2) == [(4, 4), (2, 2)]


@pytest.mark.parametrize("toml", ["[loop]\nlanes = [2]\n", "[loop]\nlanes = 'x'\n", "loop = 3\n", "[loop\n"])
def test_a_lanes_value_that_is_not_a_count_keeps_the_last_count_and_is_a_row(state, toml):
    """#8702: a file that does not parse, or holds a wrong type, never kills the loop: the last count stays, one `lanes-refused` row."""
    from fichero_builder import worker_count
    (state / "harness.toml").write_text(toml)
    assert worker_count.live_lanes(str(state), 3) == 3
    assert [r for r in journal.read() if r.get("state") == "lanes-refused"]


def test_a_workers_value_of_the_wrong_type_keeps_the_last_count(state):
    from fichero_builder import worker_count
    (state / "harness.toml").write_text("[queue]\nworkers = [2]\n")
    assert worker_count.live(str(state), 2, 7) == 7
    assert [r for r in journal.read() if r.get("state") == "workers-refused"]


def test_a_lanes_flag_keeps_its_count_over_the_file_at_every_tick(state):
    """#8702 review: `--lanes 4` with `[loop].lanes = 2` in the file stays 4; without the flag the file wins."""
    from fichero_builder import worker_count
    (state / "harness.toml").write_text("[loop]\nlanes = 2\n")
    assert worker_count.tick(str(state), None, 4, 4, lanes_flag=True)[0] == 4
    assert worker_count.tick(str(state), None, 4, 4)[0] == 2


@pytest.mark.parametrize("argv, flag, n", [(["--lanes", "4"], True, 4), ([], False, 1)])
def test_queue_run_passes_whether_lanes_was_given_so_a_flag_keeps_its_count(state, monkeypatch, argv, flag, n):
    """#8702 review: `queue run --lanes 4` with `[loop].lanes = 2` in the file stays 4; with no flag the file may resize."""
    from fichero_builder import __main__ as cli
    seen = {}
    monkeypatch.setattr(queue, "real_procs", lambda root: Fake().procs)
    monkeypatch.setattr(queue, "worker_slots", lambda root, lanes: lanes)
    monkeypatch.setattr(queue, "run", lambda procs, **k: seen.update(k) or 0)
    assert cli.main(["queue", "run", "--once", "--root", str(state), *argv]) == 0
    assert (seen["lanes_flag"], seen["lanes_n"]) == (flag, n)
