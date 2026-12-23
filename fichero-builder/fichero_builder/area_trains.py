"""local.train.areas-run-at-once: which areas have a train running, and which running train a landing restarts."""
from __future__ import annotations

import time

from fichero_builder import journal, land_tool, queue_after, train, work

RESTARTED: dict = {}  # step key -> times a landing in another area cancelled its train
MOVED: dict = {}  # tid -> the heads another area landed while it ran and left it running: its merge check holds them


def on(cfg) -> bool:
    """The key is on and `by_area` makes it mean something."""
    return cfg.areas_at_once and cfg.by_area


def busy(cfg, live: set, started: dict) -> frozenset:
    """The areas with a train running now; none with the key off (it needs `by_area`)."""
    return frozenset(started[t][2] for t in live if t in started) if on(cfg) else frozenset()


def rebase(cfg, procs, tid: str, area: str, res, live: set, started: dict, base_tid: str = "") -> None:
    """A landing in the app or other area moved the tip the other running train was built on. With disjoint files that train runs on and
    rechecks only its merge when green (`checked`); with a shared file, or a file list that cannot be read, it stops and its steps board
    again at once, on the new tip (its green rungs of the same tree are reused). A docs landing changes no file another area builds.
    A step is restarted this way once, so two areas cannot cancel each other for ever.
    ponytail: MOVED is in memory, so a train resumed by a loop restart lands on the merge alone; keep it in the train record if that bites."""
    if base_tid or not (on(cfg) and res.landed) or area in ("", "docs"):
        return
    landed = [x for x in started.get(tid, (0, []))[1] if x["key"] in res.landed]
    for other in live - {tid}:
        _t0, spec, oarea, *_ = started.get(other, (0, [], ""))
        keys = [x["key"] for x in spec]
        if oarea in ("", "docs", area) or not keys or other in train.CANCEL:
            continue
        shared = _share(procs, res.landed, keys)
        if not shared or any(RESTARTED.get(k, 0) for k in keys):
            MOVED.setdefault(other, []).extend(x["head"] for x in landed)
            if not shared:
                journal.append("train", id=other, state="train-kept", detail=f"{tid} landed in the {area} area with no file of {other} ({oarea}): it runs on")
            continue
        RESTARTED.update({k: RESTARTED.get(k, 0) + 1 for k in keys})
        train.CANCEL[other] = lambda a=area, t=tid: f"the tip moved: {t} landed in the {a} area"
        journal.append("train", id=other, state="train-rebase", detail=f"{tid} landed in the {area} area: {other} ({oarea}) restarts on the new tip")


def _share(procs, landed: list, running: list) -> bool:
    """The two trains' steps change a same file; a step whose files cannot be read counts as sharing."""
    from fichero_builder import queue
    files = queue_after.read_files(procs, queue.load(), [*landed, *running])
    if not all(files.get(k) for k in (*landed, *running)):
        return True
    return bool(set().union(*(files[k] for k in landed)) & set().union(*(files[k] for k in running)))


def checked(procs, tid: str, res, spec: list):
    """A train that ran on past another area's landing, when it has steps to land: those are merged with the landed ones onto the tip as
    it is now and the guards run on that merge (no build, no Swift rung). Red or a conflict: they wait again, result `cancelled`."""
    moved = MOVED.pop(tid, None)
    if not moved or not res.landed:
        return res
    why = procs.merge_check(tid, moved + [x["head"] for x in spec if x["key"] in res.landed], spec)
    if not why:
        journal.append("train", id=tid, state="train-merge-check", detail="green on the merge with the new tip: it lands")
        return res
    res.why = f"the tip moved and the merge check failed: {why}"[:600]
    res.bisect.append(res.why)
    res.again, res.landed, res.result = [*res.again, *res.landed], [], "cancelled"
    return res


def merge_check(heads: list, merge, rung) -> str:
    """"" when `heads` merge cleanly (`merge`, over the tip) and the guards are green on the merge; else why not."""
    cand, conflicts = merge(heads)
    if conflicts:
        return "the merge conflicts: " + "; ".join(conflicts.values())
    ok, out = rung("guards", cand)
    return "" if ok else f"guards on the merge are not green: {out[-400:]}"


def guard_data(spec: list, repo: str) -> dict:
    """#7728: head -> the guard data each boarded step's approve keeps as head's copy (guard_data_for at the boarded head)."""
    from fichero_builder import queue
    steps = {f"{x['id']}/{s['step']}": s for x in queue.load() for s in x.get("steps") or ()}
    return {x["head"]: queue.guard_data_for({**steps[x["key"]], "head": x["head"]}, repo) for x in spec if x["key"] in steps}


def real_merge_check(root, repo, branch: str, tid: str, heads: list, spec: list, max_run_min: float) -> str:
    """`merge_check` over the train's own runners, based on the land branch as it is now."""
    tip = land_tool.resolve_branch(repo, branch)
    check = tid + "-check"
    merge, rung, _ = train.real_runners(repo, branch, work.ensure_pinned(str(root), "", tip), check, time.time() + max_run_min * 60,
                                        base=tip, guard_data=guard_data(spec, str(repo)))
    try:
        return merge_check(heads, merge, rung)
    finally:
        train.drop_refs(repo, check)
