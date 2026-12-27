"""#7761: the shared worker clone's health. Two users write one clone's .git, so it must be `core.sharedRepository=group`: without it the
objects one user adds lose group write and the other's rebase fails with `insufficient permission for adding an object`."""
from __future__ import annotations

import subprocess
from pathlib import Path

SHARED = ("group", "true", "1", "all", "world", "everybody", "2", "0660", "0664", "0666")


def problems(repo: str) -> list[str]:
    """What is wrong with the clone at `repo` ([check].engine_repo); empty = fine. A folder git cannot read as a repository is only
    said when it has no `.git` at all (a stub tree is not this check's business)."""
    if not (Path(repo) / ".git").exists():  # first real check 2026-11-01: a tree under ~ is unreadable to the jailed user
        return [f"[check].engine_repo {repo!r} is not a git repository (clone the owner's repo there, readable by the jailed user)"]
    r = subprocess.run(["git", "-C", repo, "config", "--get", "core.sharedRepository"], capture_output=True, text=True)
    if r.returncode == 1 or (r.returncode == 0 and r.stdout.strip().lower() not in SHARED):  # 1 = the key is unset; other codes: not a readable repository
        return [f"[check].engine_repo {repo!r} is not core.sharedRepository=group: the objects one user adds lose group write and the other's "
                f"rebase fails (run `git -C {repo} config core.sharedRepository group`)"]
    return []
