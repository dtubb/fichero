"""`builder spec`: the brief for the spec-writer role (dev-workflows.tool.spec). It writes the brief and starts nothing;
`builder run` starts the worker. The guards are named in words so the writer meets them before they run."""
from __future__ import annotations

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
GUARDS = f"""The spec guards (scripts/) run on your file; write it so they pass:
- check_spec_behaviors_are_tagged: every behaviour bullet is `- `<area>.<id>` [TAG] — what is observed` with a tag OK, BROKEN, GAP, PARTIAL, MISSING or PROPOSED.
- check_spec_build_order_shape: the build order has exactly this shape; every behaviour tagged MISSING, GAP, BROKEN or PARTIAL is in exactly one step; every step has Behaviours and Tests; no step is Size L or lists more than five behaviours; Depends on points only at earlier steps.
{SHAPE}
- check_specs_have_tests: an APPROVED spec carries a filled test matrix and is cited by at least one test (the owner approves; you do not).
- check_spec_milestones and check_spec_manual_refs: a `> Milestone: <name>` line and a `> Manual: <path or TBD — what it must say>` line in the header."""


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
        "handoffs and notes those specs cite for it (working notes are no longer kept in the repo). "
        "2. Find what is already built: read the code that does it today, in the app, the engine and the builder "
        "(jcodemunch search by what the code does, not by name), and its tests. "
        "3. Write the spec as the one place for this behaviour: what is there (tagged OK or PARTIAL, citing the "
        "file and function), what is broken or missing (BROKEN, GAP), and the build order for the rest. "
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
