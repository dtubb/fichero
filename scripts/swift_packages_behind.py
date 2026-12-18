#!/usr/bin/env python3
"""The Xcode app's Swift packages that have a newer release than the project's resolved pin, as a markdown table.

Spec: docs/contributor_manual/specs/harness/github-ci.md (ci.swift-packages-behind). Reads the app's Package.resolved (what
the workflow's package resolution leaves) and each package's git tags (`git ls-remote --tags`); edits nothing.
A package's "allowed" version is the newest tag in the pin's own major (SwiftPM's default up-to-next-major rule); "latest"
is the newest tag overall, so a newer major shows as "latest" with "none" allowed.
Usage: swift_packages_behind.py <Package.resolved> > table.md   (the output is empty when nothing is behind)
"""
import json
import re
import subprocess
import sys

_SEMVER = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)$")  # stable tags only: a prerelease tag never matches


def read_pins(resolved_text):
    """[(identity, location, version)] for every pin that has a version (a branch or revision pin has none)."""
    pins = json.loads(resolved_text)["pins"]
    return [(p["identity"], p["location"], p["state"]["version"]) for p in pins if p["state"].get("version")]


def stable_versions(ls_remote_text):
    """The sorted (major, minor, patch) of every stable tag in `git ls-remote --tags` output."""
    found = set()
    for line in ls_remote_text.splitlines():
        m = _SEMVER.match(line.rsplit("refs/tags/", 1)[-1].removesuffix("^{}"))
        if m:
            found.add(tuple(int(g) for g in m.groups()))
    return sorted(found)


def _fmt(v):
    return ".".join(map(str, v))


def behind_rows(pins, tags_of):
    """Rows (identity, pinned, allowed, latest) for each pin below its newest tag; `tags_of(location)` returns stable_versions()."""
    rows = []
    for identity, location, version in pins:
        pinned = tuple(int(x) for x in version.split("."))
        tags = tags_of(location)
        latest = tags[-1] if tags else pinned
        allowed = max((t for t in tags if t[0] == pinned[0]), default=pinned)
        if latest > pinned:
            rows.append((identity, _fmt(pinned), _fmt(allowed) if allowed > pinned else "", _fmt(latest)))
    return sorted(rows)


def table(rows):
    if not rows:
        return ""
    out = ["| Package | Pinned | Newest allowed (same major) | Latest |", "|---|---|---|---|"]
    out += [f"| {a} | {b} | {c or 'none'} | {d} |" for a, b, c, d in rows]
    return "\n".join(out) + "\n"


def _ls_remote(location):
    # a failing remote raises: a package that could not be read is never reported as current
    return stable_versions(subprocess.run(["git", "ls-remote", "--tags", location], check=True, capture_output=True, text=True).stdout)


def main(argv):
    pins = read_pins(open(argv[1]).read())
    sys.stdout.write(table(behind_rows(pins, _ls_remote)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
