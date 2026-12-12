"""local.train.stranded-steps-requeue: what an unattended night needs of the queue. Processes are fakes."""
from __future__ import annotations

import os

import pytest

from fichero_builder import journal, queue, train
from test_train_queue import Clock


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    clock = Clock()
    monkeypatch.setattr(queue, "_now", clock)
    monkeypatch.setattr(queue, "TRAIN", [train.Cfg()])
    monkeypatch.setattr(queue, "RESUME", {})
    monkeypatch.setattr(queue, "TRAIN_THREAD", [None])
    monkeypatch.setattr(queue, "SECOND", {})
    return tmp_path, clock


def lane_with(tmp, n, **step):
    (tmp / f"b{n}").write_text("brief")
    queue.add(f"l{n}", f"/w/l{n}", n, str(tmp / f"b{n}"), [int(n)])
    lanes = queue.load()
    lane = next(x for x in lanes if x["id"] == f"l{n}")
    lane["steps"][0].update(step)
    queue.save(lanes)


def first_step(n):
    return next(x for x in queue.load() if x["id"] == f"l{n}")["steps"][0]


def rows(state):
    return [r for r in journal.read() if r["event"] == "queue" and r.get("state") == state]


def test_a_train_step_naming_a_dead_train_is_requeued(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="train", train_id="t-dead", train_pos=2)
    assert queue.requeue_stranded_trains() == ["l1/1"]
    st = first_step("1")
    assert "train_id" not in st and "train_pos" not in st
    (row,) = rows("train-requeued")
    assert "t-dead" in row["detail"]


def test_a_step_waiting_on_a_dead_train_loses_its_marks(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="train", train_wait_land="t-dead", train_after=["t-dead"])
    queue.requeue_stranded_trains()
    assert first_step("1")["train_after"] == []


def test_a_train_with_a_young_record_or_a_live_thread_keeps_its_steps(world):
    tmp, clock = world
    lane_with(tmp, "1", state="train", train_id="t-young")
    lane_with(tmp, "2", state="train", train_id="t-resume")
    journal.STATE.mkdir(parents=True, exist_ok=True)
    queue.train_record("t-young").write_text("{}")
    os.utime(queue.train_record("t-young"), (clock.t - 60, clock.t - 60))
    queue.RESUME["t-resume"] = {}
    assert queue.requeue_stranded_trains() == []
    assert first_step("1")["train_id"] == "t-young" and first_step("2")["train_id"] == "t-resume"


def test_an_old_record_does_not_keep_a_train_alive(world):
    tmp, clock = world
    lane_with(tmp, "1", state="train", train_id="t-old")
    journal.STATE.mkdir(parents=True, exist_ok=True)
    queue.train_record("t-old").write_text("{}")
    old = clock.t - queue.TRAIN[0].max_run_min * 60 - 10
    os.utime(queue.train_record("t-old"), (old, old))
    assert queue.requeue_stranded_trains() == ["l1/1"]


def test_a_step_sent_back_is_not_requeued(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="train", train_id="t-dead", train_back="culprit")
    assert queue.requeue_stranded_trains() == []


def test_a_cursor_on_a_parked_step_goes_to_the_earliest_done_step(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="parked")
    lanes = queue.load()
    lane = lanes[0]
    lane["steps"] += [dict(lane["steps"][0], step="2", state="done"), dict(lane["steps"][0], step="3", state="done")]
    lane["cursor"] = 0
    queue.save(lanes)
    queue.snapshot(queue.load()[0])
    assert queue._cursor_to_stranded(queue.load()[0]) is True
    assert queue.load()[0]["cursor"] == 1
    (row,) = rows("cursor-advanced")
    assert row["step"] == "2"


def test_a_cursor_on_a_live_step_stays(world):
    tmp, _clock = world
    lane_with(tmp, "1", state="queued")
    lanes = queue.load()
    lanes[0]["steps"].append(dict(lanes[0]["steps"][0], step="2", state="done"))
    queue.save(lanes)
    queue.snapshot(queue.load()[0])
    assert queue._cursor_to_stranded(queue.load()[0]) is False
    assert queue.load()[0]["cursor"] == 0 and not rows("cursor-advanced")
