"""#8420: the probe train and the loop's base probe, and the steps with no Swift path beside a probe train while Swift recovers."""
from __future__ import annotations

import threading
import time

from fichero_builder import check_tool, queue, train
from test_train_queue import _app_world, _down_since, world  # noqa: F401


def test_probe_train_waits_while_base_probe_is_live(world, monkeypatch):  # noqa: F811
    """local.train.swift-down-probe-train: no probe train starts while the loop's base probe runs."""
    for k in ("FIRST_TID", "PROBE_TID", "TRAIN_THREAD"):  # train_when_due sets them; none may outlive the test
        monkeypatch.setattr(queue, k, [None] if k == "TRAIN_THREAD" else [""], raising=False)
    t = _app_world(world, ["1", "2"], {"1", "2"}, train.Cfg(min_steps=1))
    check_tool.swift_down_set("imac:~/g", "hung", "train-0")
    _down_since(25)
    gate = threading.Event()
    live = threading.Thread(target=gate.wait, args=(10,), daemon=True)
    live.start()
    monkeypatch.setattr(check_tool, "_PROBE_TICK", [live])
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [], "a base probe is live: no probe train"
    gate.set()
    live.join(10)
    queue.train_when_due(t.fake.procs, None)
    assert t.trains == [["l1/1"]], "the base probe ended: the probe train boards"


def test_non_app_train_boards_beside_probe_train_during_swift_recovery(world, monkeypatch):  # noqa: F811
    """local.train.swift-down-probe-train: while Swift is recovering (not down) the steps with no Swift path still ride beside a running probe train."""
    for k in ("FIRST_TID", "PROBE_TID", "TRAIN_THREAD"):
        monkeypatch.setattr(queue, k, [None] if k == "TRAIN_THREAD" else [""], raising=False)
    monkeypatch.setattr(queue, "SECOND", {})
    t = _app_world(world, ["1", "2", "3"], {"1"}, train.Cfg(min_steps=1, swift_probe_min=20))
    gate, ran = threading.Event(), []
    inner = t.fake.procs.train_run

    def run(spec, tid, base=""):
        ran.append(([x["key"] for x in spec], base))
        if [x["key"] for x in spec] == ["l1/1"]:
            gate.wait(10)
        return inner(spec, tid)
    t.fake.procs.train_run = run
    check_tool.swift_down_set("imac:~/g", "hung", "train-0")
    _down_since(25)
    lanes = queue.load()
    for x in lanes[1:]:
        x["steps"][0]["state"] = "wait"
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, {})
    for _ in range(100):
        if ran:
            break
        time.sleep(0.05)
    assert ran == [(["l1/1"], "")]
    check_tool.swift_down_ran(True, "imac:~/g")  # recovering
    assert check_tool.swift_down()["down"] is False
    lanes = queue.load()
    for x in lanes[1:]:
        x["steps"][0]["state"] = "train"
    queue.save(lanes)
    queue.train_when_due(t.fake.procs, {})
    if queue.SECOND.get("thread"):
        queue.SECOND["thread"].join(10)
    gate.set()
    queue.TRAIN_THREAD[0].join(10)
    assert [r[0] for r in ran[1:]] == [["l2/2", "l3/3"]] and ran[1][1] == ""
