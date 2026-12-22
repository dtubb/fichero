"""local.train.conflict-holders-only, local.train.live-order-only, local.train.disjoint-steps-board (#8421): which `train_after` edges are real.
An edge is real when the two steps' changed files overlap; a diff that cannot be read keeps it."""
from __future__ import annotations


def _shares(procs, by_key: dict, a: str, b: str) -> bool:
    """False only when both steps' files were read and share none; unread (no procs, no head, an empty list) or an unknown key is True."""
    if procs is None or a not in by_key or b not in by_key:
        return True
    fa, fb = (set(procs.step_files(*by_key[k])) if by_key[k][1].get("head") else set() for k in (a, b))
    return not fa or not fb or bool(fa & fb)


def _index(lanes) -> dict:
    return {f"{x['id']}/{s['step']}": (x, s) for x, s in lanes}


def holders(procs, lanes: list, key: str, earlier: list) -> list:
    """The earlier steps of a train that a conflict of `key` leans on: those sharing a file with it. Every one when none does."""
    by_key = _index((x, s) for x in lanes for s in x["steps"])
    return sorted(k for k in earlier if _shares(procs, by_key, k, key)) or sorted(earlier)


def live(procs, lane: dict, s: dict, pending: list) -> list:
    """The `pending` predecessors a held step still waits for: one running or cleared in its train, or a movable one sharing a file."""
    from fichero_builder import queue
    me = f"{lane['id']}/{s['step']}"
    by_key = _index((x, st) for x in queue.load() for st in x["steps"])
    return [k for k in pending if k not in by_key or by_key[k][1].get("train_id") or by_key[k][1].get("train_cleared") or _shares(procs, {**by_key, me: (lane, s)}, k, me)]


def drop_disjoint(after: dict, waiting: list, procs) -> dict:
    """`after` ({key: keys it rides after}) without the edges between steps whose files are disjoint."""
    by_key = _index(waiting)
    return {k: {a for a in v if _shares(procs, by_key, a, k)} for k, v in after.items()}
