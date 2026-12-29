"""The ready check's one verdict over the PINNED copy (#8484): the presubmit (`builder done`) and `lane_ready_check.sh --pinned` both call
`pinned_ready(wt, head, pinned)`, so a lane's READY is the hand-in's verdict. Its own module: check_tool.py is ratcheted at its line count."""
from __future__ import annotations

import os
import subprocess
import sys

from fichero_builder import check_tool

TIMEOUT_S = 1200  # the presubmit's limit; a lane's run has the same one


def _run(wt, head: str, pinned, cfg, stricter: tuple, data: tuple = ()) -> tuple[bool, str]:
    """`[check].ready` without `--no-guards` in a scratch tree of `head` with the pinned check files laid over it."""
    tree = None
    try:
        tree = check_tool._scratch_tree(wt, head, pinned, cfg, data_from_head=data, stricter_from_head=stricter)
        r = subprocess.run(["bash", *[x for x in cfg.ready if x != "--no-guards"]], cwd=tree, capture_output=True, text=True,
                           timeout=TIMEOUT_S, env={**os.environ, "FICHERO_PYTHON_BIN": sys.executable})
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, f"presubmit timed out after {TIMEOUT_S} s"
    except RuntimeError as e:  # the scratch tree refused the lane's tree (a symlink out, ...): the ladder would too (review -89)
        return False, f"presubmit refused: {e}"
    finally:
        check_tool.drop_tree(wt, tree)  # a worktree of the lane's repo, or the shared clone made when its git dir was not writable


def pinned_ready(wt, head: str, pinned, approved: tuple = ()) -> tuple[bool, str]:
    """(ok, what it said) for `head` of the worktree `wt` under the pinned copy: allowlist entries only removed are head's copy
    (`stricter_files`, as the ladder), `approved` guard-data files (a manager approval bound to their content) are head's, and a red
    that head's copy of the batch's own changed guard-data files cures is green with the "presubmit green but would need the
    guard-data approve" line, as the ladder's guard-data approve does (manager 2026-11-04). Raises ValueError/OSError when the pinned rules cannot be read."""
    cfg = check_tool.load(pinned)
    g = ["git", "-c", "safe.directory=*", "-C", str(wt)]
    stricter = check_tool.stricter_files(wt, cfg.base_ref or "origin/integration", head, cfg, pinned)
    ok, said = _run(wt, head, pinned, cfg, stricter, approved)
    if ok or said.startswith(("presubmit refused", "presubmit timed out")):
        return ok, said
    base = subprocess.run(g + ["merge-base", head, "origin/integration"], capture_output=True, text=True).stdout.strip()
    files = subprocess.run(g + ["diff", "--no-ext-diff", "--name-only", base, head], capture_output=True, text=True).stdout.split() if base else []
    data = tuple(f for f in files if f.endswith(".json") and f.startswith(tuple(cfg.check_paths)) and f not in stricter)
    if data and _run(wt, head, pinned, cfg, stricter, data)[0]:
        return True, f"presubmit green but would need the guard-data approve for {', '.join(data)} (red under the pinned copy):\n{said}"
    return False, said
