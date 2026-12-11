"""local.release.close-after-owner-test: an issue closes once its fix is in a release AND the owner has tested it.

`tag_release` (the publish stage's last act): every issue the release's landed commits cite since the previous release tag gets the label
`in-release-<version>`, a comment naming what landed and one row on the owner's review list (item `rel-<version>-<N>`, area = the spec that
cites the issue, how = the landed steps). `verdict` (called by review_page.set_item for such an item): `works` closes the issue with a comment
naming the release, unless its spec line is still [BROKEN] or [GAP] (then a comment names what is left); `bug` or `polish` with a note
queues a fix step on the lane that landed the issue, citing the note."""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

from fichero_builder import journal, landed, review_page

ROOT = Path(__file__).resolve().parents[2]
SPECS = "docs/contributor_manual/specs"
OPEN = ("BROKEN", "GAP")


def previous_tag(repo, sha: str, version: str) -> str:
    """The newest `v*` tag reachable from sha other than this release's own; '' when there is none."""
    r = subprocess.run(["git", "-C", str(repo), "tag", "--merged", sha, "--list", "v*", "--sort=-version:refname"], capture_output=True, text=True)
    return next((t for t in r.stdout.split() if t != f"v{version}"), "")


def spec_of(repo, number: int) -> str:
    """The spec file (name without .md) whose text cites #N; '' when none does."""
    r = subprocess.run(["git", "-C", str(repo), "grep", "-l", "-F", "-w", f"#{number}", "--", SPECS], capture_output=True, text=True)
    return Path(r.stdout.split()[0]).stem if r.stdout.split() else ""


def tag_release(repo, sha: str, version: str, *, gh=None) -> list[str]:
    """One pass over the issues the release carries; returns one line per issue done. Re-running skips an issue already listed, before any gh call."""
    gh = gh or review_page._gh
    base = previous_tag(repo, sha, version)
    if not base:
        raise ValueError(f"no previous release tag before v{version}: cannot tell what landed since")
    by: dict[int, list[dict]] = {}
    for c in landed.cited_issues(repo, base, sha):
        by.setdefault(c["number"], []).append(c["commit"])
    out, listed = [], {i.get("id") for i in review_page.load()["items"]}
    label, made = f"in-release-{version}", False
    for n, commits in sorted(by.items()):
        if f"rel-{version}-{n}" in listed:
            out.append(f"#{n} already listed: left alone")
            continue
        what = [f"{c['sha'][:7]} {c['subject']}" for c in {c['sha']: c for c in commits}.values()]
        if not made:  # `gh issue edit --add-label` fails on a label the repo lacks; a pass with nothing to do makes no call
            rc, text = gh("label", "create", label, "--force")
            if rc:
                raise RuntimeError(f"gh label create {label} failed: {text[-200:]}")
            made = True
        for args in (("issue", "edit", str(n), "--add-label", label),
                     ("issue", "comment", str(n), "--body", f"In dev release {version}: " + "; ".join(what))):
            rc, text = gh(*args)
            if rc:
                raise RuntimeError(f"gh {args[1]} #{n} failed: {text[-200:]}")
        review_page.add(f"rel-{version}-{n}", title=f"#{n} {what[0].split(' ', 1)[1]}", area=spec_of(repo, n), build=version, how=[f"Try: {w.split(' ', 1)[1]}" for w in what],
            why=f"landed since {base}; closes once you mark it works", issue=str(n), release=version)
        out.append(f"#{n} labelled, commented, listed")
    return out


def open_lines(number: int) -> list[str]:
    """The behaviour ids whose spec line cites #N and is still [BROKEN] or [GAP]."""
    from fichero_builder import issue_reconcile
    out = []
    for p in sorted(Path(ROOT, SPECS).rglob("*.md")):
        for b in issue_reconcile.parse_bullets(p.name, p.read_text()):
            if b.tag in OPEN and number in b.owned:
                out.append(f"{b.behavior_id} [{b.tag}]")
    return out


def _number(item: dict) -> int:
    m = re.search(r"(\d+)\s*$", str(item.get("issue", "")))
    if not m:
        raise ValueError(f"review item {item.get('id')} has no issue number")
    return int(m.group(1))


def close_on_ok(item: dict) -> str:
    n, version = _number(item), item.get("release", "")
    if left := open_lines(n):
        review_page._gh("issue", "comment", str(n), "--body", f"The owner marked this OK in dev release {version}, but the spec still has: {', '.join(left)}. Left open.")
        return f"#{n} kept open: {', '.join(left)}"
    rc, text = review_page._gh("issue", "close", str(n), "--comment", f"Closed: in dev release {version} and the owner tested it (verdict: works).")
    if rc:
        raise RuntimeError(f"gh issue close #{n} failed: {text[-200:]}")
    return f"#{n} closed"


def fix_step(item: dict) -> str:
    """A fix step on the lane whose landed step cited the issue, its brief citing the owner's note; '' when no lane landed it."""
    from fichero_builder import queue
    n = _number(item)
    lane = next((x for x in queue.load() if any(s["state"] == "landed" and n in s.get("issues", []) for s in x["steps"])), None)
    if lane is None:
        return ""
    step = f"fix-{n}-{sum(1 for s in lane['steps'] if s['step'].startswith(f'fix-{n}-')) + 1}"
    brief = Path(journal.STATE) / f"brief-{lane['id']}-{step}.txt"
    brief.write_text(f"The owner tested #{n} in dev release {item.get('release')} and it is not OK ({item.get('status')}).\n"
                     f"Owner's note: {item.get('note', '').strip()}\nFix it on this lane; cite #{n} in the commit.\n")
    queue.add(lane["id"], lane["worktree"], step, str(brief), [n])
    return step
