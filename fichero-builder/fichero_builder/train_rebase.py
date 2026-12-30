"""local.train.areas-run-at-once (#8567): what a running train keeps when another area lands on its tip.

A landing that touches a step's file does not cancel the running train. It merges onto the new tip; on a clean merge the green
rungs the landed files do not reach stand, and only the reached rungs run again. A merge conflict or a red guard on the merge
restarts the train. A restart acts only on a cancel for a moved tip, and journals `train-restart`."""
from __future__ import annotations

from typing import Callable

from fichero_builder import train

MOVED = "the tip moved"  # the start of the reason area_trains gives a train it cancels for a landing
PENDING: dict = {}  # train id -> (the landed steps' files, the train's own files; None when unreadable): a train a landing cancelled restarts on the tip


def reach_of(name: str, train_files: frozenset) -> frozenset:
    """The files a rung reads: a Swift rung (train.SWIFT_CHAIN) every train file but the Python ones, a Python rung (train.REUSED_RUNGS) every one
    but the Swift ones, so a shared project file, resource or fixture reaches both; any other rung all of the train's files."""
    if name in train.SWIFT_CHAIN:
        return frozenset(f for f in train_files if not f.endswith(".py"))
    if name in train.REUSED_RUNGS:
        return frozenset(f for f in train_files if not f.endswith(".swift"))
    return frozenset(train_files)


def reads_of(name: str, landed: frozenset) -> frozenset:
    """The landed files a rung reads that are not the train's own: a Python rung's test files and the guard scripts (`scripts/check_*`),
    a Swift rung's test sources. A docs file is read by none, so a docs-only tip move reaches no rung."""
    def test(f: str) -> bool:
        return "/tests/" in "/" + f or f.rsplit("/", 1)[-1].startswith("test_") or "Tests/" in f
    if name in train.SWIFT_CHAIN:
        return frozenset(f for f in landed if f.endswith(".swift") and test(f))
    if name == "guards":
        return frozenset(f for f in landed if f.startswith("scripts/check_") or (f.endswith(".py") and test(f)))
    if name in train.REUSED_RUNGS:
        return frozenset(f for f in landed if f.endswith(".py") and test(f))
    return frozenset()


def reached(name: str, train_files: frozenset, landed: frozenset) -> bool:
    """A landing reaches a rung when it touches a train file the rung reads or a file the rung selects or checks on its own."""
    return bool(reach_of(name, train_files) & landed or reads_of(name, landed))


def restart_on_tip(res, tid: str, heads: list, passed: dict, runners: Callable, run_again: Callable):
    """A train a landing cancelled (`PENDING`) merges its steps onto the tip as it is now. A conflict or a red guard on that merge returns
    `res` as cancelled, so its steps board again. Otherwise it runs again with the green rungs the landed files do not reach passed
    (`run_again(resume)`). `runners()` -> (merge, rung) over the tip as it is now; `passed` {rung: row} of the cancelled run."""
    from fichero_builder import area_trains, journal  # area_trains imports this module
    pend = PENDING.pop(tid, None)
    if res.result != "cancelled" or pend is None or pend[1] is None:  # a run that finished keeps its result
        return res
    cancel = train.CANCEL.get(tid)
    if not cancel or not cancel().startswith(MOVED):  # the loop timed the train out, or its base failed: that cancel stands, no restart
        return res
    landed, train_files = pend
    merge, rung = runners()
    cand, why = area_trains.merged(heads, merge, rung)
    if why:
        res.why = "the tip moved and " + why
        return res
    keep = {n for n in passed if not reached(n, train_files, landed)}
    train.CANCEL.pop(tid, None)
    journal.append("train", id=tid, state="train-restart", detail=f"{res.bisect[-1] if res.bisect else 'cancelled'}: restarts on the new tip, "
                   f"passed: {', '.join(sorted(keep)) or 'none'}")
    return run_again({"candidate": cand, "passed": {n: passed[n] for n in keep}, "conflicts": {}})


def again(train_run: Callable, spec, tid: str, base: str, area: str, deadline: float) -> Callable:
    """`run_again` for `restart_on_tip`: the train runs once more with its own deadline and unhosted (a restart is never sent to GitHub again)."""
    return lambda resume: train_run(spec, tid, base, resume, area, False, deadline)
