"""#8091: a follow's re-exec waits (at most reexec_wait.WAIT_S) for running checks past their guards rung; others are cut as before."""
from __future__ import annotations

import types

import pytest

from fichero_builder import journal, queue, reexec_wait

RUNNING = types.SimpleNamespace(done=lambda: False)


@pytest.fixture(autouse=True)
def fresh_wait(monkeypatch):
    monkeypatch.setattr(reexec_wait, "FIRST", [0.0])


def _check(lane, *states):
    for s in states:
        journal.append("activity", lane=lane, kind="check", key=f"check b..{lane}", **({"state": "rung", "rung": s} if s not in ("start", "end") else {"state": s}))


def test_a_check_past_its_guards_holds_the_re_exec_until_it_ends_or_the_wait_is_up(monkeypatch):
    monkeypatch.setattr(queue, "code_mark", lambda root="": ("new",))
    monkeypatch.setattr(queue, "DRAIN_SINCE", [1000.0])
    monkeypatch.setattr(reexec_wait.time, "time", lambda: 1000.0 + 60)
    _check("a", "start", "ready", "guards", "red-on-base")
    _check("b", "start", "ready")
    chains = {"pool": object(), "a": RUNNING, "b": RUNNING}
    assert reexec_wait.past_guards({"a", "b"}) == ["a"]
    assert not queue.restart_due(("old",), "/r", chains, followed=True), "a is into its build: the re-exec waits"
    _check("a", "end")
    assert queue.restart_due(("old",), "/r", chains, followed=True), "a ended; b is before its guards and is cut as before"
    _check("a", "start", "guards")
    assert not queue.restart_due(("old",), "/r", chains, followed=True), "a's next check, past its guards, holds it again"
    monkeypatch.setattr(reexec_wait.time, "time", lambda: 1000.0 + reexec_wait.WAIT_S)
    assert queue.restart_due(("old",), "/r", chains, followed=True), "never past WAIT_S: then cut, as before"


def test_a_stage_chain_counts_by_its_lane_and_a_finished_chain_holds_nothing(monkeypatch):
    monkeypatch.setattr(queue, "code_mark", lambda root="": ("new",))
    monkeypatch.setattr(queue, "DRAIN_SINCE", [0.0])
    _check("s", "start", "guards")
    assert not queue.restart_due(("old",), "/r", {"pool": object(), "s#stage": RUNNING}, followed=True)
    assert queue.restart_due(("old",), "/r", {"pool": object(), "s#stage": types.SimpleNamespace(done=lambda: True)}, followed=True)


def test_with_no_drain_clock_the_wait_keeps_its_own_and_still_ends(monkeypatch):
    """No lane asked to start a chain, so DRAIN_SINCE stayed 0: the hold must still end WAIT_S after it began."""
    monkeypatch.setattr(reexec_wait, "FIRST", [0.0])
    _check("a", "start", "guards")
    chains = {"pool": object(), "a": RUNNING}
    assert reexec_wait.holds(chains, 0.0, now=5000.0)
    assert reexec_wait.holds(chains, 0.0, now=5000.0 + reexec_wait.WAIT_S - 1)
    assert not reexec_wait.holds(chains, 0.0, now=5000.0 + reexec_wait.WAIT_S)
