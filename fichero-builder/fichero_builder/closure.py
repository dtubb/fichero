"""The one decision every issue closer calls (#8414, spec `local.close.one-decision`): hold, comment what remains, label
`manager-check`, or close; `close_argv` is the one `gh issue close` command line, and it takes only a close decision.

The caller reads the facts (labels, what is on integration) and acts on the answer; `owning` reads the spec's status."""
from __future__ import annotations

from dataclasses import dataclass

MANAGER_CHECK = "manager-check"  # #8649 (ruling 2026-12-27): the one label a landed visible change gets; the manager tests and closes it
OWNER_TEST = "owner-test"  # only owner-only tests: a second Mac, signing, a visual judgement the owner asked for
OLD_LABEL = "needs-your-test"  # retired: never written, still read (old issues carry it)
HOLD_LABEL = MANAGER_CHECK  # the label writers add
HOLD_LABELS = (MANAGER_CHECK, OWNER_TEST, OLD_LABEL)  # the labels readers hold on
DONE_TAGS = ("[OK]", "[BUILT]")


BUILDER_PATHS = ("fichero-builder/", "scripts/", "harness.toml", "docs/contributor_manual/specs/harness/")  # #9180: what a builder-only issue may touch


def builder_only(files) -> bool:
    """True when `files` is not empty and every one is under `BUILDER_PATHS`: such an issue closes on landing, never waiting for a manager-check."""
    files = list(files)
    return bool(files) and all(f.startswith(BUILDER_PATHS) for f in files)


def unchecked_items(body: str) -> int:
    """How many `- [ ]` task items the issue body still has."""
    return sum(1 for line in body.splitlines() if line.lstrip().startswith(("- [ ]", "* [ ]")))


@dataclass(frozen=True)
class Decision:
    action: str  # "hold" (do nothing), "comment", "label-test" (add manager-check, no comment, stays open), "close"
    comment: str = ""


def owning(root=None, flipped=()) -> dict[int, list[tuple[str, str]]]:
    """The one reader of which spec bullets own an issue: {issue: [(behaviour id, "[TAG]")]} of the bullets naming it as primary
    (the `(#N)` after the bullet's own tag), over `triage.spec_files`. It reads every spec, so a closer calls it once per pass
    and looks each issue up in the result. An id in `flipped` (a `Behaviour:` trailer of this landing) reads [OK]."""
    from fichero_builder import issue_reconcile, release_issues, triage
    out: dict[int, list[tuple[str, str]]] = {}
    for p in triage.spec_files(root or release_issues.ROOT):
        for b in issue_reconcile.parse_bullets(p.name, p.read_text()):
            for n in b.owned:
                out.setdefault(n, []).append((b.behavior_id, "[OK]" if b.behavior_id in flipped else f"[{b.tag}]"))
    return out


def decide(*, labels, why: str = "done", closing: bool = True, visible: bool = False, behaviours=(), sha: str = "", test: str = "",
           train: str = "", said: str = "", builder: bool = False, unchecked: int = 0, bug: bool = False) -> Decision:
    """`why` "done" (an explicit Fixes line, a done verdict, a `fixed` class) closes when no bullet owns the issue; when one does,
    the owning bullets' tags decide (`behaviours`, [(id, tag)]): every one [OK]/[BUILT], else it stays open (manager ruling
    2026-12-23). "owner" is the owner's tick (the one close of a needs-your-test issue); any other `why`
    (not planned, duplicate, measured, the release of a `landed` issue) holds while an owning bullet is not done, else closes. `closing` False: the caller only
    reports progress. Visible work is never commented and never closed: complete, it gets the manager-check label. That the fix is on
    integration, the checks green and no step still owes it is the caller's gate: every closer acts on work already landed behind the green
    gate, and an owed `Part of` is left out of the landing's `closes` (#8414 review). `builder` (#9180): the landed diffs touch only builder
    paths, so the issue is not visible work: it closes with its commits as evidence, or one comment says how many items of its body are unchecked. `bug` (#8750): a type:bug whose landing names no `test` is never closed, as reconcile never closes one."""
    labels = set(labels)
    if labels & set(HOLD_LABELS) and why != "owner":
        return Decision("hold")
    if why not in ("done", "owner"):
        if any(t not in DONE_TAGS for _, t in behaviours):  # plan.close.not-done-needs-no-open-bullet (#8622)
            return Decision("hold")
        return Decision("close" if closing else "comment")
    if not closing:
        return Decision("hold" if visible else "comment")
    visible = visible and not builder
    left = ["it is labelled residue: part is still owed"] if "residue" in labels else []
    left += [f"{unchecked} item(s) in the issue body are unchecked"] if builder and unchecked else []
    left += ["it is a type:bug and the landing names no test (#8750)"] if bug and not test else []
    left += [f"{b} is {t}, not complete" for b, t in behaviours if t not in DONE_TAGS]
    if left:
        text = "Not closed: " + "; ".join(left) + "."
        return Decision("hold") if visible or text in said else Decision("comment", text)
    if why == "owner":
        return Decision("close")
    if visible:
        return Decision("label-test")
    ids = ", ".join(b for b, _ in behaviours)  # the evidence, when the caller has a commit to name (a burn verdict carries its own)
    return Decision("close", f"Closed: commit {sha[:9]}; behaviour {ids}; test {test or 'none named'}; train {train or 'none'}." if sha else "")


def close_argv(number, d: Decision, *, comment: str = "", reason: str = "", extra=()) -> list[str]:
    """The one `gh issue close` argv (without `gh`); refused unless `d` is a close decision from `decide`."""
    if d.action != "close":
        raise ValueError(f"#{number}: the closure decision is {d.action}, not close")
    text = " | ".join(x for x in (comment, d.comment) if x)
    return ["issue", "close", str(number), *extra, *(["--reason", reason] if reason else []), *(["--comment", text] if text else [])]


def milestone_done(open_issues: int, unfinished: int, unfiled: int) -> bool:
    """A milestone rolls up closed at zero open issues, zero unfinished behaviours and zero unfiled steps."""
    return open_issues == 0 and unfinished == 0 and unfiled == 0
