"""local.pin.hourly-prune (manager 2026-12-18): the loop's `pinned-<sha7>` copies under [land].pinned_dir were never pruned once
landings stopped going through `builder landed` (169 copies at ~146 MB, ~24 GB; the disk hit its 12 GB floor on 12-18). At most once
an hour the loop keeps the newest KEEP copies and every copy something may still read, and removes the rest, with one `pin-prune` row.

Kept: the newest KEEP by commit date, and the copies in use NOW (12-18 16:23: "every name in any state json of the last 24 h"
kept 338 names and 112 copies, the disk hit its floor): a name in a running process's command line; a running train's record
(run-train-*.json); a check's ladder json written in the last ACTIVE_H hours; the current step's `pinned` and the `session_pin` of a
lane with a step not yet landed (its writer session may be attached and run from it, #8591). Anything else is made again when it is next needed
(work.ensure_pinned, landed.pin)."""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import time
import tomllib
from pathlib import Path

from fichero_builder import journal

KEEP, EVERY_S, ACTIVE_H = 30, 3600.0, 2.0
NAME = re.compile(r"pinned-[0-9a-f]{7}\b")


def _names(text: str) -> set[str]:
    return set(NAME.findall(text))


def referenced(now: float | None = None, ps: str | None = None) -> set[str]:
    """Every pin name in use now (the docstring's list but the newest KEEP)."""
    from fichero_builder import queue
    now, out = now or time.time(), set()
    for lane in queue.load():
        steps, cur = lane.get("steps", []), lane.get("cursor", 0)
        if cur < len(steps):
            if steps[cur].get("pinned"):
                out.add(Path(steps[cur]["pinned"]).name)
        # #8591: a lane with a step not landed may still have its writer session attached, running from its session_pin, whatever
        # its cursor says; a lane whose steps have all landed holds nothing.
        if lane.get("session_pin") and any(s.get("state") != "landed" for s in steps):
            out.add(Path(lane["session_pin"]).name)
    if ps is None:
        ps = subprocess.run(["ps", "-axww", "-o", "command="], capture_output=True, text=True).stdout
    out |= _names(ps)
    for f in [*journal.STATE.glob("run-train-*.json"), *journal.STATE.glob("ladder-*.json*")]:
        try:
            if f.name.startswith("run-train-") or now - f.stat().st_mtime < ACTIVE_H * 3600:
                out |= _names(f.read_text(errors="replace"))
        except OSError:
            continue
    return out


def prune(repo: str, pinned_dir: Path, keep: set[str], newest: int | None = None, as_jail=None, stuck: list | None = None) -> tuple[list[str], int]:
    """Remove every pinned-* copy (worktree, branch, bare dir) under `pinned_dir` not in `keep` and not among the `newest`; (names, bytes).
    A worker running pinned code wrote `__pycache__/*.pyc` the loop's user cannot delete (12-18: 5 pins, "Permission denied"): those
    go first as the jail user (`as_jail(script)`); a copy still on disk after that is named in `stuck`, never counted as removed."""
    from fichero_builder import landed
    git = lambda *a: subprocess.run(["git", "-C", repo, *a], capture_output=True, text=True)  # noqa: E731
    refs = git("for-each-ref", "--sort=-committerdate", "--format=%(refname:short)", "refs/heads/pinned-*").stdout.split()
    held = set(keep) | set(refs[:KEEP if newest is None else newest])
    trees = landed.pinned_worktrees(repo)
    dirs = {p.name: p for p in pinned_dir.glob("pinned-*") if p.is_dir()}
    gone, freed = [], 0
    with journal.Lock("pin", what="the hourly pin prune"):  # never beside a copy being made
        for name in sorted((set(dirs) | set(refs)) - held):
            path = Path(trees.get(name) or dirs.get(name) or "")
            size = _size(path) if path.name and path.is_dir() else 0
            if as_jail is not None and path.name and path.is_dir():
                as_jail(f"find {shlex.quote(str(path))} -name __pycache__ -type d -user \"$(id -un)\" -prune -exec rm -rf {{}} +")
            if name in trees:
                git("worktree", "remove", "--force", trees[name])
            if path.name and path.is_dir() and path.parent == pinned_dir and path.name.startswith("pinned-"):
                shutil.rmtree(path, ignore_errors=True)
            if path.name and path.exists():  # something in it the loop's user cannot delete: kept, named, the branch with it
                (stuck if stuck is not None else []).append(name)
                continue
            if name in refs:
                git("branch", "-D", name)
            gone.append(name)
            freed += size
        git("worktree", "prune")
    return gone, freed


def _size(p: Path) -> int:
    total = 0
    for d, _sub, fs in os.walk(p):
        for f in fs:
            try:
                total += os.lstat(os.path.join(d, f)).st_size
            except OSError:
                pass
    return total


def when_due(root, now: float | None = None) -> str:
    """The loop's hook: one prune an hour (a mark file), one `pin-prune` row. '' when not due."""
    now, mark = now or time.time(), journal.STATE / "pin-prune.last"
    if mark.is_file() and now - mark.stat().st_mtime < EVERY_S:
        return ""
    try:
        rules = tomllib.loads((Path(root) / "harness.toml").read_text())
        repo, pinned_dir = rules["check"]["engine_repo"], Path(rules["land"]["pinned_dir"])
    except (OSError, ValueError, KeyError):
        return ""  # no rules here (a test's state dir, a person's checkout): nothing of ours to prune
    if not pinned_dir.is_absolute() or not pinned_dir.is_dir():
        return ""
    mark.parent.mkdir(parents=True, exist_ok=True)
    mark.write_text(time.strftime("%Y-%m-%dT%H:%M:%S"))
    keep = referenced(now)
    from fichero_builder import jail, landed
    j, stuck = jail.load(root), []
    as_jail = (lambda script: landed.as_worker(j, script)) if j is not None and j.enabled and j.workroot else None
    gone, freed = prune(repo, pinned_dir, keep, as_jail=as_jail, stuck=stuck)
    left = sum(1 for p in pinned_dir.glob("pinned-*") if p.is_dir())
    journal.append("pin-prune", removed=len(gone), freed_mb=round(freed / 1e6), left=left, kept_referenced=len(keep), names=gone[:20], stuck=stuck[:20],
                   detail=f"{len(gone)} pinned copies removed ({freed / 1e9:.1f} GB), {left} left: the newest {KEEP} and every one in use"
                   + (f"; {len(stuck)} could not be removed (files of another user): {', '.join(stuck[:5])}" if stuck else ""))
    return f"{len(gone)} removed"
