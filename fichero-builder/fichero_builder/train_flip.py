"""plan.land.flip-in-the-train (#8622): the train writes the flips. A step merged onto the candidate gets its `Behaviour:` bullets'
open tags turned [OK] inside that merge, in the train's throwaway worktree, so the merge a landing pushes lands code and tags at once.
The merge's message names the ids on `Behaviour:` lines, which `landed.untrailed_spec_flips` reads."""
from __future__ import annotations

import subprocess


def merge(git, repo, wt: str, head: str) -> subprocess.CompletedProcess:
    """`git merge --no-ff` of `head` in `wt` (as `train.git_merge` did), then its flips amended into the merge commit."""
    m = git(repo, "merge", "--no-ff", "--no-edit", "-m", f"train: merge {head[:9]}", head, cwd=wt)
    if m.returncode == 0:
        flip(git, repo, wt, head)
    return m


def flip(git, repo, wt: str, head: str) -> list[str]:
    """The ids the merge at `wt`'s HEAD now flips, from the commits it brings in (HEAD^1..head); none: the merge is left as it was."""
    from fichero_builder import landed
    changed = landed.mark_specs_ok(wt, landed.commits_of(wt, "HEAD^1", head), write=True)
    ids = sorted({c["id"] for c in changed})
    if ids:
        git(repo, "add", "--", *sorted({c["file"] for c in changed}), cwd=wt)
        msg = f"train: merge {head[:9]}\n\n" + "\n".join(f"Behaviour: {i}" for i in ids)
        git(repo, "commit", "-q", "--amend", "-m", msg, cwd=wt)
    return ids
