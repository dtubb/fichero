"""code-org.core.train-skips-hosted: the one rule that decides what a train over a Swift diff runs for the two packages.

A package-only diff lies wholly under a local Swift package, changes no `public` declaration and renames no file into a package's
`Sources/` from outside it: `swift test` on the candidate is its whole judgment (no app build, no build lock, no hosted run). A
public declaration change or a migration adds the app's compile-only build; a diff that mixes package and app files keeps the build
and the hosted run. A package-only train with no swift-core result is red, never skipped.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from fichero_builder import train_files

# a declaration keyword after `public` (its modifiers may come first); a line that only mentions `public` in a comment does not match
PUBLIC_DECL = re.compile(r"\s*(?:@\w+(?:\([^)]*\))?\s+)*(?:\w+(?:\(set\))?\s+)*(?:public|open)\s+(?:\w+(?:\(set\))?\s+)*"
                         r"(?:func|var|let|class|struct|enum|protocol|typealias|init|actor|extension|subscript|macro|operator)\b")


@dataclass(frozen=True)
class Route:
    kind: str       # "package-only" | "compile-only" | "mixed" | "app"
    build: bool     # the build slot runs (the app's compile-only build-for-testing); False only for package-only
    hosted: bool    # the hosted run stays on the train
    lock: bool      # the build lock is taken (only a build takes it)
    red: bool       # a package-only train with no swift-core result: red, never skipped
    why: str


def public_change(diff: str) -> bool:
    """True when an added or removed line of a unified diff declares a `public` symbol (a `+++`/`---` file header is not a line of code)."""
    for line in diff.splitlines():
        if line[:1] in ("+", "-") and not line.startswith(("+++", "---")) and PUBLIC_DECL.match(line[1:]):
            return True
    return False


def _under(path: str, pkg: str) -> bool:
    return path.startswith(pkg + "/")


def decide(files: list[str], core: tuple, *, diff: str = "", renames: tuple | list = (), core_result: dict | bool | None = None) -> Route:
    """The route of a train over `files` (paths, from base to the candidate). `core`: the local Swift package dirs; `diff`: the unified
    diff of the package files with zero context (for `public_change`); `renames`: (old, new) pairs of renamed files; `core_result`:
    the swift-core rung's result, None when it did not run."""
    in_core = [f for f in files if any(_under(f, p) for p in core)]
    if not in_core:
        return Route("app", build=True, hosted=True, lock=True, red=False, why="no Swift package file: the rules as before")
    if len(in_core) < len(files):
        return Route("mixed", build=True, hosted=True, lock=True, red=False, why="mixes package and app files: the app build and the hosted run stay")
    migration = any(any(_under(new, p) and "/Sources/" in new and not _under(old, p) for p in core) for old, new in renames)
    if public_change(diff) or migration:
        why = "changes a public declaration" if public_change(diff) else "a migration commit renames a file into a package's Sources/"
        return Route("compile-only", build=True, hosted=False, lock=True, red=False, why=f"{why}: the app's compile-only build-for-testing")
    return Route("package-only", build=False, hosted=False, lock=False, red=not core_result,
                 why="package-only: swift test on the candidate, no build, no lock, no hosted run")


def route_for(repo, base: str, heads, files: list[str], core: tuple, core_run: bool) -> Route:
    """The route of a train over `files` from `base` to `heads`. The diff is read only when a file lies under a package; `core_run`
    (the swift-core rung is named) stands for its result: without it a package-only route is red and keeps the build."""
    if not any(_under(f, p) for f in files for p in core):
        return decide(files, core)
    try:
        diff, renames = diff_facts(repo, base, heads, core)
    except RuntimeError as e:  # the diff cannot be read: the conservative route, the app's compile-only build
        return Route("compile-only", build=True, hosted=False, lock=True, red=False, why=str(e))
    return decide(files, core, diff=diff, renames=renames, core_result=core_run)


def diff_facts(repo, base: str, heads, core: tuple) -> tuple[str, list[tuple[str, str]]]:
    """The zero-context diff of the package files and the (old, new) renames of each head merged onto `base`
    (local.train.files-are-the-candidates-diff, as `train_files.files_changed`); a head that does not merge cleanly keeps the three-dot
    diff. A failed `git diff` raises: an empty answer would read as no public change."""
    diff, renames = [], []
    for h in heads:
        tree = train_files._merged_tree(repo, base, h)
        rng = (base, tree) if tree else (f"{base}...{h}",)
        d = train_files._diff(repo, "-U0", "--no-color", *rng, "--", *core)
        n = train_files._diff(repo, "--name-status", "-M", *rng)
        if d.returncode or n.returncode:
            raise RuntimeError(f"git diff {' '.join(rng)} failed: {(d.stderr or n.stderr).strip()}")
        diff.append(d.stdout)
        for line in n.stdout.splitlines():
            parts = line.split("\t")
            if parts and parts[0].startswith("R") and len(parts) == 3:
                renames.append((parts[1], parts[2]))
    return "\n".join(diff), renames
