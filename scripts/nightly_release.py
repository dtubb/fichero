#!/usr/bin/env python3
"""The tested rules of scripts/nightly-release.sh (spec: release.nightly.* in
docs/contributor_manual/specs/harness/release-and-versioning.md). The shell script orders the stages and calls
these; nothing here talks to Apple, GitHub or Messages.

    state-init SHA VERSION      freeze: write the candidate to the run's state file
    next-stage                  the first stage not done (what a re-run resumes at)
    done STAGE                  mark a stage done
    lanes-to-pause              lanes with unfinished work that are not paused already (read from the builder's queue.json)
    disk-plan                   what is on the free-list and how big each is
    disk-free NEED_GB           free from the list, in order, until NEED_GB are free; log each with its size
    version-guard VERSION       refuse a tag on another commit, or a version not newer than the live appcast's newest
    build-args                  the extra release-all.sh flags for a (re)run: --skip-app-build once the app is staged
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import release_guard as rg  # noqa: E402  (the feed, the free-space reading and the thin command live there)

STAGES = ("freeze", "pause", "disk", "version", "verify", "build", "merge", "restore", "testflight")
NEED_GB = 10.0  # the measured peak need of a dev release
FORBIDDEN = re.compile(r"(^|/)(venv-[^/]*|\.venv|DerivedData)(/|$)")  # never freed, even if a list entry resolves under one


# ── the run's state file: the frozen candidate and the stages done ──────────
def load(path: Path) -> dict:
    return json.loads(path.read_text())


def save(path: Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=1) + "\n")


def freeze(path: Path, sha: str, version: str) -> dict:
    state = {"candidate": sha, "version": version, "done": ["freeze"], "paused": []}
    save(path, state)
    return state


def next_stage(state: dict) -> str | None:
    """Resume point: the first stage not done. A stage that failed is not marked done, so a re-run starts there, not at the top."""
    return next((s for s in STAGES if s not in state["done"]), None)


def mark_done(state: dict, stage: str) -> dict:
    if stage not in STAGES:
        raise ValueError(f"unknown stage {stage!r}")
    if stage not in state["done"]:
        state["done"].append(stage)
    return state


def build_args(app_staged: bool) -> list[str]:
    """release-all.sh flags for the build stage: the same ones every time, plus --skip-app-build once the app is built and staged."""
    return ["--dev", "--github", "--public", "--skip-testflight", *(["--skip-app-build"] if app_staged else [])]


# ── lanes ───────────────────────────────────────────────────────────────────
def lanes_to_pause(lanes: list[dict]) -> list[str]:
    """Lanes with a step not yet landed or parked, that are not paused already (those stay paused when the run ends)."""
    open_states = ("queued", "sent", "done", "blocked", "checking", "reviewing")
    return [x["id"] for x in lanes if not x.get("paused") and any(s["state"] in open_states for s in x["steps"])]


# ── disk: only a fixed list of regenerable things ───────────────────────────
@dataclass(frozen=True)
class Item:
    name: str
    path: Path | None  # None = Time Machine local snapshots (a command, not a path)


def free_list(*, api_client_roots: list[Path], jcm_indexes: Path | None, live_trees: set[str], pip_cache: Path,
              sparkle: Path | None, release_tree: Path | None, app_staged: bool) -> list[Item]:
    """The only things the run may free, in the order it frees them. venv-*, what integration/.venv points at, owner app data and
    the DerivedData of the owner's own checkout are not here, and `free` refuses them anyway."""
    items = [Item("Time Machine local snapshots", None)]
    items += [Item(f"SwiftPM cache {r.parent.parent.name}", r) for r in api_client_roots]
    if jcm_indexes and jcm_indexes.is_dir():
        items += [Item(f"jcodemunch index {d.name}", d) for d in sorted(jcm_indexes.iterdir()) if d.is_dir() and d.name not in live_trees]
    items.append(Item("worker pip cache", pip_cache))
    if sparkle:
        items.append(Item("Sparkle downloaded installers", sparkle))
    if release_tree and app_staged:  # only once the app is staged: the DMG stage no longer needs its intermediates
        items.append(Item("release tree Xcode Intermediates", release_tree / "fichero" / "build" / "xcode" / "Build" / "Intermediates.noindex"))
    return items


def size_gb(path: Path) -> float:
    out = subprocess.run(["du", "-sk", str(path)], capture_output=True, text=True, check=False).stdout.split()
    return int(out[0]) / 1e6 if out else 0.0


def _rm(path: Path) -> None:
    shutil.rmtree(path)


def free(items: list[Item], need_gb: float, *, free_gb: Callable[[], float] = rg.free_gb, size: Callable[[Path], float] = size_gb,
         remove: Callable[[Path], None] = _rm, thin: Callable[[], None] | None = None, log: Callable[[str], None] = print,
         allowed: list[Item] | None = None) -> tuple[bool, float]:
    """Free items in order until `need_gb` are free. Each one is logged with its size. A path that is not in `allowed` (default: `items`)
    or that sits under a forbidden name raises before anything is removed. Returns (enough, free GB at the end)."""
    on_list = {i.path for i in (items if allowed is None else allowed)}
    for it in items:
        if it.path is not None and (it.path not in on_list or FORBIDDEN.search(str(it.path))):
            raise ValueError(f"refusing to free {it.path}: not on the free-list")
    for it in items:
        have = free_gb()
        if have >= need_gb:
            return True, have
        if it.path is None:
            log(f"  disk: {have:.1f} GB free; thinning Time Machine local snapshots")
            (thin or (lambda: subprocess.run(rg.THIN_CMD, check=False, capture_output=True, timeout=600)))()
        elif it.path.exists():
            log(f"  disk: {have:.1f} GB free; freeing {it.name} ({size(it.path):.1f} GB) at {it.path}")
            remove(it.path)
    have = free_gb()
    return have >= need_gb, have


def disk_message(ok: bool, have: float, need: float) -> str:
    return (f"  disk OK: {have:.1f} GB free" if ok else
            f"error: {have:.1f} GB free after freeing everything on the list; the release needs {need:g} GB, {need - have:.1f} GB are missing")


# ── publish guards ──────────────────────────────────────────────────────────
def version_key(v: str) -> tuple:
    """YYYY.MM.DD[.N][-beta] ordered by date, then sub-number (a bare date is .1)."""
    m = re.fullmatch(r"(\d{4})\.(\d{2})\.(\d{2})(?:\.(\d+))?(-beta)?", v)
    if not m:
        raise ValueError(f"not a release version: {v!r}")
    y, mo, d, n, _ = m.groups()
    return int(y), int(mo), int(d), int(n or 1)


def appcast_versions(xml: str) -> list[str]:
    return re.findall(r"<sparkle:shortVersionString>\s*([^<\s]+)\s*</sparkle:shortVersionString>", xml)


def newer_problem(version: str, live: list[str]) -> str | None:
    """None when VERSION is above every version in the live appcast; refuses an empty feed (blind is not green)."""
    if not live:
        return "error: the live appcast lists no version; cannot tell whether this one is newer"
    top = max(live, key=version_key)
    if version_key(version) <= version_key(top):
        return f"error: version {version} is not newer than the live appcast's newest, {top}"
    return None


def tag_problem(version: str, tag_commit: str | None, candidate: str) -> str | None:
    """None when v<VERSION> does not exist yet or already points at the candidate; refuses a tag on another commit."""
    if tag_commit and tag_commit != candidate:
        return f"error: tag v{version} exists on {tag_commit[:9]}, not on the candidate {candidate[:9]}"
    return None


def version_problem(version: str, candidate: str, live: list[str], tag_commit: str | None) -> str | None:
    return tag_problem(version, tag_commit, candidate) or newer_problem(version, live)


def tag_commit(version: str, root: Path = rg.ROOT) -> str | None:
    subprocess.run(["git", "-C", str(root), "fetch", "-q", "--tags", "origin"], check=False, capture_output=True, timeout=60)
    out = subprocess.run(["git", "-C", str(root), "rev-parse", "-q", "--verify", f"refs/tags/v{version}^{{commit}}"],
                         capture_output=True, text=True, check=False).stdout.strip()
    return out or None


# ── the free-list of this machine, from the environment ─────────────────────
def machine_list(app_staged: bool) -> list[Item]:
    env = os.environ
    p = lambda k: Path(env[k]) if env.get(k) else None  # noqa: E731
    workers = Path(env.get("FICHERO_NIGHTLY_WORKERS", "/Users/Shared/fichero-worker"))
    roots = sorted(workers.glob("*/fichero-api-client/.build")) + sorted(workers.glob("*/*/fichero-api-client/.build"))
    live = {d.name for d in workers.glob("wt-*") if d.is_dir()}
    return free_list(api_client_roots=roots, jcm_indexes=p("FICHERO_NIGHTLY_JCM_INDEXES"), live_trees=live,
                     pip_cache=Path(env.get("FICHERO_NIGHTLY_PIP_CACHE", str(workers / ".cache" / "pip"))),
                     sparkle=p("FICHERO_NIGHTLY_SPARKLE_CACHE"), release_tree=p("FICHERO_NIGHTLY_RELEASE_TREE"),
                     app_staged=app_staged)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state-file", type=Path, default=Path(os.environ.get("FICHERO_NIGHTLY_STATE", rg.ROOT / "build" / "nightly" / "state.json")))
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("state-init")
    i.add_argument("sha")
    i.add_argument("version")
    sub.add_parser("next-stage")
    sub.add_parser("done").add_argument("stage")
    lp = sub.add_parser("lanes-to-pause")
    lp.add_argument("queue_json", type=Path)
    for name in ("disk-plan", "disk-free"):
        d = sub.add_parser(name)
        d.add_argument("--app-staged", action="store_true")
        if name == "disk-free":
            d.add_argument("need_gb", type=float, nargs="?", default=NEED_GB)
    sub.add_parser("version-guard").add_argument("version")
    ba = sub.add_parser("build-args")
    ba.add_argument("--app-staged", action="store_true")
    a = ap.parse_args(argv)

    if a.cmd == "state-init":
        freeze(a.state_file, a.sha, a.version)
    elif a.cmd == "next-stage":
        print(next_stage(load(a.state_file)) or "")
    elif a.cmd == "done":
        st = load(a.state_file)
        save(a.state_file, mark_done(st, a.stage))
    elif a.cmd == "lanes-to-pause":
        print("\n".join(lanes_to_pause(json.loads(a.queue_json.read_text())["lanes"])))
    elif a.cmd == "disk-plan":
        for it in machine_list(a.app_staged):
            print(f"{it.name}\t{it.path or '-'}\t{size_gb(it.path) if it.path and it.path.exists() else 0:.1f} GB")
    elif a.cmd == "disk-free":
        items = machine_list(a.app_staged)
        ok, have = free(items, a.need_gb, thin=lambda: subprocess.run(rg.THIN_CMD, check=False, capture_output=True, timeout=600))
        print(disk_message(ok, have, a.need_gb), file=sys.stdout if ok else sys.stderr)
        return 0 if ok else 1
    elif a.cmd == "version-guard":
        st = load(a.state_file)
        try:
            live = appcast_versions(rg.fetch_feed())
        except OSError as exc:
            print(f"error: the live appcast cannot be read: {exc}", file=sys.stderr)
            return 1
        problem = version_problem(a.version, st["candidate"], live, tag_commit(a.version))
        print(problem or f"  version OK: {a.version} is new and its tag is free", file=sys.stderr if problem else sys.stdout)
        return 1 if problem else 0
    elif a.cmd == "build-args":
        print(" ".join(build_args(a.app_staged)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
