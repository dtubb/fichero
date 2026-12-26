"""The ready check's one verdict over the PINNED copy (#8484): the presubmit (`builder done`) and `lane_ready_check.sh --pinned` both call
`pinned_ready`, so a lane's READY is the hand-in's verdict. Its own module: check_tool.py is ratcheted at its line count."""
from __future__ import annotations

import os
import subprocess
import sys

from fichero_builder import check_tool


def pinned_ready(wt, head: str, pinned, cfg: check_tool.Config, timeout_s: float, data_from_head: tuple = (), stricter_from_head: tuple = ()) -> tuple[bool, str]:
    """`[check].ready` without `--no-guards`, run in a scratch tree of `head` with the pinned check files laid over it, so the script,
    its guards, the spec and diff rungs and their bounds are the pinned copy's. (ok, what it said). RuntimeError: the scratch tree
    refused `wt`. subprocess.TimeoutExpired: the run passed `timeout_s`."""
    argv = [x for x in cfg.ready if x != "--no-guards"]
    tree = None
    try:
        tree = check_tool._scratch_tree(wt, head, pinned, cfg, data_from_head=data_from_head, stricter_from_head=stricter_from_head)
        r = subprocess.run(["bash", *argv], cwd=tree, capture_output=True, text=True, timeout=timeout_s,
                           env={**os.environ, "FICHERO_PYTHON_BIN": sys.executable})
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    finally:
        check_tool.drop_tree(wt, tree)  # a worktree of the lane's repo, or the shared clone made when its git dir was not writable
