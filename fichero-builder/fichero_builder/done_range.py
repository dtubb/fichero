"""#8259 (done-range-check): what a DONE with no commit over origin means, told back to the session once instead of an alert."""
from __future__ import annotations

import subprocess
from pathlib import Path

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


def ahead_of_base(worktree: str, base: str) -> bool:
    """#9181: a stacked part's own range: the tree has a commit past `base` (the head of the part before it); git unable to say is False."""
    r = _git(worktree, "rev-list", "--count", f"{base}..HEAD")
    return r.returncode == 0 and int(r.stdout.strip() or 0) > 0


def empty_range(procs, lane: dict, s: dict, row: dict, block, move, end):
    """#9181: the DONE's empty-range outcome, or None when the range holds commits. A stacked part (`part_base`, the head of the part before
    it) counts its range from that base; empty, it lands when origin holds its issue commits (#8565). Any other step counts from origin."""
    if base := s.get("part_base"):
        if row.get("moved") or (ahead_of_base(lane["worktree"], base) and procs.ahead_of_origin(lane)):  # #6507: a retried batch's commits predate the session; else it must be past the part before it AND past origin: a rebase onto newer commits of other lanes is not the part's work
            return None
        sha = procs.origin_landing(lane, s)
        return land_on_origin(lane, s, sha, CITES, move, end) if sha else tell_back(block, lane["id"], s, *procs.range_state(lane))
    return None if row.get("moved") or procs.ahead_of_origin(lane) else tell_back(block, lane["id"], s, *procs.range_state(lane))


def nothing_to_land(worktree: str, branch: str) -> bool:
    """#8649: the lane has 0 commits over origin/<branch> by patch (`git rev-list --count --cherry-pick --right-only --no-merges origin/<b>...HEAD`); git unable to say is False."""
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", worktree, "rev-list", "--count", "--cherry-pick", "--right-only", "--no-merges", f"origin/{branch}...HEAD"], capture_output=True, text=True)
    return r.returncode == 0 and int(r.stdout.strip() or 0) == 0


CITES = "a commit there cites the step's issue"


def origin_landing(worktree: str, branch: str, step: dict, other_heads: list) -> str:
    """#8565: the origin/<branch> commit that already lands this step's work, or '' (no match, or git cannot say). Never the tree's HEAD.
    With the step's recorded head: a commit on origin citing one of the step's issues (`#N`) lands it when the head is on origin and that
    commit is in the head's history, or when its patch-id is the head's (a rebased copy); never another step's recorded head. With no
    recorded head (a writer reported an empty branch) the step has no commits of its own to match, so only a commit made since the step was queued that
    finishes each of its issues (a `Fixes|Closes|Resolves #N` line per issue) lands it; a `Part of #N` commit is an earlier step's."""
    issues = step.get("issues") or []
    if not issues or not Path(worktree).is_dir():
        return ""
    origin = f"origin/{branch}"
    if not step.get("head"):
        since = step.get("queued_at")  # a step queued before this field existed fails closed
        if since is None:
            return ""
        # the commit time is compared here: git reads a small `--since=<n>` (0, 100) as an approximate date, not epoch seconds
        logs = [_git(worktree, "log", origin, "--format=%H %ct", "-E", f"--grep=^(Fixes|Closes|Resolves) #{n}([^0-9]|$)").stdout.split("\n") for n in issues]
        finish = [[c for c, t in (ln.split() for ln in log if ln) if int(t) >= since] for log in logs]
        return finish[0][0] if all(finish) else ""
    head = step["head"]
    if head in other_heads:
        return ""
    greps = ["-E", *(f"--grep=#{n}([^0-9]|$)" for n in issues)]  # several --grep are ORed
    if _git(worktree, "merge-base", "--is-ancestor", head, origin).returncode == 0 and _git(worktree, "log", head, "--format=%H", "-1", *greps).stdout.strip():
        return head
    mine = _patch_id(worktree, head)
    if not mine:
        return ""
    log = _git(worktree, "log", "-p", "--no-merges", origin, "--format=commit %H", *greps)  # every citing commit's patch-id in one pass
    r = subprocess.run(["git", "patch-id", "--stable"], input=log.stdout, capture_output=True, text=True)
    return next((c for pid, c in (ln.split() for ln in r.stdout.splitlines() if len(ln.split()) == 2) if pid == mine), "")


def _git(worktree: str, *a) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "safe.directory=*", "-C", worktree, *a], capture_output=True, text=True)


def _patch_id(worktree: str, sha: str) -> str:
    """`git patch-id --stable` of one commit's diff; '' when git cannot say."""
    show = _git(worktree, "show", "--format=", sha)
    if show.returncode:
        return ""
    r = subprocess.run(["git", "patch-id", "--stable"], input=show.stdout, capture_output=True, text=True)
    return r.stdout.split(" ")[0] if r.returncode == 0 else ""


def land_on_origin(lane: dict, s: dict, sha: str, why: str, move, end) -> bool:
    """#8565: a step whose work is already on origin lands as it is: `sha` is the origin commit that holds it (the step's head is set to
    it), or '' for an external lane's batch with no commit of its own on origin (#6466); `why` is the reason in the moves-on row. Its open alerts are
    answered, the cursor moves on, and one moves-on row is written. Nothing is sent."""
    from fichero_builder import queue  # queue imports this module: the alert and moves-on helpers are looked up at call time
    note = f"already on origin at {sha[:9]}" if sha else "already on origin"
    queue.close_alerts(lane["id"], s["step"], note)
    if sha:
        s["head"] = sha
    end()
    lane["cursor"] += 1
    queue.moved_on(lane, s["step"])
    move(s, "landed", f"{note}: {why}")
    return True


def land_nothing(lane: dict, s: dict, end, move) -> bool:
    """#8649: a land-written lane with no commit over origin lands as done-empty (journal row landed-nothing), not a block."""
    journal.append("queue", lane=lane["id"], step=s["step"], state="landed-nothing", detail="0 commits over origin by patch")
    s["outcome"] = "done-empty"
    lane["cursor"] += 1
    end()
    move(s, "landed", "done-empty: the lane has no commit over origin to land; landed nothing")
    return True
