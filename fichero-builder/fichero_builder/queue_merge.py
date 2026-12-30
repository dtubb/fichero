"""A queue lane copy meeting the file: what changed outside since the tick took its copy is kept (#6589 reliab-1, #8034)."""
from __future__ import annotations

import json
import os

_GONE = object()


def snapshot(lane: dict) -> None:
    """What the file held for this lane when the tick took its copy (kept in the copy as `_base`, never written): `store` tells a change
    made from outside since then from the tick's own, step by step and field by field (#8034)."""
    lane["_base"] = {"cursor": lane["cursor"], "order": [x["step"] for x in lane["steps"]],
                     "steps": {x["step"]: json.dumps(x, sort_keys=True) for x in lane["steps"]},
                     "lane": {k: json.dumps(v, sort_keys=True) for k, v in lane.items() if k not in ("steps", "_base")}}


def claimed(lane: dict, step: str, issues: list) -> bool:
    """`queue.claim` wrote the step `sent` in the file itself: that is what the tick last saw, not an outside edit (else a step the tick
    moved back to queued came back `sent` from the file)."""
    if (was := (lane.get("_base") or {}).get("steps", {}).get(step)) is not None:
        lane["_base"]["steps"][step] = json.dumps({**json.loads(was), "state": "sent", "issues": issues}, sort_keys=True)
    return True


def _merge_fields(mine: dict, was: dict, theirs: dict) -> None:
    """Into `mine`, each field the file changed since `was` (the tick's copy at its load) that the tick did not change itself:
    an edit made under the queue lock between the tick's load and its save survives (#8034); a field both changed is the tick's."""
    def j(v):
        return "\0gone" if v is _GONE else json.dumps(v, sort_keys=True)
    for k in {*mine, *was, *theirs}:
        m, w, t = mine.get(k, _GONE), was.get(k, _GONE), theirs.get(k, _GONE)
        if j(m) == j(w) and j(t) != j(w):  # the tick left it, the file changed it
            if t is _GONE:
                del mine[k]
            else:
                mine[k] = t


def _merge_outside(lane: dict, fresh: dict) -> None:
    """#6589 reliab-1: a `queue park`, `move` or `drop` made while the tick held its copy is kept: a step the tick left as it loaded
    it takes the file's version, goes when the file dropped it, and the file's order and cursor stand when the tick did not move them.
    #8034: a step the tick did change keeps every field the file changed that the tick did not, and so do the lane's own fields."""
    base = lane.get("_base")
    if base is None:
        return
    theirs = {x["step"]: x for x in fresh["steps"]}
    mine = []
    for x in lane["steps"]:
        was = base["steps"].get(x["step"])
        if was is not None and json.dumps(x, sort_keys=True) == was:  # the tick did not touch it
            if x["step"] not in theirs:
                continue  # dropped from outside
            x = theirs[x["step"]]
        elif was is not None and x["step"] not in theirs:
            continue  # dropped from outside while the tick changed a field of it: the drop stands
        elif was is not None:  # touched by both: the file's changes to the fields the tick left
            _merge_fields(x, json.loads(was), theirs[x["step"]])
        mine.append(x)
    names = {x["step"] for x in mine}
    mine += [x for x in fresh["steps"] if x["step"] not in names]  # a step added from outside
    if [x["step"] for x in lane["steps"]] == base["order"]:  # the tick did not reorder: the file's order stands
        rank = {x["step"]: i for i, x in enumerate(fresh["steps"])}
        mine.sort(key=lambda x: rank.get(x["step"], len(rank)))
    lane["steps"][:] = mine
    if lane["cursor"] == base["cursor"]:
        lane["cursor"] = fresh["cursor"]
    if "lane" in base:
        _merge_fields(lane, {k: json.loads(v) for k, v in base["lane"].items()}, {k: v for k, v in fresh.items() if k not in ("steps", "_base")})


def needs_clean_up(lane: dict) -> bool:
    """clean_up has something to look at: a landed step's land tree still on disk, or a finished worker lane's own tree. No git call."""
    if any(s["state"] == "landed" and s.get("head") and s.get("land_tree") and os.path.isdir(s["land_tree"]) for s in lane["steps"]):
        return True
    wt = lane["worktree"]
    return bool(lane.get("kind") != "external" and lane["steps"] and lane["cursor"] >= len(lane["steps"]) and all(s["state"] == "landed" for s in lane["steps"])
                and os.path.basename(wt) == f"wt-{lane['id']}" and os.path.isdir(wt))
