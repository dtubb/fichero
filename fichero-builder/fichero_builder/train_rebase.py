"""local.train.areas-run-at-once (#8567): what a running train keeps when another area lands on its tip.

A landing that touches a step's file does not cancel the running train. It merges onto the new tip; on a clean merge the green
rungs the landed files do not reach stand, and only the reached rungs run again. A merge conflict or a red guard on the merge
restarts the train. Pure: the caller supplies each green rung's reach (the files it reads, by the reach the train computes)."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable

SWIFT_RUNGS = ("build", "swift-core", "swift-compile", "swift-tests", "ui", "ui-smoke")  # the rungs that need the app build (train.SWIFT_CHAIN)
PYTHON_RUNGS = ("guards", "whole-tests", "unit", "security")  # the rungs over the Python tree (train.REUSED_RUNGS)
PENDING: dict = {}  # train id -> (the landed steps' files, the train's own files; None when unreadable): a train a landing cancelled restarts on the tip


@dataclass(frozen=True)
class Rung:
    name: str
    reach: frozenset  # the files this green rung read when it went green


@dataclass(frozen=True)
class Decision:
    restart: bool  # the train is cancelled and its steps board again on the new tip
    rerun: frozenset  # rung names that run again on the new tip
    keep: frozenset  # rung names whose green result stands
    why: str


def decide(rungs: Iterable[Rung], landed: Iterable[str], *, merge_conflict: bool = False, merge_red: bool = False) -> Decision:
    """A conflict or a red merge restarts every rung. Otherwise a rung is reached when a landed file is in its reach."""
    rungs = list(rungs)
    names = frozenset(r.name for r in rungs)
    if merge_conflict:
        return Decision(True, names, frozenset(), "a merge conflict on the new tip: the train restarts")
    if merge_red:
        return Decision(True, names, frozenset(), "a red guard on the merge: the train restarts")
    landed = frozenset(landed)
    rerun = frozenset(r.name for r in rungs if r.reach & landed)
    return Decision(False, rerun, names - rerun, f"{len(rerun)} rung(s) reached by the landing run again, {len(names - rerun)} kept")


def reach_of(name: str, train_files: frozenset) -> frozenset:
    """The files a rung reads: a Swift rung the train's Swift files, a Python rung its Python files, any other rung all of the train's files."""
    if name in SWIFT_RUNGS:
        return frozenset(f for f in train_files if f.endswith(".swift"))
    if name in PYTHON_RUNGS:
        return frozenset(f for f in train_files if f.endswith(".py"))
    return frozenset(train_files)


def restart_on_tip(res, tid: str, heads: list, passed: dict, runners: Callable, run_again: Callable):
    """A train a landing cancelled (`PENDING`) merges its steps onto the tip as it is now. A conflict or a red guard on that merge returns
    `res` as cancelled, so its steps board again. Otherwise it runs again with the green rungs the landed files do not reach passed
    (`run_again(resume)`). `runners()` -> (merge, guards_ok) over the tip as it is now; `passed` {rung: row} of the cancelled run."""
    from fichero_builder import journal, train
    pend = PENDING.pop(tid, None)
    if pend is None or pend[1] is None:
        return res
    landed, train_files = pend
    merge, guards_ok = runners()
    cand, conflicts = merge(heads)
    if conflicts:
        res.why = "the tip moved and the merge conflicts: " + "; ".join(conflicts.values())
        return res
    d = decide([Rung(n, reach_of(n, train_files)) for n in passed], landed, merge_red=not guards_ok(cand))
    if d.restart:
        res.why = "the tip moved and the merge check failed: " + d.why
        return res
    train.CANCEL.pop(tid, None)
    journal.append("train", id=tid, state="train-restart", detail=f"{res.bisect[-1] if res.bisect else 'cancelled'}: restarts on the new tip, "
                   f"passed: {', '.join(sorted(d.keep)) or 'none'}")
    return run_again({"candidate": cand, "passed": {n: passed[n] for n in d.keep}, "conflicts": {}})


def tip_runners(repo, branch: str, root, tid: str, spec: list, area: str, cfg):
    """(merge, guards_ok) over the land branch's tip as it is now: the runners `queue.train_run` builds, for the restart's own merge."""
    import time

    from fichero_builder import area_trains, land_tool, tip_watch, train, work
    deadline = time.time() + cfg.max_run_min * 60
    merge, rung, _ = train.real_runners(repo, branch, work.ensure_pinned(str(root), "", land_tool.resolve_branch(repo, branch)), tid, deadline,
                                        scans=tip_watch.scans_on_train(cfg.security_perf, cfg.scans_at_tip), area=area, infra=cfg.infra_is_not_red,
                                        python_at_once=cfg.python_at_once, owed={x["head"]: x.get("owed") or [] for x in spec},
                                        guard_data=area_trains.guard_data(spec, str(repo)))
    return merge, lambda cand: rung("guards", cand)[0]
