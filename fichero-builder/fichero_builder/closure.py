"""The one decision every issue closer calls (#8414, spec `local.close.one-decision`): hold, comment what remains, label
`needs-your-test`, or close; `close_argv` is the one `gh issue close` command line, and it takes only a close decision.

The caller reads the facts (labels, what is on integration) and acts on the answer; `owning` reads the spec's status."""
from __future__ import annotations

from dataclasses import dataclass

HOLD_LABEL = "needs-your-test"  # master plan answer 14: only the owner's tick closes it
LABEL_TEST_WHY = f"complete and visible: labelled {HOLD_LABEL}, only the owner's tick closes it"
DONE_TAGS = ("[OK]", "[BUILT]")


@dataclass(frozen=True)
class Decision:
    action: str  # "hold" (do nothing), "comment", "label-test" (add needs-your-test, no comment, stays open), "close"
    comment: str = ""
    reason: str = ""  # why a hold does not close, for the caller's row or reply; never posted on the issue (LABEL_TEST_WHY: a label-test's)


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
           train: str = "", said: str = "") -> Decision:
    """`why` "done" (an explicit Fixes line, a done verdict, a `fixed` class) closes when no bullet owns the issue; when one does,
    the owning bullets' tags decide (`behaviours`, [(id, tag)]): every one [OK]/[BUILT], else it stays open (manager ruling
    2026-12-23). "owner" is the owner's tick (the one close of a needs-your-test issue); any other `why`
    (not planned, duplicate, measured, the release of a `landed` issue) applies only the hold, and holds while a bullet in
    `behaviours` is open (re-point that bullet's `(#N)` to the surviving issue first; a caller that passes none is not checked). `closing` False: the caller only
    reports progress. Visible work is never commented and never closed: complete, it gets the needs-your-test label. That the fix is on
    integration, the checks green and no step still owes it is the caller's gate: every closer acts on work already landed behind the green
    gate, and an owed `Part of` is left out of the landing's `closes` (#8414 review)."""
    labels = set(labels)
    if HOLD_LABEL in labels and why != "owner":
        return Decision("hold", reason=f"labelled {HOLD_LABEL}: only the owner's tick closes it")
    if why not in ("done", "owner"):  # plan.close.not-done-needs-no-open-bullet: an open owning bullet would be left with no open issue
        if open_ := ", ".join(b for b, t in behaviours if t not in DONE_TAGS):
            return Decision("hold", reason=f"the open bullet(s) {open_} own it: re-point their (#N) to the surviving issue first")
        return Decision("close" if closing else "comment")
    if not closing:
        return Decision("hold", reason="visible work: only progress is reported, never commented") if visible else Decision("comment")
    left = ["it is labelled residue: part is still owed"] if "residue" in labels else []
    left += [f"{b} is {t}, not complete" for b, t in behaviours if t not in DONE_TAGS]
    if left:
        text = "Not closed: " + "; ".join(left) + "."
        return Decision("hold", reason=text + (" (already commented)" if text in said else "")) if visible or text in said else Decision("comment", text)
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
