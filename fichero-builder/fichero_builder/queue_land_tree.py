"""The land tree `done` makes for an external lane, and the write-access check before a rebase in it (#8496).

The land tree and its admin dir are made by the builder's user inside a repo other users also write, so the tree is
group-writable and checked before any rebase; `queue.done` takes `land_tree` from here.
"""
from __future__ import annotations

import os
import pwd
import stat
import subprocess
from pathlib import Path


NOT_WRITABLE = "is not writable by this user"  # queue.done tells this refusal from the others by it


def _writable_by_us(p: Path) -> str:
    """'' when this process may write `p` (the owner, or a group-writable path), else why, naming the path and its owner (#8496:
    a land tree made by one user inside a repo another user writes refused every rebase with a bare Permission denied)."""
    st = p.stat()
    if os.access(p, os.W_OK) and (st.st_uid == os.getuid() or st.st_mode & stat.S_IWGRP):
        return ""
    try:
        owner = pwd.getpwuid(st.st_uid).pw_name
    except KeyError:
        owner = str(st.st_uid)
    return f"{p} {NOT_WRITABLE} (owner {owner}, mode {stat.filemode(st.st_mode)}): the land tree's git state must be group-writable; fix its mode and run builder done again"


def _land_access(path: str) -> str:
    """'' when the land tree's admin dir, the common refs and its FETCH_HEAD are writable here, else the first why (#8496). Checked
    before a rebase, so an unwritable land tree is one alert and not a `could not detach HEAD` in the chain."""
    g = ["git", "-c", "safe.directory=*", "-C", path]
    admin = Path(path, subprocess.run(g + ["rev-parse", "--git-dir"], capture_output=True, text=True).stdout.strip()).resolve()
    common = Path(path, subprocess.run(g + ["rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip()).resolve()
    for p in (admin, common / "refs" / "heads", admin / "FETCH_HEAD"):
        if p.exists() and (why := _writable_by_us(p)):
            return why
    return ""


def land_tree(lane: dict, sha: str, n: str = "") -> tuple[str, str]:
    """(path, '') of `land-<lane>` (a queued piece's: `land-<lane>-<n>`, #8553) beside the lane's worktree, made or reset at `sha` as the owner; the lane's own tree and
    branch are never touched (its agent works there). ('', why) when git refuses or this user cannot write the tree's git state.
    A new tree is made group-writable (umask 002, core.sharedRepository=group, its admin dir g+rwX; #8496)."""
    path = str(Path(lane["worktree"]).resolve().parent / (name := f"land-{lane['id']}" + (f"-{n}" if n else "")))
    g = ["git", "-c", "safe.directory=*"]
    if Path(path).is_dir():
        if why := _land_access(path):
            return "", why
        r = subprocess.run(g + ["-C", path, "checkout", "-q", "-f", "-B", name, sha], capture_output=True, text=True)
    else:
        old = os.umask(0o002)
        try:
            subprocess.run(g + ["-C", lane["worktree"], "config", "core.sharedRepository", "group"], capture_output=True, text=True)
            r = subprocess.run(g + ["-C", lane["worktree"], "worktree", "add", "-q", "-f", "-B", name, path, sha], capture_output=True, text=True)
        finally:
            os.umask(old)
        if r.returncode == 0:
            admin = subprocess.run(g + ["-C", path, "rev-parse", "--git-dir"], capture_output=True, text=True).stdout.strip()
            subprocess.run(["chmod", "-R", "g+rwX", str(Path(path, admin).resolve())], capture_output=True)
    if r.returncode != 0:
        return "", (r.stderr or r.stdout).strip()[-300:]
    if why := _land_access(path):
        return "", why
    return path, ""
