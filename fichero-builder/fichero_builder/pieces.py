"""dev-workflows.run.piece-by-piece-landing (#8553): a writer hands each finished piece at once, on top of the last. A `builder done`
while the lane's batch is in the ladder queues the new head as the next batch, with its own `land-<lane>-<n>` snapshot, instead of
refusing; the loop takes it when the cursor reaches it (the batch under it landed), and the chain rebases its snapshot onto the tip."""
from __future__ import annotations

from typing import Callable


def stack(lane: dict, sha: str, land_tree: Callable[[dict, str, str], tuple[str, str]], rewrites: Callable[[str, str, str], bool],
          now: float, save: Callable[[], None]) -> tuple[str, dict | None]:
    """Queue `sha` behind the lane's batch in the ladder: a rewrite of the newest queued piece takes that piece's place, as does a
    last step added with no head yet (`builder order` adds its step, then runs done); the same head as a step not yet landed is
    refused; anything else is a new `batch-N` step, `done` at `sha`. (why, the step); `save` is called once the step is written."""
    steps = lane["steps"]
    if not sha:
        return f"cannot read {lane['id']}'s HEAD in {lane['worktree']}", None
    if any(x.get("head") == sha for x in steps[lane["cursor"]:]):
        return f"{lane['id']} already has {sha[:9]} in the ladder or queued behind it", None
    last = steps[-1] if len(steps) - 1 > lane["cursor"] else None
    new = last is None or bool(last.get("head")) and not rewrites(lane["worktree"], last["head"], sha)
    if new:
        n = sum(1 for x in steps if x["step"].startswith("batch-")) + 1
        last = {"step": f"batch-{n}", "brief": steps[-1]["brief"], "issues": [], "waits": [], "state": "done", "head": "", "why": "",
                "rounds": 0, "restarts": 0, "entered_at": now}
        steps.append(last)
    path, why = land_tree(lane, sha, last["step"].removeprefix("batch-"))
    if why:
        if new:
            steps.remove(last)
        return why, None
    last.update(state="done", head=sha, land_tree=path, why=f"DONE {sha} (external), queued behind {steps[lane['cursor']]['step']}", entered_at=now)
    save()
    return "", last
