#!/usr/bin/env python3
"""Choose the next manager delegation batch from the one plan: the milestones in build order and their issues.

The plan is the public GitHub Project "Fichero 1.0" (owner 2026-12-23, #8513/#8514): one milestone per spec, the
milestones' order is docs/contributor_manual/specs/milestones.txt (read only through fichero_builder.target_milestones),
and the order of work inside a milestone is the issue order in the Project. The selector is deterministic: it walks the
milestones in that order, skips claimed/in-progress work, and returns either one large issue or a 3-10 issue batch of the
first milestone with ready work, in the Project's issue order. With no network or no token it falls back to the
milestones file alone and names the first milestone. It does not claim or edit issues.

Usage:
    scripts/choose_next.py
    scripts/choose_next.py --json
    scripts/choose_next.py --issues-json /tmp/issues.json   # a fixture, in the Project's issue order
    scripts/choose_next.py --self-test
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable


ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "fichero-builder"))
from fichero_builder import target_milestones  # noqa: E402  (#8513: the one reader of milestones.txt)

PROJECT_OWNER = "dtubb"  # the public GitHub Project "Fichero 1.0", https://github.com/users/dtubb/projects/16
PROJECT_NUMBER = 16
BLOCKING_LABELS = {"status:in-progress", "needs-design"}
SECONDARY_SKIP_LABELS = {"status:blocked", "needs-human-test", "needs:human"}
BIG_MARKERS = (
    "epic",
    "keystone",
    "cross-cutting",
    "cross cutting",
    "migration",
    "new store",
    "store registry",
    "action layer",
    "remote",
    "self-hosting",
    "architecture",
)
MINI_MARKERS = (
    "docs",
    "doc",
    "guardrail",
    "verify",
    "script",
    "tooling",
    "lint",
    "parity",
    "hygiene",
    "matrix",
)


@dataclass(frozen=True)
class RoadmapTier:
    key: str
    title: str
    milestones: tuple[str, ...]
    issue_numbers: tuple[int, ...]


@dataclass(frozen=True)
class Issue:
    number: int
    title: str
    labels: tuple[str, ...]
    assignees: tuple[str, ...]
    milestone: str
    state: str = "OPEN"
    body: str = ""
    url: str = ""

    @property
    def is_ready(self) -> bool:
        if self.state.upper() != "OPEN":
            return False
        if self.assignees:
            return False
        return not (set(self.labels) & BLOCKING_LABELS)

    @property
    def is_secondary_skip(self) -> bool:
        return bool(set(self.labels) & SECONDARY_SKIP_LABELS)

    @property
    def is_big(self) -> bool:
        text = " ".join((self.title, *self.labels)).lower()
        return any(marker in text for marker in BIG_MARKERS)

    @property
    def is_small(self) -> bool:
        return not self.is_big

    @property
    def priority_rank(self) -> int:
        labels = set(self.labels)
        if "priority:P0" in labels or "priority:p0" in labels:
            return 0
        if "priority:P1" in labels or "priority:p1" in labels:
            return 1
        if "priority:P2" in labels or "priority:p2" in labels:
            return 2
        if "priority:P3" in labels or "priority:p3" in labels:
            return 3
        return 4


def _dedupe_keep_order(items: Iterable[str]) -> tuple[str, ...]:
    seen: set[str] = set()
    ordered: list[str] = []
    for item in items:
        cleaned = item.strip().strip(".")
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            ordered.append(cleaned)
    return tuple(ordered)


def _dedupe_numbers(items: Iterable[int]) -> tuple[int, ...]:
    seen: set[int] = set()
    ordered: list[int] = []
    for item in items:
        if item not in seen:
            seen.add(item)
            ordered.append(item)
    return tuple(ordered)


def plan_tiers(root: Path = ROOT) -> list[RoadmapTier]:
    """One tier per milestone, in build order (milestones.txt through fichero_builder.target_milestones)."""
    return tiers_from_names(target_milestones.names(root))


def _run_gh(args: list[str]) -> Any:
    result = subprocess.run(
        ["gh", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def _labels(raw: list[dict[str, Any]]) -> tuple[str, ...]:
    return tuple(item.get("name", "") for item in raw if item.get("name"))


def _assignees(raw: list[dict[str, Any]]) -> tuple[str, ...]:
    return tuple(item.get("login", "") for item in raw if item.get("login"))


def issue_from_payload(payload: dict[str, Any]) -> Issue:
    milestone = payload.get("milestone") or {}
    milestone_title = milestone.get("title") if isinstance(milestone, dict) else milestone
    return Issue(
        number=int(payload["number"]),
        title=payload.get("title", ""),
        labels=_labels(payload.get("labels", [])),
        assignees=_assignees(payload.get("assignees", [])),
        milestone=milestone_title or "No milestone",
        state=payload.get("state", "OPEN"),
        body=payload.get("body", "") or "",
        url=payload.get("url", ""),
    )


_ALL_OPEN_ISSUES: list[Issue] | None = None


def project_order() -> dict[int, int]:
    """Issue number -> position in the GitHub Project (its issue order). {} when the Project cannot be read."""
    try:
        payload = _run_gh(["project", "item-list", str(PROJECT_NUMBER), "--owner", PROJECT_OWNER,
                           "--format", "json", "--limit", "5000"])
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError):
        return {}
    items = payload.get("items", []) if isinstance(payload, dict) else []
    order: dict[int, int] = {}
    for item in items:
        number = (item.get("content") or {}).get("number")
        if isinstance(number, int) and number not in order:
            order[number] = len(order)
    return order


def _all_open_issues(limit: int = 1000) -> list[Issue]:
    """One gh call for every open issue, cached, in the Project's issue order (issues not in the Project last, by
    number). One bulk fetch + Python filtering is a few seconds."""
    global _ALL_OPEN_ISSUES
    if _ALL_OPEN_ISSUES is None:
        payload = _run_gh(
            [
                "issue", "list", "--state", "open", "--limit", str(limit),
                "--json", "number,title,labels,assignees,milestone,state,body,url",
            ]
        )
        order = project_order()
        issues = [issue_from_payload(item) for item in payload]
        _ALL_OPEN_ISSUES = sorted(issues, key=lambda i: (order.get(i.number, len(order)), i.number))
    return _ALL_OPEN_ISSUES


def fetch_milestone_issues(milestone: str, limit: int) -> list[Issue]:
    return [i for i in _all_open_issues() if target_milestones.same(i.milestone, milestone)][:limit]


def fetch_issue(number: int) -> Issue | None:
    for issue in _all_open_issues():
        if issue.number == number:
            return issue
    try:
        payload = _run_gh(
            [
                "issue",
                "view",
                str(number),
                "--json",
                "number,title,labels,assignees,milestone,state,body,url",
            ]
        )
    except subprocess.CalledProcessError:
        return None
    return issue_from_payload(payload)


def load_fixture(path: Path) -> list[Issue]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("issues", [])
    return [issue_from_payload(item) for item in payload]


def _model_for(issues: list[Issue]) -> str:
    text = " ".join(issue.title + " " + " ".join(issue.labels) for issue in issues).lower()
    if any(marker in text for marker in ("swiftui", "client:swiftui", "frontend", "ui", "view")):
        return "Sonnet (frontend/default)"
    if any(issue.is_big for issue in issues):
        return "codex 5.5 or Opus (keystone/high-blast-radius)"
    return "codex 5.4-mini (backend/tooling/default)"


def _objective(issues: list[Issue]) -> str:
    if len(issues) == 1:
        return issues[0].title
    labels = " ".join(label for issue in issues for label in issue.labels).lower()
    if any(marker in labels for marker in MINI_MARKERS):
        return "Clear same-milestone DX/guardrail/tooling issues while reusing context."
    return "Complete a same-milestone batch while reusing worker context."


def select_batch(tiers: list[RoadmapTier], all_issues: list[Issue]) -> dict[str, Any]:
    by_number = {issue.number: issue for issue in all_issues}
    position = {issue.number: index for index, issue in enumerate(all_issues)}  # all_issues is in the Project's issue order
    by_milestone: dict[str, list[Issue]] = defaultdict(list)
    for issue in all_issues:
        by_milestone[target_milestones.milestone_name(issue.milestone)].append(issue)  # "13 x" is "x" (#8649)

    for tier in tiers:
        candidates: list[Issue] = []
        for number in tier.issue_numbers:
            issue = by_number.get(number)
            if issue is not None:
                candidates.append(issue)
        for milestone in tier.milestones:
            candidates.extend(sorted(by_milestone.get(target_milestones.milestone_name(milestone), []), key=lambda i: position[i.number]))
        candidate_order = {issue.number: index for index, issue in enumerate(_dedupe_issues(candidates))}

        def tier_sort_key(issue: Issue) -> tuple[int, int]:
            return (candidate_order.get(issue.number, 10_000), issue.number)

        ready = [issue for issue in _dedupe_issues(candidates) if issue.is_ready and not issue.is_secondary_skip]
        skipped_ready = [issue for issue in _dedupe_issues(candidates) if issue.is_ready and issue.is_secondary_skip]
        if not ready and skipped_ready:
            ready = skipped_ready
        if not ready:
            continue

        # The milestone order is authoritative (milestones.txt, the one plan): the first
        # milestone with ready work wins, in the Project's issue order. We must NOT jump to
        # a big/keystone issue in a LATER milestone while an earlier milestone still has
        # ready work (#2913). Big-vs-batch is decided WITHIN the first ready milestone only.
        grouped: dict[str, list[Issue]] = defaultdict(list)
        for issue in ready:
            grouped[target_milestones.milestone_name(issue.milestone)].append(issue)
        milestone_order = _dedupe_keep_order([target_milestones.milestone_name(m) for m in [*tier.milestones, *[issue.milestone for issue in ready]]])

        selected: list[Issue] = []
        mode = ""
        for milestone in milestone_order:
            group = sorted(grouped.get(milestone, []), key=tier_sort_key)
            if not group:
                continue
            bigs = [issue for issue in group if issue.is_big]
            if bigs:
                selected = [bigs[0]]
                mode = "one-big"
            elif len(group) >= 3:
                selected = group[:10]
                mode = "small-batch"
            else:
                selected = group
                mode = "small-batch" if len(group) > 1 else "one-ready-fallback"
            break
        if not selected:
            continue

        return {
            "tier": {"key": tier.key, "title": tier.title},
            "milestone": selected[0].milestone,
            "mode": mode,
            "model": _model_for(selected),
            "objective": _objective(selected),
            "issues": [_issue_dict(issue) for issue in selected],
        }

    return {"tier": None, "milestone": None, "mode": "none", "model": None, "objective": "No ready unclaimed issue found.", "issues": []}


def _dedupe_issues(issues: Iterable[Issue]) -> list[Issue]:
    seen: set[int] = set()
    ordered: list[Issue] = []
    for issue in issues:
        if issue.number not in seen:
            seen.add(issue.number)
            ordered.append(issue)
    return ordered


def _issue_dict(issue: Issue) -> dict[str, Any]:
    return {
        "number": issue.number,
        "title": issue.title,
        "milestone": issue.milestone,
        "labels": list(issue.labels),
        "url": issue.url,
    }


def load_issues(tiers: list[RoadmapTier], *, fixture: Path | None, limit: int) -> list[Issue]:
    if fixture is not None:
        return load_fixture(fixture)

    issues: list[Issue] = []
    seen_numbers: set[int] = set()
    for tier in tiers:
        for milestone in tier.milestones:
            for issue in fetch_milestone_issues(milestone, limit):
                if issue.number not in seen_numbers:
                    seen_numbers.add(issue.number)
                    issues.append(issue)
        for number in tier.issue_numbers:
            if number in seen_numbers:
                continue
            issue = fetch_issue(number)
            if issue is not None:
                seen_numbers.add(number)
                issues.append(issue)
    return issues


def offline_selection(tiers: list[RoadmapTier], reason: str) -> dict[str, Any]:
    """No network or no token: the milestones file alone names the first milestone; its issues are not known."""
    first = tiers[0]
    return {"tier": {"key": first.key, "title": first.title}, "milestone": first.title, "mode": "offline", "model": None,
            "objective": f"GitHub could not be read ({reason}): work the first milestone in milestones.txt, in its Project issue order.",
            "issues": []}


def render_text(selection: dict[str, Any]) -> str:
    if not selection["issues"] and selection["mode"] != "offline":
        return "CHOOSE NEXT\nNo ready unclaimed issue found."

    tier = selection["tier"]
    lines = [
        "CHOOSE NEXT",
        f"Milestone {tier['key']}: {selection['milestone']}",
        f"Mode: {selection['mode']}",
        f"Model: {selection['model']}",
        f"Objective: {selection['objective']}",
    ]
    if selection["issues"]:
        lines.append("Issues:")
    for issue in selection["issues"]:
        lines.append(f"- #{issue['number']} {issue['title']}")
    return "\n".join(lines)


def tiers_from_names(names: Iterable[str]) -> list[RoadmapTier]:
    return [RoadmapTier(str(n), name, (name,), ()) for n, name in enumerate(names, 1)]


def run_self_test() -> int:
    tiers = tiers_from_names(["Developer Experience", "Infrastructure"])
    issues = [
        Issue(1920, "endpoint usage guardrail", ("backend",), (), "Developer Experience"),
        Issue(1921, "CLI frontend OpenAPI parity guardrail", ("backend", "status:in-progress"), (), "Developer Experience"),
        Issue(1922, "feature flag hygiene", ("backend",), ("someone",), "Developer Experience"),
        Issue(1923, "version date consistency", ("backend",), (), "Developer Experience"),
        Issue(1924, "choose next selector", ("backend",), (), "Developer Experience"),
        Issue(74, "Remote & self-hosting", ("type:feature",), (), "Infrastructure"),
    ]
    selection = select_batch(tiers, issues)
    selected_numbers = [issue["number"] for issue in selection["issues"]]
    assert selection["tier"]["key"] == "1", selection
    assert selection["mode"] == "small-batch", selection
    assert selected_numbers == [1920, 1923, 1924], selection

    big_selection = select_batch(tiers, [issues[1], issues[5]])
    assert big_selection["tier"]["key"] == "2", big_selection
    assert big_selection["mode"] == "one-big", big_selection
    assert [issue["number"] for issue in big_selection["issues"]] == [74], big_selection

    # Regression #2913: the earliest milestone with ready work wins; a keystone in a LATER milestone does not jump ahead.
    spine = tiers_from_names(["Dev & Build Harness", "Developer Experience"])
    spine_issues = [
        Issue(2870, "nightly build + changelog", ("backend",), (), "Dev & Build Harness"),
        Issue(2888, "CLI keystone: route through the audited action registry", ("backend",), (), "Developer Experience"),
    ]
    assert select_batch(spine, spine_issues)["milestone"] == "Dev & Build Harness"

    # The Project's issue order, not the issue number, decides the first issue of a milestone (#8514).
    ordered = [Issue(30, "later number, first in the Project", (), (), "A"), Issue(10, "earlier number", (), (), "A")]
    assert [i["number"] for i in select_batch(tiers_from_names(["A"]), ordered)["issues"]] == [30, 10]

    # The real milestones file is the order.
    assert plan_tiers()[0].title == target_milestones.names(ROOT)[0]
    print("choose_next self-test passed")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="The checkout whose milestones.txt is read.")
    parser.add_argument("--issues-json", type=Path, help="Use fixture issues (in the Project's issue order) instead of gh.")
    parser.add_argument("--limit", type=int, default=100, help="Open issues to fetch per milestone.")
    parser.add_argument("--json", action="store_true", help="Print machine-readable selection JSON.")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic selector self-tests.")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    try:
        tiers = plan_tiers(args.root)
    except OSError as exc:
        print(f"choose_next: cannot read the milestones file: {exc}", file=sys.stderr)
        return 1
    if not tiers:
        print(f"choose_next: no milestones in {target_milestones.PATH}", file=sys.stderr)
        return 1

    try:
        issues = load_issues(tiers, fixture=args.issues_json, limit=args.limit)
        selection = select_batch(tiers, issues)
    except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError) as exc:
        if args.issues_json is not None:
            print(f"choose_next: failed to load the issues fixture: {exc}", file=sys.stderr)
            return 1
        selection = offline_selection(tiers, type(exc).__name__)
    if args.json:
        print(json.dumps(selection, indent=2, sort_keys=True))
    else:
        print(render_text(selection))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
