"""`builder spec`: the brief for the spec-writer role (dev-workflows.tool.spec). It writes the brief and starts nothing;
`builder run` starts the worker. The guards are named in words so the writer meets them before they run."""
from __future__ import annotations

import subprocess
from pathlib import Path

from fichero_builder import brief_tool

SPECS = "docs/contributor_manual/specs"
SHAPE = """## Build order
### Stage N — title                      (optional)
#### Step N.M — title (#NNNN)            (issue number optional until filed)
- Behaviours: `id.one`, `id.two`
- Tests: path/a.py, path/b.py
- Depends on: N.M, ...                   (optional; default: the step before, in-stage)
- Size: S | M | L"""
GUARDS = """The spec guards (scripts/) run on your file; write it so they pass:
- check_spec_behaviors_are_tagged: every behaviour bullet is `- `<area>.<id>` [TAG] — what is observed` with a tag OK, BROKEN, GAP, PARTIAL, MISSING or PROPOSED.
- check_spec_build_order_shape: reads only the build orders older specs still carry. Write none: the order of work is the milestone's issue order in the GitHub Project (#8514), and check_spec_milestones refuses a new Build order, Stage or step-order section.
- check_specs_have_tests: an APPROVED spec carries a filled test matrix and is cited by at least one test (the owner approves; you do not).
- check_spec_milestones and check_spec_manual_refs: `> Milestone: <name>` (a name on docs/contributor_manual/specs/milestones.txt, never a new one), `> Phase: <1-7>` and `> Manual: <path or TBD — what it must say>` in the header; the owner's rulings go in its Decisions section, dated."""


def template(root) -> str:
    for name in ("TEMPLATE.md", "_TEMPLATE.md"):
        f = Path(root) / SPECS / name
        if f.is_file():
            return f"(from {SPECS}/{name})\n\n{f.read_text()}"
    return f"(no template file; the headings the build-order guard expects)\n\n{SHAPE}"


def brief(issue: dict, root) -> str:
    return "\n".join([
        "You are the spec-writer in the dev harness. Build on what exists; extend and combine, never start over. "
        f"1. Find what is already written: the specs under {SPECS}/ that touch this behaviour, and the older plans, "
        "handoffs and notes (agent-work/ and the like) that describe it. "
        "2. Find what is already built: read the code that does it today, in the app, the engine and the builder "
        "(jcodemunch search by what the code does, not by name), and its tests. "
        "3. Write the spec as the one place for this behaviour: what is there (tagged OK or PARTIAL, citing the "
        "file and function), and what is broken or missing (BROKEN, GAP), each naming its issue; no build order (#8514). "
        "Extend the spec that already owns the behaviour; where two specs or plans cover it, combine them into one and "
        "leave a one-line pointer in the other. Write a new spec file under "
        f"{SPECS}/<area>/ only when no spec covers the area. "
        "A line or step that adds a second path (a store, client, view, route or runner) where an existing one could be "
        "improved or merged is wrong: name the existing one and specify the merge. "
        "Your DONE names the specs, plans and code you read and what you combined.",
        "The file's header carries `> **Status: PROPOSED**`. Never write APPROVED: the owner approves by editing that line, "
        "and nothing in the spec is built before that. Do not write code or tests; touch only the spec files and the plans you fold in.",
        "Commit it on this branch (message ends `Part of #" + str(issue["number"]) + "`), then print on its own line: DONE <short sha>.",
        "", GUARDS, "", "## The spec template", template(root), "", "## The issue", brief_tool.build(issue, repo=str(root))])


def run(issue_number: int, out, root, *, gh: str = "gh") -> str:
    text = brief(brief_tool.fetch_issue(issue_number, gh=gh), root)
    Path(out).write_text(text)
    return text


def spec_touched(root, since: str, head: str) -> dict:
    """local.check.spec-touched (#8487): red when the diff since...head changes a file a spec names by its `path:line`, or a test file
    it names (`path::test`, or the test file's path in backticks), and leaves that spec file alone. A cheap rung, and part of the DONE
    prediction. Only a behaviour bullet's lines count (`landed.bullet_spans`): a code file named only in backticks, or in a table or
    prose, is a pointer, not a claim about its behaviour."""
    from fichero_builder import landed
    def git(*args):
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True)
    r = git("diff", "--name-only", "--no-renames", f"{since}...{head}")
    if r.returncode:
        return {"name": "spec-touched", "ok": False, "git_error": True, "stdout_tail": "", "stderr_tail": (r.stderr or "git diff failed").strip()[-2000:]}
    changed = [n for n in r.stdout.splitlines() if n]
    specs = {n for n in changed if n.startswith(SPECS + "/")}
    named: dict = {}  # (changed path, spec) -> the first spec line naming it
    in_bullets: dict = {}  # spec -> the 1-based line numbers inside its behaviour bullets, read once

    def bullet_line(spec: str, line: int) -> bool:
        if spec not in in_bullets:
            lines = git("show", f"{head}:{spec}").stdout.split("\n")
            in_bullets[spec] = {k + 1 for _id, span in landed.bullet_spans(lines) for k in span}
        return line in in_bullets[spec]
    pats = {path: [f"{path}:"] + ([f"{path}`"] if landed.TEST_FILE.search(path) else []) for path in changed if path not in specs}
    hits = git("grep", "-n", "-F", *(a for ps in pats.values() for p in ps for a in ("-e", p)), head, "--", SPECS).stdout if pats else ""
    for ln in hits.splitlines():  # one grep for every path; each hit goes back to the paths it names
        _rev, spec, line, text = ln.split(":", 3)
        for path in (p for p, ps in pats.items() if any(x in text for x in ps)):
            if spec not in specs and bullet_line(spec, int(line)):
                named.setdefault((path, spec), line)
    found = [f"{path} is named in {spec}:{line}, which the diff leaves alone" for (path, spec), line in sorted(named.items())]
    msg = ("spec-touched: the diff changes behaviour a spec bullet names without touching that spec; update the bullet (its "
           "status, a Built note, the test path):\n" + "\n".join(found[:20])) if found else ""
    return {"name": "spec-touched", "ok": not found, "stdout_tail": f"{len(changed)} files, {len(found)} named in an untouched spec", "stderr_tail": msg}
