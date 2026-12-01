#!/usr/bin/env python3
"""The GitHub milestones agree with the plan: every milestone in build-order.md's "In order" list is in the cached GitHub export
with the description line `Tier N · step M` that roadmap.yaml and the order give it (local.github-sync.milestones-follow-plan).

Offline on purpose: it reads `docs/contributor_manual/roadmap/milestones-export.json`, which `builder github-sync --apply` writes,
and never calls gh. With no export file there is nothing to compare and it passes, saying so (ponytail: a first run of
github-sync --apply creates the file; from then on a plan change without a sync fails here).

Run: python scripts/check_milestones_match_plan.py [ROOT]
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "fichero-builder"))
from fichero_builder import github_sync, roadmap  # noqa: E402


def main(root: pathlib.Path) -> int:
    try:
        lines = github_sync.plan_lines(root)
    except (roadmap.Missing, ValueError) as e:
        print(f"FAIL: the plan cannot be read: {e}")
        return 1
    export = root / github_sync.EXPORT
    if not export.is_file():
        print(f"ok: no cached GitHub export at {github_sync.EXPORT}; nothing to compare ({len(lines)} milestones in the plan)")
        return 0
    bad = github_sync.check_export(lines, json.loads(export.read_text()))
    for b in bad:
        print(f"FAIL: {b}")
    if bad:
        print("fix: run `builder github-sync --apply`, then commit the refreshed export")
        return 1
    print(f"ok: {len(lines)} milestones match the plan")
    return 0


if __name__ == "__main__":
    sys.exit(main(pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()))
