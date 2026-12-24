"""`builder order --file F`: the owner's new build order (from the console) as one commit on branch `build-order`, queued as a
tiny batch the loop checks and lands like any other (dev-workflows.run.loop-status, Console; issues-and-labels build order).
F is JSON {"order": [milestone, ...], "parked": [milestone, ...]}: the whole milestone list top to bottom, and the milestones
the owner parked. The file is the one plan's milestones.txt (owner 2026-12-23, #8513/#8514), read through
fichero_builder.target_milestones; its comment lines are kept. The order the loop uses is the landed one, so a pending
reorder shows as saving until its batch lands."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from fichero_builder import journal, queue, target_milestones

FILE = Path(target_milestones.PATH)
LANE = "build-order"


def rewrite(text: str, order: list[str], parked: list[str], today: str = "") -> str:
    """milestones.txt with its names replaced by `order`, each newly parked milestone added as a `# parked:` line and a
    milestone in `order` taken off the parked lines; the other comment lines are kept, in place, above. Refuses (ValueError)
    a name in both lists or listed twice. `today` is kept for the caller's signature: the commit carries the date."""
    if len(set(order)) != len(order) or set(order) & set(parked):
        raise ValueError("a milestone is listed twice, or both ordered and parked")
    lines = text.splitlines()
    pk = target_milestones.PARKED
    comments = [ln for ln in lines if ln.lstrip().startswith("#") and not ln.strip().startswith(pk)]
    was = [ln.strip()[len(pk):].strip() for ln in lines if ln.strip().startswith(pk)]
    keep = [n for n in was if n not in order] + [n for n in parked if n not in was]
    return "\n".join([*comments, *(f"{pk} {n}" for n in keep), *order]) + "\n"


def _git(cwd, *a) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *a], cwd=str(cwd), capture_output=True, text=True)


def save(root, order: list[str], parked: list[str], branch: str = "integration") -> tuple[int, str]:
    """Commit the rewrite in the `build-order` worktree (beside the checkout; made from origin/<branch> when missing or
    when its last reorder has landed), then queue it on the external lane `build-order` and say DONE at the commit."""
    if pending():
        return 1, "a reorder is still saving: it lands first, then the next one"
    root = Path(root).resolve()
    wt = root.parent / LANE
    _git(root, "fetch", "-q", "origin", branch)
    if not wt.is_dir():
        r = _git(root, "worktree", "add", "-q", "-B", LANE, str(wt), f"origin/{branch}")
        if r.returncode:
            return 1, f"could not make the {LANE} worktree: {r.stderr.strip()[-300:]}"
    elif not _git(wt, "merge-base", "--is-ancestor", "HEAD", f"origin/{branch}").returncode:  # the last reorder landed: start fresh
        _git(wt, "checkout", "-q", "-B", LANE, f"origin/{branch}")
    f = wt / FILE
    try:
        new = rewrite(f.read_text(), order, parked, time.strftime("%Y-%m-%d"))
    except (OSError, ValueError) as e:
        return 1, str(e)
    if new == f.read_text():
        return 0, "the order is unchanged"
    f.write_text(new)
    moved = ", ".join(order[:3]) + (" …" if len(order) > 3 else "")
    msg = f"docs(build-order): owner reorders: {moved}" + (f"; parks {', '.join(parked)}" if parked else "") + "\n\nWritten-By: Claude\n"
    r = _git(wt, "-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "commit", "-q", "-m", msg, "--", str(FILE))
    if r.returncode:
        return 1, f"commit failed: {r.stderr.strip()[-300:]}"
    sha = _git(wt, "rev-parse", "HEAD").stdout.strip()
    step = f"reorder-{time.strftime('%Y%m%d-%H%M%S')}"
    brief = journal.STATE / f"{step}.md"
    brief.parent.mkdir(parents=True, exist_ok=True)
    brief.write_text(f"# The owner's build order\n\n{msg}")
    queue.add(LANE, str(wt), step, str(brief), [], kind="external")
    if why := queue.done(LANE, sha):
        return 1, why
    journal.append("order", sha=sha, step=step, order=order, parked=parked)
    return 0, f"saving: {sha[:9]} queued on lane {LANE} ({step})"


def pending() -> bool:
    """A reorder queued and not landed yet: the console shows it as saving."""
    return any(x["id"] == LANE and any(s["state"] != "landed" for s in x["steps"]) for x in queue.load())


def main(a, store=None) -> int:
    data = json.loads(Path(a.file).read_text())
    import tomllib
    branch = tomllib.loads((Path(a.root) / "harness.toml").read_text()).get("land", {}).get("branch", "integration")
    order = [str(x) for x in data.get("order", [])]
    from fichero_builder import work_store, work_tree
    store = store or work_store.open_store("github", cwd=a.root)
    try:
        work_tree.check_order(order, [m["title"] for m in store.milestones()])
    except (ValueError, work_store.StoreError) as e:
        print(f"REFUSED: {e}")
        return 1
    rc, out = save(a.root, order, [str(x) for x in data.get("parked", [])], branch)
    if rc == 0:
        work_tree.write_order(order)  # the record; save's own `order` row is the one row for this edit
    print(out)
    return rc
