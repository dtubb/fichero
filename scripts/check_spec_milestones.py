#!/usr/bin/env python3
"""Every APPROVED design-led spec is tracked by a GitHub milestone of the SAME name.

The rule (creative-director, 2026-09-09): spec name == milestone name, so a feature's
design (the spec), its issues (the milestone), and its tests (the tag/marker) all share one
identifier. This is bidirectional — the milestone's description points back at the spec.

Enforcement is split so the gate stays deterministic OFFLINE:
  * HARD (this guardrail, offline): an APPROVED spec MUST declare `Milestone: <name>` in its
    header. That is the contract the gate owns.
  * SOFT (only when `gh` is available AND online): the declared milestone should actually exist
    on GitHub. A missing milestone prints a warning here but does NOT fail the gate — creating /
    renaming the milestone is done as the spec is written, not blocked by network in CI.

One plan (#8513, owner 2026-12-23: "if someone tries to make a new master plan or spec not tied to a milestone it's an
issue"), all HARD and offline:
  * every spec declares `Milestone: <name>` and the name is on the target list, the data file
    `docs/contributor_manual/specs/milestones.txt` (read by `fichero_builder.target_milestones`); the specs that declare
    none, and those whose milestone is not on the list yet, are known lists;
  * a plan, roadmap, build-order or master-plan document (file name, or first heading) under docs/ or agents/, or at the
    root, is one of the known plan files;
  * a build-order or step-order heading inside a spec is a known one (counted per spec).
The known lists are `scripts/check_spec_milestones_known.json` and shrink only: an entry whose file no longer matches fails
until it is removed.

Run: python scripts/check_spec_milestones.py
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
import shutil
import subprocess
from _scan_files import scan_rglob

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "fichero-builder"))
from fichero_builder import target_milestones  # noqa: E402  (#8513: the one reader of milestones.txt)

SPECS_DIR = pathlib.Path("docs/contributor_manual/specs")
MILESTONE_RE = re.compile(r"Milestone:\**\s*(.+)")  # the whole title to the end of the line: names have spaces ("Security and dependencies")
NOTE = re.compile(r"\s+\(|;\s|\.\s")  # where a trailing note starts: ` (GitHub #316)`, `; also ...`, `. Companion to ...`

ROOT = pathlib.Path(".")
PLAN_ROOTS = ("docs", "agents")
PLAN_NAME = re.compile(r"(?i)plan|roadmap|build[-_ ]?order|milestones")
PLAN_HEADING = re.compile(r"(?i)\b(?:master plan|plan|roadmap|build order|milestones list)\b")
BUILD_ORDER = re.compile(r"(?im)^#{2,6} .*\b(?:build[- ]order|step order|order of (?:the )?(?:steps|work)|build steps)\b")
KNOWN = pathlib.Path(__file__).with_name("check_spec_milestones_known.json")


def _targets() -> set[str]:
    """The target milestone list (`fichero_builder.target_milestones`); a missing file fails the gate."""
    return {target_milestones.milestone_name(n) for n in target_milestones.names(ROOT)}  # "13 x" is "x" (#8649)


def _known() -> dict:
    return json.loads(KNOWN.read_text(encoding="utf-8"))


def _plan_files() -> list[str]:
    """Plan-like documents: under PLAN_ROOTS or at the root, by file name or first `# ` heading; the target list is not one."""
    found = []
    roots = [ROOT / r for r in PLAN_ROOTS if (ROOT / r).is_dir()]
    paths = [p for r in roots for p in scan_rglob(r, "*") if p.suffix in (".md", ".yaml", ".yml")] + sorted(ROOT.glob("*.md"))
    for p in paths:
        if p == ROOT / target_milestones.PATH or p.name.startswith("_"):
            continue
        head = re.search(r"(?m)^# .*$", p.read_text(encoding="utf-8", errors="replace")[:3000]) if p.suffix == ".md" else None
        if PLAN_NAME.search(p.name) or (head and PLAN_HEADING.search(head.group(0))):
            found.append(p.relative_to(ROOT).as_posix())
    return sorted(found)


def one_plan() -> list[str]:
    """#8513: the plan files, the build-order sections in specs and the specs with no milestone, against the known lists."""
    known, bad = _known(), []
    plans = set(_plan_files())
    bad += [f"{p}: a new plan document; the plan is one (owner 2026-12-23): put it in a spec tied to a milestone" for p in sorted(plans - set(known["plans"]))]
    bad += [f"{p}: listed as a known plan file but no longer one: remove it from {KNOWN.name} (the list shrinks only)" for p in sorted(set(known["plans"]) - plans)]
    orders = {}
    for spec in scan_rglob(SPECS_DIR, "*.md"):
        if not _is_scaffold(spec) and (n := len(BUILD_ORDER.findall(spec.read_text(encoding="utf-8")))):
            orders[spec.relative_to(SPECS_DIR).as_posix()] = n
    for rel in sorted(set(orders) | set(known["build_orders"])):
        have, was = orders.get(rel, 0), known["build_orders"].get(rel, 0)
        if have > was:
            bad.append(f"{rel}: a new build-order or step-order section ({have}, known {was}); the order of work is the one plan's, not a spec's")
        elif have < was:
            bad.append(f"{rel}: {was - have} known build-order section(s) gone: lower its count in {KNOWN.name} (the list shrinks only)")
    return bad


# Specs approved BEFORE the milestone-declaration rule (2026-09-09). They graduate off this
# list by gaining a `Milestone:` header as their area is next worked — "sorted over time"
# (creative-director). Do NOT add new specs here; new APPROVED specs must declare a milestone.
MILESTONE_GRANDFATHERED = {
    "workflow-node-config",
}


def _is_scaffold(p: pathlib.Path) -> bool:
    return p.name.startswith("_")


def _approved_specs() -> list[pathlib.Path]:
    out = []
    for p in scan_rglob(SPECS_DIR, "*.md"):
        if _is_scaffold(p):
            continue
        head = p.read_text(encoding="utf-8")[:800]
        if re.search(r"Status:\s*APPROVED", head):
            out.append(p)
    return out


def _declared_milestone(spec: pathlib.Path) -> str | None:
    m = MILESTONE_RE.search(spec.read_text(encoding="utf-8")[:800])
    if not m:
        return None
    name = NOTE.split(m.group(1).strip().strip("*`").strip(), maxsplit=1)[0].strip().rstrip(".").strip("*` ")
    return name or None


def _live_milestones() -> set[str] | None:
    """GitHub milestone titles, or None when gh/network is unavailable (soft-skip)."""
    if shutil.which("gh") is None:
        return None
    try:
        proc = subprocess.run(
            ["gh", "api", "repos/:owner/:repo/milestones", "--paginate",
             "-q", ".[].title"],
            capture_output=True, text=True, timeout=15,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    if proc.returncode != 0:
        return None
    return {line.strip() for line in proc.stdout.splitlines() if line.strip()}


def write_known() -> int:
    """#9176 `--write`: the known file with the current tree's new offenders APPENDED (a plan file, a spec with no or an off-list milestone,
    a spec with build-order sections the file does not list). Nothing is removed and no count is raised: what still fails after this is a
    person's, and the loop (`milestones-known-regen`) commits the file only when it differs by appended entries."""
    known, targets = _known(), _targets()
    known["plans"] += [p for p in _plan_files() if p not in known["plans"]]
    for spec in (p for p in scan_rglob(SPECS_DIR, "*.md") if not _is_scaffold(p)):
        rel, name = spec.relative_to(SPECS_DIR).as_posix(), _declared_milestone(spec)
        if name is None and rel not in known["no_milestone"] and spec.stem not in MILESTONE_GRANDFATHERED:
            known["no_milestone"].append(rel)
        elif name is not None and target_milestones.milestone_name(name) not in targets and rel not in known["off_list"]:
            known["off_list"][rel] = name
        if rel not in known["build_orders"] and (n := len(BUILD_ORDER.findall(spec.read_text(encoding="utf-8")))):
            known["build_orders"][rel] = n
    KNOWN.write_text(json.dumps(known, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return 0


def main() -> int:
    if "--write" in sys.argv:
        return write_known()
    if not SPECS_DIR.exists():
        print(f"FAIL: specs directory missing: {SPECS_DIR}")
        return 1

    approved = _approved_specs()
    hard_failures: list[str] = one_plan()
    declared: dict[str, str] = {}
    targets, unnamed, off = _targets(), set(_known()["no_milestone"]), _known().get("off_list", {})
    for spec in (p for p in scan_rglob(SPECS_DIR, "*.md") if not _is_scaffold(p)):  # #8513: every spec, not only APPROVED ones
        rel, name = spec.relative_to(SPECS_DIR).as_posix(), _declared_milestone(spec)
        if name is None and rel not in unnamed and spec.stem not in MILESTONE_GRANDFATHERED:
            hard_failures.append(f"{rel}: a spec must declare `Milestone: <name>` from milestones.txt (#8513: no spec outside the plan)")
        elif name is not None and rel in unnamed:
            hard_failures.append(f"{rel}: declares a milestone now: remove it from no_milestone in {KNOWN.name} (the list shrinks only)")
        elif name is not None and rel in off and (name != off[rel] or target_milestones.milestone_name(name) in targets):
            hard_failures.append(f"{rel}: now declares `{name}`: remove it from off_list in {KNOWN.name} (the list shrinks only)")
        elif name is not None and target_milestones.milestone_name(name) not in targets and rel not in off:
            hard_failures.append(f"{rel}: `Milestone: {name}` is not on the target list (docs/contributor_manual/specs/milestones.txt)")
    hard_failures += [f"{rel}: listed in {key} but gone: remove it from {KNOWN.name}" for key, rels in (("no_milestone", unnamed), ("off_list", off))
                      for rel in sorted(rels) if not (SPECS_DIR / rel).is_file()]
    for spec in approved:  # the every-spec rule above refuses a missing one; this feeds the soft GitHub check
        if (name := _declared_milestone(spec)) is not None:
            declared[spec.stem] = name

    # Soft, best-effort: does each declared milestone actually exist?
    live = _live_milestones()
    if live is not None:
        for stem, name in sorted(declared.items()):
            if target_milestones.milestone_name(name) not in {target_milestones.milestone_name(t) for t in live}:
                print(
                    f"WARN {stem}: declared Milestone '{name}' not found on GitHub — "
                    f"create or rename it (not a hard gate)."
                )

    if hard_failures:
        print("FAIL check_spec_milestones:")
        for f in hard_failures:
            print(f"  - {f}")
        return 1
    print(
        f"OK check_spec_milestones: every spec on the target list or known ({len(approved)} approved); the plan files and build-order sections are the known ones"
        + ("" if live is None else "; existence checked against GitHub")
        + "."
    )
    return 0


def _self_test() -> int:
    """Run `main()` over scratch trees: an APPROVED spec with no `Milestone:` header must fail, one that declares it
    must pass (rule 0: a guard must know when it is blind). GitHub is not asked."""
    import contextlib
    import io
    import os
    import tempfile

    global _live_milestones, _known
    real, _live_milestones = _live_milestones, lambda: None
    real_known, _known = _known, lambda: {"plans": [], "no_milestone": [], "off_list": {}, "build_orders": {}}

    def verdict(header: str) -> int:
        with tempfile.TemporaryDirectory() as scratch:
            root = pathlib.Path(scratch)
            (root / SPECS_DIR).mkdir(parents=True)
            (root / SPECS_DIR / "milestones.txt").write_text("scratch-surface\n", encoding="utf-8")
            (root / SPECS_DIR / "scratch-surface.md").write_text(f"# Scratch\n\nStatus: APPROVED\n{header}\n",
                                                                 encoding="utf-8")
            here = pathlib.Path.cwd()
            os.chdir(root)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    return main()
            finally:
                os.chdir(here)

    try:
        missing, declared = verdict(""), verdict("Milestone: scratch-surface")
    finally:
        _live_milestones, _known = real, real_known
    ok = (missing, declared) == (1, 0)
    print("self-test " + ("ok" if ok else f"FAILED: expected (missing, declared) = (1, 0), got ({missing}, {declared})"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(_self_test() if "--self-test" in sys.argv else main())
