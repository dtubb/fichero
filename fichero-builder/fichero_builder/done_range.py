"""#8259 (done-range-check): what a DONE with no commit over origin means, told back to the session once instead of an alert."""
from __future__ import annotations

import subprocess

from fichero_builder import journal

WORDS = {
    "uncommitted": "the tree has uncommitted changes and no commit over origin/{b}: commit them, then end your turn with DONE <sha>",
    "integrated": "every commit of the branch is already on origin/{b} by patch: nothing is left to land; if the step's work is already there, say so with the grep or probe that shows it, else commit the missing work",
    "empty": "the branch has no commit over origin/{b} and no change in the tree: do the step, commit it, then end your turn with DONE <sha>",
}


def range_state(worktree: str, branch: str) -> str:
    """'uncommitted' (a dirty tree), 'integrated' (commits over origin all already there by patch), 'empty' (nothing), '' (git cannot say)."""
    def git(*a):
        return subprocess.run(["git", "-c", "safe.directory=*", "-C", worktree, *a], capture_output=True, text=True)
    status, over = git("status", "--porcelain"), git("rev-list", "--count", f"origin/{branch}..HEAD")
    if status.returncode or over.returncode:
        return ""
    if status.stdout.strip():
        return "uncommitted"
    return "integrated" if int(over.stdout.strip() or 0) else "empty"


def tell_back(block, lane_id: str, s: dict, state: str, branch: str):
    """The block for a DONE the origin range does not hold: the first time a classified one goes back to the same session (a row names the
    class), any other, or the second time, is the plain block."""
    if state and not s.get("done_told"):
        s["done_told"] = state
        journal.append("queue", lane=lane_id, step=s["step"], state="done-range", detail=state)
        return block(s, f"DONE not accepted: {WORDS[state].format(b=branch)}", auto_send_back=True)
    return block(s, "the worker said DONE with no commit on this step")


def nothing_to_land(worktree: str, branch: str) -> bool:
    """#8649: the lane has 0 commits over origin/<branch> by patch (`git rev-list --count --cherry-pick --right-only --no-merges origin/<b>...HEAD`); git unable to say is False."""
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", worktree, "rev-list", "--count", "--cherry-pick", "--right-only", "--no-merges", f"origin/{branch}...HEAD"], capture_output=True, text=True)
    return r.returncode == 0 and int(r.stdout.strip() or 0) == 0


def land_nothing(lane: dict, s: dict, end, move) -> bool:
    """#8649: a land-written lane with no commit over origin lands as done-empty (journal row landed-nothing), not a block."""
    journal.append("queue", lane=lane["id"], step=s["step"], state="landed-nothing", detail="0 commits over origin by patch")
    s["outcome"] = "done-empty"
    lane["cursor"] += 1
    end()
    move(s, "landed", "done-empty: the lane has no commit over origin to land; landed nothing")
    return True
