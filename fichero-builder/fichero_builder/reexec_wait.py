"""#8091 (manager 2026-12-18): a follow's re-exec no longer cuts checks that are deep into their ladders.

After a follow, `queue.restart_due` re-execed at once and cut every running check (07:27: eight checks started over, each a lost
build). Now the drain (no new chain starts) waits while a running check has finished its guards rung, at most WAIT_S from the start of
the drain; a check still before its guards is cut as before (a few cheap rungs lost). A check's progress is read from its `activity`
rows: a `start` for the lane, then a `rung` row for guards; an `end` closes it."""
from __future__ import annotations

import time

FIRST = [0.0]  # when this process first held a re-exec, for a drain whose own clock never started
WAIT_S = 900.0  # the longest a follow's re-exec waits for checks past their guards; past it they are cut, as before


def past_guards(lanes) -> list[str]:
    """The lanes among `lanes` whose latest check has a guards `rung` row after its `start` and no `end` yet."""
    from fichero_builder import journal
    state: dict = {}
    for r in journal.read_cached(keep=lambda r: r.get("event") == "activity" and r.get("kind") == "check", markers=(b'"kind": "check"',)):
        ln = r.get("lane")
        if ln not in lanes:
            continue
        if r.get("state") == "start":
            state[ln] = False
        elif r.get("state") == "end":
            state.pop(ln, None)
        elif r.get("state") == "rung" and r.get("rung") == "guards" and ln in state:
            state[ln] = True
    return sorted(ln for ln, past in state.items() if past)


def holds(chains, since: float, now: float | None = None) -> bool:
    """True while the re-exec should wait: a running chain's check is past its guards and the drain (`since`) is under WAIT_S old."""
    running = {k.split("#")[0] for k, f in (chains or {}).items() if k != "pool" and not f.done()}  # a stage chain is "<lane>#stage"
    now = time.time() if now is None else now
    since = FIRST[0] = since or FIRST[0] or now  # no drain clock yet (no lane asked to start): the wait's own, never an endless hold
    if not running or now - since >= WAIT_S:
        return False
    return bool(past_guards(running))


def drain_expired(since: float, bound: float, now: float | None = None) -> bool:
    """#8719 local.reliable.drain-is-bounded: the drain has lasted `bound` seconds, so a running train no longer holds the re-exec."""
    return bool(since) and (time.time() if now is None else now) - since >= bound


def cut_train(since: float, bound: float, running: bool) -> None:
    """#8719: a re-exec past the drain's bound ends the running train `interrupted` (train.INTERRUPT); its record resumes after the restart."""
    from fichero_builder import train
    if running and drain_expired(since, bound):
        train.INTERRUPT.set()
