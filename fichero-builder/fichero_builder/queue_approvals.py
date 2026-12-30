"""Approvals that carry across heads: the same-diff carry, guard-data blobs and test-file fingerprints (moved out of queue.py, #9194; queue re-exports every name)."""
from __future__ import annotations

import subprocess

from fichero_builder import journal


CARRYABLE = {"approve_red", "approve_weakened", "approve_guard_data"}  # approvals bound to the files they named; never maintainer or pinned-new


def carry_approvals(step: dict, repo: str, base_ref: str, auto) -> bool:
    """`approval-carry-same-file-diffs`: the step's approve, given on an older head, holds at its new head when each file the approve
    named has the same diff from its base at both heads (one patch-id): commits only added elsewhere, or a rebase whose range-diff of
    those files is empty. A named file whose diff changed, an approval kind not bound to files, or no named file: no carry.
    True when it carried (one `auto` row; the step's approved_head moves)."""
    old, new, named = step.get("approved_head", ""), step.get("head", ""), list(step.get("approved_tests") or [])
    if not old:  # approved while a worker lane's step had no head (#6589 2026-11-21): the head its alert judged stands in for it
        old = next((h for j in (step.get("approved_for") or {}) if (h := subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "rev-parse", "--verify", "-q", f"{j}^{{commit}}"],
                                                                                   capture_output=True, text=True).stdout.strip())), "")
    flags = {k for k in (*CARRYABLE, "approve_pinned_new", "maintainer") if step.get(k)}
    if not old or not new or old == new or not flags:
        return False  # nothing to carry

    def declined(why: str) -> bool:  # an older approve that does not carry says why (2026-11-04: a miss left no trace)
        journal.append("carry-declined", step=step.get("step", ""), head=new, approved_head=old, detail=why)
        return False
    if "approval-carry-same-file-diffs" not in auto:
        return declined("the rule is not in [check].auto")
    if not named:
        return declined("the approve named no file")
    if flags - CARRYABLE:
        return declined(f"an approval kind that never carries: {sorted(flags - CARRYABLE)}")

    def pid(head: str, f: str) -> str | None:
        g = ["git", "-c", "safe.directory=*", "-C", repo]
        base = subprocess.run(g + ["merge-base", base_ref, head], capture_output=True, text=True).stdout.strip()
        if not base:
            return None
        d = subprocess.run(g + ["diff", "--no-ext-diff", base, head, "--", f], capture_output=True)
        if d.returncode:
            return None
        if not d.stdout:
            return ""
        return subprocess.run(["git", "patch-id", "--stable"], input=d.stdout, capture_output=True).stdout.decode().split(" ")[0]
    for f in named:
        a, b = pid(old, f), pid(new, f)
        if a is None or a != b:
            return declined(f"{f}: " + ("its diff could not be read at one head" if a is None or b is None else "its diff changed"))
    step["approved_head"] = new
    journal.append("auto", rule="approval-carry-same-file-diffs", head=new, file=", ".join(named), detail=f"the approve given at {old[:9]} holds: the same diff of each named file")
    return True


def carry_in_lane(step: dict, lane: dict, branch: str, auto) -> bool:
    """The chain's carry, in the lane's own repo (its land tree, else its worktree) against its origin/<branch>: that repo holds both
    heads; the engine repo gets the new head only when the chain fetches it, after the carry (2026-11-04: carry-declined 'its diff could
    not be read at one head', twice)."""
    return carry_approvals(step, step.get("land_tree") or lane["worktree"], f"origin/{branch}", auto)


def blob_at(repo: str, head: str, path: str) -> str:
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "rev-parse", "--verify", "-q", f"{head}:{path}"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""


def guard_data_for(step: dict | None, repo: str) -> tuple:
    """The guard DATA files (.json under a check path) whose HEAD copy the pinned guards judge against: the approve's files at the head it
    was given on, or (2026-11-11, alert 541) at any later head where each file's blob is the one approved (`approved_guard_blobs`): one
    `auto` row. A file whose content changed: nothing, the manager's call again."""
    if not step:
        return ()
    if _approved(step, "approve_guard_data"):
        return tuple(f for f in step.get("approved_tests", ()) if f.endswith(".json"))
    blobs, head = step.get("approved_guard_blobs") or {}, step.get("head", "")
    if blobs and head and all(blob_at(repo, head, f) == b for f, b in blobs.items()):
        journal.append("auto", rule="guard-data-same-content", head=head, file=", ".join(sorted(blobs)),
                       detail=f"the guard data approved at {step.get('approved_head', '')[:9]} is unchanged at this head: HEAD's copies under the pinned guards")
        return tuple(sorted(blobs))
    return ()


BASE_REF = "origin/integration"  # ponytail: the land branch the presubmit diffs against too; a project with another branch passes its own


def test_fingerprint(repo: str, head: str, f: str, base_ref: str = BASE_REF) -> dict:
    # the chain passes the ladder's own base COMMIT (the engine repo's land branch tip), never the lane repo's possibly stale origin
    # ref; a commit the lane repo lacks gives {} (no match: the manager is asked again)
    """{base, head}: the file's blob at the merge base of `head` with `base_ref` and at `head` ('' = absent there); {} when git cannot say.
    Both, so a base that changed the file (new tests added upstream, the lane's copy kept) never matches an approve given before it."""
    r = subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "merge-base", base_ref, head], capture_output=True, text=True)
    base = r.stdout.strip()
    return {"base": blob_at(repo, base, f), "head": blob_at(repo, head, f)} if r.returncode == 0 and base else {}


def content_approvals(step: dict | None, repo: str, base_ref: str = BASE_REF) -> dict:
    """The red-on-base and weakened-tests approvals the ladder runs with (ladder.approve-is-fingerprinted): the approve given at this head,
    or, per file and per kind, at any later head where a test file the approve named has the same blob at its base and at head as when it
    was approved (`approved_test_blobs`; one `auto` row `approve-same-test-content`). A file not named, or changed on either side: the
    manager's call again, and its stale binding is dropped. {approve_red: False | True | (files), approve_weakened: likewise}; a tuple
    excuses only refusals naming those files."""
    out: dict = {"approve_red": False, "approve_weakened": False}
    if not step:
        return out
    if _approved(step, "approve_red"):
        out["approve_red"] = tuple(f for f in step.get("approved_tests") or () if f.endswith(".py")) or True
    if _approved(step, "approve_weakened"):
        out["approve_weakened"] = True
    bound = step.get("approved_test_blobs") or {}
    # a worker lane's step has no head until a chain is green (2026-11-25: app-bugs nightly-green-1 was approved at f8dd07262 and asked
    # again at the SAME head, the binding never read): the tree's HEAD is the head the ladder will judge
    head = step.get("head", "") or (subprocess.run(["git", "-c", "safe.directory=*", "-C", repo, "rev-parse", "HEAD"],
                                                   capture_output=True, text=True).stdout.strip() if bound else "")
    if not bound or not head:
        return out
    held: dict = {}
    for f, fp in list(bound.items()):
        if not isinstance(fp, dict):  # an older plain-blob entry: never matches, never raises
            continue
        now = test_fingerprint(repo, head, f, base_ref)
        if now and now == {"base": fp.get("base"), "head": fp.get("head")}:
            held.setdefault(fp.get("kind", "approve_red"), []).append(f)
        elif now:
            del bound[f]  # changed on the lane's side or the base's: never again by itself
    for k, files in held.items():
        if out.get(k) is not True:
            out[k] = tuple(sorted({*(out[k] or ()), *files}))
            journal.append("auto", rule="approve-same-test-content", head=head, file=", ".join(sorted(files)),
                           detail=f"{k}: each named test file has the blob at its base and at head that it had when approved")
    return out


def _approved(step: dict | None, key: str) -> bool:
    """An approve counts only for the head it was given on (defect 2026-11-02: alert -36's approve_red excused a later head)."""
    # a worker lane's step has no head until a chain is green: its approve is recorded with head "" and holds while it still has none
    return bool(step and step.get(key) and step.get("approved_head") == step.get("head", ""))
