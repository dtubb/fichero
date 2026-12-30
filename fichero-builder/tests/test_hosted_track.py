"""local.throughput.hosted-train-track: a second train whose rungs run on GitHub's hosted runners; GitHub is a fake, the clock too."""
# ruff: noqa: F811  (the imported `world` fixture is the argument its tests name)
from __future__ import annotations

import pytest

from fichero_builder import ci, hosted_track, journal, queue, train
from test_ci_train import LOG, TEST_JOB, Clock, FakeHosted, check
from test_train_queue import _two_trains, world  # noqa: F401  (the fixture)

CFG = ci.Cfg(train="required", xcode_cloud_hours_month=25)
SPEC = [{"key": "a/1", "head": "h1"}, {"key": "b/2", "head": "h2"}]


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    return tmp_path


def _merge(conflict=()):
    return lambda heads: ("+".join(h for h in heads if h not in conflict), {h: f"conflict in {h}" for h in conflict if h in heads})


def _run(h, spec=SPEC, conflict=(), search=None):
    clock = Clock()
    return hosted_track.run(spec, "train-1-h", "base", _merge(conflict), h, CFG, lambda m: None, search=search, clock=clock, sleep=clock.sleep)


def _red(cid=1):
    return [check("train-gate", "failure", cid=cid, run_id="r1")]


def test_a_green_hosted_run_pushes_the_candidate_dispatches_on_it_and_deletes_its_branches(state):
    h = FakeHosted({"h1+h2": [[check("train-gate", "success")]]})
    res = _run(h)
    assert res.result == "green" and res.landed == ["a/1", "b/2"] and res.candidate == "h1+h2"
    pushed = [c for c in h.calls if c[0] in ("push", "dispatch", "delete")]
    assert pushed[0] == ("push", "h1+h2", "builder/train-hosted-train-1-h")
    assert pushed[1] == ("dispatch", "builder/train-hosted-train-1-h", {"head": "h1+h2", "key": "train-1-h"})
    assert ("delete", "builder/train-hosted-train-1-h") in h.calls and ("delete", "builder/train-hosted-train-1-h-base") in h.calls


def test_a_run_that_never_starts_is_infra_and_its_steps_go_back_to_the_local_queue(state):
    h = FakeHosted({"h1+h2": [[]]})
    res = _run(h)
    assert res.result in ("infra", "timeout") and res.again == ["a/1", "b/2"] and not res.landed
    assert ("delete", "builder/train-hosted-train-1-h") in h.calls


def test_a_hosted_api_that_is_down_is_infra_not_red(state):
    res = _run(FakeHosted(down=True))
    assert res.result in ("infra", "timeout") and res.again == ["a/1", "b/2"] and not res.back


def test_a_case_red_on_the_candidate_and_on_the_base_is_green_and_a_new_case_is_red(state):
    same = FakeHosted({"h1+h2": [_red(1), _red(2)], "base": [[check("train-gate", "failure", cid=5, run_id="r9")]]},
                      {"r1": [TEST_JOB], "r9": [TEST_JOB]}, {("r1", 11): LOG, ("r9", 11): LOG})
    assert _run(same).result == "green"
    new = FakeHosted({"h1+h2": [_red(1), _red(2)], "base": [[check("train-gate", "success", cid=5)]]}, {"r1": [TEST_JOB]}, {("r1", 11): LOG})
    searched = []
    res = _run(new, search=lambda r, cases: searched.append(cases) or r)
    assert res.result == "red" and not res.landed and searched == [["tests/unit/test_x.py::test_a"]]


def test_a_conflicting_step_goes_back_and_the_rest_ride(state):
    h = FakeHosted({"h1": [[check("train-gate", "success")]]})
    res = _run(h, conflict=("h2",))
    assert res.back["b/2"]["kind"] == "conflict" and res.landed == ["a/1"]
    assert _run(FakeHosted(), conflict=("h1", "h2")).result == "conflict"


def _local(result, rungs):
    return lambda: train.Result(id="t", steps=["a/1"], result=result, rungs=rungs)


@pytest.mark.parametrize("hosted,local,agree", [("success", "green", True), ("failure", "green", False), ("failure", "red", True)])
def test_the_report_row_says_whether_hosted_and_local_agree_overall_and_per_rung(state, hosted, local, agree):
    plan = {"cand": [[check("train-gate", hosted, run_id="r1"), check("train-gate", hosted, run_id="r1")]]}
    h = FakeHosted(plan, {"r1": [TEST_JOB]}, {("r1", 11): LOG})
    h.plan["cand"] = [[check("Engine contract tier", hosted), check("train-gate", hosted)], [check("Engine contract tier", hosted, cid=2), check("train-gate", hosted, cid=2)]]
    h.plan["base"] = [[check("train-gate", "success", cid=9)]]
    clock = Clock()
    row = hosted_track.report("t-r", "cand", "base", h, CFG, lambda m: None,
                              _local(local, [{"name": "unit", "ok": local == "green"}, {"name": "build", "ok": True}]), clock=clock, sleep=clock.sleep)
    assert row["agree"] is agree and row["local"] == local
    unit, build = row["rungs"]
    assert unit["name"] == "unit" and unit["hosted"] == ("green" if hosted == "success" else "red") and unit["agree"] is (unit["hosted"] == unit["local"])
    assert build["hosted"] == "not-run" and build["agree"] is None, "the Swift build is not run on the hosted track"
    assert [r for r in journal.read() if r.get("state") == "hosted-track-report"][0]["agree"] is agree
    assert ("delete", "builder/train-hosted-t-r") in h.calls


def test_report_with_no_dispatch_is_not_run_and_agrees_with_nothing(state):
    row = hosted_track.report("t-r", "cand", "base", FakeHosted(down=True), CFG, lambda m: None, _local("green", []))
    assert row["hosted"] == "not-run" and row["agree"] is None


def test_hosted_track_must_be_off_report_or_on_and_hosted_min_steps_one_or_more():
    assert train.load({"train": {"hosted_track": "on"}}).hosted_track == "on"
    assert train.load({}).hosted_track == "off"
    for bad in ({"hosted_track": "yes"}, {"hosted_min_steps": 0}):
        with pytest.raises(ValueError):
            train.load({"train": bad})


# --- the queue: when the hosted track boards -----------------------------------------------------------------------------------

def _hosted_world(world, monkeypatch, app=(), waiting=("3", "4", "5"), min_steps=3, mode="on", second_running=False):
    import threading
    tmp, _clock = world
    for k, v in (("FIRST_TID", [""]), ("TRAIN_THREAD", [None])):
        monkeypatch.setattr(queue, k, v)
    for k in ("SECOND", "HOSTED", "TRAIN_DONE"):
        monkeypatch.setattr(queue, k, {})
    monkeypatch.setattr(queue, "HOSTED_REPORTED", set())
    monkeypatch.setattr(queue, "RECENT", ["green"] * 4)
    monkeypatch.setattr(train, "CAND", {})
    queue.TRAIN[0] = train.Cfg(overlap=1, min_steps=2, hosted_track=mode, hosted_min_steps=min_steps)
    from test_queue_verb import Fake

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

    def train_run(spec, tid, base="", hosted=False):
        calls.append((tid, base, hosted, [x["key"] for x in spec]))
        keys = [x["key"] for x in spec]
        if not base:
            train.CAND[tid] = "cand1"
            release.wait(10)
        return train.Result(id=tid, steps=keys, landed=keys, result="green")
    fake = Fake()
    fake.procs.train_run = train_run
    fake.procs.touches_app = lambda lane, step: step["step"] in app
    wait(["1", "2"])
    queue.train_when_due(fake.procs, {})
    wait(list(waiting))
    stop = threading.Event()
    if second_running:  # a second train (not the hosted one) is alive
        queue.SECOND.update(tid="train-second", base="", thread=threading.Thread(target=stop.wait, args=(10,), daemon=True))
        queue.SECOND["thread"].start()
    queue.train_when_due(fake.procs, {})
    stop.set()
    release.set()
    queue.TRAIN_THREAD[0].join(10)
    if queue.SECOND.get("thread"):
        queue.SECOND["thread"].join(10)
    if queue.HOSTED.get("thread"):
        queue.HOSTED["thread"].join(10)
    return calls


def test_with_the_track_on_three_waiting_steps_board_a_hosted_train_on_the_local_candidate_and_land_after_it(world, monkeypatch):
    calls = _hosted_world(world, monkeypatch)
    assert [(c[1], c[2], c[3]) for c in calls] == [("", False, ["l1/1", "l2/2"]), ("cand1", True, ["l3/3", "l4/4", "l5/5"])]
    assert calls[1][0].endswith("-h")
    st = {x["id"]: x["steps"][0] for x in queue.load()}
    assert st["l3"]["train_base"] == calls[0][0]


def test_a_hosted_train_boards_while_a_second_train_runs(world, monkeypatch):
    """local.throughput.hosted-track-has-its-own-slot: the hosted train has its own slot, so a running second train does not shut it out."""
    calls = _hosted_world(world, monkeypatch, second_running=True)
    assert [c[3] for c in calls if c[2]] == [["l3/3", "l4/4", "l5/5"]]


def test_a_second_train_boards_while_a_hosted_train_runs(world, monkeypatch):
    """local.throughput.hosted-track-has-its-own-slot: a live hosted train sits in HOSTED, not SECOND, so the second train still boards on the first one's candidate."""
    import threading
    stop = threading.Event()
    monkeypatch.setattr(queue, "HOSTED", {})
    hosted = threading.Thread(target=stop.wait, args=(10,), daemon=True)

    def hosted_running():
        queue.HOSTED.update(tid="train-hosted-h", base="cand1", thread=hosted)
        hosted.start()
    try:
        calls = _two_trains(world, monkeypatch, between=hosted_running)
    finally:
        stop.set()
        hosted.join(10)
    assert [(c[1], c[2]) for c in calls] == [("", ["l1/1", "l2/2"]), ("cand1", ["l3/3", "l4/4"])]


def test_fewer_than_hosted_min_steps_waiting_boards_no_hosted_train(world, monkeypatch):
    assert len(_hosted_world(world, monkeypatch, waiting=("3", "4"))) == 1


def test_a_step_that_touches_the_app_never_boards_the_hosted_track(world, monkeypatch):
    calls = _hosted_world(world, monkeypatch, app=("3",), waiting=("3", "4", "5", "6"))
    assert [c[3] for c in calls if c[2]] == [["l4/4", "l5/5", "l6/6"]]


def test_two_non_app_steps_are_below_hosted_min_steps_even_when_an_app_step_waits_too(world, monkeypatch):
    assert len(_hosted_world(world, monkeypatch, app=("3",), waiting=("3", "4", "5"))) == 1


def test_with_the_track_off_no_hosted_train_boards(world, monkeypatch):
    assert len(_hosted_world(world, monkeypatch, mode="off")) == 1


def test_app_only_waiting_steps_boarded_nowhere_by_the_hosted_track_raise_no_train_stuck_alert(world, monkeypatch):
    told = []
    monkeypatch.setattr(queue, "STUCK_TOLD", [""])
    monkeypatch.setattr(queue, "alert", lambda *a, **k: told.append(a))
    calls = _hosted_world(world, monkeypatch, app=("3", "4", "5"), waiting=("3", "4", "5"))
    assert [c for c in calls if c[2]] == []
    assert not [a for a in told if a[1] == "train-stuck"]
