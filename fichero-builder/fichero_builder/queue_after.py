"""local.train.conflict-holders-only, local.train.live-order-only, local.train.disjoint-steps-board (#8421): which `train_after` edges are real.
An edge is real when the two steps' changed files overlap outside the `[check].generated` files (the train re-bakes those); a diff that cannot be read keeps it."""
from __future__ import annotations

from fichero_builder import journal


def _shares(procs, by_key: dict, a: str, b: str, files: dict) -> bool:
    """False only when both steps' files were read and share none; unread (no procs, no head, an empty list) or an unknown key is True.
    `files` caches each step's changed files by key for the caller's one pass, so a step's diff is read once."""
    if procs is None or a not in by_key or b not in by_key:
        return True
    for k in (a, b):
        if k not in files:
            files[k] = set(procs.step_files(*by_key[k])) if by_key[k][1].get("head") else set()
    gen = set(getattr(procs, "generated", ()))  # the train re-bakes these: a step that shares only them shares nothing
    return not files[a] or not files[b] or bool((files[a] & files[b]) - gen)


def real_conflicts(names: list, generated: tuple) -> list:
    """`names` (the paths a test-merge conflicts in), or [] when every one is a `[check].generated` file the train re-bakes."""
    return [] if set(names) <= set(generated) else list(names)


def _load() -> list:
    from fichero_builder import queue
    return queue.load()


def _index(lanes) -> dict:
    return {f"{x['id']}/{s['step']}": (x, s) for x, s in lanes}


def read_files(procs, lanes: list, keys) -> dict:
    """The changed files of the steps `keys`, read now (git diffs), for `holders` to use under a lock without reading any."""
    by_key, files = _index((x, s) for x in lanes for s in x["steps"]), {}
    for k in keys:
        _shares(procs, by_key, k, k, files)
    return files


def holders(procs, lanes: list, key: str, earlier: list, files: dict | None = None) -> list:
    """The earlier steps of a train that a conflict of `key` leans on: those sharing a file with it. Every one when none does.
    `files` (from `read_files`) holds what was read already. A diff that cannot be read, the step's own or any earlier one's, keeps every earlier step (#8760)."""
    by_key, files = _index((x, s) for x in lanes for s in x["steps"]), {} if files is None else files
    held = sorted(k for k in earlier if _shares(procs, by_key, k, key, files))
    return sorted(earlier) if not held or any(not files.get(k) for k in (key, *earlier)) else held


def live(procs, lane: dict, s: dict, pending: list, lanes: list | None = None) -> list:
    """The `pending` predecessors a held step still waits for: one running in its original train, one cleared, or a movable one sharing a file."""
    if not pending:
        return []
    me = f"{lane['id']}/{s['step']}"
    by_key, files = _index((x, st) for x in (lanes if lanes is not None else _load()) for st in x["steps"]), {}
    by_key[me] = (lane, s)
    wait = s.get("train_wait_land")  # the original train: a predecessor running in another train is no live order (#8759)
    return [k for k in pending if k not in by_key or (by_key[k][1].get("train_id") and (not wait or by_key[k][1]["train_id"] == wait))
            or by_key[k][1].get("train_cleared") or _shares(procs, by_key, k, me, files)]


def drop_disjoint(after: dict, waiting: list, procs) -> dict:
    """`after` ({key: keys it rides after}) without the edges between steps whose files are disjoint."""
    by_key, files = _index(waiting), {}
    return {k: {a for a in v if _shares(procs, by_key, a, k, files)} for k, v in after.items()}


def refuse_beside_sent(lane: dict, f: dict, s: dict, busy, save) -> bool:
    """#8484: one outstanding step per lane. True when another step `busy` says is in flight holds the lane: it takes the cursor (only the
    cursor's step is ever adopted or restarted, so a dead session of a step off the cursor would hang the lane), a row names it, and
    `save` writes the file; the next tick recovers it like any sent step. A queued step is never in flight (#9170): it holds no lane,
    so two queued steps (one with a fix round reads as `fixing`) cannot refuse each other in turn."""
    steps = lane["steps"]
    if (b := next((x for x in steps if x is not f and x["state"] != "queued" and busy(x)), None)) is None:
        return False
    lane["cursor"] = min(lane["cursor"], steps.index(b))
    steps.insert(lane["cursor"], steps.pop(steps.index(b)))
    save()
    journal.append("queue", lane=lane["id"], step=s["step"], state="claim-refused", detail=f"step {b['step']} is {b['state']} in this lane: it takes the cursor, then this step")
    return True
