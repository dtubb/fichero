"""dev-workflows.run.piece-by-piece-landing (#8553): a writer hands each finished piece at once, on top of the last. A `builder done`
while the lane's batch is in the ladder queues the new head as the next batch, with its own `land-<lane>-<n>` snapshot, instead of
refusing; the loop takes it when the cursor reaches it (the batch under it landed), and the chain rebases its snapshot onto the tip.
A bounced piece comes back alone: a later piece that touches none of its files goes on without it (`go_on`), one that does waits and
says on which piece, and the writer's next done re-takes the bounced piece (`bounced`)."""
from __future__ import annotations

import os
import re
import subprocess
from typing import Callable


def _git(tree: str, *a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "safe.directory=*", "-c", "user.name=Claude", "-c", "user.email=noreply@anthropic.com", "-C", tree, *a],
                          capture_output=True, text=True)


def _files(tree: str, a: str, b: str) -> set[str]:
    return set(_git(tree, "diff", "--name-only", a, b).stdout.split())


def bounced(lane: dict, sha: str) -> dict | None:
    """The lane's bounced piece (`blocked`, at or past the cursor) that `sha` descends from: the writer's fix of it, so done re-takes
    that piece wherever the cursor stands."""
    return next((x for x in lane["steps"][lane["cursor"]:] if x["state"] == "blocked" and x.get("head")
                 and _git(lane["worktree"], "merge-base", "--is-ancestor", x.get("piece_head") or x["head"], sha).returncode == 0), None)


def past_cut(lane: dict, sha: str, now: float) -> dict | None:
    """#6589: `sha` descends from the cursor's cut piece still waiting (`done` with a `rest`): done measured it from that piece, so it is the
    next piece, a new `batch-N` step behind it (re-taking the piece would hand in the piece and `sha` together, over the bound). None otherwise."""
    cur = lane["steps"][lane["cursor"]] if lane["cursor"] < len(lane["steps"]) else {}
    if not (cur.get("rest") and cur["state"] == "done" and cur.get("head")) or sha == (cur.get("piece_head") or cur["head"]) or _git(
            lane["worktree"], "merge-base", "--is-ancestor", cur.get("piece_head") or cur["head"], sha).returncode:
        return None
    step = queued(f"batch-{batch_n(lane['steps'])}", cur["brief"], [], now, "done")
    step["land_tree"] = f"land-{lane['id']}-{step['step'].removeprefix('batch-')}"  # its own tree (tree_n reads the name); done sets the path
    lane["steps"].append(step)
    return step


def held(lane: dict, sha: str) -> bool:
    """True when `sha` is already inside a step at or after the cursor (an ancestor of its head or piece_head): handing it in again would queue a duplicate."""
    return any(_git(lane["worktree"], "merge-base", "--is-ancestor", sha, h).returncode == 0
               for x in lane["steps"][lane["cursor"]:] for h in (x.get("head"), x.get("piece_head")) if h)


def tree_n(lane: dict, s: dict) -> str:
    """The `<n>` of the step's own land tree (`land-<lane>-<n>`; '' for `land-<lane>`), so a new head of that step resets its own tree."""
    return os.path.basename(s.get("land_tree", "")).removeprefix(f"land-{lane['id']}").removeprefix("-")


def fresh_head(s: dict) -> None:
    """Step `s` takes a new head: what its train, retry and settling said of the old one goes, and its rounds start again (#6506: a
    fresh done is green-first again; #8553 review #8: a train-cleared piece re-taken by `stack` kept `train_cleared`, and its unchecked
    rewrite landed on the next tick). `queue.done` and `stack` both call it."""
    for k in ("settling", "retry_of", "train_cleared", "train_id", "train_back", "train_since", "owed_not_run", "owed_wait_until", "rest"):  # rest: the old head's cut leftovers; a fresh cut records its own
        s.pop(k, None)
    s.update(rounds=0, restarts=0)


def retake(s: dict, tree: str, sha: str, base: str) -> str:
    """`sha` is step `s`'s new head. A piece that went on alone without the piece under it (`planted_on`) is replanted the same way,
    its `piece_head` the writer's head (#8553 review #5: a stale piece_head made the next piece read as its rewrite, and the rewrite
    brought the bounced piece back); a head that no longer sits on that piece (the writer rebuilt it) is taken as it is, as is any
    other step's, with no piece_head left over. '' or why not."""
    s.pop("piece_head", None)
    s["head"] = sha
    if not (s.get("planted_on") and tree) or _git(tree, "merge-base", "--is-ancestor", s["planted_on"], sha).returncode:
        s.pop("planted_on", None)
        return ""
    return _replant(tree, base, s["planted_on"], s)


def stack(lane: dict, sha: str, land_tree: Callable[[dict, str, str], tuple[str, str]], rewrites: Callable[[str, str, str], bool],
          now: float, save: Callable[[], None], base: str, rest: str = "") -> tuple[str, dict | None]:
    """Queue `sha` behind the lane's batch in the ladder: a rewrite of the cursor piece re-takes it, whatever its state (#8553 review
    #7: asked after bounced(), the rewrite of a piece that went on alone re-took the bounced piece it still sits on); the writer's
    fix of a bounced piece re-takes that piece; a rewrite of the
    newest queued piece takes that piece's place, as does a last step added with no head yet (`builder order` adds its step, then runs
    done); the same head as a step not yet landed is refused; anything else is a new `batch-N` step, `done` at `sha`. (why, the step);
    `save` is called once the step is written; `rest` (the original head of a cut hand-in, #6589) is kept on it."""
    steps = lane["steps"]
    if not sha:
        return f"cannot read {lane['id']}'s HEAD in {lane['worktree']}", None
    if any(sha in (x.get("head"), x.get("piece_head")) for x in steps[lane["cursor"]:]):
        return f"{lane['id']} already has {sha[:9]} in the ladder or queued behind it", None
    cur = steps[lane["cursor"]]
    if cur.get("head") and rewrites(lane["worktree"], cur.get("piece_head") or cur["head"], sha):
        last = cur
    else:
        last = bounced(lane, sha) or (steps[-1] if len(steps) - 1 > lane["cursor"] else None)
    new = last is None or last is not cur and last["state"] != "blocked" and bool(last.get("head")) and not rewrites(lane["worktree"], last.get("piece_head") or last["head"], sha)
    if new:
        last = queued(f"batch-{batch_n(steps)}", steps[-1]["brief"], [], now, "done")
        steps.append(last)
    n = tree_n(lane, last) if last.get("land_tree") else last["step"].removeprefix("batch-")
    path, why = land_tree(lane, sha, n)
    last.pop("waits_on", None)
    why = why or retake(last, path, sha, base)
    if why:
        if new:
            steps.remove(last)
        return why, None
    fresh_head(last)
    last.update(state="done", land_tree=path, why=f"DONE {sha} (external)" + ("" if last is cur else f", queued behind {cur['step']}"), entered_at=now,
                **({"rest": rest} if rest else {}))
    save()
    return "", last


def go_on(lane: dict, s: dict, q) -> dict:
    """The cursor's piece `s` bounced: under the queue lock (`q` the queue module), on the file's copy of the lane and only while its
    cursor piece is still `s` at the same head and bounced (a concurrent `builder done` re-takes or resets it, #8553 review), the first
    later queued piece that changes none of the files `s` (and each piece passed over) changes, and whose own commits rebase onto the
    base alone, goes to the cursor with its snapshot replanted there; each piece passed over says which piece it waits on (one
    `piece-waits` row). The tick's copy takes the file's steps. Returns the cursor's step."""
    with q.journal.Lock("queue"):
        lanes = q.load()
        fresh = next((x for x in lanes if x["id"] == lane["id"]), None)
        cur = fresh["steps"][fresh["cursor"]] if fresh and fresh["cursor"] < len(fresh["steps"]) else {}
        if not fresh or fresh["cursor"] != lane["cursor"] or (cur.get("step"), cur.get("head"), cur.get("state")) != (s["step"], s.get("head"), "blocked"):
            return s
        seen = " ".join([cur["head"], *(f"{p['step']}@{p.get('head', '')}" for p in fresh["steps"][fresh["cursor"] + 1:] if p["state"] == "done")])
        if cur.get("go_on_seen") == seen:  # #8553 review: the same pieces at the same heads were looked at: no git each tick (ponytail: the base tip is not in the key; add it if a piece that did not apply should retry as integration moves)
            return s
        moved = _go_on(fresh, cur, q.BASE_REF, q.journal.append)
        if moved is cur:
            cur["go_on_seen"] = seen
        q.save(lanes)
    lane["steps"] = fresh["steps"]
    q.snapshot(lane)
    return moved


def _go_on(lane: dict, s: dict, base: str, journal_row: Callable[..., None]) -> dict:
    steps, i, held, moved = lane["steps"], lane["cursor"], None, None
    for k, p in enumerate(steps[i + 1:], i + 1):
        if p["state"] != "done" or not p.get("land_tree") or not p.get("head"):
            continue
        tree, prev = p["land_tree"], steps[k - 1].get("piece_head") or steps[k - 1].get("head") or base
        if held is None:
            held = _files(tree, _git(tree, "merge-base", base, s.get("piece_head") or s["head"]).stdout.strip() or base, s.get("piece_head") or s["head"])
        own = _files(tree, prev, p.get("piece_head") or p["head"])
        why = f"touches {', '.join(sorted(own & held)[:5])}" if own & held else _replant(tree, base, prev, p)
        if not why:
            moved = p
            break
        held |= own
        if p.get("waits_on") != s["step"]:
            p.update(waits_on=s["step"], why=f"waits on {s['step']}: {why}")
            journal_row("queue", lane=lane["id"], step=p["step"], state="piece-waits", detail=p["why"][:300])
    if moved is None:
        return s
    steps.remove(moved)
    steps.insert(i, moved)
    moved.pop("waits_on", None)
    journal_row("queue", lane=lane["id"], step=moved["step"], state="piece-goes-on", detail=f"{s['step']} bounced; {moved['step']} goes on alone at {moved['head'][:9]}")
    return moved


def _replant(tree: str, base: str, prev: str, p: dict) -> str:
    """The piece's own commits (`prev`..its head) rebased onto `base` in its snapshot; its head becomes the replanted one. '' or why not."""
    own, name = p.get("piece_head") or p["head"], os.path.basename(tree)
    if _git(tree, "checkout", "-q", "-f", "-B", name, own).returncode or _git(tree, "rebase", "-q", "--onto", base, prev).returncode:
        _git(tree, "rebase", "--abort")
        _git(tree, "checkout", "-q", "-f", "-B", name, own)
        return "its own commits do not apply without it"
    p.update(piece_head=own, planted_on=prev, head=_git(tree, "rev-parse", "HEAD").stdout.strip())
    return ""


def _message(tree: str, sha: str) -> str:
    return _git(tree, "log", "-1", "--format=%B", sha).stdout


def is_test(tree: str, sha: str, test_file: Callable[[str], bool]) -> bool:
    """A test commit: its subject is a `test` one, or every file it changes is a test file (`test_file`, #6589)."""
    subject = _message(tree, sha).splitlines()[:1]
    if subject and re.match(r"test\b", subject[0], re.I):
        return True
    files = _git(tree, "diff-tree", "--no-commit-id", "--name-only", "-r", sha).stdout.split()
    return bool(files) and all(test_file(f) for f in files)


def pair(tree: str, a: str, b: str, test_file: Callable[[str], bool]) -> bool:
    """`a` is a test commit and `b` cites an issue `a` cites: the two are one piece, never split (#6589)."""
    issues = set(re.findall(r"#(\d+)", _message(tree, a))) & set(re.findall(r"#(\d+)", _message(tree, b)))
    return bool(issues) and is_test(tree, a, test_file)


def batch_n(steps: list) -> int:
    """The number of the next `batch-N` step of a lane."""
    return sum(1 for x in steps if x["step"].startswith("batch-")) + 1


def queued(step: str, brief: str, issues: list, now: float, state: str = "queued", waits: list | None = None) -> dict:
    """A lane step that has not run: the one shape every step-adding path builds."""
    return {"step": step, "brief": brief, "issues": issues, "waits": waits or [], "state": state, "head": "", "why": "", "rounds": 0, "restarts": 0, "entered_at": now, "queued_at": now}


def first_piece(tree: str, base: str, head: str, fits: Callable[[str, str], bool], test_file: Callable[[str], bool]) -> tuple[str, str]:
    """The first piece of the hand-in `base..head` (#6589): the longest prefix that fits the bound (`fits(prev, sha)`: the commits
    from prev to sha) and ends on a commit boundary, never between a test commit and the fix that cites its issue. (sha, '') or
    ('', why): refused when one commit alone is over the bound, or a test commit and its fix are over it together."""
    commits = _git(tree, "rev-list", "--reverse", f"{base}..{head}").stdout.split()
    if not commits:
        return "", f"nothing to hand in between {base} and {head[:9]}"
    last = None
    for k, sha in enumerate(commits):
        if not fits(base, sha):
            break
        if k == len(commits) - 1 or not pair(tree, sha, commits[k + 1], test_file):
            last = k
    if last is not None:
        return commits[last], ""
    if not fits(base, commits[0]):
        return "", f"commit {commits[0][:9]} alone is over the bound: split the commit, the reviewer must see all of it"
    return "", f"the test commit {commits[0][:9]} and its fix are over the bound together, and a test and its fix are never split"


def cut_to_piece(lane: dict | None, sha: str, base_ref: str, head_of: Callable[[str], str]) -> tuple[str, str, str]:
    """#6589: a hand-in over the diff bound is cut to its first piece (`first_piece`). Only an external, non-maintainer lane's readable
    head is cut (`head_of` reads the worktree's HEAD when `sha` is empty; the bound skips a maintainer batch). Measured from the newest
    lane head it descends from, so stacked heads are not counted twice. (piece, rest, why): rest is the original head when cut."""
    from fichero_builder import check_tool
    if lane is None or lane.get("kind") != "external" or lane.get("maintainer") or not os.path.isdir(lane["worktree"]):
        return sha, "", ""
    wt = lane["worktree"]
    sha = sha or head_of(wt)
    if not sha:
        return sha, "", ""
    cfg = check_tool.load(wt)

    def fits(prev: str, c: str) -> bool:
        return check_tool.diff_bound(wt, prev, c, cfg)["ok"]
    base = next((h for x in reversed(lane["steps"]) if (h := x.get("piece_head") or x.get("head")) and h != sha
                 and _git(wt, "merge-base", "--is-ancestor", h, sha).returncode == 0), base_ref)
    if _git(wt, "rev-parse", "--verify", "-q", base).returncode or fits(base, sha):  # no base to measure from: the ladder judges it
        return sha, "", ""
    piece, why = first_piece(wt, base, sha, fits, lambda f: check_tool.inert(f, cfg))
    return piece, "" if why else sha, why


def can_stack_next(lane: dict, i: int, s: dict, depth: int) -> bool:
    """#9181: step i, waiting for the train, may carry the next queued step of its lane: the stack under it is under `depth` steps deep."""
    n, u = 0, s
    while u.get("stacked_on") and (u := next((y for y in lane["steps"] if y["step"] == u["stacked_on"]), None)) is not None and u["state"] != "landed":
        n += 1
    nxt = lane["steps"][i + 1] if i + 1 < len(lane["steps"]) else None
    return bool(nxt and nxt["state"] == "queued" and s["state"] == "train" and s.get("head") and depth > n
                and not (s.get("part2") or s.get("left") or "train_back" in s or nxt.get("stack_held")))


def stack_next(lane: dict, i: int, s: dict, store, row) -> bool:
    """#9181: the lane's next step starts on step i's head (stacked), the cursor moves to it."""
    nxt = lane["steps"][i + 1]
    nxt["stacked_on"], nxt["stack_base"] = s["step"], s["head"]
    lane["cursor"] = i + 1
    store(lane)
    row(nxt, "stacked", f"on {s['step']} at {s['head'][:9]}, which waits for the train")
    return True


def stack_waits(lane: dict, j: int) -> bool:
    """#9181: step j and every step it is stacked on wait for the train (state `train`, not sent back); a landed one under them is past."""
    while True:
        s = lane["steps"][j]
        if s["state"] != "train" or "train_back" in s:
            return False
        if not (s.get("stacked_on") and j and lane["steps"][j - 1]["step"] == s["stacked_on"] and lane["steps"][j - 1]["state"] != "landed"):
            return True
        j -= 1
