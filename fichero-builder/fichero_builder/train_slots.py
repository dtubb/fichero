"""#8592 train-slot-reserved (manager ruling 2026-12-29 under #8592 fix 3): the one ladder slot a host over its load keeps for a
waiting train. A new module, so check_tool.py stays at its size baseline (check_python_file_size_ratchet)."""
from __future__ import annotations


def reserve(why: dict) -> int:
    """How many hosts keep one train slot, given runner_slots' `why` (runner -> reason). A host over its load (reason "load ...")
    whose dirs give no slot keeps one, unless no other host counts (every runner over its load, or the rest unfit): then the `slots_min` floor alone counts (no reserve).
    Each reserved runner's reason gains "keeps its one train slot"."""
    over = {k for k, w in why.items() if w.startswith("load ")}
    counted = {k.partition(":")[0] for k, w in why.items() if w.startswith("counts")}
    if not over or not counted:  # no host is under its load (all over, or the rest unreachable/unfit): the `slots_min` floor alone
        return 0
    hosts = {k.partition(":")[0] for k in over} - counted
    for k in over:
        if k.partition(":")[0] in hosts:
            why[k] += "; keeps its one train slot"
    return len(hosts)
