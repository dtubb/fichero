"""local.train.*: the queue holds green steps in state `train`, runs one train over them, lands the cleared ones in order and
sends the culprit or the conflicting step back. Processes are fakes."""
from __future__ import annotations

import subprocess
import json
import time
import types

import pytest

from fichero_builder import area_trains, check_tool, ci, journal, lane_priority, queue, queue_after, train, train_areas, train_rebase, work
from test_queue_verb import Fake


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n')
    clock = Clock()
    monkeypatch.setattr(queue, "_now", clock)
    monkeypatch.setattr(queue, "TRAIN", [train.Cfg()])
    monkeypatch.setattr(queue, "TRAIN_SIZE", [0])
    monkeypatch.setattr(queue, "RECENT", [])
    monkeypatch.setattr(queue, "MEMORY_READ", [False])
    monkeypatch.setattr(queue, "CYCLES_SEEN", set())
    monkeypatch.setattr(queue, "GATE", {})  # a train's gate list outlives the test that set it
    monkeypatch.setattr(area_trains, "RESTARTED", {})
    monkeypatch.setattr(area_trains, "MOVED", {}, raising=False)
    monkeypatch.setattr(train, "CANCEL", {})  # a timed-out train's cancel flag is keyed by an id the fake clock repeats
    for name, empty in (("GATHER_DUE", {}), ("GATHER_TOLD", [0.0]), ("AREA_MEM", {}), ("AREA_SKIPS", {}), ("LAST_AREA", [""]), ("FIRST_AREA", [""]), ("STUCK_TOLD", [""])):
        monkeypatch.setattr(queue, name, empty)
    return tmp_path, clock


@pytest.fixture
def state_rules(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[models]\nproviders = ["claude-code"]\n'
                                           'builder = { provider = "claude-code", model = "sonnet" }\nreviewer = { provider = "claude-code", model = "opus" }\n')
    return tmp_path


class Trained:
    """A fake loop with one single-step lane per name; `bad` heads fail swift-tests, `conflict` heads do not merge."""

    def __init__(self, tmp, clock, names, bad=(), conflict=(), cfg=None):
        for n in names:
            (tmp / f"b{n}").write_text(f"brief {n}")
            queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
        queue.TRAIN[0] = cfg or train.Cfg()
        self.fake, self.bad, self.conflict, self.rungs, self.trains, self.areas = Fake(), set(bad), set(conflict), [], [], []
        self.fake.procs.train_run = self.run_train
        self.resumes = []
        self.fake.procs.sleep = lambda s: setattr(clock, "t", clock.t + 600)  # ten minutes a tick
        self.fake.chain = self.chain
        self.fake.procs.chain = self.chain

    def chain(self, lane, step, stage):
        stage("checking"), stage("reviewing")
        head = "h" + step["step"]
        if head in self.bad and any("merge train" in m for m in self.fake.sent):  # a sent-back step is fixed at a NEW head (local.train.sent-back-keeps-its-finding)
            head += "x"
        return {"ok": True, "head": head, "why": "", "findings": ""}

    def merge(self, heads):
        return "+".join(h for h in heads if h not in self.conflict), {h: f"conflict in {h}" for h in heads if h in self.conflict}

    def rung(self, name, cand):
        self.rungs.append((name, cand))
        fixed = any("merge train" in m for m in self.fake.sent)  # the worker fixed the culprit once it was told
        hit = [h for h in cand.split("+") if h in self.bad and name == "swift-tests" and not fixed]
        return not hit, f"{name} failed: {hit}" if hit else "ok"

    def run_train(self, spec, tid, area=None, resume=None, **kw):
        self.trains.append([x["key"] for x in spec])
        self.areas.append(area)
        self.resumes.append(resume)
        passed = {}  # the rows the run reports as passed: a train a landing cancelled restarts with the unreached ones (#8567, as queue.train_run)
        res = train.run_train(spec, merge=self.merge, rung=self.rung, rungs_for=lambda hs: ["build", "swift-tests", "unit"], tid=tid, resume=resume,
                              on_progress=lambda kind, value: passed.__setitem__(value["name"], value) if kind == "passed" else None)
        return train_rebase.restart_on_tip(res, tid, [x["head"] for x in spec], passed, lambda: (self.merge, self.rung),
                                           lambda r: self.run_train(spec, tid, area=area, resume=r))

    def go(self, n=4):
        return queue.run(self.fake.procs, workers_n=n, push=True, out=lambda s: None)


def states():
    return {x["id"]: x["steps"][0]["state"] for x in queue.load()}


def landed_rows():
    return [r for r in journal.read() if r["event"] == "queue" and r.get("state") == "landed"]


def test_four_green_steps_land_together_after_one_swift_run(world):
    t = Trained(*world, ["1", "2", "3", "4"])
    assert t.go() == 0
    assert set(states().values()) == {"landed"}
    assert [h for h, _p in t.fake.landed_calls] == ["h1", "h2", "h3", "h4"], "in the order they entered the train"
    assert [n for n, _c in t.rungs] == ["build", "swift-tests", "unit"], "each rung once for the four steps"
    assert len(t.trains) == 1 and t.trains[0] == ["l1/1", "l2/2", "l3/3", "l4/4"]
    (row,) = [r for r in journal.read() if r["event"] == "train"]
    assert row["steps"] == t.trains[0] and row["result"] == "green" and row["candidate"] == "h1+h2+h3+h4" and row["rungs"]
    assert all(row["id"] in r["detail"] for r in landed_rows()) and len(landed_rows()) == 4, "one row per step naming the train"


def test_a_red_train_of_four_lands_three_and_sends_the_culprit_back(world):
    t = Trained(*world, ["1", "2", "3", "4"], bad={"h3"})
    t.go()
    assert [h for h, _p in t.fake.landed_calls[:3]] == ["h1", "h2", "h4"]
    (row,) = [r for r in journal.read() if r["event"] == "train" and r["result"] == "red"]
    assert row["landed"] == ["l1/1", "l2/2", "l4/4"] and list(row["back"]) == ["l3/3"] and row["extra_runs"] <= 3 and row["bisect"]
    told = [m for m in t.fake.sent if "swift-tests failed" in m]
    assert told and "DONE <short sha" in told[0], "the culprit's lane got the failing output as its fix brief"
    assert queue.load()[2]["steps"][0]["rounds"] == 1
    assert t.fake.landed_calls[-1][0] == "h3x", "fixed, it waited for the next train (max_wait) and landed"
    assert len([r for r in journal.read() if r["event"] == "train"]) == 2


def test_a_merge_conflict_drops_one_step_and_the_train_goes_on(world):
    t = Trained(*world, ["1", "2", "3", "4"], conflict={"h2"})
    t.go()
    first = [r for r in journal.read() if r["event"] == "train"][0]
    assert first["landed"] == ["l1/1", "l3/3", "l4/4"] and list(first["back"]) == ["l2/2"] and first["candidate"] == "h1+h3+h4"
    assert [h for h, _p in t.fake.landed_calls[:3]] == ["h1", "h3", "h4"]
    brief = (journal.STATE / "fix-l2-2-conflict.txt").read_text()  # its train session was closed: the conflict is in the new session's brief
    assert "conflict in h2" in brief and "branch head is h2" in brief, "the lane got the conflict and the head"


def test_a_step_reviewed_on_an_old_base_that_no_longer_merges_onto_the_tip_goes_back_to_rebase_as_a_conflict_not_a_red(world):
    """local.train.no-rebase-before-review: a passed check goes to review and the train at its own head; one the tip moved past and
    that no longer merges is sent back to rebase (a conflict round), never counted as a red round, and the rest of the train lands."""
    t = Trained(*world, ["1", "2"], conflict={"h2"})
    t.go(2)
    first = [r for r in journal.read() if r["event"] == "train"][0]
    assert first["back"]["l2/2"]["kind"] == "conflict" and first["landed"] == ["l1/1"]
    st = queue.load()[1]["steps"][0]
    assert st.get("conflict_rounds") == 1 and not st.get("rounds"), "a conflict round, not a red round"
    assert any(r.get("rule") == "rebase-conflict-to-worker" and r.get("lane") == "l2" for r in journal.read() if r["event"] == "auto")


def test_max_wait_triggers_a_train_of_two(world):
    t = Trained(*world, ["1", "2"])
    t.go(2)
    assert t.trains == [["l1/1", "l2/2"]] and set(states().values()) == {"landed"}
    assert queue._now() - 1000 >= 45 * 60, "it waited for the oldest step to be 45 minutes old"


def test_a_train_that_is_off_lands_each_step_by_itself(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(enabled=False))
    t.go(2)
    assert not t.trains and [h for h, _p in t.fake.landed_calls] == ["h1", "h2"]


def test_a_loop_without_train_wiring_lands_as_before(world):
    t = Trained(*world, ["1", "2"])
    t.fake.procs.train_run = None
    t.go(2)
    assert not t.trains and len(t.fake.landed_calls) == 2


def test_a_restarted_loop_takes_steps_of_a_dead_train_back_into_the_queue(world):
    t = Trained(*world, ["1", "2"])
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=1.0, train_id="train-dead")
    queue.save(lanes)
    t.go(2)
    assert set(states().values()) == {"landed"} and len(t.trains) == 1


def test_the_console_shows_a_train_as_one_row_with_its_steps_and_the_waiting_ones(world):
    from fichero_builder import console
    t = Trained(*world, ["1", "2", "3", "4"], bad={"h3"})
    t.go()
    lanes = queue.load()
    lanes[0]["cursor"], lanes[0]["steps"][0]["state"] = 0, "train"  # one more waiting for the next train
    st = console.status(journal.read(), lanes)
    first = st["trains"][0]
    assert first["steps"] == ["l1/1", "l2/2", "l3/3", "l4/4"] and first["result"] == "red" and first["landed"] == ["l1/1", "l2/2", "l4/4"] and first["back"] == ["l3/3"]
    assert st["waiting_for_train"] == ["l1/1"]


def test_the_console_counts_waiting_and_landed_per_hour_by_area(world):
    from fichero_builder import console
    Trained(*world, ["1"])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="hd", train_area="docs", train_area_head="hd")
    rows = [{"event": "train", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "landed": ["a", "b", "c"], "area": "docs"},
            {"event": "train", "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "landed": ["d"]}]
    assert console.by_area(rows, lanes) == {"docs": {"waiting": 1, "landed_per_hour": 0.12}, "app": {"waiting": 0, "landed_per_hour": 0.04}}
    assert console.status(rows, lanes)["by_area"]["docs"]["waiting"] == 1


def test_a_step_that_waits_not_yet_due_has_its_area_saved_and_its_diff_read_once(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(**AREAS_ON))
    calls = []
    t.fake.procs.area_of = lambda head: (calls.append(head), "other")[1]
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=queue._now())
    queue.save(lanes)
    assert queue._pick_train("", t.fake.procs) is None and queue._pick_train("", t.fake.procs) is None, "one step, min_steps 3: not due"
    st = queue.load()[0]["steps"][0]
    assert st["train_area"] == "other" and st["train_area_head"] == "h1" and calls == ["h1"]


def test_a_tick_with_no_dead_train_does_not_rewrite_the_lanes_file(world, monkeypatch):
    t = Trained(*world, ["1", "2"])
    saves = []
    real = queue.save
    monkeypatch.setattr(queue, "save", lambda lanes: (saves.append(1), real(lanes))[1])
    queue.train_when_due(t.fake.procs, None)  # two queued steps, nothing waiting, nothing to put back
    assert saves == []


def test_a_done_that_conflicts_with_the_land_branch_is_told_before_any_ladder_runs(monkeypatch, tmp_path):
    """local.check.conflict-told-at-done: the chain's rebase onto the land branch comes before any ladder slot; its conflict is the
    worker's conflict fix round at once (run.rebase-conflict-fix-round), and no ladder runs."""
    import types

    from fichero_builder import work
    monkeypatch.setattr(journal, "STATE", tmp_path)
    monkeypatch.setattr(work, "do_rebase", lambda a, branch: "conflict in segments.py" + work.REBASE_CONFLICT + "the files: segments.py")
    monkeypatch.setattr(work, "ladder_slot", lambda *a, **k: (_ for _ in ()).throw(AssertionError("a ladder slot was taken")))
    a = types.SimpleNamespace(name="seg-draw", issues=[], worktree=str(tmp_path / "wt"), pinned=str(tmp_path))
    r = work.after_run(a, str(tmp_path), "integration", "opus")
    assert r["kind"] == "conflict" and "segments.py" in r["findings"]


def test_a_done_that_conflicts_with_a_waiting_step_rides_the_train_after_it(world):
    """local.check.conflict-told-at-done: a DONE whose head conflicts with a step waiting for the train is one `conflicts-with` row,
    is checked as usual, and is held out of that step's train, so it merges after it."""
    t = Trained(*world, ["1", "2"])
    asked = []

    def premerge(lane, head):
        asked.append(lane["id"])
        return [("l1/1", ["fichero-server/src/segments.py"])] if lane["id"] == "l2" else []
    t.fake.procs.premerge = premerge
    t.fake.procs.head_of = lambda lane: "tip-" + lane["id"]  # the DONE's tree head (the chain fetches it later)
    t.go(2)
    rows = [r for r in journal.read() if r.get("state") == "conflicts-with"]
    assert [(r["lane"], r["other"]) for r in rows] == [("l2", "l1/1")] and "segments.py" in rows[0]["detail"]
    assert t.trains == [["l1/1"], ["l2/2"]], "l2 rides the train after l1's"
    assert set(states().values()) == {"landed"}
    assert asked.count("l2") == 1, "once per head"


def test_a_worker_lanes_done_is_premerged_by_its_chain_right_after_the_fetch(monkeypatch, tmp_path):
    """local.check.conflict-told-at-done (2026-11-26: seg-batch-6 and seg-select-1 met only in the train's merge): a worker lane's new
    head is not in the engine repo at DONE, so the tick's premerge cannot judge (None: nothing marked); the chain asks once its fetch
    brought the head in, before any ladder slot."""
    import types

    from fichero_builder import work
    monkeypatch.setattr(journal, "STATE", tmp_path)
    lane, s = {"id": "seg-tools", "steps": []}, {"step": "seg-batch-6", "head": ""}
    queue.mark_conflicts(lane, s, "abc", None)
    assert "premerged" not in s
    seen = []
    monkeypatch.setattr(work, "do_rebase", lambda a, branch: "")
    monkeypatch.setattr(work, "do_export", lambda a, branch: 1)
    monkeypatch.setattr(work, "do_fetch", lambda a, repo, branch: "abc123")
    monkeypatch.setattr(work, "check_since", lambda a, repo, branch, head="": (_ for _ in ()).throw(RuntimeError("stop here")))
    monkeypatch.setattr(work, "ladder_slot", lambda *a, **k: (_ for _ in ()).throw(AssertionError("stop")))
    a = types.SimpleNamespace(name="seg-tools", issues=[], worktree=str(tmp_path / "wt"), pinned=str(tmp_path), after_fetch=seen.append)
    try:
        work.after_run(a, str(tmp_path), "integration", "opus")
    except Exception:  # noqa: BLE001 - the fake ladder stops the chain; only the premerge call is under test
        pass
    assert seen == ["abc123"]


def test_a_train_takes_at_most_size_steps_in_order_and_the_rest_wait(world):
    """local.train.size-follows-the-last-result: at most `size` (from [train].max_steps) waiting steps, in queue order; the rest wait
    for the next train; the row carries size and the number left."""
    t = Trained(*world, ["1", "2", "3", "4", "5"], cfg=train.Cfg(max_steps=3))
    t.go(5)
    assert t.trains[0] == ["l1/1", "l2/2", "l3/3"] and t.trains[1][:2] == ["l4/4", "l5/5"]
    first = [r for r in journal.read() if r["event"] == "train"][0]
    assert (first["size"], first["left"]) == (3, 2)
    assert set(states().values()) == {"landed"}


def test_a_train_with_room_for_one_takes_the_earlier_milestone_though_the_later_one_queued_first(world, monkeypatch):
    """#8701 (owner 2026-12-27): two ready steps with room for one: the cached GitHub Order of their issues (#8699) decides, so
    the step with the lower Order boards even though the other was queued first."""
    tmp, _clock = world
    (tmp / "harness.toml").write_text((tmp / "harness.toml").read_text() + "[train]\nmax_steps = 1\n")
    t = Trained(*world, ["9", "1"], cfg=train.Cfg(max_steps=1))
    monkeypatch.setattr(lane_priority, "load_orders", lambda state: lane_priority.ORDERS.__setitem__(0, {9: 20, 1: 10}))  # the tick's cache read
    t.go(2)
    assert t.trains[0] == ["l1/1"], f"the lower Order boards first: {t.trains}"
    assert t.trains[1] == ["l9/9"]


def test_size_halves_after_a_red_train_and_doubles_after_a_green_one_up_to_max_steps():
    cfg = train.Cfg(max_steps=6)
    assert [train.next_size(6, r, cfg) for r in ("red", "unresolved", "timeout", "error")] == [3, 3, 3, 3]
    assert train.next_size(1, "red", cfg) == 1 and train.next_size(3, "green", cfg) == 6 and train.next_size(6, "green", cfg) == 6
    assert train.next_size(2, "conflict", cfg) == 4, "a green train that dropped a conflicting step is green"
    assert train.load({"train": {"max_steps": 2}}).max_steps == 2 and train.load({}).max_steps == 6
    with pytest.raises(ValueError):
        train.load({"train": {"max_steps": 0}})


def test_a_red_train_halves_the_next_ones_size(world):
    """A red that landed nothing (its one step was the culprit) halves the size."""
    t = Trained(*world, ["1"], bad={"h1"}, cfg=train.Cfg(max_steps=4))
    t.go(4)
    t.fake.sent.append("merge train")  # the worker is told and fixes the culprit at a new head, which boards again
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="queued", rounds=0)
    queue.save(lanes)
    t.go(4)
    rows = [r for r in journal.read() if r["event"] == "train"]
    assert rows[0]["size"] == 4 and rows[0]["result"] == "red" and rows[1]["size"] == 2


def test_a_red_train_that_named_its_culprit_and_landed_the_rest_keeps_the_size(world):
    t = Trained(*world, ["1", "2", "3", "4"], bad={"h3"}, cfg=train.Cfg(max_steps=4))
    t.go(4)
    rows = [r for r in journal.read() if r["event"] == "train"]
    assert rows[0]["size"] == 4 and rows[0]["result"] == "red" and rows[1]["size"] == 4


def _two_trains(world, monkeypatch, first_back=False, greens=4, recent=None, gate=None, between=None, build_free=None, at_once=False):
    """Two lanes waiting for a train; the first train blocks until released; then two more lanes wait (the second train)."""
    import threading
    tmp, _clock = world
    for k in ("FIRST_TID", "TRAIN_THREAD"):
        monkeypatch.setattr(queue, k, [""] if k == "FIRST_TID" else [None])
    monkeypatch.setattr(queue, "SECOND", {})
    monkeypatch.setattr(queue, "TRAIN_DONE", {})
    monkeypatch.setattr(queue, "RECENT", list(recent) if recent else ["green"] * greens)
    monkeypatch.setattr(queue, "GATE", {"app": list(gate)} if gate else {}, raising=False)
    monkeypatch.setattr(train, "CAND", {})
    queue.TRAIN[0] = train.Cfg(overlap=2, min_steps=2, by_area=at_once, areas_at_once=at_once)

    def wait(names):
        for n in names:
            (tmp / f"b{n}").write_text("b")
            queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
        lanes = queue.load()
        for x in lanes:
            if x["id"] in {f"l{n}" for n in names}:
                x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=1.0)
        queue.save(lanes)
    release, calls = threading.Event(), []

    def train_run(spec, tid, base="", **_kw):
        calls.append((tid, base, [x["key"] for x in spec]))
        keys = [x["key"] for x in spec]
        if not base:
            train.CAND[tid] = "cand1"
            release.wait(10)
            if first_back:
                return train.Result(id=tid, steps=keys, landed=keys[:1], back={keys[1]: {"kind": "red", "why": "x", "findings": "x"}}, result="red")
        return train.Result(id=tid, steps=keys, landed=keys, result="green")
    fake = Fake()
    fake.procs.train_run = train_run
    if build_free:
        fake.procs.build_free = build_free
    fake.procs.area_of = lambda head: "app"
    fake.procs.touches_app = lambda lane, step: False  # no app path: only the gate can stop the second train
    wait(["1", "2"])
    queue.train_when_due(fake.procs, {})
    if between:
        between()
    wait(["3", "4"])
    queue.train_when_due(fake.procs, {})
    release.set()
    queue.TRAIN_THREAD[0].join(10)
    if queue.SECOND.get("thread"):
        queue.SECOND["thread"].join(10)
    return calls


def test_a_second_train_runs_on_the_firsts_candidate_and_lands_after_it(world, monkeypatch):
    """local.train.second-train-on-the-first: [train].overlap = 2, 4 of the last 5 green: a second train starts on the first's
    candidate while it runs; its steps are cleared and land only after the first train's."""
    calls = _two_trains(world, monkeypatch)
    assert [(c[1], c[2]) for c in calls] == [("", ["l1/1", "l2/2"]), ("cand1", ["l3/3", "l4/4"])]
    st = {x["id"]: x["steps"][0] for x in queue.load()}
    assert st["l3"]["state"] == "done" and st["l3"]["train_base"] == calls[0][0]
    assert queue.train_waits(next(x for x in queue.load() if x["id"] == "l3"), st["l3"]), "it waits for the first train's steps to land"


def test_with_two_build_remotes_and_one_locked_a_second_train_starts_on_the_firsts_candidate(world, monkeypatch, tmp_path):
    """local.train.second-train-on-the-first (#8425): build_lock_free answers per build remote, so the second train starts on CAND[A]."""
    import fcntl
    from fichero_builder import check_tool
    cfg = check_tool.Config(build_lock=str(tmp_path / "build.lock"), build_lock_per_runner=True, build_tree=str(tmp_path / "tree"), build_remotes=("m1:~/g", "m2:~/g"))
    held = open(check_tool._build_lock_path(check_tool.replace(cfg, build_remote="m1:~/g")), "a")
    fcntl.flock(held, fcntl.LOCK_EX)
    try:
        assert check_tool.build_lock_free(cfg), "m2 is free"
        calls = _two_trains(world, monkeypatch, build_free=lambda: check_tool.build_lock_free(cfg))
    finally:
        held.close()
    assert [(c[1], c[2]) for c in calls] == [("", ["l1/1", "l2/2"]), ("cand1", ["l3/3", "l4/4"])]


def test_with_areas_at_once_on_and_no_other_area_waiting_the_second_train_still_runs_on_the_first(world, monkeypatch):
    """local.train.areas-run-at-once: the key takes the beside path only when a step of another area waits; steps of one area keep overlap = 2."""
    calls = _two_trains(world, monkeypatch, at_once=True)
    assert [(c[1], c[2]) for c in calls] == [("", ["l1/1", "l2/2"]), ("cand1", ["l3/3", "l4/4"])]


def test_when_the_first_train_sends_a_step_back_the_second_is_cancelled_and_its_steps_wait_again(world, monkeypatch):
    calls = _two_trains(world, monkeypatch, first_back=True)
    assert len(calls) == 2
    rows = [r for r in journal.read() if r["event"] == "train" and r.get("result") == "cancelled"]
    assert len(rows) == 1 and rows[0]["detail"].startswith("cancelled: its base did not land")
    st = {x["id"]: x["steps"][0] for x in queue.load()}
    assert st["l3"]["state"] == "train" and not st["l3"].get("train_id") and "train_back" not in st["l3"], "waits again, sent back to no worker"


def test_a_second_train_cancelled_by_its_base_counts_no_result_and_its_steps_board_the_next_train_at_once(world, monkeypatch):
    """local.train.speculative-cancel-is-no-result (speed idea 4): the first train is red, so the second is cancelled. The cancel adds
    nothing to the last five results; its steps start the next train at once, below min_steps and before
    max_wait_min (B starts alone)."""
    calls = _two_trains(world, monkeypatch, first_back=True)
    assert queue.RECENT[-5:] == ["green"] * 4 + ["red-landed"], "the first train's red (it landed a step) is counted once; the cancel is not a result"
    queue.TRAIN[0] = train.Cfg(min_steps=6, max_wait_min=45)
    later = []
    fake = Fake()
    fake.procs.train_run = lambda spec, tid, base="": (later.append([x["key"] for x in spec]),
                                                        train.Result(id=tid, steps=[x["key"] for x in spec], result="green"))[1]
    queue.train_when_due(fake.procs, None)
    assert later == [["l3/3", "l4/4"]], f"its steps start the next train at once ({calls})"
    assert not any(s.get("train_due") for x in queue.load() for s in x["steps"]), "the mark is spent once they board"


def test_a_cancelled_speculative_train_leaves_no_green_row_for_landing_to_read(world, monkeypatch):
    """local.train.speculative-cancel-is-no-result (#8747): the second train's own green row is written only once its base landed; a
    cancelled one has the cancelled row alone, so a landing that reads the train's rows never finds a green one."""
    calls = _two_trains(world, monkeypatch, first_back=True)
    second = calls[1][0]
    rows = [r for r in journal.read() if r.get("event") == "train" and r.get("id") == second]
    assert [r["result"] for r in rows] == ["cancelled"], rows
    assert not any(r.get("landed") for r in rows)


def test_no_second_train_starts_unless_four_of_the_last_five_were_green(world, monkeypatch):
    calls = _two_trains(world, monkeypatch, greens=3)
    assert len(calls) == 1
    queue.TRAIN[0] = train.Cfg()
    with pytest.raises(ValueError):
        train.load({"train": {"overlap": 3}})


@pytest.mark.parametrize("recent,second", [(["green", "red-landed", "green", "green", "green"], True), (["red", "red-landed", "green", "green", "green"], True),
                                           (["red", "red", "red-landed", "green", "green"], False)])
def test_the_gate_counts_a_red_that_landed_steps_as_green(world, monkeypatch, recent, second):
    assert len(_two_trains(world, monkeypatch, recent=recent)) == (2 if second else 1)


@pytest.mark.parametrize("case", ["swift-down", "cancelled", "swift-held", "timeout", "infra", "error"])
def test_no_second_train_starts_on_a_probe_train_or_after_trains_with_no_verdict(world, monkeypatch, case):
    """local.reliable.no-second-train-on-a-doomed-first (#7305; 17 second trains were cancelled after running rungs, 4.5 hours): the
    gate read greens in a list no cancel enters. No second train while swift-down.json stands (a probe train boards only then), nor
    when one of the area's last five first trains ended with no verdict; every first train's result is kept for this gate."""
    def down():  # the first train is a probe or rides while Swift goes down
        check_tool.swift_down_set("imac:~/g", "no build runner fits the Swift tests", "train-0")
    calls = _two_trains(world, monkeypatch, gate=None if case == "swift-down" else ["green", case, "green", "green", "green"],
                        between=down if case == "swift-down" else None)
    assert len(calls) == 1, f"{case}: the first train only ({calls})"
    assert queue.GATE["app"][-1] == "green", "the first train's own result is kept for the gate"


def test_a_stacked_step_never_enters_a_train_ahead_of_the_step_under_it(world):
    """local.step.stacks-on-a-waiting-step: N+1 rides only behind N in the same train; a cut of the train's size never takes N+1 alone."""
    tmp, _clock = world
    for lid, n in (("la", "1"), ("la", "2"), ("lb", "3")):
        (tmp / f"b{n}").write_text(n)
        queue.add(lid, f"/w/{lid}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    a, b = lanes
    a["cursor"] = 1
    a["steps"][0].update(state="train", head="h1", train_since=5.0, train_back={"ok": False, "kind": "red", "why": "r"})  # sent back, not told yet
    a["steps"][1].update(state="train", head="h2", train_since=2.0, stacked_on="1", stack_base="h1")
    b["steps"][0].update(state="train", head="h3", train_since=1.0)
    queue.save(lanes)
    taken = []
    fake = Fake()
    fake.procs.train_run = lambda spec, tid, **k: taken.append([x["key"] for x in spec]) or train.Result(id=tid, steps=[x["key"] for x in spec], again=[x["key"] for x in spec])
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    assert taken == [["lb/3"]], "the step under it is not waiting: it waits too"
    lanes = queue.load()
    lanes[0]["steps"][0].pop("train_back")
    queue.save(lanes)
    queue.TRAIN_SIZE[0] = 2
    queue.train_when_due(fake.procs, None)
    assert taken[-1] == ["la/1", "la/2"], "lb/3 rode once already: la/1 (no ride) first, and la/2 only behind it, never alone"
    queue.TRAIN_SIZE[0] = 3
    queue.train_when_due(fake.procs, None)
    queue.TRAIN_SIZE[0] = 1
    queue.train_when_due(fake.procs, None)
    assert taken[-1] == ["lb/3"], "a cut of one never takes la/2 alone: lb/3 has the fewest rides now"
    queue.TRAIN_SIZE[0] = 3
    queue.train_when_due(fake.procs, None)
    assert taken[-1] in (["la/1", "la/2", "lb/3"], ["lb/3", "la/1", "la/2"]) and taken[-1].index("la/2") == taken[-1].index("la/1") + 1, \
        "behind the step under it, whatever its own wait"


def test_a_step_never_lands_from_a_train_that_did_not_run_its_owed_dirs(world):
    """local.train.whole-tests-against-base: a step whose ladder left whole-tests dirs to the train lands only from one that ran them."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=2))
    t.chain = lambda lane, step, stage: {"ok": True, "head": "h" + step["step"], "why": "", "findings": "", **({"owed": ["pkg/tests"]} if step["step"] == "1" else {})}
    t.fake.procs.chain = t.chain
    ran = {"dirs": []}

    def run_train(spec, tid):
        t.trains.append([x["key"] for x in spec])
        return train.Result(id=tid, candidate="c", steps=[x["key"] for x in spec], landed=[x["key"] for x in spec], result="green",
                            rungs=[{"name": "whole-tests", "ok": True, "dirs": list(ran["dirs"])}])
    t.fake.procs.train_run = run_train
    queue.TRAIN_SIZE[0] = 0
    hs: dict = {}
    for _ in range(6):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert states()["l2"] == "landed" and states()["l1"] == "train", "the step that owes nothing lands; the other waits"
    assert any(r.get("state") == "owed-not-run" and r["step"] == "1" for r in journal.read())
    ran["dirs"] = ["pkg/tests"]
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    lanes = queue.load()
    [st.pop("owed_wait_until", None) for x in lanes for st in x["steps"]]  # the back-off is the next test's
    queue.save(lanes)
    for _ in range(4):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert states()["l1"] == "landed"


def test_a_hosted_green_on_the_rung_covers_the_owed_dirs_and_leaves_no_lockout(world):
    """#9171 fix 1: a hosted green on a train's whole-tests rung covers the dirs the step owes, so the step lands with no owed_wait_until."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=2))
    t.chain = lambda lane, step, stage: {"ok": True, "head": "h" + step["step"], "why": "", "findings": "", **({"owed": ["pkg/tests"]} if step["step"] == "1" else {})}
    t.fake.procs.chain = t.chain

    def run_train(spec, tid):
        t.trains.append([x["key"] for x in spec])
        return train.Result(id=tid, candidate="c", steps=[x["key"] for x in spec], landed=[x["key"] for x in spec], result="green",
                            rungs=[{"name": "whole-tests", "ok": True, "dirs": ["pkg/tests"]}])
    t.fake.procs.train_run = run_train
    queue.TRAIN_SIZE[0] = 0
    hs: dict = {}
    for _ in range(6):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert states()["l1"] == "landed" and states()["l2"] == "landed", "a hosted green that covers the owed dirs does not hold the step"
    assert not any(r.get("state") == "owed-not-run" for r in journal.read())
    assert not any("owed_wait_until" in st for x in queue.load() for st in x["steps"])


def test_a_boarded_steps_owed_tests_ride_in_the_train_spec(world):
    """local.train.whole-tests-against-base: the step's `owed` goes into the spec the train runs, so its Python selection holds them."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=2))
    owed = ["fichero-server/tests/unit/api/test_no_model_work_in_gets.py"]
    t.fake.procs.chain = lambda lane, step, stage: {"ok": True, "head": "h" + step["step"], "why": "", "findings": "", **({"owed": owed} if step["step"] == "1" else {})}
    seen = []
    t.fake.procs.train_run = lambda spec, tid: seen.append(spec) or train.Result(id=tid, candidate="c", steps=[x["key"] for x in spec], result="error")
    queue.TRAIN_SIZE[0] = 0
    hs: dict = {}
    for _ in range(6):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert seen and {x["key"]: x["owed"] for x in seen[0]} == {"l1/1": owed, "l2/2": []}


def test_a_train_row_lists_landed_only_the_steps_that_land_and_a_held_step_under_its_own_key(world):
    """local.train.whole-tests-against-base: a step held for owed-not-run is not in `landed` (2026-12-07: trains 130147 and 132726 said landed, nothing was pushed)."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=2))
    t.fake.procs.chain = lambda lane, step, stage: {"ok": True, "head": "h" + step["step"], "why": "", "findings": "", **({"owed": ["pkg/tests"]} if step["step"] == "1" else {})}
    t.fake.procs.train_run = lambda spec, tid: train.Result(id=tid, candidate="c", steps=[x["key"] for x in spec], landed=[x["key"] for x in spec], result="green",
                                                            rungs=[{"name": "whole-tests", "ok": True, "dirs": []}])
    queue.TRAIN_SIZE[0] = 0
    hs: dict = {}
    for _ in range(6):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    (row,) = [r for r in journal.read() if r["event"] == "train"]
    assert row["landed"] == ["l2/2"] and row["owed_not_run"] == {"l1/1": ["pkg/tests"]}


def test_the_train_size_and_the_last_results_survive_a_restart(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=1, max_steps=4))
    t.result = "red"
    t.fake.procs.train_run = lambda spec, tid: t.trains.append(spec) or train.Result(id=tid, candidate="c", steps=[x["key"] for x in spec],
                                                                                     again=[x["key"] for x in spec], result="unresolved")
    queue.TRAIN_SIZE[0] = 4
    hs: dict = {}
    for _ in range(4):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert t.trains, "a train ran"
    size, recent = queue.TRAIN_SIZE[0], list(queue.RECENT)
    assert size < 4 and recent
    queue.TRAIN_SIZE[0], queue.RECENT[:], queue.MEMORY_READ[0] = 0, [], False  # a restart
    queue._train_memory()
    assert (queue.TRAIN_SIZE[0], queue.RECENT) == (size, recent)


def test_train_cleared_steps_land_the_trains_merge_with_no_new_ladder_or_review_and_one_failure_never_holds_the_others(world):
    """train-20261126-181343 was green over kg-readable-representation/2.1, read-any-hand/0.1, seg-finish/bug-7076. The first went
    back through rebase, fetch, a 31-minute ladder and a whole review (NOT READY on a moved base) and held the other two behind it."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=3))
    chains, lands = [], []

    def chain(lane, step, stage):
        chains.append(step["step"])
        return t.chain(lane, step, stage)
    t.fake.chain = t.fake.procs.chain = chain

    def land_cleared(lane, head, push, tid, key):
        lands.append((key, tid))
        return (1, "REFUSED (train-merge): TRAIN MERGE CONFLICT\nmerging h1 conflicts in: a.py") if key == "l1/1" else (0, f"landed {head}")
    t.fake.procs.land_cleared = land_cleared
    hs: dict = {}
    for _ in range(8):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    (row,) = [r for r in journal.read() if r["event"] == "train"][:1]
    assert row["result"] == "green" and row["landed"] == ["l1/1", "l2/2", "l3/3"]
    assert chains.count("2") == chains.count("3") == 1, "one ladder each, before the train; none after it cleared them"
    assert chains.count("1") == 2, "the conflicting step's fix round is checked again, as any new head"
    assert [k for k, _t in lands[:3]] == ["l1/1", "l2/2", "l3/3"] and all(tid == row["id"] for _k, tid in lands[:3])
    assert not t.fake.landed_calls, "no `builder landed` for the plain READY path"
    s = states()
    assert s["l2"] == "landed" and s["l3"] == "landed", "the first one's conflict never holds the other two"
    assert s["l1"] != "landed" and any("merging h1 conflicts" in m for m in t.fake.sent), "the conflicting step goes back to its worker"


def test_two_steps_that_conflict_both_ways_never_wait_on_each_other_and_the_older_rides_the_next_train(world):
    """2026-11-26/27, 9 h: seg-tools/seg-batch-6 rode after seg-draw/seg-select-1 and seg-select-1 after seg-batch-6 (both touch
    segment-editor.md and RegionInteractionLayer.swift); neither joined a train since 17:32 and 18:02."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=1))
    lanes = queue.load()  # the deadlock as the queue held it: each waiting, each after the other
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=100 + i,
                             train_after=[f"{lanes[1 - i]['id']}/{lanes[1 - i]['steps'][0]['step']}"])
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]], "the older one rides first; the newer waits for the next train"
    rows = [r for r in journal.read() if r.get("state") == "train-after-cycle"]
    assert len(rows) == 1 and rows[0]["lane"] == "l1"
    # at the mark: the newer step meets the older one that already waits on it, and the older stops waiting
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", train_after=["l2/2"], train_since=100)
    lanes[1]["steps"][0].update(state="done", train_since=None)
    lanes[1]["steps"][0].pop("train_after", None)
    queue.save(lanes)
    l2 = queue.load()[1]
    queue.mark_conflicts(l2, l2["steps"][0], "h2", [("l1/1", ["segment-editor.md"])])
    s1, s2 = (x["steps"][0] for x in queue.load())
    assert "train_after" not in s1 and s2["train_after"] == ["l1/1"], "only the newer waits"


def test_a_step_that_conflicts_only_with_another_step_of_its_train_rides_the_next_train_with_no_worker_round(world):
    """The second of two steps that conflict with each other (not with origin) is held after the first: no fix round, rebased onto
    origin by its own chain once the first has landed, then on the next train. A conflict that stays alone is still the worker's."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=2))
    t.merge = lambda heads: ("+".join(h for h in heads if not (h == "h2" and "h1" in heads)), {"h2": "conflict in a.py"} if {"h1", "h2"} <= set(heads) else {})
    chains = []
    orig = t.fake.procs.chain
    t.fake.procs.chain = t.fake.chain = lambda lane, step, stage: chains.append(step["step"]) or orig(lane, step, stage)
    queue.TRAIN[0] = train.Cfg(min_steps=2)
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    for _ in range(8):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert t.trains[:2] == [["l1/1", "l2/2"], ["l2/2"]], "the second rides the next train"
    assert set(states().values()) == {"landed"}
    assert not any("conflict" in m for m in t.fake.sent) and len(t.fake.starts) == 2, "no worker round"
    held = [r for r in journal.read() if r.get("state") == "train-conflict-held"]
    assert len(held) == 1 and held[0]["lane"] == "l2" and held[0]["other"] == "l1/1"
    assert chains.count("2") == 2, "its chain ran again after l1 landed: the loop's rebase onto origin"


def test_trains_of_one_take_each_waiting_step_in_turn_never_the_same_front_step_again(world):
    """2026-11-27 07:05-10:15: after five non-green trains the size was 1, and waiting[:1] in queue order took bug-7077 or nav-3 every
    time (unresolved again) while five other steps waited 3-5 hours. The fewest rides go first, then the longest wait."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=3))

    def run_train(spec, tid):
        t.trains.append([x["key"] for x in spec])
        keys = [x["key"] for x in spec]
        return train.Result(id=tid, candidate="c", steps=keys, again=keys, result="unresolved")
    t.fake.procs.train_run = run_train
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.TRAIN_SIZE[0] = 1
    for _ in range(6):
        queue.TRAIN_SIZE[0] = 1
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    firsts = [tr for tr in t.trains if len(tr) == 1][:3]
    assert sorted(k for tr in firsts for k in tr) == ["l1/1", "l2/2", "l3/3"], f"each step boards in turn: {t.trains}"


def test_a_restart_mid_train_frees_its_steps_with_one_row_and_a_lane_with_no_paused_key_never_crashes_a_tick(world):
    """2026-11-27 10:58: a kickstart mid-train left seg-batch-6, 0.3 and 1b holding train-20261127-104519 with no train running; and
    two lanes with no `paused` key crashed every tick in idle_alert, before train_when_due could free them."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9))
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(train_id="train-20261127-104519", train_pos=0)
        x.pop("paused", None)
    since = {x["id"]: x["steps"][0]["train_since"] for x in lanes}
    queue.save(lanes)
    assert queue.requeue_lost_trains() == ["train-20261127-104519"]
    rows = [r for r in journal.read() if r.get("state") == "train-lost"]
    assert len(rows) == 1 and rows[0]["steps"] == ["l1/1", "l2/2"] and "lost to a restart" in rows[0]["detail"]
    after = queue.load()
    assert all("train_id" not in x["steps"][0] and x["steps"][0]["train_since"] == since[x["id"]] for x in after)
    assert all(x["paused"] is False for x in after)
    queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert not [r for r in journal.read() if r.get("state") == "lane-error"]


def test_a_step_waiting_on_a_lost_train_joins_the_next_train(world):
    """2026-12-02: three steps marked train_wait_land = train-20261202-171646 waited 3 h after a restart lost it, until cleared by hand."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9))
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    lanes = queue.load()
    lanes[0]["steps"][0].update(train_id="train-x", train_pos=0)
    lanes[1]["steps"][0].update(state="train", train_wait_land="train-x", train_after=["l1/1"])
    queue.save(lanes)
    assert queue.requeue_lost_trains() == ["train-x"]
    b = queue.load()[1]["steps"][0]
    assert b["train_after"] == [] and b["state"] == "train"
    rows = [r for r in journal.read() if r.get("state") == "train-requeued" and r.get("lane") == "l2"]
    assert len(rows) == 1
    queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    b = queue.load()[1]["steps"][0]
    assert "train_wait_land" not in b and b["state"] != "train", "the existing release path moves it to its rebase"


def test_a_step_held_after_a_finished_train_stays_held_across_a_restart(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9))
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", train_cleared="train-x")
    lanes[1]["steps"][0].update(state="train", train_wait_land="train-x", train_after=["l1/1"])
    queue.save(lanes)
    queue.requeue_lost_trains()
    b = queue.load()[1]["steps"][0]
    assert b["train_wait_land"] == "train-x" and b["train_after"] == ["l1/1"]
    assert not [r for r in journal.read() if r.get("state") == "train-requeued"]


def test_a_train_that_cannot_run_records_its_error_with_the_path_and_the_traceback(world):
    """2026-11-28 11:13: train-20261128-102821 ended with only "PermissionError: [Errno 1] Operation not permitted": no path, no
    traceback. Its row now has both."""
    tmp, _clock = world
    for lid, n in (("la", "1"),):
        (tmp / f"b{n}").write_text("brief")
        queue.add(lid, f"/w/{lid}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=1.0)
    queue.save(lanes)
    fake = Fake()

    def boom(spec, tid, **k):
        raise PermissionError(1, "Operation not permitted", "/Users/Shared/fichero-pinned/pinned-abc/x")
    fake.procs.train_run = boom
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    for t in list(queue.BUILDS):
        t.join(5)
    (row,) = [r for r in journal.read() if r.get("event") == "train" and r.get("result") == "error"]
    assert row["path"] == "/Users/Shared/fichero-pinned/pinned-abc/x"
    assert "Traceback (most recent call last)" in row["traceback"] and "boom" in row["traceback"]


def _held_train(tmp):
    (tmp / "b1").write_text("brief")
    queue.add("la", "/w/la", "1", str(tmp / "b1"), [1])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=1.0)
    queue.save(lanes)


def test_a_train_whose_rules_do_not_load_follows_the_landed_code_at_once_and_starts_once_more_then_one_alert(world, monkeypatch):
    """local.speed.train-follows-code-on-a-rules-error: an unknown [check] key: one follow, one more start, then one alert and the step waits."""
    tmp, _clock = world
    _held_train(tmp)
    fake, starts, follows = Fake(), [], []
    fake.procs.root = str(tmp)
    monkeypatch.setattr(queue, "follow_landed", lambda root, out=print: follows.append(root) or "followed abc123456")
    monkeypatch.setattr(queue, "FOLLOWED", [False])

    def refuse(spec, tid, **k):
        starts.append(tid)
        raise ValueError("harness.toml [check]: unknown keys ['guards_from_actions']")
    fake.procs.train_run = refuse
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    for t in list(queue.BUILDS):
        t.join(5)
    assert follows == [str(tmp)] and len(starts) == 2 and starts[0] == starts[1], "one follow, one more start"
    assert queue.FOLLOWED[0] is True, "the loop re-execs onto the followed code at once"
    alerts = [r for r in journal.read() if r["event"] == "alert"]
    assert len(alerts) == 1 and "could not run" in alerts[0]["what"], "the second failure is one alert"
    s = queue.load()[0]["steps"][0]
    assert s["state"] == "train" and not s.get("train_id"), "the step waits for the next train: not landed, not sent back"


def test_a_rules_error_the_followed_code_clears_raises_no_alert(world, monkeypatch):
    tmp, _clock = world
    _held_train(tmp)
    fake, starts = Fake(), []
    fake.procs.root = str(tmp)
    monkeypatch.setattr(queue, "follow_landed", lambda root, out=print: "followed abc123456")
    monkeypatch.setattr(queue, "FOLLOWED", [False])

    def once_then_green(spec, tid, **k):
        starts.append(tid)
        if len(starts) == 1:
            raise ValueError("harness.toml [check].parallel: must be a positive integer")  # a bad value, not only an unknown key
        return train.Result(id=tid, steps=[x["key"] for x in spec], landed=[x["key"] for x in spec], result="green")
    fake.procs.train_run = once_then_green
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    for t in list(queue.BUILDS):
        t.join(5)
    assert len(starts) == 2 and not [r for r in journal.read() if r["event"] == "alert"]


def _cut_off_train(t, tid, candidate="cand1", passed=("build",), extra=None):
    """Two steps holding `tid` as a restart leaves them, with the record the train kept."""
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_id=tid, train_pos=i)
    queue.save(lanes)
    spec = [{"key": f"{x['id']}/{x['steps'][0]['step']}", "head": x["steps"][0]["head"]} for x in lanes]
    queue.train_record(tid).write_text(json.dumps({"steps": spec, "candidate": candidate, "passed": {n: {"name": n, "ok": True, **({"dirs": ["pkg/tests"]} if n == "whole-tests" else {})} for n in passed}, **(extra or {})}))
    return spec


def test_a_train_cut_off_by_a_restart_resumes_on_its_candidate_with_the_rungs_that_passed(world):
    """2026-12-01/02: nine batches lost to restarts. The record names the candidate and the rungs green on it; the restart starts the
    same train id again, from that candidate, instead of requeueing its steps."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9))
    spec = _cut_off_train(t, "train-20261201-230000")
    asked = []

    def run_train(spec_, tid, **kw):
        asked.append((tid, kw))
        keys = [x["key"] for x in spec_]
        return train.Result(id=tid, candidate="cand1", steps=keys, landed=keys, result="green")
    t.fake.procs.train_run = run_train
    assert queue.requeue_lost_trains() == []
    assert all(x["steps"][0]["train_id"] == "train-20261201-230000" for x in queue.load())
    queue.train_when_due(t.fake.procs, None)
    assert asked == [("train-20261201-230000", {"resume": {"steps": spec, "candidate": "cand1", "passed": {"build": {"name": "build", "ok": True}}}})]
    assert [r for r in journal.read() if r.get("state") == "train-resuming"]
    assert all(x["steps"][0]["state"] == "done" for x in queue.load()), "the resumed train's verdict is applied"


def test_a_record_that_no_longer_matches_its_steps_is_a_lost_train(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9))
    _cut_off_train(t, "train-20261201-230000")
    lanes = queue.load()
    lanes[0]["steps"][0]["head"] = "moved"
    queue.save(lanes)
    assert queue.requeue_lost_trains() == ["train-20261201-230000"]
    assert all("train_id" not in x["steps"][0] for x in queue.load())
    assert not queue.train_record("train-20261201-230000").exists()


def test_hold_trains_lets_the_running_train_finish_and_starts_no_new_one(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=1))
    ran = []
    t.fake.procs.train_run = lambda spec, tid, **k: (ran.append(tid), train.Result(id=tid, steps=[x["key"] for x in spec], again=[x["key"] for x in spec], result="unresolved"))[1]
    assert queue.main(types.SimpleNamespace(action="hold-trains")) == 0 and queue.train_hold().exists()
    hs: dict = {}
    for _ in range(4):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert ran == [], "steps wait in `train` while the hold stands"
    assert queue.main(types.SimpleNamespace(action="release-trains")) == 0 and not queue.train_hold().exists()
    queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert len(ran) == 1


def test_a_resumed_train_counts_the_whole_tests_dirs_that_ran_before_the_restart(world):
    """#7196: the row of a rung skipped on resume is the saved one, with its `dirs`: a step that owes them is cleared, not held as not run."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9))
    _cut_off_train(t, "train-20261201-230000", passed=("build", "whole-tests"))
    lanes = queue.load()
    lanes[0]["steps"][0]["owed"] = ["pkg/tests"]
    queue.save(lanes)

    def run_train(spec_, tid, resume=None, **kw):
        keys = [x["key"] for x in spec_]
        rungs = [{**resume["passed"][n], "resumed": True} for n in ("build", "whole-tests")]
        return train.Result(id=tid, candidate="cand1", steps=keys, landed=keys, result="green", rungs=rungs)
    t.fake.procs.train_run = run_train
    assert queue.requeue_lost_trains() == []
    queue.train_when_due(t.fake.procs, None)
    assert all(x["steps"][0]["state"] == "done" for x in queue.load())
    assert not [r for r in journal.read() if r.get("state") == "owed-not-run"]


def _app_world(world, names, app, cfg):
    """Steps `names` wait in state `train`; the ones in `app` change a [check].build_paths file. Swift rungs run only for a train with one."""
    t = Trained(*world, names, cfg=cfg)
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=100 + i)
    queue.save(lanes)
    t.fake.procs.touches_app = lambda lane, step: step["step"] in app

    def run_train(spec, tid):
        t.trains.append([x["key"] for x in spec])
        return train.run_train(spec, merge=t.merge, rung=t.rung, tid=tid,
                               rungs_for=lambda hs: (["build", "swift-tests"] if any(h[1:] in app for h in hs) else []) + ["unit"])
    t.fake.procs.train_run = run_train
    return t


def test_generated_contract_steps_board_during_swift_down(world):
    """local.train.generated-contract-only-is-other (#8420): a diff whose only app paths are the two generated client contract outputs is
    area engine (was other before #9183), boards while Swift is down, and keeps a build rung without Swift tests."""
    bp = ("fichero/",)
    files = {"1": list(work.CONTRACT_OUTPUTS), "2": ["fichero/fichero/A.swift", work.CONTRACT_OUTPUTS[0]], "3": ["x.py"]}
    assert train.area_of(files["1"], bp, {}) == "engine" and train.area_of(files["2"], bp, {}) == "app"
    assert train.names_for(files["1"], bp, lambda f: False) == ["build", "guards", "unit"], "the contract verification build stays, no Swift tests"
    t = _app_world(world, ["1", "2", "3"], set(), train.Cfg(min_steps=2))
    t.fake.procs.touches_app = lambda lane, step: work.app_changed(files[step["step"]], bp)
    check_tool.swift_down_set("m4:~/g", "the test runner hung before establishing connection", "train-0")
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1", "l3/3"]], "the contract-only step boards beside the Python step; the app step l2/2 waits"


def test_while_swift_is_down_a_train_takes_only_the_steps_with_no_app_path_and_the_app_steps_keep_their_place(world):
    """local.train.swift-down-holds-app-steps (2026-12-04 09:39-12:19: six trains in a row carried an app step and were cancelled on a
    Swift NOT RUN; the two trains with no app step landed in 5-6 min)."""
    t = _app_world(world, ["1", "2", "3", "4", "5", "6"], {"1", "2", "6"}, train.Cfg(min_steps=3))
    check_tool.swift_down_set("m4:~/g", "the test runner hung before establishing connection", "train-0")
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l3/3", "l4/4", "l5/5"]] and [n for n, _c in t.rungs] == ["unit"], "one train of the three, no build or Swift rung"
    s1, s2 = (x["steps"][0] for x in queue.load()[:2])
    assert (s1["state"], s1["train_since"], s2["state"], s2["train_since"]) == ("train", 100, "train", 101), "the app steps keep their place"
    assert "train_id" not in s1 and "train_id" not in s2
    _down_since(25)  # local.reliable.probe-honours-its-timer: past swift_probe_min
    queue.train_when_due(t.fake.procs, None)
    assert t.trains[1:] == [["l1/1"]], "two app steps alone: the oldest boards alone as the probe (local.train.swift-down-probe-train)"
    check_tool.swift_down_ran(True, "imac:~/g")  # back, recovering: one app step per train, first
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains[-1] == ["l2/2"], "the app step that waited longest boards first (l1/1 went as the probe)"
    n, probes = len(t.trains), len([r for r in journal.read() if r["event"] == "swift-probe"])
    queue.TRAIN[0] = train.Cfg(min_steps=1, swift_down_holds_app_only=False)
    check_tool.swift_down_set("m4:~/g", "hung", "train-9")
    queue.train_when_due(t.fake.procs, None)
    assert len(t.trains) == n + 1, "a new train started while the fact is down"
    assert len([r for r in journal.read() if r["event"] == "swift-probe"]) == probes, "the opt-out boards it as before: no probe row"
    assert t.trains[-1] == ["l6/6"], "[train].swift_down_holds_app_only = false: the pick is as before"


def test_swift_held_step_boards_first_during_recovering(world):
    """local.reliable.swift-held-is-its-own-result (2026-12-22, #8422): after swift-up a swift-held step boarded nothing for a train and
    blocked a never-held step by conflict. Recovering (down false, greens 0): the held step is the one app step picked, ahead of older never-held ones."""
    t = _app_world(world, ["1", "2"], {"1", "2"}, train.Cfg(min_steps=1))
    lanes = queue.load()
    lanes[1]["steps"][0].update(waits_for="swift-runner", waits_why="no build runner fits", train_since=500)
    queue.save(lanes)
    check_tool._swift_down_write({"down": False, "since": "2026-12-22T06:00:00", "runner": "imac:~/g", "reason": "x", "train": "t", "greens": 0})
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l2/2"]]


def test_a_step_waiting_behind_an_app_step_boards_while_swift_is_down(world):
    """2026-12-04: train_after put reconstruct 1.1 behind kg-confidence 3.1, an app step that could not land."""
    t = _app_world(world, ["1", "2"], {"1"}, train.Cfg(min_steps=1))
    lanes = queue.load()
    lanes[1]["steps"][0]["train_after"] = ["l1/1"]
    queue.save(lanes)
    check_tool.swift_down_set("m4:~/g", "hung", "train-0")
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l2/2"]]
    t.fake.procs.touches_app = lambda lane, step: True  # a diff that cannot be read is an app step
    lanes = queue.load()
    lanes[1]["steps"][0].update(state="train", train_since=200)
    lanes[1]["steps"][0].pop("train_id", None)
    queue.save(lanes)
    _down_since(25)  # local.reliable.probe-honours-its-timer: past swift_probe_min
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l2/2"], ["l1/1"]], "only the app step waits: it goes alone as the probe, not with the step it follows"


def test_a_cancelled_train_leaves_train_rides_unchanged(world):
    """local.train.fair-boarding, 2026-12-04: scale-1, builder-batch/1 and base-red-7211 showed 7 to 8 rides after six cancelled trains
    while three fix steps never boarded. A ride counts only when the train reaches a verdict on the step."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=1))
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=100 + i)
    queue.save(lanes)
    outcome = {}

    def run_train(spec, tid):
        keys = [x["key"] for x in spec]
        return train.Result(id=tid, steps=keys, again=keys, **outcome)
    t.fake.procs.train_run = run_train

    def rides():
        return [x["steps"][0].get("train_rides", 0) for x in queue.load()]
    for result in ("cancelled", "timeout", "error"):
        outcome.update(result=result)
        queue.train_when_due(t.fake.procs, None)
        assert rides() == [0, 0, 0], result
    outcome.update(result="unresolved", aside=["l1/1"])
    queue.TRAIN_SIZE[0] = 3  # the timeout and the error halved it
    queue.train_when_due(t.fake.procs, None)
    assert rides() == [0, 1, 1], "a verdict counts a ride; a step set aside adds none"


def _waiting_n(tmp, n, red=()):
    for i in range(n):
        (tmp / f"b{i}").write_text("b")
        queue.add(f"f{i}", f"/w/f{i}", str(i + 1), str(tmp / f"b{i}"), [i])
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head=f"h{i}", train_since=1.0 + i, **({"train_red_head": f"h{i}"} if i in red else {}))
    queue.save(lanes)


def test_the_size_floor_lifts_a_size_of_one_to_the_eligible_steps(world):
    """local.train.size-follows-the-last-result: with [train].size_floor 4 a size memory of 1 and 20 eligible steps waiting gives a train
    of 4, with one `size-floor` row."""
    tmp, clock = world
    _waiting_n(tmp, 20)
    queue.TRAIN[0] = train.Cfg(size_floor=4, max_steps=6)
    queue.TRAIN_SIZE[0] = 1
    _tid, spec, size, left, _area = queue._pick_train("")
    assert (size, len(spec), left) == (4, 4, 16)
    row = next(r for r in journal.read() if r["event"] == "size-floor")
    assert (row["was"], row["size"], row["eligible"]) == (1, 4, 20)


def test_the_size_floor_never_forces_a_red_named_step_into_a_train(world):
    tmp, clock = world
    _waiting_n(tmp, 20, red=range(2, 20))
    queue.TRAIN[0] = train.Cfg(size_floor=4, max_steps=6)
    queue.TRAIN_SIZE[0] = 1
    _tid, spec, size, _left, _area = queue._pick_train("")
    assert size == 2 and {x["key"] for x in spec} == {"f0/1", "f1/2"}


def test_size_floor_off_keeps_the_memory_size(world):
    tmp, clock = world
    _waiting_n(tmp, 3)
    queue.TRAIN[0] = train.Cfg(size_floor=0, max_steps=6, min_steps=3)
    queue.TRAIN_SIZE[0] = 1
    _tid, spec, size, _left, _area = queue._pick_train("")
    assert size == 1 and len(spec) == 1 and not [r for r in journal.read() if r["event"] == "size-floor"]


def test_the_size_floor_is_capped_at_max_steps(world):
    tmp, clock = world
    _waiting_n(tmp, 20)
    queue.TRAIN[0] = train.Cfg(size_floor=8, max_steps=6)
    queue.TRAIN_SIZE[0] = 1
    assert queue._pick_train("")[2] == 6


def test_with_size_min_the_size_never_falls_under_the_floor_after_any_result():
    """local.train.size-has-a-floor (#7762): with [train].size_min 4 a red, unresolved, timed-out or error train leaves the size at 4,
    not 2 and then 1; a green one still doubles up to max_steps; the floor is capped at max_steps."""
    cfg = train.Cfg(max_steps=8, size_min=4)
    assert [train.next_size(8, r, cfg) for r in ("red", "unresolved", "timeout", "error")] == [4, 4, 4, 4]
    assert [train.next_size(4, r, cfg) for r in ("red", "unresolved", "timeout", "error")] == [4, 4, 4, 4], "halved again, it stays"
    assert train.next_size(1, "red", cfg) == 4 and train.next_size(2, "red-landed", cfg) == 4, "a size set under the floor comes back to it"
    assert train.next_size(4, "green", cfg) == 8 and train.next_size(8, "green", cfg) == 8 and train.next_size(6, "red-landed", cfg) == 6
    assert train.next_size(6, "red", train.Cfg(max_steps=6, size_min=10)) == 6, "never over max_steps"
    assert train.load({"train": {"size_min": 4}}).size_min == 4
    with pytest.raises(ValueError):
        train.load({"train": {"size_min": 0}})


def test_size_min_unset_is_no_floor_the_size_halves_down_to_one():
    """The default keeps what was built: 8, 4, 2, 1, 1 after red after red; `[train]` with no size_min loads 1."""
    cfg = train.load({"train": {"max_steps": 8}})
    assert cfg.size_min == 1 and train.Cfg().size_min == 1
    size, seen = 8, []
    for _ in range(5):
        size = train.next_size(size, "red", cfg)
        seen.append(size)
    assert seen == [4, 2, 1, 1, 1]
    assert train.next_size(2, "red-landed", cfg) == 2 and train.next_size(1, "green", cfg) == 2 and train.next_size(3, "unresolved", cfg) == 1


def test_with_size_min_a_red_train_does_not_halve_the_next_ones_size(world):
    """The same red as test_a_red_train_halves_the_next_ones_size (it landed nothing), with the floor at 4: the next train's size is 4,
    and the state dir's memory holds it."""
    t = Trained(*world, ["1"], bad={"h1"}, cfg=train.Cfg(max_steps=4, size_min=4))
    t.go(4)
    t.fake.sent.append("merge train")
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="queued", rounds=0)
    queue.save(lanes)
    t.go(4)
    rows = [r for r in journal.read() if r["event"] == "train"]
    assert rows[0]["size"] == 4 and rows[0]["result"] == "red" and rows[1]["size"] == 4
    assert json.loads((journal.STATE / "train-memory.json").read_text())["size"] == 4


def test_with_size_min_the_train_after_a_red_carries_four_and_its_search_still_names_the_culprit(world):
    """A red train that landed nothing, then four steps wait, one of them bad. Without the floor the next train takes 2; with it the
    train takes all four, its search names the one culprit and sends it back, and the other three land."""
    tmp, clock = world
    cfg = train.Cfg(max_steps=4, size_min=4)
    queue.TRAIN_SIZE[0] = train.next_size(4, "red", cfg)
    assert queue.TRAIN_SIZE[0] == 4 and train.next_size(4, "red", train.Cfg(max_steps=4)) == 2
    queue.MEMORY_READ[0] = True  # the size above is the memory: no file to read over it
    t = Trained(tmp, clock, ["1", "2", "3", "4"], bad={"h3"}, cfg=cfg)
    t.go()
    assert t.trains[0] == ["l1/1", "l2/2", "l3/3", "l4/4"]
    (row,) = [r for r in journal.read() if r["event"] == "train" and r["result"] == "red"]
    assert row["size"] == 4 and row["landed"] == ["l1/1", "l2/2", "l4/4"] and list(row["back"]) == ["l3/3"] and row["extra_runs"] <= 3 and row["bisect"]
    assert [h for h, _p in t.fake.landed_calls[:3]] == ["h1", "h2", "h4"]
    assert [m for m in t.fake.sent if "swift-tests failed" in m], "the culprit's lane got the failing output"


def test_with_size_min_steps_left_unresolved_still_board_alone(world):
    """local.train.unresolved-rides-alone is not the size's: with the floor at 3 the three steps an unresolved train left unjudged
    board one a train, each alone, though the size memory stays 3."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=3, max_steps=3, size_min=3))

    def run_train(spec, tid):
        keys = [x["key"] for x in spec]
        t.trains.append(keys)
        return train.Result(id=tid, candidate="c", steps=keys, again=keys, result="unresolved", bisect=["no step alone fails it"],
                            base_red=True, rungs=[{"name": "swift-tests", "ok": False, "tail": "3 issues"}])
    t.fake.procs.train_run = run_train
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    queue.TRAIN[0] = train.Cfg(min_steps=1, max_steps=3, size_min=3)
    for _ in range(6):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    assert t.trains[0] == ["l1/1", "l2/2", "l3/3"] and len(t.trains) >= 4 and all(len(tr) == 1 for tr in t.trains[1:]), f"together once, then alone: {t.trains}"
    assert queue.TRAIN_SIZE[0] == 3


def test_a_rules_error_in_the_loop_is_not_a_train_result_and_new_code_on_disk_starts_no_train(world, monkeypatch):
    """2026-12-02 21:53-22:43: the followed landing named a [check].auto rule the running loop did not know; every train failed
    "unknown rules" and the size fell 12 -> 1. That error is the loop's own: no result, no size change; and while new code waits
    for its re-exec (DRAIN) no train starts."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(max_steps=12, min_steps=1))
    monkeypatch.setattr(queue, "TRAIN_SIZE", [12])
    monkeypatch.setattr(queue, "_follow_now", lambda root: "")
    calls = []

    def boom(spec, tid, **kw):
        calls.append(tid)
        raise ValueError("harness.toml [check].auto: unknown rules ['x'] (known: [])")
    t.fake.procs.train_run = boom
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=1.0)
    queue.save(lanes)
    monkeypatch.setattr(queue, "DRAIN", [True])
    queue.train_when_due(t.fake.procs, None)
    assert calls == []
    monkeypatch.setattr(queue, "DRAIN", [False])
    queue.train_when_due(t.fake.procs, None)
    assert len(calls) == 2, "the train ran once and once more after the follow"
    assert queue.TRAIN_SIZE[0] == 12 and queue.RECENT == []


# local.train.one-area-per-train ([train].by_area)
AREAS_ON = dict(by_area=True, min_steps=3)


def by_area(t, areas: dict):
    t.fake.procs.area_of = lambda head: areas[head[:2]]  # a fixed step has a new head "hNx" (local.train.sent-back-keeps-its-finding)


def test_two_app_two_other_and_one_docs_step_make_three_trains_docs_first_none_mixed(world):
    t = Trained(*world, ["1", "2", "3", "4", "5"], cfg=train.Cfg(**AREAS_ON))
    by_area(t, {"h1": "app", "h2": "app", "h3": "other", "h4": "other", "h5": "docs"})
    t.go()
    assert t.trains[0] == ["l5/5"] and t.areas[0] == "docs", "docs boards at once, before the others reach min_steps or max_wait"
    assert sorted(map(sorted, t.trains[1:])) == [["l1/1", "l2/2"], ["l3/3", "l4/4"]] and len(t.trains) == 3
    assert sorted(t.areas) == ["app", "docs", "other"] and set(states().values()) == {"landed"}
    assert [r["area"] for r in journal.read() if r["event"] == "train"] == t.areas


def test_a_docs_step_alone_starts_a_train_at_once_and_its_rungs_hold_no_build_unit_or_perf(world):
    t = Trained(*world, ["1"], cfg=train.Cfg(**AREAS_ON, security_perf=True))
    by_area(t, {"h1": "docs"})
    t.go(1)
    assert t.trains == [["l1/1"]] and queue._now() - 1000 < 45 * 60, "no min_steps, no max_wait"
    names = train.names_for(["docs/a.md"], ("fichero/",), lambda f: True, whole=("docs-tests",), scans=True, area="docs")
    assert names == ["guards", "whole-tests", "security"], "the scanners still read a token in a .md"
    assert train.names_for(["docs/a.md"], ("fichero/",), lambda f: True, scans=True, area="docs") == ["guards", "security"]
    assert "build" in train.names_for(["fichero/a.swift"], ("fichero/",), lambda f: False, scans=True, area="app")
    assert train.names_for(["scripts/x.py"], ("fichero/",), lambda f: False, scans=True, area="other") == ["guards", "unit", "security"]  # #8256: perf left the train on purpose (was ... "security", "perf"])


def test_a_red_app_train_leaves_the_other_and_docs_size_and_recent_list_unchanged(world):
    t = Trained(*world, ["1", "2", "3", "4"], bad={"h3"}, cfg=train.Cfg(**AREAS_ON))
    by_area(t, {f"h{n}": "app" for n in "1234"})
    queue.AREA_MEM.update(docs=([3], ["green"]), other=([2], ["red", "green"]))
    t.go()
    assert queue.RECENT and "red-landed" in queue.RECENT and queue.TRAIN_SIZE[0] != 0
    assert queue.AREA_MEM == {"docs": ([3], ["green"]), "other": ([2], ["red", "green"])}


def test_an_old_train_memory_file_loads_with_its_size_kept_and_is_copied_to_the_other_areas_once(world):
    (journal.STATE).mkdir(parents=True, exist_ok=True)
    (journal.STATE / "train-memory.json").write_text(json.dumps({"size": 3, "recent": ["green", "red"]}))
    queue._train_memory()
    assert queue.TRAIN_SIZE[0] == 3 and queue.RECENT == ["green", "red"]
    assert queue.AREA_MEM == {a: ([3], ["green", "red"]) for a in ("docs", "other", "builder", "engine", "app+engine")}  # #9183: each area has its copy
    queue.TRAIN[0] = train.Cfg(by_area=True)
    queue.AREA_MEM["docs"][0][0] = 1
    queue._train_memory(save_it=True)
    saved = json.loads((journal.STATE / "train-memory.json").read_text())
    assert saved["size"] == 3 and saved["areas"]["docs"]["size"] == 1 and saved["areas"]["other"]["size"] == 3


def test_the_key_off_saves_the_one_list_file_and_boards_every_area_in_one_train(world):
    t = Trained(*world, ["1", "2", "3", "4"])
    by_area(t, {"h1": "app", "h2": "docs", "h3": "other", "h4": "docs"})
    t.go()
    assert t.trains == [["l1/1", "l2/2", "l3/3", "l4/4"]] and t.areas == [None], "no area is passed to the train"
    assert set(json.loads((journal.STATE / "train-memory.json").read_text())) == {"size", "recent", "gate"}, "no areas key (the gate list is local.reliable.no-second-train-on-a-doomed-first)"
    assert all("area" not in r for r in journal.read() if r["event"] == "train")


def _wait(n, head, since):
    return ({"id": f"l{n}"}, {"step": str(n), "head": head, "train_since": since})


def test_with_app_steps_arriving_every_turn_an_other_step_still_boards_within_three_trains(world):
    """#8279 (change 5): the step still boards, bounded by the three-skips rule: it is passed over three app trains (it no longer boards first), then boards on the fourth."""
    queue.TRAIN[0] = train.Cfg(**AREAS_ON)
    procs = types.SimpleNamespace(area_of=lambda h: "other" if h == "o" else "app")
    boarded = []
    for i in range(6):
        got = queue._choose_area([_wait(i, f"a{i}", 100 + i) for i in range(3)] + [_wait(9, "o", 100)], "", procs)
        boarded.append(got[0])
    assert boarded[:4] == ["app", "app", "app", "other"]


def test_a_lone_other_step_after_an_app_train_waits_as_due_says_and_boards_when_it_is_due(world):
    """#8279 (change 5): after an app train a lone `other` step no longer boards at once; it obeys min_steps and max_wait_min."""
    tmp, clock = world
    queue.TRAIN[0] = train.Cfg(**AREAS_ON, max_wait_min=15)
    queue.LAST_AREA[0] = "app"
    procs = types.SimpleNamespace(area_of=lambda h: "other")
    waiting = [_wait(1, "o", clock.t)]
    assert queue._choose_area(waiting, "", procs) is None, "one step, min_steps 3, not waited max_wait_min"
    clock.t += 15 * 60
    assert queue._choose_area(waiting, "", procs)[0] == "other", "max_wait_min is up: it boards"


def test_gather_min_counts_from_when_the_train_is_due_not_from_the_oldest_steps_arrival(world):
    """#8279 (change 5): a train due by max_wait_min waits gather_min for the steps in their checks, however old its oldest step is."""
    tmp, clock = world
    for n in ("1", "2"):
        (tmp / f"b{n}").write_text("brief")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=clock.t)
    lanes[1]["steps"][0]["state"] = "checking"
    queue.save(lanes)
    waiting = [(queue.load()[0], queue.load()[0]["steps"][0])]
    queue.TRAIN[0] = train.Cfg(min_steps=3, max_wait_min=15, max_steps=4, gather_min=5)
    clock.t += 14 * 60
    assert not queue._is_due(waiting, [], ""), "not due yet: 14 min of 15"
    clock.t += 60
    assert not queue._is_due(waiting, [], ""), "due by max_wait_min, but a step is in its check: the gather wait starts now"
    clock.t += 4 * 60
    assert not queue._is_due(waiting, [], ""), "4 of 5 gather minutes since it was due"
    clock.t += 60
    assert queue._is_due(waiting, [], ""), "gather_min since due is up: it starts with what it has"


def test_the_gather_wait_of_two_due_areas_is_kept_per_area_and_each_expires(world):
    """#8279: `_choose_area` asks `_is_due` for every area each pass; one area's ask must not restart another's gather wait."""
    tmp, clock = world
    for n in ("1", "2", "3"):
        (tmp / f"b{n}").write_text("brief")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=clock.t)
    lanes[1]["steps"][0].update(state="train", head="h2", train_since=clock.t + 1)
    lanes[2]["steps"][0]["state"] = "checking"
    queue.save(lanes)
    lanes = queue.load()
    app, other = [(lanes[0], lanes[0]["steps"][0])], [(lanes[1], lanes[1]["steps"][0])]
    queue.TRAIN[0] = train.Cfg(min_steps=1, max_wait_min=15, max_steps=4, gather_min=5)
    assert not queue._is_due(app, [], "", 0, "app") and not queue._is_due(other, [], "", 0, "other"), "both due and gathering"
    clock.t += 5 * 60
    assert queue._is_due(app, [], "", 0, "app"), "app's gather_min since it was due is up"
    assert queue._is_due(other, [], "", 0, "other"), "other's gather wait was not restarted by app's ask"


def test_an_area_passed_over_by_three_trains_boards_next(world):
    queue.TRAIN[0] = train.Cfg(**AREAS_ON)
    procs = types.SimpleNamespace(area_of=lambda h: {"d": "docs", "a": "app"}[h[0]])
    boarded = [queue._choose_area([_wait(1, "d1", 200), _wait(2, "a1", 100), _wait(3, "a2", 100)], "", procs)[0] for _ in range(4)]
    assert boarded == ["docs", "docs", "docs", "app"]


def test_a_step_back_from_owed_not_run_waits_max_wait_min_and_the_second_time_raises_one_alert(world, monkeypatch):
    """2026-12-05: a step came back owed-not-run and boarded the next train 35 s later, six times."""
    t = Trained(*world, ["1"], cfg=train.Cfg(min_steps=1, max_wait_min=45.0))
    t.chain = lambda lane, step, stage: {"ok": True, "head": "h" + step["step"], "why": "", "findings": "", "owed": ["pkg/tests"]}
    t.fake.procs.chain = t.chain
    now = [1000.0]
    monkeypatch.setattr(queue, "_now", lambda: now[0])

    def run_train(spec, tid):
        t.trains.append([x["key"] for x in spec])
        return train.Result(id=tid, candidate="c", steps=[x["key"] for x in spec], landed=[x["key"] for x in spec], result="green",
                            rungs=[{"name": "whole-tests", "ok": True, "dirs": []}])
    t.fake.procs.train_run = run_train
    queue.TRAIN_SIZE[0] = 0
    hs: dict = {}

    def ticks(n=6):
        for _ in range(n):
            queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    ticks()
    assert len(t.trains) == 1 and states()["l1"] == "train", "the first train ran none of the owed dirs"
    now[0] += 600
    ticks()
    assert len(t.trains) == 1, "it waits max_wait_min (45 min) before it boards again"
    assert not [r for r in journal.read() if r.get("event") == "alert"]
    now[0] += 45 * 60
    ticks()
    assert len(t.trains) == 2, "after the wait it boards"
    alerts = [r for r in journal.read() if r.get("event") == "alert" and "owed-not-run twice" in r.get("what", "")]
    assert len(alerts) == 1, "the second time raises one alert"
    now[0] += 45 * 60 + 1
    ticks()
    assert len(t.trains) == 3
    assert len([r for r in journal.read() if r.get("event") == "alert" and "owed-not-run twice" in r.get("what", "")]) == 1, "only the second time"


def _held(world, blocker, paused=False):
    """l2 waits for l1's train (train_wait_land), l1 is in `blocker`'s state: (Trained, loop handles)."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9))
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    lanes = queue.load()
    lanes[0]["paused"] = paused
    lanes[0]["steps"][0].update(blocker)
    lanes[1]["steps"][0].update(state="train", train_wait_land="train-x", train_after=["l1/1"], train_wait_since=world[1]())
    queue.save(lanes)
    return t, hs


@pytest.mark.parametrize("blocker,paused", [({"state": "blocked", "why": "stuck"}, False), ({"state": "parked"}, False),
                                            ({"state": "train", "head": "h1"}, True)])
def test_a_step_held_behind_a_step_that_cannot_move_is_released_with_one_row_naming_it(world, blocker, paused):
    """2026-12-04: gt-2 sat cleared in a paused lane and held two steps behind it for 5 h and 16 h."""
    t, hs = _held(world, blocker, paused)
    queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    b = queue.load()[1]["steps"][0]
    assert "train_wait_land" not in b and "train_after" not in b and b["state"] != "train"
    rows = [r for r in journal.read() if r["event"] == "queue" and r.get("lane") == "l2" and "dropped l1/1" in r.get("detail", "")]
    assert len(rows) == 1 and "cannot move" in rows[0]["detail"]


def test_a_step_held_behind_a_cleared_step_in_a_paused_lane_keeps_waiting(world):
    """The cleared step lands whatever the pause, so what waits for it waits for a real landing."""
    t, hs = _held(world, {"state": "done", "head": "h1", "train_cleared": "train-x"}, paused=True)
    assert queue._pending(["l1/1"]) == ["l1/1"]
    b = queue.load()[1]["steps"][0]
    assert b["train_wait_land"] == "train-x" and b["state"] == "train"


def test_a_step_held_past_two_hours_raises_one_alert_naming_the_chain(world):
    tmp, clock = world
    t, _hs = _held(world, {"state": "done", "head": "h1", "train_cleared": "train-x"}, paused=True)
    queue.held_alert()
    assert not [r for r in journal.read() if r["event"] == "alert"], "not yet two hours"
    clock.t += 3 * 3600
    queue.held_alert()
    queue.held_alert()
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    assert a["lane"] == "l2" and a["actions"] == ["resume", "release"]
    assert "l2/2" in a["what"] and "l1/1 (done cleared)" in a["what"] and "train-x" in a["what"]


def test_the_held_alerts_release_rebases_the_step(world):
    tmp, clock = world
    _held(world, {"state": "done", "head": "h1", "train_cleared": "train-x"}, paused=True)
    clock.t += 3 * 3600
    queue.held_alert()
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    rc, out = queue.answer(a["id"], "release")
    assert rc == 0, out
    b = queue.load()[1]["steps"][0]
    assert b["state"] == "done" and "train_wait_land" not in b


def test_what_waits_behind_a_step_is_named(world):
    _held(world, {"state": "done", "head": "h1"}, paused=True)
    assert queue._behind("l1/1") == ["l2/2"] and queue._behind("l2/2") == []


def test_train_size_sets_the_next_trains_size_in_the_running_loop_and_a_train_result_does_not_undo_it(world):
    """2026-12-04 00:56: a hand edit of train-memory.json (size 4) was overwritten at 01:09 by the loop's value."""
    t = Trained(*world, ["1", "2", "3", "4"], cfg=train.Cfg(max_steps=4))
    queue.TRAIN_SIZE[0] = 1  # what the loop holds in memory
    assert queue.main(types.SimpleNamespace(action="train-size", size=3)) == 0
    t.go(4)
    rows = [r for r in journal.read() if r["event"] == "train"]
    assert rows[0]["size"] == 3 and len(rows[0]["steps"]) == 3, "the next pick takes the size set by hand"
    assert rows[0]["result"] == "green" and rows[1]["size"] >= 3, "one train result later it is not back at the loop's old value"
    assert not (journal.STATE / "train-size").exists(), "the file is read once by the loop"


def test_train_size_refuses_a_size_below_one(world):
    assert queue.main(types.SimpleNamespace(action="train-size", size=0)) == 1 and not (journal.STATE / "train-size").exists()


def test_the_held_alerts_resume_unpauses_the_holder_lane_not_the_held_steps_own(world):
    tmp, clock = world
    _held(world, {"state": "done", "head": "h1", "train_cleared": "train-x"}, paused=True)
    lanes = queue.load()
    lanes[1]["paused"] = True
    queue.save(lanes)
    clock.t += 3 * 3600
    queue.held_alert()
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    rc, out = queue.answer(a["id"], "resume")
    assert rc == 0, out
    after = queue.load()
    assert after[0]["paused"] is False and after[1]["paused"] is True


def test_a_train_size_file_below_one_is_refused_by_the_loop(world):
    Trained(*world, ["1"], cfg=train.Cfg(max_steps=4))
    queue.TRAIN_SIZE[0] = 2
    journal.STATE.mkdir(parents=True, exist_ok=True)
    queue.train_size_file().write_text("0\n")
    queue._size_by_hand()
    assert queue.TRAIN_SIZE[0] == 2 and not queue.train_size_file().exists()


def test_the_held_alerts_resume_is_refused_when_no_holder_lane_is_paused(world):
    tmp, clock = world
    _held(world, {"state": "train", "head": "h1", "train_id": "train-y"}, paused=False)
    clock.t += 3 * 3600
    queue.held_alert()
    (a,) = [r for r in journal.read() if r["event"] == "alert"]
    rc, out = queue.answer(a["id"], "resume")
    assert rc == 1 and "use release" in out
    assert not [r for r in journal.read() if r.get("state") == "resume"], "no resume row for a lane that was never paused"


def _down_since(minutes_ago: float) -> None:
    d = check_tool.swift_down()
    check_tool._swift_down_write({**d, "since": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - minutes_ago * 60))})


def test_swift_down_with_only_app_steps_waiting_boards_the_oldest_alone_as_a_probe(world):
    """local.train.swift-down-probe-train (2026-12-05 10:44-14:35: 18 steps waited, every one an app step or after one): with
    nothing that can board, the oldest app step goes alone, on its timer (local.reliable.probe-honours-its-timer), and one swift-probe
    row names the train and the step."""
    t = _app_world(world, ["1", "2", "3"], {"1", "2", "3"}, train.Cfg(min_steps=1))
    check_tool.swift_down_set("imac:~/g", "SIGSEGV before the test started", "train-0")
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [], "down just now: no probe before swift_probe_min"
    _down_since(25)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]]
    (row,) = [r for r in journal.read() if r["event"] == "swift-probe"]
    assert (row["step"], row["why"], row["kind"]) == ("l1/1", "nothing else can board", "train") and row["train"].startswith("train-")
    assert (check_tool.swift_down() or {}).get("down") is True, "a probe that ran no case leaves the fact down"
    check_tool.swift_down_ran(True, "imac:~/g")  # its Swift run executed a case and was green: recovering
    assert check_tool.swift_down()["down"] is False


def test_no_probe_train_boards_while_the_last_swift_run_was_held_before_any_build_inside_20_minutes(world, monkeypatch):
    """local.train.swift-down-probe-train (2026-12-06 08:21-12:47: eight trains ran their Python rungs 20-30 min each, then held at
    "no build runner fits"): while the last swift-tests row is such a hold younger than SWIFT_PROBE_S, no train probes; the base probe does."""
    t = _app_world(world, ["1", "2", "3"], {"1", "2", "3"}, train.Cfg(min_steps=1))
    check_tool.swift_down_set("", "no build runner fits the Swift tests", "train-0")
    held = {"event": "check", "state": "not-run", "rung": "swift-tests", "runner": "",
            "reason": "no build runner fits the Swift tests (no runner row with a usable GUI session, see the route row); never this Mac"}
    with journal.path().open("a") as f:
        f.write(json.dumps({**held, "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 5 * 60))}) + "\n")
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [] and not [r for r in journal.read() if r["event"] == "swift-probe"], "held 5 minutes ago: no train"
    check_tool._built_set("imac:~/g", {"sha": "s", "xctestrun": "/d/x.xctestrun"})
    ran = {"ok": True, "skipped": False, "results": [{"name": "test", "ok": True, "exit_code": 0, "stdout_tail": "Executed 8 tests, with 0 failures"}]}
    monkeypatch.setattr(check_tool, "_remote_build", lambda *a, **k: ran)
    monkeypatch.setattr(check_tool, "_ssh", lambda *a, **k: subprocess.CompletedProcess([], 255, b"", b""))  # no real ssh
    cfg = check_tool.Config(swift_tests=("xb", "test"), swift_test_target="T", swift_canary=("A",), build_remotes=("imac:~/g",))
    assert check_tool.swift_canary(world[0], cfg, "imac:~/g")["fit"] is True
    assert check_tool.swift_down()["down"] is True, "a fit canary does not end the down fact while the route held the last run"
    with journal.path().open("a") as f:
        f.write(json.dumps({**held, "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 25 * 60))}) + "\n")
    _down_since(25)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]], "held 25 minutes ago: the oldest app step probes"


def test_a_probe_train_held_for_no_build_runner_is_not_sent_again_before_swift_probe_min(world):
    """2026-12-05 evening: with no GUI runner each probe train was cancelled at "no build runner fits" and the next boarded 20 min later;
    with swift_probe_min = 120 the hold keeps the next probe off for 120 min."""
    t = _app_world(world, ["1", "2", "3"], {"1", "2", "3"}, train.Cfg(min_steps=1, swift_probe_min=120))
    check_tool.swift_down_set("", "no build runner fits the Swift tests", "train-0")
    held = {"event": "check", "state": "not-run", "rung": "swift-tests", "runner": "",
            "reason": "no build runner fits the Swift tests (no runner row with a usable GUI session, see the route row); never this Mac"}
    def _held(minutes):
        with journal.path().open("a") as f:
            f.write(json.dumps({**held, "ts": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - minutes * 60))}) + "\n")
    _down_since(200)
    _held(30)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [] and not [r for r in journal.read() if r["event"] == "swift-probe"], "held 30 minutes ago: no probe inside 120"
    _held(125)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]], "the last hold is 125 minutes old: the oldest app step probes"


def test_swift_down_with_a_step_that_can_board_probes_only_after_swift_probe_min(world):
    """The same probe on a timer: the steps that can board keep their trains until [train].swift_probe_min minutes have passed since the
    down time or the last probe; then the oldest app step goes alone."""
    t = _app_world(world, ["1", "2", "3"], {"1", "2"}, train.Cfg(min_steps=1, swift_probe_min=20))
    check_tool.swift_down_set("imac:~/g", "hung", "train-0")
    _down_since(5)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l3/3"]] and not [r for r in journal.read() if r["event"] == "swift-probe"], "5 minutes in: the current behaviour"
    lanes = queue.load()
    lanes[2]["steps"][0].update(state="train", train_since=300)
    lanes[2]["steps"][0].pop("train_id", None)
    queue.save(lanes)
    _down_since(25)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains[-1] == ["l1/1"], "25 minutes in: the oldest app step, alone, though a non-app step waits"
    (row,) = [r for r in journal.read() if r["event"] == "swift-probe"]
    assert row["why"] == "swift_probe_min passed"
    queue.train_when_due(t.fake.procs, None)
    assert t.trains[-1] == ["l3/3"] and len([r for r in journal.read() if r["event"] == "swift-probe"]) == 1, "no second probe inside swift_probe_min"



@pytest.mark.parametrize("result,why,bisect,want", [
    ("cancelled", "", ["merged 2 heads", "cancelled 1803 s in: NOT RUN: no build runner fits the Swift tests"],
     "cancelled 1803 s in: NOT RUN: no build runner fits the Swift tests"),
    ("timeout", "", ["stopped after 60 min with no verdict"], "stopped after 60 min with no verdict"),
    ("infra", "the runner went away", ["x"], "the runner went away"),
])
def test_a_train_with_no_green_verdict_writes_its_reason_in_detail(world, result, why, bisect, want):
    """Bug review 10 (#7303): 90 cancelled rows and 3 timeout rows this week had no `detail`; the reason sat only in `bisect`."""
    t = Trained(*world, ["1"], cfg=train.Cfg(min_steps=1))
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=100)
    queue.save(lanes)
    t.fake.procs.train_run = lambda spec, tid, base="": train.Result(id=tid, steps=["l1/1"], again=["l1/1"], result=result, why=why,
                                                                      bisect=bisect)
    queue.train_when_due(t.fake.procs, None)
    if queue.TRAIN_THREAD[0] is not None:
        queue.TRAIN_THREAD[0].join(10)
    rows = [r for r in journal.read() if r["event"] == "train" and r.get("result") == result]
    assert len(rows) == 1 and rows[0].get("detail") == want, rows



def test_a_step_whose_train_was_swift_held_does_not_board_again_until_a_runner_fits(world):
    """local.reliable.swift-held-is-its-own-result (#7304; 2026-12-05 16:50 to 12-06 12:49 three steps rode about 60 trains, each
    thrown away at a held Swift rung): the train ends `swift-held`; its steps wait (`waits_for: swift-runner`) while the down fact
    is down, and board again once it is recovering or gone. The probe on its timer is the other way back (a test of its own)."""
    t = Trained(*world, ["1"], cfg=train.Cfg(min_steps=1))
    t.fake.procs.touches_app = lambda lane, step: True
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=100)
    queue.save(lanes)
    rode = []

    def held(spec, tid, base=""):
        rode.append(tid)
        check_tool.swift_down_set("imac:~/g", "NOT RUN: no build runner fits the Swift tests", tid)  # as the real rung does
        res = train.run_train([{"key": x["key"], "head": x["head"]} for x in spec], merge=lambda heads: ("c", {}),
                              rung=lambda name, cand, only=(): (None, "NOT RUN: no build runner fits the Swift tests") if name == "swift-tests" else (True, "ok"),
                              rungs_for=lambda h: ["unit", "swift-tests"], tid=tid, touches_app=lambda head: True)
        assert res.result == "swift-held" and res.again == ["l1/1"] and "no build runner fits" in res.why, res
        return res
    t.fake.procs.train_run = held

    def turn():
        queue.train_when_due(t.fake.procs, None)
        if queue.TRAIN_THREAD[0] is not None:
            queue.TRAIN_THREAD[0].join(10)
    turn()
    assert len(rode) == 1
    st = queue.load()[0]["steps"][0]
    assert st["state"] == "train" and st.get("waits_for") == "swift-runner" and not st.get("train_due"), st
    d = check_tool.swift_down()
    check_tool._swift_down_write({**d, "down": False})  # a canary said fit: recovering, yet no train has run a case
    turn()
    assert len(rode) == 2, "recovering (down false): the swift-held step boards (local.reliable.swift-held-is-its-own-result, 2026-12-22)"
    check_tool._swift_down_write({**check_tool.swift_down(), "down": True})
    st = queue.load()[0]["steps"][0]
    assert st["state"] == "train"
    for _ in range(3):
        turn()
    assert len(rode) == 2, "no train while the fact says down"



def test_after_a_probe_train_ends_not_run_no_second_probe_boards_before_swift_probe_min(world):
    """local.reliable.probe-honours-its-timer (#7304; probe trains ran back to back at 01:14, 01:39 and 02:25 on 2026-12-06, 19
    `swift-probe` rows said nothing else can board): with only app steps waiting, a probe boards at most once per swift_probe_min."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=1, swift_probe_min=20))
    t.fake.procs.touches_app = lambda lane, step: True
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=100 + i)
    queue.save(lanes)
    hour_ago = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 3600))
    check_tool._swift_down_write({"down": True, "since": hour_ago, "runner": "imac:~/g", "reason": "no build runner fits", "greens": 0})
    check_tool._state_json_write(check_tool.SWIFT_PROBE, {"at": time.time() - 60, "ran": True, "ok": False})
    assert queue._pick_train("", t.fake.procs) is None, "the last probe was a minute ago"
    check_tool._state_json_write(check_tool.SWIFT_PROBE, {"at": time.time() - 21 * 60, "ran": True, "ok": False})
    got = queue._pick_train("", t.fake.procs)
    assert got is not None and [x["key"] for x in got[1]] == ["l1/1"], "21 min on: the oldest boards alone as the probe"
    assert [r["why"] for r in journal.read() if r["event"] == "swift-probe"] == ["nothing else can board"]


def test_steps_left_unresolved_together_board_alone_next_and_a_step_red_alone_goes_back(world):
    """2026-12-07, train-20261207-102650 and -111304: the same three steps were unresolved together, train after train. A step an
    unresolved train left unjudged boards alone next; unresolved again alone, on a base that judged, it goes back to its lane; when the
    base is what could not judge (base_red), it waits again and is never sent back."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=3))
    base_red = {"l2/2"}

    def run_train(spec, tid):
        keys = [x["key"] for x in spec]
        t.trains.append(keys)
        return train.Result(id=tid, candidate="c", steps=keys, again=keys, result="unresolved", bisect=["no step alone fails it"],
                            base_red=bool(set(keys) & base_red), rungs=[{"name": "swift-tests", "ok": False, "tail": "3 issues"}])
    t.fake.procs.train_run = run_train
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    for _ in range(8):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    assert t.trains[0] == ["l1/1", "l2/2", "l3/3"] and all(len(tr) == 1 for tr in t.trains[1:]), f"together once, then alone: {t.trains}"
    assert {tr[0] for tr in t.trains[1:4]} == {"l1/1", "l2/2", "l3/3"}
    sent = [r for r in journal.read() if r.get("state") == "train-sent-back"]
    assert {r["lane"] for r in sent} == {"l1", "l3"} and "alone in it" in sent[0]["detail"], "the base-red one is never sent back"


def test_a_tooling_unresolved_train_stamps_no_step_and_sends_none_back_even_alone(world):
    """local.train.whole-tests-against-base: a rerun that ran no test judges nothing; its steps do not ride alone for it, and the same
    tooling failure on a one-step train never sends the step back as red."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=3))

    def run_train(spec, tid):
        keys = [x["key"] for x in spec]
        t.trains.append(keys)
        return train.Result(id=tid, candidate="c", steps=keys, again=keys, result="unresolved", tooling=True,
                            rungs=[{"name": "whole-tests", "ok": False, "tail": "no tests ran"}])
    t.fake.procs.train_run = run_train
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    for _ in range(8):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    assert not [r for r in journal.read() if r.get("state") == "train-sent-back"]
    assert not any(st.get("train_unresolved_head") for lane in queue.load() for st in lane["steps"])


def test_a_base_not_run_unresolved_train_stamps_no_step_so_none_rides_solo(world):
    """#9191 (#9170): an unresolved train whose base did not run (`base_not_run`, with `base_red`) judged nothing about
    the steps: none boards alone next, and a one-step train of that kind never sends the step back."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=3))

    def run_train(spec, tid):
        keys = [x["key"] for x in spec]
        t.trains.append(keys)
        return train.Result(id=tid, candidate="c", steps=keys, again=keys, result="unresolved", base_red=True, base_not_run=True,
                            bisect=["the base did not run: it judges nothing, no step is sent back"])
    t.fake.procs.train_run = run_train
    hs: dict = {}
    for _ in range(3):
        queue.tick(t.fake.procs, hs, workers_n=3, push=True, out=lambda s: None)
    assert not any(st.get("train_unresolved_head") for lane in queue.load() for st in lane["steps"])
    assert not [r for r in journal.read() if r.get("state") == "train-sent-back"]


def _stack_cycle_lanes(tmp):
    """2026-12-08 01:45-02:40: engine 1.3 stacked on 1.4; 1.4 rides after importer 1.3 and 1.4; importer 1.3 and 1.4 ride after engine 1.3."""
    for lid, n in (("le", "4"), ("le", "3"), ("li", "5"), ("li", "6")):
        (tmp / f"b{n}").write_text(n)
        queue.add(lid, f"/w/{lid}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    e, i = lanes
    e["cursor"] = 1
    e["steps"][0].update(state="train", head="h4", train_since=1.0, train_after=["li/5", "li/6"])
    e["steps"][1].update(state="train", head="h3", train_since=2.0, stacked_on="4", stack_base="h4")
    i["steps"][0].update(state="train", head="h5", train_since=3.0, train_after=["le/3"])
    i["steps"][1].update(state="train", head="h6", train_since=4.0, train_after=["le/3"])
    queue.save(lanes)


def test_a_cycle_through_a_stack_and_its_base_is_broken_and_a_train_boards(world):
    tmp, _clock = world
    _stack_cycle_lanes(tmp)
    taken = []
    fake = Fake()
    fake.procs.train_run = lambda spec, tid, **k: taken.append([x["key"] for x in spec]) or train.Result(id=tid, steps=[x["key"] for x in spec], again=[x["key"] for x in spec])
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    assert taken and taken[0][:2] == ["le/4", "le/3"], "the stack (the oldest node) rides first, the base ahead of the step on it"
    assert [r for r in journal.read() if r.get("state") == "train-after-cycle"]


def test_waiting_steps_that_none_can_board_raise_one_alert_naming_the_cycle(world, monkeypatch):
    tmp, _clock = world
    _stack_cycle_lanes(tmp)
    monkeypatch.setattr(queue, "_after_no_cycle", lambda waiting: {f"{x['id']}/{s['step']}": set(s.get("train_after") or ()) for x, s in waiting})
    fake = Fake()
    fake.procs.train_run = lambda spec, tid, **k: pytest.fail("no train can board")
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    queue.train_when_due(fake.procs, None)
    rows = [r for r in journal.read() if r.get("event") == "alert" and r.get("step") == "train-stuck"]
    assert len(rows) == 1 and "le/4" in rows[0]["what"] and "li/5" in rows[0]["what"]


def test_a_train_step_boards_wherever_its_lanes_cursor_stands(world):
    """local.train.steps-off-cursor-still-board (2026-12-09: 17 steps sat in `train` for hours): the cursor on a blocked step, or on a
    step after it, hides no earlier `train` step of the lane from the train."""
    tmp, _clock = world
    for n in ("1", "2"):
        (tmp / f"b{n}").write_text(n)
        queue.add("la", "/w/la", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["cursor"] = 1
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=1.0)
    lanes[0]["steps"][1].update(state="blocked", head="h2")
    queue.save(lanes)
    assert [(x["id"], s["step"]) for x, s in queue._waiting_for_train()] == [("la", "1")]
    taken = []
    fake = Fake()
    fake.procs.train_run = lambda spec, tid, **k: taken.append([x["key"] for x in spec]) or train.Result(id=tid, steps=[x["key"] for x in spec], again=[x["key"] for x in spec])
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    assert taken == [["la/1"]]


def test_the_cursor_skips_a_dropped_step(world):
    tmp, _clock = world
    for n in ("1", "2"):
        (tmp / f"b{n}").write_text(n)
        queue.add("la", "/w/la", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "dropped"
    queue.save(lanes)
    queue.tick(Fake().procs, {}, workers_n=1, push=False, out=lambda *a: None)
    assert queue.load()[0]["cursor"] == 1
    assert any(r.get("state") == "cursor-advanced" and "dropped" in r.get("detail", "") for r in journal.read())


def test_a_lane_with_two_train_steps_boards_the_earlier_one_first(world):
    tmp, _clock = world
    for n in ("1", "2"):
        (tmp / f"b{n}").write_text(n)
        queue.add("la", "/w/la", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["cursor"] = 1
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=5.0)
    lanes[0]["steps"][1].update(state="train", head="h2", train_since=1.0)
    queue.save(lanes)
    taken = []
    fake = Fake()
    fake.procs.train_run = lambda spec, tid, **k: taken.append([x["key"] for x in spec]) or train.Result(id=tid, steps=[x["key"] for x in spec], again=[x["key"] for x in spec])
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.TRAIN_SIZE[0] = 2
    queue.train_when_due(fake.procs, None)
    assert taken == [["la/1"]], "one step per lane per train, the earlier first"


def test_a_stacked_step_whose_base_is_not_its_lanes_earliest_train_step_does_not_board_without_it(world):
    """local.train.steps-off-cursor-still-board: a lane holds 1, 2 and 3 (stacked on 2), all in `train`: only 1 boards."""
    tmp, _clock = world
    for n in ("1", "2", "3"):
        (tmp / f"b{n}").write_text(n)
        queue.add("la", "/w/la", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["cursor"] = 3
    for i, s in enumerate(lanes[0]["steps"]):
        s.update(state="train", head=f"h{i}", train_since=float(i + 1))
    lanes[0]["steps"][2]["stacked_on"] = "2"
    queue.save(lanes)
    taken = []
    fake = Fake()
    fake.procs.train_run = lambda spec, tid, **k: taken.append([x["key"] for x in spec]) or train.Result(id=tid, steps=[x["key"] for x in spec], again=[x["key"] for x in spec])
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.TRAIN_SIZE[0] = 3
    queue.train_when_due(fake.procs, None)
    assert taken == [["la/1"]], "3 rides with 2, and 2 waits for 1"


def _cleared_behind_the_cursor(t, upstream, handles=None, chains=None, extra=False):
    """One lane, steps 1 and 2: step 1 cleared by a train, the cursor already on step 2 (queued). A second lane's step waits behind it."""
    lanes = queue.load()
    lanes[0]["cursor"] = 1
    lanes[0]["steps"][0].update(state="done", head="h1", train_cleared="train-X", train_pos=0)
    lanes[0]["steps"].append(dict(lanes[0]["steps"][0], step="2", state="blocked", head="h2", why="x"))
    lanes[0]["steps"][1].pop("train_cleared")
    if extra:
        lanes[0]["steps"].append(dict(lanes[0]["steps"][1], step="4", state="queued", head="", why=""))
    lanes[1]["steps"][0].update(state="done", head="h3", train_cleared="train-X", train_pos=1)
    queue.save(lanes)
    t.fake.procs.on_branch = lambda lane, head: upstream and head == "h1"
    lands = []
    t.fake.procs.land_cleared = lambda lane, head, push, tid, key: lands.append(key) or (0, f"landed {head}")
    for _ in range(3):
        queue.tick(t.fake.procs, {} if handles is None else handles, workers_n=2, push=True, out=lambda s: None, chains=chains)
    return lands


def test_a_cleared_step_behind_its_lanes_cursor_whose_head_is_upstream_lands_and_holds_no_later_step(world):
    t = Trained(*world, ["1", "3"], cfg=train.Cfg(min_steps=9))
    lands = _cleared_behind_the_cursor(t, upstream=True)
    lanes = {x["id"]: x for x in queue.load()}
    assert lanes["l1"]["steps"][0]["state"] == "landed" and "train-X" in lanes["l1"]["steps"][0]["why"]
    assert lanes["l1"]["cursor"] == 1 and lanes["l1"]["steps"][1]["state"] == "blocked", "the cursor stays on its step"
    assert lands == ["l3/3"], "the upstream one needs no landing; the one behind it was not held"
    assert lanes["l3"]["steps"][0]["state"] == "landed"


def test_a_cleared_step_behind_its_lanes_cursor_whose_head_is_not_upstream_is_landed_at_once(world):
    t = Trained(*world, ["1", "3"], cfg=train.Cfg(min_steps=9))
    lands = _cleared_behind_the_cursor(t, upstream=False)
    lanes = {x["id"]: x for x in queue.load()}
    assert sorted(lands) == ["l1/1", "l3/3"]
    assert lanes["l1"]["steps"][0]["state"] == "landed" and lanes["l1"]["cursor"] == 1
    assert lanes["l3"]["steps"][0]["state"] == "landed"


def test_landing_a_cleared_step_off_the_cursor_keeps_the_session_of_the_worker_on_the_cursor_step(world):
    t = Trained(*world, ["1", "3"], cfg=train.Cfg(min_steps=9))
    lanes = queue.load()
    lanes[0].update(feed="feed-dir", session_steps=3, sent_misses=1)
    queue.save(lanes)
    handle, stopped = object(), []
    t.fake.procs.alive = lambda h: True
    t.fake.procs.stop = lambda ln: stopped.append(ln["id"])
    handles, chains = {"l1": handle}, {}
    lands = _cleared_behind_the_cursor(t, upstream=True, handles=handles, chains=chains, extra=True)
    lane = {x["id"]: x for x in queue.load()}["l1"]
    assert lane["steps"][0]["state"] == "landed" and lane["cursor"] == 1
    assert (lane["feed"], lane["session_steps"], lane.get("sent_misses")) == ("feed-dir", 3, 1), "the cursor step's worker session is not ended"
    assert handles == {"l1": handle} and not stopped and chains == {}
    assert not any(r.get("state") == "session-fresh" for r in journal.read())
    assert lands == ["l3/3"]


def test_a_cleared_step_behind_the_cursor_that_split_or_left_parts_waits_for_the_cursor(world):
    t = Trained(*world, ["1", "3"], cfg=train.Cfg(min_steps=9))
    lanes = queue.load()
    lanes[0]["steps"][0]["part2"] = "l1-part2"
    queue.save(lanes)
    lands = _cleared_behind_the_cursor(t, upstream=False)
    lane = {x["id"]: x for x in queue.load()}["l1"]
    assert lane["steps"][0]["state"] == "done" and len(lane["steps"]) == 2 and "l1/1" not in lands, "no part2 step is inserted behind the cursor"


def test_a_cleared_step_behind_the_cursor_that_conflicts_is_blocked_not_queued(world):
    t = Trained(*world, ["1", "3"], cfg=train.Cfg(min_steps=9))
    _cleared_behind_the_cursor(t, upstream=False)
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", train_cleared="train-X")
    queue.save(lanes)
    t.fake.procs.land_cleared = lambda lane, head, push, tid, key: (1, queue.TRAIN_CONFLICT + "x.py")
    queue.tick(t.fake.procs, {}, workers_n=2, push=True, out=lambda s: None, chains=None)
    s = {x["id"]: x for x in queue.load()}["l1"]["steps"][0]
    assert s["state"] == "blocked" and "train_cleared" not in s


def test_a_cleared_last_step_landed_ahead_of_the_cursor_does_not_queue_the_verify_all(world, monkeypatch):
    t = Trained(*world, ["1", "3"], cfg=train.Cfg(min_steps=9))
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="blocked", head="h0", why="x")
    lanes[0]["steps"][0].pop("train_cleared", None)
    lanes[0]["steps"].append(dict(lanes[0]["steps"][0], step="2", state="done", head="h2", train_cleared="train-X", train_pos=0, product=True))
    lanes[0]["cursor"] = 0
    queue.save(lanes)
    t.fake.procs.on_branch = lambda lane, head: True
    monkeypatch.setattr(queue, "_merge_outside", lambda lane, fresh: None)  # the pass's temporary cursor survives the stores, as it does when no store comes first
    verifies = []
    t.fake.procs.verify_all = lambda: verifies.append(1) or (0, "")
    for _ in range(3):
        queue.tick(t.fake.procs, {}, workers_n=2, push=True, out=lambda s: None, chains=None)
    lane = {x["id"]: x for x in queue.load()}["l1"]
    assert lane["steps"][1]["state"] == "landed" and lane["cursor"] == 0
    assert not verifies and not (journal.STATE / queue.VERIFY_PENDING).exists()


def test_a_hung_train_thread_is_timed_out_by_the_tick_and_a_late_result_changes_nothing(world, monkeypatch):
    """#7726: a train whose rung blocks forever (its inner deadline never runs) is timed out by the loop past [train].max_run_min + grace:
    one timeout row with the thread's stack, one alert, its steps wait again and board a new train; the old thread's late result is ignored."""
    import threading
    tmp, clock = world
    monkeypatch.setattr(queue, "FIRST_TID", [""])
    monkeypatch.setattr(queue, "TRAIN_THREAD", [None])
    monkeypatch.setattr(queue, "SECOND", {})
    monkeypatch.setattr(queue, "TRAIN_DONE", {})
    monkeypatch.setattr(queue, "TRAIN_STARTED", {})
    monkeypatch.setattr(queue, "ABANDONED", set())
    alerts = []
    monkeypatch.setattr(queue, "alert", lambda *a, **k: alerts.append(a[2]) or "")
    queue.TRAIN[0] = train.Cfg(min_steps=2, max_run_min=75)
    for n in ("1", "2"):
        (tmp / f"b{n}").write_text("b")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=1.0)
    queue.save(lanes)
    release, calls = threading.Event(), []

    def train_run(spec, tid, base=""):
        keys = [x["key"] for x in spec]
        calls.append(tid)
        if len(calls) == 1:
            release.wait(30)  # the rung that never returns
        return train.Result(id=tid, steps=keys, landed=keys, result="green")
    fake = Fake()
    fake.procs.train_run = train_run
    fake.procs.touches_app = lambda lane, step: False
    queue.train_when_due(fake.procs, {})
    old, hung = queue.FIRST_TID[0], queue.TRAIN_THREAD[0]
    assert queue.train_overdue() == [], "inside its limit the train runs on"
    clock.t += 75 * 60 + queue.TRAIN_GRACE_S + 1
    size_was = queue.TRAIN_STARTED[old][3]
    assert queue.train_overdue() == [old] and queue.train_overdue() == [], "timed out once"
    assert queue.TRAIN_SIZE[0] == max(1, size_was // 2) and queue.RECENT[-1] == "timeout", "#8309: the timed-out train halves the next size"
    assert json.loads((journal.STATE / "train-memory.json").read_text())["size"] == queue.TRAIN_SIZE[0], "and it is kept"
    row = next(r for r in journal.read() if r["event"] == "train" and r.get("result") == "timeout")
    assert row["id"] == old and "release.wait" in row["stack"] and len(alerts) == 1
    assert old not in queue._live_train_ids()
    st = {x["id"]: x["steps"][0] for x in queue.load()}
    assert all(s["state"] == "train" and "train_id" not in s and s["train_since"] == 1.0 for s in st.values()), st
    queue.train_when_due(fake.procs, {})  # a new train boards the same steps while the old thread still hangs
    new = queue.FIRST_TID[0]
    assert new != old and hung.is_alive()
    queue.TRAIN_THREAD[0].join(10)
    landed = {x["id"]: x["steps"][0]["state"] for x in queue.load()}
    release.set()
    hung.join(10)
    assert {x["id"]: x["steps"][0]["state"] for x in queue.load()} == landed, "the late result changed nothing"
    assert any(r.get("state") == "train-late-result" and r["id"] == old for r in journal.read())
    assert len(alerts) == 1


def test_a_step_a_train_sent_back_does_not_board_again_at_the_same_head_but_does_at_a_new_one(world):
    """local.train.sent-back-keeps-its-finding (2026-12-08: github-ci-reds went back three times at one head, each time green on the
    cheap rungs): the same head waits for a retry; a new head boards."""
    t = Trained(*world, ["1"], bad={"h1"}, cfg=train.Cfg(max_steps=1, min_steps=1))
    sent_back_head = {"h": "h1"}
    t.fake.chain = t.fake.procs.chain = lambda lane, step, stage: (stage("checking"), stage("reviewing"), {"ok": True, "head": sent_back_head["h"], "why": "", "findings": ""})[-1]
    hs: dict = {}
    for _ in range(12):
        queue.tick(t.fake.procs, hs, workers_n=1, push=True, out=lambda s: None)
    s = queue.load()[0]["steps"][0]
    assert len(t.trains) == 1, f"one train only: {t.trains}"
    assert s["state"] == "blocked", s["state"]
    assert s["train_red_head"] == "h1" and "swift-tests" in s["train_finding"]
    sent_back_head["h"] = "h1y"  # a new head: the fix round's
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="queued", rounds=0)
    queue.save(lanes)
    for _ in range(12):
        queue.tick(t.fake.procs, hs, workers_n=1, push=True, out=lambda s: None)
    assert len(t.trains) == 2 and queue.load()[0]["steps"][0]["state"] == "landed", f"a new head boards: {t.trains}"


def test_a_train_red_at_a_guard_names_it_to_the_lane_check(world):
    """The guards a train was red at (named in its finding) are the lane check's `train_guards`."""
    st: dict = {}
    ci.keep_finding(st, {"findings": "red at guards\nfailing: check_requirements_matches_pyproject\nx"})
    assert st["train_finding_guards"] == ["check_requirements_matches_pyproject"] and "failing" in st["train_finding"]


def test_a_named_guard_runs_though_the_diff_touches_none_of_its_inputs(tmp_path):
    from fichero_builder import check_tool
    root = tmp_path
    (root / "scripts").mkdir()
    g = root / "scripts" / "check_x.py"
    g.write_text("")
    cfg = check_tool.Config(guard_inputs={"check_x": ["fichero-server/pyproject.toml"]})
    assert check_tool.untouched_guards([g], root, cfg, ["docs/a.md"]) == {g}
    assert check_tool.untouched_guards([g], root, cfg, ["docs/a.md"], force=("check_x",)) == set()


def test_the_forced_run_on_the_merged_base_keeps_the_projects_skipped_guards_skipped(tmp_path, monkeypatch):
    """A guard the project hands to the nightly (`guard_skip`) does not run on the merged tree; only the named one does."""
    from fichero_builder import check_tool
    (tmp_path / "scripts").mkdir()
    for n in ("check_named", "check_other", "check_nightly"):
        (tmp_path / "scripts" / f"{n}.py").write_text("")
    cfg = check_tool.Config(guard_glob="scripts/check_*.py", guard_skip=frozenset({"check_nightly"}))
    seen = {}
    monkeypatch.setattr(check_tool, "_merged_with_base", lambda *a: ("m", "tip0000000"))
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tmp_path))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a: None)
    monkeypatch.setattr(check_tool, "guards", lambda tree, c, *a, **k: seen.update(skip=c.guard_skip) or {"ok": True, "results": []})
    assert check_tool._forced_on_base(tmp_path, "h", tmp_path, cfg, ("check_named",)) is None
    assert seen["skip"] == {"check_other", "check_nightly"}


def test_a_due_train_with_room_waits_gather_min_for_the_steps_in_their_checks(world):
    """local.train.gathers-what-is-near (#7762): with `[train].gather_min` a due train with room does not start while a step of
    another lane is in its check and the oldest waiting step has waited under gather_min; it starts when nothing is near, when the
    time is up, when it is full, or for a step marked due. Off (0): as before."""
    tmp, clock = world
    for n in ("1", "2"):
        (tmp / f"b{n}").write_text("brief")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=clock.t)
    queue.save(lanes)
    waiting = [(queue.load()[0], queue.load()[0]["steps"][0])]
    queue.TRAIN[0] = train.Cfg(min_steps=1, max_wait_min=15, max_steps=4, gather_min=5)
    assert queue._is_due(waiting, [], ""), "nothing is in a check: the train starts at once"
    lanes[1]["steps"][0]["state"] = "checking"
    queue.save(lanes)
    assert not queue._is_due(waiting, [], ""), "a step of another lane is in its check: the train waits for it"
    assert not queue._is_due(waiting, [], "")
    rows = [r for r in journal.read() if r.get("state") == "train-gathering"]
    assert len(rows) == 1 and rows[0]["near"] == ["l2/2"], "one row a spell"
    clock.t += 5 * 60
    assert queue._is_due(waiting, [], ""), "gather_min is up: it starts with what it has"
    clock.t -= 5 * 60
    assert queue._is_due([(waiting[0][0], {**waiting[0][1], "train_due": True})], [], ""), "a step marked due never waits"
    assert queue._is_due(waiting * 4, [], ""), "a full train does not wait"
    queue.TRAIN[0] = train.Cfg(min_steps=1, max_wait_min=15, max_steps=4)
    assert queue._is_due(waiting, [], ""), "gather_min unset: as before"
    with pytest.raises(ValueError, match="gather_min"):
        train.load({"train": {"gather_min": 99}})
    assert train.load({"train": {"gather_min": 5}}).gather_min == 5


def test_steps_with_no_swift_path_board_a_train_beside_the_running_probe_while_swift_is_down(world, monkeypatch):
    """local.train.swift-down-probe-train (#7815: 9 steps that touch no Swift waited behind a probe train, the second train refused while
    Swift was down): they ride a train of their own, on no base, while the probe runs."""
    import threading
    for k in ("FIRST_TID", "PROBE_TID", "TRAIN_THREAD"):
        monkeypatch.setattr(queue, k, [None] if k == "TRAIN_THREAD" else [""], raising=False)
    monkeypatch.setattr(queue, "SECOND", {})
    t = _app_world(world, ["1", "2", "3"], {"1"}, train.Cfg(min_steps=1, swift_probe_min=20))
    gate, ran = threading.Event(), []
    inner = t.fake.procs.train_run

    def run(spec, tid, base=""):
        ran.append(([x["key"] for x in spec], base))
        if [x["key"] for x in spec] == ["l1/1"]:
            gate.wait(10)  # the probe train is still running
        return inner(spec, tid)
    t.fake.procs.train_run = run
    check_tool.swift_down_set("imac:~/g", "hung", "train-0")
    _down_since(25)
    lanes = queue.load()
    for x in lanes[1:]:
        x["steps"][0]["state"] = "wait"  # only the app step waits for now
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, {})
    for _ in range(100):
        if ran:
            break
        time.sleep(0.05)
    assert ran == [(["l1/1"], "")], "the probe boards alone"
    lanes = queue.load()
    for x in lanes[1:]:
        x["steps"][0]["state"] = "train"
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, {})
    queue.SECOND["thread"].join(10)
    gate.set()
    queue.TRAIN_THREAD[0].join(10)
    assert [r[0] for r in ran[1:]] == [["l2/2", "l3/3"]] and ran[1][1] == "", "the steps with no Swift path ride beside the probe, on no base"


def test_every_train_writes_a_started_row_with_its_id_steps_and_area(world):
    """#7816: only a swift-probe train said it started; a plain train showed up in the journal only when it ended."""
    t = Trained(*world, ["1", "2", "3", "4"])
    t.go()
    (row,) = [r for r in journal.read() if r["event"] == "train-start"]
    assert row["steps"] == t.trains[0] and row["id"] and "area" in row


def test_a_step_that_turns_a_train_red_twice_on_the_same_check_is_parked_with_an_alert(world, monkeypatch):
    """#8091: deps/ultralytics-floor made five trains red on check_requirements_matches_pyproject."""
    Trained(*world, ["1"])
    alerts = []
    monkeypatch.setattr(queue, "alert", lambda *a: alerts.append(a))

    def red(tid, head, why):
        lanes = queue.load()
        lanes[0]["steps"][0].update(state="train", head=head, train_id=tid)
        queue.save(lanes)
        spec = [{"key": "l1/1", "head": head}]
        queue.apply_train(train.Result(id=tid, steps=["l1/1"], back={"l1/1": {"kind": "red", "why": why, "findings": why}}, result="red"), spec)
        return queue.load()[0]["steps"][0]

    first = red("t1", "h1", "check_requirements_matches_pyproject: red")
    assert first["state"] == "train" and "train_back" in first and not alerts, "the first red goes back to the lane"
    lanes = queue.load()
    lanes[0]["steps"][0].pop("train_back")
    queue.save(lanes)
    second = red("t2", "h2", "check_requirements_matches_pyproject: red again")
    assert second["state"] == "parked" and "train_back" not in second and "second time" in second["why"]
    assert len(alerts) == 1
    other = red("t3", "h3", "check_other_guard: a different red")
    assert other["state"] == "train", "a different failing check is not the same red"


def test_a_cleared_step_whose_landing_errored_but_whose_commits_are_on_origin_lands_on_its_next_check(world):
    """12-18 15:55: the landing push said "RPC failed; HTTP2 framing" yet went through; the step was blocked ("landing refused"), and
    its retry's "no commits over origin/integration" blocked it again. A step a train cleared that has no commits over origin LANDED."""
    t = Trained(*world, ["1", "3"], cfg=train.Cfg(min_steps=9))
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="done", head="h1", train_cleared="train-X")
    queue.save(lanes)
    t.fake.procs.land_cleared = lambda lane, head, push, tid, key: (1, "REFUSED (push): push: error: RPC failed; curl 16 Error in the HTTP2 framing layer")
    queue.tick(t.fake.procs, {}, workers_n=2, push=True, out=lambda s: None, chains=None)
    s = {x["id"]: x for x in queue.load()}["l1"]["steps"][0]
    assert s["state"] == "blocked" and s["was_cleared"] == "train-X" and "train_cleared" not in s
    lanes = queue.load()
    lanes[0]["steps"][0]["state"] = "done"  # a retry: the check runs again and finds every commit on origin
    queue.save(lanes)
    t.fake.procs.chain = lambda lane, s, cb: {"ok": False, "kind": "already-landed", "why": "the worktree has no commits over origin/integration"}
    t.fake.procs.landed = lambda *a: pytest.fail("a landed step is never pushed again")
    t.fake.procs.on_branch = lambda lane, head: False  # the lane's tree has not fetched yet: only the check's own fetch saw origin
    queue.tick(t.fake.procs, {}, workers_n=2, push=True, out=lambda s: None, chains=None)
    lane = {x["id"]: x for x in queue.load()}["l1"]
    assert lane["steps"][0]["state"] == "landed" and lane["cursor"] >= 1 and "was_cleared" not in lane["steps"][0]


def test_the_merged_base_guard_run_gets_the_same_changed_paths_as_the_first_run(tmp_path, monkeypatch):
    """#8091: with guards_by_diff the first guards run and the one over head merged with the base are selected by the same diff."""
    from fichero_builder import check_tool
    cfg = check_tool.Config(guard_glob="scripts/check_*.py", guards_by_diff=True)
    seen = []
    monkeypatch.setattr(check_tool, "_lines", lambda *a: ["docs/a.md"])
    monkeypatch.setattr(check_tool, "_merged_with_base", lambda *a: ("m", "tip0000000"))
    monkeypatch.setattr(check_tool, "_scratch_tree", lambda *a, **k: str(tmp_path))
    monkeypatch.setattr(check_tool, "drop_tree", lambda *a: None)
    monkeypatch.setattr(check_tool, "guards", lambda tree, c, changed=None, force=(): seen.append(changed) or {"ok": True, "results": []})
    assert check_tool.guards_on_current_base(tmp_path, "since", "head", tmp_path, cfg, tmp_path)["ok"]
    assert seen == [["docs/a.md"], ["docs/a.md"]]


def test_a_merge_conflict_or_a_missing_tip_in_the_merged_base_run_is_red_not_green(tmp_path, monkeypatch):
    """#8091 part 4: `_forced_on_base` returned None (green) when head did not merge with the base; a conflict is red, head holding the tip is not."""
    from fichero_builder import check_tool
    cfg = check_tool.Config()
    monkeypatch.setattr(check_tool, "_merged_with_base", lambda *a: ("", "tip0000000"))
    monkeypatch.setattr(check_tool, "_git", lambda *a: {"ok": False})  # the tip is not an ancestor: a conflict
    red = check_tool._forced_on_base(tmp_path, "h", tmp_path, cfg, ())
    assert red and not red["ok"] and "does not merge cleanly" in red["reason"]
    monkeypatch.setattr(check_tool, "_git", lambda *a: {"ok": True})  # head already holds the tip
    assert check_tool._forced_on_base(tmp_path, "h", tmp_path, cfg, ()) is None
    monkeypatch.setattr(check_tool, "_merged_with_base", lambda *a: ("", ""))
    assert not check_tool._forced_on_base(tmp_path, "h", tmp_path, cfg, ())["ok"]


def test_a_known_red_never_excuses_a_test_under_a_touched_directory():
    """#8091 part 4: a red test file under tests/unit/<touched src dir> is the lane's, though it is on the known-reds list."""
    from fichero_builder import affected
    changed = ["fichero-server/src/fichero_server/db/store.py"]
    assert affected.under_touched_dir("fichero-server/tests/unit/db/test_x.py", changed)
    assert not affected.under_touched_dir("fichero-server/tests/unit/media/test_x.py", changed)


def test_restored_capacity_of_one_is_lifted_to_size_min_and_gathering_ignores_incompatible_steps(world, monkeypatch):
    """train-fill (#6589): a memory of size 1 does not make a train of one; a step of another area in its check is not waited for."""
    tmp, clock = world
    monkeypatch.setattr(queue, "GATHER_TOLD", [0.0])  # the told-once marker outlives the test that set it
    for n in ("1", "2", "3", "4"):
        (tmp / f"b{n}").write_text("brief")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    for i in range(3):
        lanes[i]["steps"][0].update(state="train", head=f"h{i}", train_since=clock.t - 3600, train_area="app", train_area_head=f"h{i}")
    queue.save(lanes)
    queue.TRAIN[0] = train.Cfg(min_steps=3, size_min=3, max_steps=8, by_area=True)
    (tmp / "s").mkdir(exist_ok=True)
    (tmp / "s" / "train-memory.json").write_text('{"size": 1, "recent": []}')
    queue._train_memory()
    assert queue.TRAIN_SIZE[0] == 3
    assert queue._pick_train("")[2] == 3
    lanes = queue.load()
    lanes[2]["steps"][0].update(state="checking", train_area="docs")
    lanes[3]["steps"][0].update(state="checking", train_area="app")
    for s in lanes[0]["steps"] + lanes[1]["steps"]:
        s["train_since"] = clock.t
    queue.save(lanes)
    queue.TRAIN[0] = train.Cfg(min_steps=1, size_min=1, max_steps=8, by_area=True, gather_min=5)
    lanes = queue.load()
    waiting = [(lanes[i], lanes[i]["steps"][0]) for i in range(2)]
    queue._gathering(waiting)
    row = [r for r in journal.read() if r.get("state") == "train-gathering"][-1]
    assert row["near"] == ["l4/4"]


def _lone_world(world, area="other", n=2, state=None):
    tmp, clock = world
    for i in range(1, n + 1):
        (tmp / f"b{i}").write_text("brief")
        queue.add(f"l{i}", f"/w/l{i}", str(i), str(tmp / f"b{i}"), [i])
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=clock.t, train_area=area, train_area_head="h1")
    if state:
        lanes[1]["steps"][0].update(state=state, train_area=area)
    queue.save(lanes)
    queue.TRAIN[0] = train.Cfg(min_steps=3, max_wait_min=15, max_steps=8, by_area=True, gather_min=1, lone_wait_min=3)
    lane = queue.load()[0]
    return clock, [(lane, lane["steps"][0])]


def test_a_lone_non_swift_step_leaves_after_lone_wait_min_not_max_wait_min(world):
    """local.train.lone-step-leaves-early (#8217)."""
    clock, waiting = _lone_world(world)
    assert not queue._is_due(waiting, [], ""), "just arrived: waits"
    clock.t += 3 * 60
    assert queue._is_due(waiting, [], ""), "alone for 3 min: it leaves"
    queue.TRAIN[0] = train.Cfg(min_steps=3, max_wait_min=15, max_steps=8, by_area=True, gather_min=1)
    assert not queue._is_due(waiting, [], ""), "lone_wait_min unset: waits for min_steps or max_wait_min"


def test_a_lone_step_waits_for_an_imminent_same_area_companion_but_not_another_area(world):
    clock, waiting = _lone_world(world, state="checking")
    clock.t += 4 * 60
    assert not queue._is_due(waiting, [], ""), "a same-area step is in its check: it rides along"
    clock, waiting = _lone_world(world, state="checking")
    lanes = queue.load()
    lanes[1]["steps"][0]["train_area"] = "app"
    queue.save(lanes)
    clock.t += 4 * 60
    assert queue._is_due(waiting, [], ""), "the one in its check is an app step: not within reach, the lone step leaves"


def test_a_lone_swift_step_and_a_busy_runner_keep_batching(world):
    clock, waiting = _lone_world(world, area="app")
    clock.t += 4 * 60
    assert not queue._is_due(waiting, [], ""), "an app step keeps batching"
    clock, waiting = _lone_world(world)
    clock.t += 4 * 60
    assert not queue._is_due(waiting, [], "t1"), "a train runs: the second train needs min_steps"
    assert queue._is_due(waiting, [], "") and train.load({"train": {"lone_wait_min": 3}}).lone_wait_min == 3
    with pytest.raises(ValueError, match="lone_wait_min"):
        train.load({"train": {"lone_wait_min": 99}})


def test_an_area_table_overrides_boarding_for_that_area_only(world):
    """local.train.settings-per-area: [train.other] max_wait_min boards an "other" step early; an app step keeps [train]'s."""
    clock, waiting = _lone_world(world, n=1)
    queue.TRAIN[0] = train.load({"train": {"by_area": True, "min_steps": 3, "max_wait_min": 15, "other": {"max_wait_min": 2, "min_steps": 1}}})
    clock.t += 3 * 60
    assert queue._is_due(waiting, [], "", 0, "other") and not queue._is_due(waiting, [], "", 0, "app")


def test_area_tables_are_validated():
    cfg = train.load({"train": {"min_steps": 3, "max_wait_min": 15, "app": {"min_steps": 2, "gather_min": 3}}})
    assert (train_areas.overlay(cfg, "app").min_steps, train_areas.overlay(cfg, "app").gather_min, train_areas.overlay(cfg, "other").min_steps, cfg.areas["app"]) == (2, 3.0, 3, {"min_steps": 2, "gather_min": 3.0})
    for bad in ({"app": {"overlap": 2}}, {"app": {"gather_min": 99}}, {"docs": 3}, {"lone_wait_min": 3, "other": {"lone_wait_min": 99}}):
        with pytest.raises(ValueError, match=r"\[train"):
            train.load({"train": {"max_wait_min": 15, **bad}})


def _files_world(world, names, files, cfg=None):
    """Single-step lanes l<n> waiting in `train` with heads h<n>; `files` maps a step to the paths its commits touch (a step not in it is unread)."""
    t = Trained(*world, names, cfg=cfg or train.Cfg(min_steps=1))
    t.fake.procs.step_files = lambda lane, step: files.get(step["step"], [])
    lanes = queue.load()
    for i, x in enumerate(lanes):
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=100 + i)
    queue.save(lanes)
    return t


def test_a_candidate_conflict_holds_only_the_earlier_steps_that_share_a_file(world):
    """local.train.conflict-holders-only (#8421): l3 conflicted in the train of l1, l2, l3; only l1 touches l3's file, so l2 holds nothing."""
    t = _files_world(world, ["1", "2", "3"], {"1": ["a.py"], "2": ["b.py"], "3": ["a.py", "c.py"]})
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(train_id="train-x")
    lanes[2]["steps"][0]["train_after"] = ["l2/2", "l1/1", "l9/9"]  # an old hold: replaced, not added to
    queue.save(lanes)
    spec = [{"key": f"l{n}/{n}", "head": f"h{n}"} for n in "123"]
    res = train.Result(id="train-x", steps=[x["key"] for x in spec], landed=["l1/1", "l2/2"], back={"l3/3": {"kind": "conflict", "why": "x"}}, result="conflict")
    queue.apply_train(res, spec, t.fake.procs)
    s = queue.load()[2]["steps"][0]
    assert s["train_after"] == ["l1/1"] and s["train_wait_land"] == "train-x"
    row = [r for r in journal.read() if r.get("state") == "train-conflict-held"]
    assert len(row) == 1 and row[0]["other"] == "l1/1"


def test_a_candidate_conflict_with_unreadable_diffs_keeps_every_earlier_step(world):
    """local.train.conflict-holders-only: a diff that cannot be read keeps the edge."""
    t = _files_world(world, ["1", "2", "3"], {"1": ["a.py"], "3": ["a.py"]})  # l2 is unread
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(train_id="train-x")
    queue.save(lanes)
    spec = [{"key": f"l{n}/{n}", "head": f"h{n}"} for n in "123"]
    res = train.Result(id="train-x", steps=[x["key"] for x in spec], landed=["l1/1", "l2/2"], back={"l3/3": {"kind": "conflict", "why": "x"}}, result="conflict")
    queue.apply_train(res, spec, t.fake.procs)
    assert queue.load()[2]["steps"][0]["train_after"] == ["l1/1", "l2/2"]


def test_a_candidate_conflict_with_one_unreadable_diff_keeps_every_earlier_step_though_another_is_disjoint(world):
    """local.train.conflict-holders-only (#8760): l1 is readable and disjoint from l3, l2 cannot be read: both stay, not only l2."""
    t = _files_world(world, ["1", "2", "3"], {"1": ["b.py"], "3": ["a.py"]})  # l2 is unread
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(train_id="train-x")
    queue.save(lanes)
    spec = [{"key": f"l{n}/{n}", "head": f"h{n}"} for n in "123"]
    res = train.Result(id="train-x", steps=[x["key"] for x in spec], landed=["l1/1", "l2/2"], back={"l3/3": {"kind": "conflict", "why": "x"}}, result="conflict")
    queue.apply_train(res, spec, t.fake.procs)
    assert queue.load()[2]["steps"][0]["train_after"] == ["l1/1", "l2/2"]


@pytest.mark.parametrize("pred_train,released", [("train-x", False), ("train-y", True)])
def test_only_a_predecessor_in_the_original_train_holds_a_disjoint_step(world, pred_train, released):
    """local.train.live-order-only (#8759): l2 waits on train-x; l1 running in train-y (a different train) is no live order for it."""
    t = _files_world(world, ["1", "2"], {"1": ["a.py"], "2": ["b.py"]}, train.Cfg(min_steps=9))
    lanes = queue.load()
    lanes[0]["steps"][0]["train_id"] = pred_train
    lanes[1]["steps"][0].update(train_wait_land="train-x", train_after=["l1/1"], train_wait_since=world[1]())
    queue.save(lanes)
    lanes = queue.load()
    assert (queue_after.live(t.fake.procs, lanes[1], lanes[1]["steps"][0], ["l1/1"], lanes) == []) is released


@pytest.mark.parametrize("l1,files,released", [({}, {"1": ["a.py"], "2": ["b.py"]}, True),  # waits for a train, shares nothing: not a holder
                                               ({}, {"1": ["a.py"], "2": ["a.py"]}, False),  # a movable predecessor sharing a file holds
                                               ({"train_cleared": "train-y"}, {"1": ["a.py"], "2": ["b.py"]}, False),  # cleared: live order
                                               ({}, {"2": ["b.py"]}, False)])  # l1's diff cannot be read: the edge stays
def test_a_held_step_waits_only_for_a_live_predecessor_or_one_sharing_files(world, l1, files, released):
    """local.train.live-order-only (#8421)."""
    t = _files_world(world, ["1", "2"], files, train.Cfg(min_steps=9))
    lanes = queue.load()
    lanes[0]["steps"][0].update(l1)
    lanes[1]["steps"][0].update(train_wait_land="train-x", train_after=["l1/1"], train_wait_since=world[1]())
    queue.save(lanes)
    queue.tick(t.fake.procs, {}, workers_n=2, push=True, out=lambda s: None)
    b = queue.load()[1]["steps"][0]
    assert ("train_wait_land" not in b) is released, b


def test_a_stale_train_after_between_disjoint_steps_does_not_keep_either_from_boarding(world):
    """local.train.disjoint-steps-board (#8421): l2 rides after l1 by an old edge, but their heads share no file: one train takes both."""
    t = _files_world(world, ["1", "2"], {"1": ["a.py"], "2": ["b.py"]})
    lanes = queue.load()
    lanes[1]["steps"][0]["train_after"] = ["l1/1"]
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1", "l2/2"]]


@pytest.mark.parametrize("files", [{"1": ["a.py"], "2": ["a.py"]}, {"1": ["a.py"]}])
def test_a_train_after_between_steps_sharing_a_file_or_unread_still_holds_the_later_one_back(world, files):
    """local.train.disjoint-steps-board: the edge stays when the files overlap, and when a diff cannot be read."""
    t = _files_world(world, ["1", "2"], files)
    lanes = queue.load()
    lanes[1]["steps"][0]["train_after"] = ["l1/1"]
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]]


GEN = ["fichero-server/src/fichero_server/api/contract_identity_generated.py", "fichero/fichero-api-client/Sources/FicheroAPIClient/ContractIdentity.generated.swift"]


def test_steps_sharing_only_generated_files_board_one_train_despite_a_train_after_edge(world):
    """local.train.disjoint-steps-board (#8421): l2 rides after l1, but the only files they share are the contract-identity generated files
    the train re-bakes: one train takes both."""
    t = _files_world(world, ["1", "2"], {"1": ["a.py", *GEN], "2": ["b.py", *GEN]})
    t.fake.procs.generated = tuple(GEN)
    lanes = queue.load()
    lanes[1]["steps"][0]["train_after"] = ["l1/1"]
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1", "l2/2"]]


def test_a_shared_real_source_file_still_holds_the_later_step_when_generated_files_are_shared_too(world):
    """local.train.disjoint-steps-board: a shared file that is not generated keeps the edge."""
    t = _files_world(world, ["1", "2"], {"1": ["a.py", *GEN], "2": ["a.py", *GEN]})
    t.fake.procs.generated = tuple(GEN)
    lanes = queue.load()
    lanes[1]["steps"][0]["train_after"] = ["l1/1"]
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]]


@pytest.mark.parametrize("names,real", [(GEN, []), ([*GEN, "a.py"], [*GEN, "a.py"]), (["a.py"], ["a.py"])])
def test_a_premerge_conflict_in_only_generated_files_is_no_conflict(names, real):
    """local.train.disjoint-steps-board: a DONE whose test-merge conflicts only in generated files is not held out of the other's train."""
    assert queue_after.real_conflicts(names, tuple(GEN)) == real


def test_a_predecessor_running_in_its_train_holds_a_disjoint_step(world):
    """local.train.live-order-only: a step on a train that runs is live order whatever its files."""
    t = _files_world(world, ["1", "2"], {"1": ["a.py"], "2": ["b.py"]})
    lanes = queue.load()
    lanes[0]["steps"][0]["train_id"] = "train-y"
    queue.save(lanes)
    lanes = queue.load()
    assert queue_after.live(t.fake.procs, lanes[1], lanes[1]["steps"][0], ["l1/1"]) == ["l1/1"]


def test_no_probe_train_boards_while_every_swift_machine_is_benched_until_a_newer_fit_canary(world):
    """local.reliable.runner-fit-is-one-answer (#8420; 23:30 train 232957 ran every rung for 11 min, then swift_tests refused: every runner benched):
    a probe train boards only when a Swift runner is eligible now, so a fresh runner fault on every Swift machine holds it, and a fit canary
    newer than the fault lets it board."""
    t = _app_world(world, ["1", "2", "3"], {"1", "2", "3"}, train.Cfg(min_steps=1))
    check_tool.swift_down_set("imac:~/g", "hung", "train-0")
    _down_since(25)
    for m in ("imac:~/g", "m4:~/g"):
        journal.append("check", state="not-run", rung="swift-tests", reason="the test host never connected", runner=m, runner_fault=True)
    assert set(check_tool.swift_benched()) == {"imac", "m4"}
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [] and not [r for r in journal.read() if r["event"] == "swift-probe"], "every Swift machine is benched: no probe train"
    time.sleep(1.1)  # the fault row's second
    check_tool._state_json_write(check_tool.SWIFT_CANARY, {"imac:~/g": {"fit": True, "why": "", "at": time.time(), "cases": 8}})
    assert set(check_tool.swift_benched()) == {"m4"}
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]], "a fit canary newer than the fault: the probe boards"

# local.train.areas-run-at-once ([train].areas_at_once)
AT_ONCE = dict(by_area=True, areas_at_once=True, min_steps=1, max_run_min=100000)  # the fake clock jumps ten minutes a tick while a real thread runs


def go_threaded(t):
    """The loop with lanes_n above 1, as it runs live: a train runs on its own thread, so the tick goes on while it runs."""
    return queue.run(t.fake.procs, workers_n=2, push=True, lanes_n=2, out=lambda s: None)


class Overlap:
    """Wraps a Trained's train run: every train waits (up to `wait` s) until `target` trains have started, and the peak of trains running at once is kept."""

    def __init__(self, t, target, wait=30.0, hold=None):
        import threading
        self.t, self.target, self.wait, self.hold = t, target, wait, hold or {}
        self.lock, self.active, self.peak, self.started = threading.Lock(), 0, 0, []
        self.seen = threading.Event()
        self.inner = t.fake.procs.train_run
        t.fake.procs.train_run = self.run

    def run(self, spec, tid, **kw):
        with self.lock:
            self.active += 1
            self.peak = max(self.peak, self.active)
            self.started.append(kw.get("area"))
            if len(self.started) >= self.target:
                self.seen.set()
        try:
            self.seen.wait(self.wait)
            if (until := self.hold.get(kw.get("area"))) and not until[1]:  # held once, until the cancel flag of this train is set
                until[1].append(1)
                deadline = time.time() + self.wait
                while not train.CANCEL.get(tid) and time.time() < deadline:
                    time.sleep(0.01)
            return self.inner(spec, tid, **kw)
        finally:
            with self.lock:
                self.active -= 1


def test_two_areas_waiting_start_two_trains_at_once(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(**AT_ONCE))
    by_area(t, {"h1": "app", "h2": "docs"})
    o = Overlap(t, 2)
    go_threaded(t)
    assert o.peak == 2 and sorted(o.started) == ["app", "docs"], "the docs train did not wait for the app train"
    assert set(states().values()) == {"landed"}


def test_two_app_steps_make_one_train_at_a_time(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(**AT_ONCE))
    by_area(t, {"h1": "app", "h2": "app"})
    o = Overlap(t, 2, wait=1.0)
    go_threaded(t)
    assert o.peak == 1 and len(t.trains) >= 1 and set(states().values()) == {"landed"}, "never two trains of one area"


def test_with_the_key_off_an_app_and_a_docs_step_do_not_run_trains_together(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(by_area=True, min_steps=1, max_run_min=100000))
    by_area(t, {"h1": "app", "h2": "docs"})
    o = Overlap(t, 2, wait=1.0)
    go_threaded(t)
    assert o.peak == 1 and set(states().values()) == {"landed"}


def test_a_landing_in_the_app_area_restarts_the_other_area_train_on_the_new_tip_once(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(**AT_ONCE))
    by_area(t, {"h1": "app", "h2": "other"})
    Overlap(t, 2, hold={"other": ("cancel", [])})
    go_threaded(t)
    rows = [r for r in journal.read() if r["event"] == "train"]
    assert any(r.get("state") == "train-rebase" and "app area" in r["detail"] for r in rows), "the landing named the train it restarts"
    assert [r["result"] for r in rows if r.get("result") == "cancelled"] == ["cancelled"], "the other area's train stopped once"
    assert "tip moved" in [r for r in rows if r.get("result") == "cancelled"][0]["detail"]
    assert t.trains.count(["l2/2"]) == 2 and set(states().values()) == {"landed"}, "its step boarded again and landed"


def test_a_landing_in_the_docs_area_leaves_the_other_area_train_running(world):
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(**AT_ONCE))
    by_area(t, {"h1": "docs", "h2": "app"})
    Overlap(t, 2)
    go_threaded(t)
    assert not [r for r in journal.read() if r["event"] == "train" and r.get("state") == "train-rebase"] and t.trains.count(["l2/2"]) == 1


def _app_lands_while_other_runs(world, files, why=""):
    """An app and an other train at once; the other one is still running when the app one lands. `files`: {head: its files}."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(**AT_ONCE))
    by_area(t, {"h1": "app", "h2": "other"})
    t.fake.procs.step_files = lambda lane, step: files[step["head"]]
    checks = []
    t.fake.procs.merge_check = lambda tid, heads, spec: checks.append(sorted(heads)) or why
    real = t.fake.procs.train_run

    def run(spec, tid, **kw):  # the other area's train goes on only once the app landing has said what it does to it
        deadline = time.time() + 30
        while kw.get("area") == "other" and time.time() < deadline \
                and not any(r.get("state") in ("train-kept", "train-rebase") for r in journal.read()):
            time.sleep(0.01)
        return real(spec, tid, **kw)
    t.fake.procs.train_run = run
    Overlap(t, 2)
    go_threaded(t)
    cancelled = [r for r in journal.read() if r["event"] == "train" and r.get("result") == "cancelled"]
    return t, checks, cancelled


def test_a_landing_with_disjoint_files_leaves_the_other_train_running_and_rechecks_only_the_merge(world):
    """local.train.areas-run-at-once (#8487): the running train is not cancelled and lands after the cheap merge check."""
    t, checks, cancelled = _app_lands_while_other_runs(world, {"h1": ["app.swift"], "h2": ["builder.py"]})
    assert cancelled == [] and t.trains.count(["l2/2"]) == 1, "one run of the other train: no build or Swift rung again"
    assert checks == [["h1", "h2"]], "the merge of the landed step and its own, once"
    assert set(states().values()) == {"landed"}


def test_a_landing_with_a_shared_file_restarts_the_other_train(world):
    t, checks, cancelled = _app_lands_while_other_runs(world, {"h1": ["a.py", "both.py"], "h2": ["both.py"]})
    restarts = [r for r in journal.read() if r["event"] == "train" and r.get("state") == "train-restart"]
    assert len(restarts) == 1 and cancelled == [] and t.trains.count(["l2/2"]) == 2
    assert checks == [] and set(states().values()) == {"landed"}


def test_a_failed_merge_check_restarts_the_train_that_ran_on(world):
    t, checks, cancelled = _app_lands_while_other_runs(world, {"h1": ["app.swift"], "h2": ["builder.py"]}, why="guards red")
    assert len(checks) == 1 and len(cancelled) == 1 and "guards red" in cancelled[0]["detail"] and t.trains.count(["l2/2"]) == 2
    assert set(states().values()) == {"landed"}


def test_a_disjoint_landing_in_the_other_area_keeps_the_running_train_and_its_green_rungs(world):
    """local.train.areas-run-at-once (#8425): the running train is kept, its one run (the rungs it found green) is not repeated; only the merge is checked."""
    t, checks, cancelled = _app_lands_while_other_runs(world, {"h1": ["app.swift"], "h2": ["builder.py"]})
    kept = [r for r in journal.read() if r["event"] == "train" and r.get("state") == "train-kept"]
    assert len(kept) == 1 and "no file" in kept[0]["detail"], "the landing names the train it leaves running"
    assert cancelled == [] and t.trains.count(["l2/2"]) == 1, "no second run: the green rungs stand"
    assert checks == [["h1", "h2"]], "only the merge check runs over the new tip"
    assert set(states().values()) == {"landed"}


def test_a_landing_that_touches_a_step_file_restarts_the_running_train_on_the_new_tip(world):
    """local.train.areas-run-at-once (#8567): a shared file cancels the running run once; the train restarts on the new tip (its own steps
    merged onto it) and lands. Its unreached green rungs are passed on the restart (train_rebase tests)."""
    t, checks, cancelled = _app_lands_while_other_runs(world, {"h1": ["app.py", "shared.py"], "h2": ["shared.py"]})
    restarts = [r for r in journal.read() if r["event"] == "train" and r.get("state") == "train-restart"]
    assert len(restarts) == 1 and cancelled == [], "one restart on the tip, and no cancelled result of the train"
    assert t.trains.count(["l2/2"]) == 2 and checks == [] and set(states().values()) == {"landed"}
    assert t.resumes[-1] == {"candidate": "h2", "passed": {}, "conflicts": {}}, "the restart merges the train's steps onto the tip as it is now"


def test_the_merge_check_runs_only_the_guards_on_the_merge():
    ran = []
    def merge(heads):
        return "cand", {}

    def rung(name, cand):
        ran.append((name, cand))
        return True, "ok"
    assert area_trains.merged(["a", "b"], merge, rung)[1] == "" and ran == [("guards", "cand")]
    assert "conflicts" in area_trains.merged(["a"], lambda h: ("c", {"a": "conflict"}), rung)[1] and len(ran) == 1
    assert "boom" in area_trains.merged(["a"], merge, lambda n, c: (False, "boom"))[1]
    assert area_trains.merged(["a"], merge, lambda n, c: (None, "no runner"))[1], "held is not green"


def test_the_real_merge_check_is_based_on_the_tip_as_it_is_now(state_rules, monkeypatch):
    seen = {}

    def runners(repo, branch, pinned, tid, deadline, base="", **kw):
        seen.update(base=base, tid=tid)
        return (lambda heads: seen.update(heads=heads) or ("cand", {})), (lambda name, cand: (True, "ok")), None
    monkeypatch.setattr(queue.work, "ensure_pinned", lambda root, brief, base: str(state_rules))
    monkeypatch.setattr(queue.land_tool, "resolve_branch", lambda repo, branch: "d" * 40)
    monkeypatch.setattr(train, "real_runners", runners)
    monkeypatch.setattr(train, "drop_refs", lambda repo, tid: seen.update(dropped=tid))
    assert queue.real_procs(state_rules).merge_check("train-x", ["a"], []) == ""
    assert seen == {"base": "d" * 40, "tid": "train-x-check", "heads": ["a"], "dropped": "train-x-check"}


def test_areas_at_once_is_a_live_key_off_by_default_and_idle_without_by_area():
    assert train.load({"train": {"by_area": True, "areas_at_once": True}}).areas_at_once
    assert not train.load({}).areas_at_once
    assert area_trains.busy(train.Cfg(areas_at_once=True), {"t"}, {"t": (0, [], "app")}) == frozenset()
    assert area_trains.busy(train.Cfg(areas_at_once=True, by_area=True), {"t"}, {"t": (0, [], "app")}) == {"app"}


@pytest.mark.parametrize("area, boards", [("app", 3), ("docs", 8)])
def test_a_size_memory_above_the_areas_cap_boards_the_cap_and_another_area_keeps_its_size(world, area, boards):
    """local.train.size-follows-the-last-result: with [train.app] max_steps = 3 a memory of 8 on app boards 3; docs boards its 8."""
    tmp, clock = world
    _waiting_n(tmp, 8)
    queue.TRAIN[0] = train.Cfg(min_steps=1, max_steps=8, by_area=True, areas={"app": {"max_steps": 3}})
    queue.TRAIN_SIZE[0] = 8
    queue.AREA_MEM["docs"] = ([8], [])
    lanes = queue.load()
    for lane in lanes:
        for s in lane["steps"]:
            s.update(train_area=area, train_area_head=s.get("head"))
    queue.save(lanes)
    assert queue._pick_train("")[2] == boards


def test_a_paused_lanes_waiting_step_never_boards_a_train(world):
    """local.train.paused-lane-never-boards (#8420; the paused research/3.3 kept boarding and took the one recovering app slot): a train-state
    step on a paused lane with no train_cleared is not waiting for a train, so only the newer active step boards, also while Swift recovers."""
    for recovering in (False, True):
        t = _app_world(world, ["1", "2"], {"1", "2"}, train.Cfg(min_steps=1))
        if recovering:
            check_tool.swift_down_set("imac:~/g", "hung", "train-0")
            check_tool.swift_down_ran(True, "imac:~/g")
            assert check_tool.swift_down()["down"] is False
        lanes = queue.load()
        lanes[0]["paused"] = True
        queue.save(lanes)
        assert [st["step"] for _x, st in queue._waiting_for_train()] == ["2"]
        queue.train_when_due(t.fake.procs, None)
        assert t.trains == [["l2/2"]], f"only the active lane boards (recovering={recovering})"
        for k in ("FIRST_TID", "PROBE_TID", "TRAIN_THREAD"):
            queue.__dict__[k][0:] = [None] if k == "TRAIN_THREAD" else [""]


def _flaky_whole_tests_run(spec, tid, dirs, fail_first):
    """The real `train.run_train` over a whole-tests rung that is red once on the full candidate (one timing case) and green for that case alone;
    the full run records its dirs in the rung's facts, the rerun of the one case records none (as the real rung does)."""
    import threading
    state = {"full": 0}

    def rung(name, cand, only=()):
        rung.facts.last = {} if only else {"dirs": list(dirs)}
        if name == "whole-tests" and "+" in cand:
            state["full"] += 1
            if state["full"] <= fail_first:
                return False, "RED: 1 case(s)\nfailing: tests/test_x.py::test_quick\n"
        return True, "ok"
    rung.facts = threading.local()
    return train.run_train(spec, merge=lambda hs: ("+".join(hs), {}), rung=rung, rungs_for=lambda hs: ["whole-tests"], tid=tid,
                           touches_swift=lambda h: False, touches=lambda n, h, new: True)


def test_a_whole_tests_run_whose_only_red_was_confirmed_flaky_on_the_same_candidate_credits_its_dirs_and_the_step_lands(world):
    """local.train.flaky-cases + local.train.whole-tests-against-base (#8422; train-20261222-162313 ran fichero-builder/tests, one case failed and passed on
    its rerun, the train was green and landed nothing): the confirmed flake credits the dirs the failed run covered."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=2))
    t.chain = lambda lane, step, stage: {"ok": True, "head": "h" + step["step"], "why": "", "findings": "", **({"owed": ["pkg/tests"]} if step["step"] == "1" else {})}
    t.fake.procs.chain = t.chain
    t.fake.procs.train_run = lambda spec, tid: _flaky_whole_tests_run(spec, tid, ["pkg/tests"], 1)
    queue.TRAIN_SIZE[0] = 0
    hs: dict = {}
    for _ in range(8):
        queue.tick(t.fake.procs, hs, workers_n=2, push=True, out=lambda s: None)
    assert states()["l1"] == "landed" and states()["l2"] == "landed"
    assert not any(r.get("state") == "owed-not-run" for r in journal.read())


def test_a_whole_tests_red_that_is_not_confirmed_credits_no_dirs():
    res = _flaky_whole_tests_run([{"key": "l1/1", "head": "a"}, {"key": "l2/2", "head": "b"}], "t9", ["pkg/tests"], 2)
    assert not any(r.get("ok") and r.get("dirs") for r in res.rungs if r["name"] == "whole-tests" and r.get("phase") == "flaky"), res.rungs

@pytest.mark.parametrize("area", ["docs", "other", "app"])
@pytest.mark.parametrize("passed", [(), ("build",), ("build", "whole-tests")])
def test_a_resumed_train_keeps_its_area_and_sizing_after_any_rung(world, area, passed):
    """Codex 2026-12-19: a resumed docs or engine train lost its area and used the boarded step count as its size, so its verdict
    updated the app history. The record keeps the area, the size and the left count the train started with."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=9, by_area=True))
    _cut_off_train(t, "train-20261201-230000", passed=passed, extra={"area": area, "size": 5, "left": 2})
    app_before = list(queue.TRAIN_SIZE)
    asked = []

    def run_train(spec_, tid, **kw):
        asked.append(kw)
        keys = [x["key"] for x in spec_]
        return train.Result(id=tid, candidate="cand1", steps=keys, landed=keys, result="green")
    t.fake.procs.train_run = run_train
    queue.requeue_lost_trains()
    queue.train_when_due(t.fake.procs, None)
    row = [r for r in journal.read() if r["event"] == "train" and r.get("result") == "green"][-1]
    assert (row.get("area", ""), row["size"], row["left"]) == (area, 5, 2)
    if area != "app":
        assert queue.AREA_MEM[area][0][0] != 0 and queue.TRAIN_SIZE == app_before, "the area's memory moved, the app's did not"


def test_a_fresh_train_hands_its_size_and_left_count_to_train_run_for_its_record(world):
    tmp, _clock = world
    _held_train(tmp)
    fake, asked = Fake(), []
    fake.procs.root = str(tmp)

    def run_train(spec_, tid, **kw):
        asked.append(queue.TRAIN_STARTED[tid][3:])
        keys = [x["key"] for x in spec_]
        return train.Result(id=tid, steps=keys, landed=keys, result="green")
    fake.procs.train_run = run_train
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, None)
    for th in list(queue.BUILDS):
        th.join(5)
    assert asked and asked[0][0] > 0, "the size and left count train_run writes into its record"


def test_the_hosted_pick_leaves_a_tip_held_area_and_a_child_of_its_step(world, monkeypatch):
    """Codex 2026-12-19: the hosted track bypassed the tip-watch hold the local picker obeys: a held engine step and its stacked child
    boarded; the docs step beside them still does."""
    tmp, _clock = world
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=1, hosted_min_steps=1))
    lanes = queue.load()
    for x, h in zip(lanes, ("h1", "h2", "h3")):
        x["steps"][0].update(state="train", head=h, train_since=1.0)
    lanes[0]["steps"].append({"step": "1b", "state": "train", "head": "h1b", "train_since": 2.0, "stacked_on": "1", "stack_base": "h1"})
    queue.save(lanes)
    t.fake.procs.touches_app = lambda lane, step: False
    t.fake.procs.area_of = lambda head: "docs" if head == "h3" else "other"
    monkeypatch.setattr(queue.tip_watch, "held_areas", lambda st=None: {"other"})
    got = queue._pick_train("train-first", t.fake.procs, True)
    assert got and [x["key"] for x in got[1]] == ["l3/3"], "only the docs step boards; the held engine step and its stacked child stay"


def test_a_wait_on_a_first_train_ends_with_that_train_not_with_the_next_first_train(world):
    """Codex 2026-12-19: the waits read the mutable TRAIN_THREAD[0]: with a second first train running, the report of the earlier one
    (and a second train's base wait) waited on the unrelated thread."""
    import threading
    import time as _time
    from fichero_builder import hosted_track
    stop = threading.Event()
    first, later = threading.Thread(target=lambda: None), threading.Thread(target=stop.wait, daemon=True)
    first.start(), first.join(), later.start()
    hosted_track.FIRST_THREADS.update({"t1": first, "t2": later})
    queue.TRAIN_THREAD[0] = later
    try:
        t0 = _time.time()
        hosted_track.await_first("t1", set())
        assert _time.time() - t0 < 2, "t1 ended: no wait on t2's thread"
        hosted_track.await_first("t2", {"t2"})  # an abandoned train is not waited for
    finally:
        stop.set(), later.join(5)
        hosted_track.FIRST_THREADS.clear()


def test_a_first_train_leaves_no_thread_entry_behind_when_it_ends(world):
    from fichero_builder import hosted_track
    tmp, _clock = world
    _held_train(tmp)
    fake = Fake()
    fake.procs.root = str(tmp)
    fake.procs.train_run = lambda spec_, tid, **kw: train.Result(id=tid, steps=[x["key"] for x in spec_], landed=[x["key"] for x in spec_], result="green")
    queue.TRAIN[0] = train.Cfg(min_steps=1)
    queue.train_when_due(fake.procs, {})
    for th in list(queue.BUILDS) + [queue.TRAIN_THREAD[0]]:
        th.join(5)
    assert not hosted_track.FIRST_THREADS


def test_a_docs_step_with_a_docs_table_waits_its_short_wait_then_boards_first(world):
    """#8279 (change 5): `[train.docs]` gives docs a short wait; with none docs still boards at once."""
    tmp, clock = world
    procs = types.SimpleNamespace(area_of=lambda h: "docs")
    waiting = [_wait(1, "d", clock.t)]
    queue.TRAIN[0] = train.Cfg(**AREAS_ON)
    assert queue._choose_area(waiting, "", procs)[0] == "docs", "no table: at once"
    queue.TRAIN[0] = train.Cfg(**AREAS_ON, areas={"docs": {"max_wait_min": 2.0}})
    assert queue._choose_area(waiting, "", procs) is None, "table: a lone docs step waits"
    clock.t += 2 * 60
    assert queue._choose_area(waiting, "", procs)[0] == "docs"


def test_steps_arriving_at_0_6_8_minutes_with_one_in_its_check_board_together_after_gather_min(world):
    """#8279 (change 5): a fake clock; the train is due by max_wait_min, waits gather_min for the step in its check, then takes all four."""
    tmp, clock = world
    for n in "12345":
        (tmp / f"b{n}").write_text("brief")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    queue.TRAIN[0] = train.Cfg(min_steps=5, max_wait_min=10, max_steps=8, gather_min=2)
    lanes = queue.load()
    t0 = clock.t
    for i, at in enumerate((0, 6, 8, 9)):
        lanes[i]["steps"][0].update(state="train", head=f"h{i}", train_since=t0 + at * 60)
    lanes[4]["steps"][0]["state"] = "checking"
    queue.save(lanes)
    def waiting():
        return [(x, x["steps"][0]) for x in queue.load() if x["steps"][0]["state"] == "train"]
    clock.t = t0 + 9 * 60
    assert not queue._is_due(waiting(), [], ""), "4 of 5 steps, the oldest has waited 9 of 10 min"
    clock.t = t0 + 10 * 60
    assert not queue._is_due(waiting(), [], ""), "due by max_wait_min: it waits gather_min for the step in its check"
    clock.t = t0 + 11 * 60 + 59
    assert not queue._is_due(waiting(), [], "")
    clock.t = t0 + 12 * 60
    assert queue._is_due(waiting(), [], "") and len(waiting()) == 4, "gather_min since due is up: all four board"


def test_while_hosted_swift_is_on_swift_down_holds_no_app_step_and_the_hold_stays_when_it_is_off(world):
    """#8552 (manager ruling 2026-12-23): with [ci].hosted_swift on, the hosted run decides a down Swift rung, so app steps keep boarding;
    the hold of local.train.swift-down-holds-app-steps stays only with hosted Swift off."""
    assert train.load({"ci": {"hosted_swift": "off"}}).swift_down_holds_app_only is True
    assert train.load({"train": {"swift_down_holds_app_only": True}, "ci": {"hosted_swift": "report-yml"}}).swift_down_holds_app_only is False
    t = _app_world(world, ["1", "2", "3"], {"1"}, train.load({"train": {"min_steps": 3}, "ci": {"hosted_swift": "report-yml"}}))
    check_tool.swift_down_set("m4:~/g", "the test runner hung before establishing connection", "train-0")
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1", "l2/2", "l3/3"]], "the app step l1/1 boards: hosted Swift decides it"


def test_a_train_that_ended_infra_re_boards_its_steps_only_after_the_back_off(world):
    """local.train.dead-runners-are-probed-again (#8552: 22 of 37 app trains ended infra on 2026-12-23, each step back on the next
    train at once): a plain `infra` end puts its steps on a train again only after runner_wait.REBOARD_S."""
    from fichero_builder import runner_wait
    t = Trained(*world, ["1"], cfg=train.Cfg(min_steps=1))
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=100)
    queue.save(lanes)
    rode = []
    t.fake.procs.train_run = lambda spec, tid, base="": rode.append(tid) or train.Result(id=tid, steps=["l1/1"], again=["l1/1"], result="infra",
                                                                                        why="NOT RUN: no check runner answered: imac:~/g: Connection refused")

    def turn():
        queue.train_when_due(t.fake.procs, None)
        if queue.TRAIN_THREAD[0] is not None:
            queue.TRAIN_THREAD[0].join(10)
    turn()
    assert len(rode) == 1
    turn()
    assert len(rode) == 1, "inside the back-off: not on the next train"
    world[1].t += runner_wait.REBOARD_S
    turn()
    assert len(rode) == 2, "after the back-off it boards again"


def test_three_same_area_steps_passing_review_within_two_minutes_land_on_one_train(world):
    """#8487 fix 3: 17 of 29 trains landed one step. With the committed gather_min of 1 min, steps passing review at 0, 1 and 2 min
    board one train: each step that boards inside the gather window opens it again, never past max_wait_min from when it was due."""
    tmp, clock = world
    for n in "123":
        (tmp / f"b{n}").write_text("brief")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    queue.TRAIN[0] = train.Cfg(min_steps=1, max_wait_min=10, max_steps=8, gather_min=1)
    lanes = queue.load()
    t0 = clock.t
    lanes[0]["steps"][0].update(state="train", head="h0", train_since=t0)
    for x in lanes[1:]:
        x["steps"][0]["state"] = "reviewing"
    queue.save(lanes)

    def waiting():
        return [(x, x["steps"][0]) for x in queue.load() if x["steps"][0]["state"] == "train"]

    def passes(i, at):
        clock.t = t0 + at
        lanes = queue.load()
        lanes[i]["steps"][0].update(state="train", head=f"h{i}", train_since=clock.t)
        queue.save(lanes)
    assert not queue._is_due(waiting(), [], ""), "two more are in review: it gathers"
    passes(1, 60)
    assert not queue._is_due(waiting(), [], "")
    passes(2, 119)
    assert queue._is_due(waiting(), [], "") and len(waiting()) == 3, "nothing left in review: the three board together"


def test_the_reopened_gather_window_never_holds_a_train_past_max_wait_min(world):
    tmp, clock = world
    for n in "12345":
        (tmp / f"b{n}").write_text("brief")
        queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    queue.TRAIN[0] = train.Cfg(min_steps=1, max_wait_min=3, max_steps=8, gather_min=1)
    lanes = queue.load()
    t0 = clock.t
    lanes[0]["steps"][0].update(state="train", head="h0", train_since=t0)
    for x in lanes[1:]:
        x["steps"][0]["state"] = "reviewing"
    queue.save(lanes)
    waiting = lambda: [(x, x["steps"][0]) for x in queue.load() if x["steps"][0]["state"] == "train"]  # noqa: E731
    assert not queue._is_due(waiting(), [], "")
    for i, at in ((1, 50), (2, 100), (3, 150)):  # a step boards every 50 s while the fifth stays in review
        clock.t = t0 + at
        lanes = queue.load()
        lanes[i]["steps"][0].update(state="train", head=f"h{i}", train_since=clock.t)
        queue.save(lanes)
        assert not queue._is_due(waiting(), [], "")
    clock.t = t0 + 180
    assert queue._is_due(waiting(), [], "") and len(waiting()) == 4, "max_wait_min since it was due: it leaves"


def test_a_due_train_starts_before_the_serial_lane_sweep_and_only_once(world, monkeypatch):
    """#8557: tick walked every lane (5-6 min with slow ones) and only then called train_when_due, so a due green step waited for the
    sweep. The due train starts before the sweep, while a slow unrelated lane still waits its turn, and the after-sweep call adds none."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(min_steps=1))
    lanes = queue.load()
    lanes[0]["steps"][0].update(state="train", head="h1", train_since=100)
    queue.save(lanes)
    order, real = [], queue.tick_lane
    t.fake.procs.train_run = lambda spec, tid, base="": order.append(("train", [x["key"] for x in spec])) or train.Result(
        id=tid, candidate="c", steps=[x["key"] for x in spec], landed=[x["key"] for x in spec], result="green")

    def tick_lane(lane, *a, **k):
        if lane["id"] == "l2":
            order.append(("slow lane", lane["id"]))
        return real(lane, *a, **k)
    monkeypatch.setattr(queue, "tick_lane", tick_lane)
    queue.tick(t.fake.procs, {}, workers_n=2, push=True, out=lambda s: None)
    assert order[0] == ("train", ["l1/1"]) and ("slow lane", "l2") in order, order
    assert [x for x in order if x[0] == "train"] == [("train", ["l1/1"])], "exactly one train"


def test_every_cleared_step_of_a_train_lands_in_one_tick_whatever_the_lane_order(world):
    """#8279: lanes are visited in their own order, so a cleared step whose earlier train step is in a later lane waited one tick (30 s) per
    step. The tick goes on over the lanes while cleared steps land: all of them land in the train's order in the one tick."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=9))
    lanes = queue.load()
    for pos, x in zip((2, 1, 0), lanes):  # the first lane holds the train's last step
        x["steps"][0].update(state="done", head="h" + x["steps"][0]["step"], train_cleared="train-X", train_pos=pos)
    queue.save(lanes)
    lands = []
    t.fake.procs.on_branch = lambda lane, head: False
    t.fake.procs.land_cleared = lambda lane, head, push, tid, key: lands.append(key) or (0, f"landed {head}")
    queue.tick(t.fake.procs, {}, workers_n=3, push=True, out=lambda s: None, chains=None)
    assert lands == ["l3/3", "l2/2", "l1/1"]
    assert all(x["steps"][0]["state"] == "landed" for x in queue.load())


def test_the_extra_cleared_step_passes_run_no_lane_work_but_the_landing(world, monkeypatch):
    """#8279: a second pass over the lanes lands cleared steps only: `tick_lane` (a worker start, a state move) runs once per lane per tick."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=9))
    lanes = queue.load()
    for pos, x in zip((2, 1, 0), lanes):
        x["steps"][0].update(state="done", head="h" + x["steps"][0]["step"], train_cleared="train-X", train_pos=pos)
    queue.save(lanes)
    t.fake.procs.on_branch = lambda lane, head: False
    t.fake.procs.land_cleared = lambda lane, head, push, tid, key: (0, f"landed {head}")
    calls = []
    real = queue.tick_lane
    monkeypatch.setattr(queue, "tick_lane", lambda lane, *a, **k: calls.append((lane["id"], k.get("off_cursor", False))) or real(lane, *a, **k))
    queue.tick(t.fake.procs, {}, workers_n=3, push=True, out=lambda s: None, chains=None)
    plain = [c[0] for c in calls if not c[1]]
    assert all(plain.count(x) <= 2 for x in ("l1", "l2", "l3")), "the main pass, plus the landing of a cleared cursor step"
    assert all(x["steps"][0]["state"] == "landed" for x in queue.load())


def test_a_cleared_cursor_step_landed_by_an_extra_pass_still_writes_verify_all_and_moves_on(world, monkeypatch):
    """#8279: the extra pass lands a cleared cursor step as tick_lane always does: end_session, the moves-on row, and verify-all for a milestone's last step."""
    t = Trained(*world, ["1", "2", "3"], cfg=train.Cfg(min_steps=9))
    lanes = queue.load()
    for pos, x in zip((2, 1, 0), lanes):
        x["steps"][0].update(state="done", head="h" + x["steps"][0]["step"], train_cleared="train-X", train_pos=pos, product=True)
    queue.save(lanes)
    t.fake.procs.on_branch = lambda lane, head: False
    t.fake.procs.land_cleared = lambda lane, head, push, tid, key: (0, f"landed {head}")
    ended, moved = [], []
    monkeypatch.setattr(queue, "end_session", lambda lane, s, *a, **k: ended.append(lane["id"]))
    monkeypatch.setattr(queue, "moved_on", lambda lane, step: moved.append(lane["id"]))
    queue.tick(t.fake.procs, {}, workers_n=3, push=True, out=lambda s: None, chains=None)
    assert all(x["steps"][0]["state"] == "landed" for x in queue.load())
    assert sorted(ended) == sorted(moved) == ["l1", "l2", "l3"]
    assert (journal.STATE / queue.VERIFY_PENDING).exists()


def test_the_committed_harness_sets_the_train_size_floor():
    """local.train.size-has-a-floor (#8091): the committed harness.toml sets [train].size_min to 3."""
    import tomllib
    from pathlib import Path
    cfg = tomllib.loads((Path(__file__).resolve().parents[2] / "harness.toml").read_text())
    assert cfg["train"]["size_min"] == 3


def test_rules_problem_reads_ci_with_check_and_train(tmp_path):
    """#9191 (#9170): a [ci] value the running code refuses (a newer harness.toml: hosted_whole = "rung" before #9171) is a rules problem
    before boarding, like [check] and [train], not an error inside the train."""
    (tmp_path / "harness.toml").write_text("[ci]\nhosted_whole = \"a-newer-mode\"\n")
    assert "hosted_whole" in queue.rules_problem(tmp_path)
    (tmp_path / "harness.toml").write_text("")
    assert queue.rules_problem(tmp_path) == ""


def test_a_rules_problem_follows_the_landed_code_first_and_boards_no_train_or_alert(world, monkeypatch):
    """#9191: rules newer than the running code: the train is kept (no train row, no alert), the landed code is followed once, and the
    loop re-execs before any retry in this interpreter."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(max_steps=12, min_steps=1, infra_is_not_red=True))
    t.fake.procs.root = "/nonexistent-root"
    monkeypatch.setattr(queue, "RULES_ALERT", [""])
    followed, alerts = [], []
    monkeypatch.setattr(queue, "rules_problem", lambda root: "ValueError: harness.toml [ci]: hosted_whole is newer")
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [True])
    monkeypatch.setattr(queue, "FOLLOWED", [False])
    monkeypatch.setattr(queue, "_follow_now", lambda root, why="": (followed.append(why), queue.FOLLOWED.__setitem__(0, True), "followed")[2])
    monkeypatch.setattr(queue, "alert", lambda *a, **k: alerts.append(a))
    calls = []
    t.fake.procs.train_run = lambda spec, tid, **kw: calls.append(tid)
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=1.0)
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, None)
    queue.train_when_due(t.fake.procs, None)
    assert calls == [] and alerts == [] and followed == ["rules-newer"], "followed once, no alert, no train"


def test_a_lane_paused_in_the_boarding_window_does_not_board(world):
    """#8756 (local.train.paused-lane-never-boards): the decision read the step unpaused; the lane is paused before the seats are
    written. The board rechecks under the queue lock: no seat is taken, and no train is named."""
    tmp, _clock = world
    (tmp / "b1").write_text("brief 1")
    queue.add("l1", "/w/l1", "1", str(tmp / "b1"), [1])
    lanes = queue.load()
    st = lanes[0]["steps"][0]
    st.update(state="train", head="h1", train_since=1.0)
    queue.save(lanes)
    decided = [(lanes[0], st)]  # the decision, taken while the lane was not paused
    fresh = queue.load()
    fresh[0]["paused"] = True  # paused between the decision and the save
    queue.save(fresh)
    tid, spec = queue._board(decided, "")
    assert spec == [] and tid == "", "a paused lane's step boards no train"
    assert "train_id" not in queue.load()[0]["steps"][0], "no seat was written for the paused lane"


def test_no_train_boards_while_the_rules_cannot_be_read_and_one_alert_is_raised(world, monkeypatch):
    """#8720 (local.reliable.no-train-on-rules-the-code-cannot-read): the rules hold a key the running code does not know. With the
    default [train] (infra_is_not_red off) no train boards, errors with rules-error and frees its steps: the gate holds them, one alert."""
    t = Trained(*world, ["1", "2"], cfg=train.Cfg(max_steps=12, min_steps=1))  # infra_is_not_red is off (the default)
    t.fake.procs.root = "/nonexistent-root"
    monkeypatch.setattr(queue, "RULES_ALERT", [""])
    monkeypatch.setattr(queue, "FOLLOW_BEFORE_REFUSE", [False])
    monkeypatch.setattr(queue, "rules_problem", lambda root: "ValueError: harness.toml [check]: unknown keys ['future_key']")
    alerts, calls = [], []
    monkeypatch.setattr(queue, "alert", lambda *a, **k: alerts.append(a))
    run = t.run_train
    t.fake.procs.train_run = lambda spec, tid, **kw: (calls.append(tid), run(spec, tid, **kw))[1]
    lanes = queue.load()
    for x in lanes:
        x["steps"][0].update(state="train", head="h" + x["steps"][0]["step"], train_since=1.0)
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, None)
    queue.train_when_due(t.fake.procs, None)
    assert calls == [], "no train boards while the rules do not load"
    assert len(alerts) == 1 and "does not load" in alerts[0][2], "one alert, naming the rules"

def test_a_lone_other_step_never_hijacks_the_slot_while_four_app_steps_wait(world):
    """#8354: after an app train, 1 `other` step waiting 30 s with 4 `app` steps waiting: the app batch boards, not the lone step."""
    tmp, clock = world
    queue.TRAIN[0] = train.Cfg(**AREAS_ON, lone_wait_min=0.25)
    queue.LAST_AREA[0] = "app"
    procs = types.SimpleNamespace(area_of=lambda h: "other" if h == "o" else "app")
    waiting = [_wait(i, f"a{i}", clock.t - 30) for i in range(4)] + [_wait(9, "o", clock.t - 30)]
    got = queue._choose_area(waiting, "", procs)
    assert got[0] == "app" and len(got[1]) == 4, "the lone step waited past lone_wait_min and still did not leave: a full app batch waits"


def test_a_lone_step_leaves_early_unless_another_area_has_a_full_batch_waiting():
    """#8354: lone.left holds the early departure back while another area has min_steps steps waiting for the one train slot."""
    from fichero_builder import lone
    cfg = train.Cfg(by_area=True, min_steps=3, lone_wait_min=2)
    waiting = [({"id": "l9"}, {"step": "9", "train_area": "other", "train_since": 0})]
    assert lone.left(cfg, waiting, 3 * 60, "", 0, lambda: []) is True, "alone, past lone_wait_min: it leaves"
    assert lone.left(cfg, waiting, 3 * 60, "", 0, lambda: [], rival=True) is False, "a full batch of another area waits: it stays"


def test_a_builder_step_boards_a_builder_train_while_an_engine_train_runs_and_a_mixed_step_boards_app_engine(world):
    """#9183: the five areas each board at once; `busy` is an area with a train in flight."""
    queue.TRAIN[0] = train.Cfg(**{**AREAS_ON, "min_steps": 1}, areas_at_once=True)
    kinds = {"b": "builder", "e": "engine", "m": "app+engine"}
    procs = types.SimpleNamespace(area_of=lambda h: kinds[h])
    waiting = [_wait(1, "b", 100), _wait(2, "e", 100), _wait(3, "m", 100)]
    area, steps = queue._choose_area(waiting, "", procs, frozenset({"engine"}))
    assert area in ("builder", "app+engine") and {s["head"] for _l, s in steps} == {"b" if area == "builder" else "m"}
    queue.AREA_SKIPS.clear()
    assert queue._choose_area([_wait(1, "e", 100), _wait(3, "m", 100)], "", procs, frozenset({"engine"}))[0] == "app+engine"
    assert queue._choose_area([_wait(2, "e", 100)], "", procs, frozenset({"engine"})) is None, "never two trains of one area"


def test_the_older_other_and_app_tables_reach_the_builder_engine_and_app_engine_trains():
    """#9183 review: [train.other] and [train.app] settings (#8600 app max_steps = 4) still apply to the areas that grew out of them; an area's own key wins, testers never falls back."""
    cfg = train.load({"train": {"max_steps": 8, "other": {"min_steps": 2, "max_wait_min": 5}, "app": {"max_steps": 4}, "engine": {"min_steps": 1, "testers": ["mac"]}}})
    ov = lambda a: train_areas.overlay(cfg, a)  # noqa: E731
    assert (ov("builder").min_steps, ov("builder").max_wait_min, ov("builder").testers) == (2, 5, ())
    assert (ov("engine").min_steps, ov("engine").max_wait_min, ov("engine").testers) == (1, 5, ("mac",))
    assert (ov("app+engine").max_steps, ov("app").max_steps, ov("docs").max_steps) == (4, 4, 8)


def test_owed_counts_only_the_trains_own_candidate_row():
    """#8748: owed whole-tests coverage is what the train's candidate ran. A green base row or a search row on another tree owes nothing."""
    res = train.Result(id="t1", candidate="cand")
    res.rungs = [
        {"name": "whole-tests", "ok": True, "dirs": ["pkg/tests"], "phase": "base", "on": "base"},
        {"name": "whole-tests", "ok": True, "dirs": ["pkg/tests"], "phase": "search", "on": "other"},
    ]
    assert queue._owed_short({"owed": ["pkg/tests"]}, res) == ["pkg/tests"], "rows on other trees do not cover the owed dirs"
    res.rungs.append({"name": "whole-tests", "ok": True, "dirs": ["pkg/tests"], "phase": "train", "on": "cand"})
    assert queue._owed_short({"owed": ["pkg/tests"]}, res) == [], "the candidate's own green row covers them"
