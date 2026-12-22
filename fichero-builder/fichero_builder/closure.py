"""The one decision every issue closer calls (#8414, spec `local.close.one-decision`): hold, comment what remains, label `landed`, or close.

Pure: the caller reads the facts (labels, behaviour tags, what is on integration) and acts on the answer."""
from __future__ import annotations

from dataclasses import dataclass

HOLD_LABEL = "needs-your-test"  # master plan answer 14: only the owner's tick closes it
DONE_TAGS = ("[OK]", "[BUILT]")


@dataclass(frozen=True)
class Decision:
    action: str  # "hold" (do nothing), "comment", "label-landed" (comment + label, stays open), "close"
    comment: str = ""


def decide(*, labels, on_integration: bool = True, checks_green: bool = True, remaining=(), behaviours=(), visible: bool = False,
           at_release: bool = False, sha: str = "", test: str = "", train: str = "", said: str = "") -> Decision:
    """`behaviours` is [(id, tag)] of the owning lines; `remaining` the steps still owing the issue; `said` the issue's earlier comments
    (a comment already made is not made twice). Visible work closes only `at_release`."""
    labels = set(labels)
    if HOLD_LABEL in labels:
        return Decision("hold")
    left = []
    if not on_integration:
        left.append("its fix is not on integration yet")
    if not checks_green:
        left.append("the checks are not green")
    left += [f"step {s} still owes it" for s in remaining]
    if "residue" in labels:
        left.append("it is labelled residue: part is still owed")
    left += [f"{b} is {t}, not complete" for b, t in behaviours if t not in DONE_TAGS]
    if left:
        text = "Not closed: " + "; ".join(left) + "."
        return Decision("hold") if text in said else Decision("comment", text)
    ids = ", ".join(b for b, _ in behaviours) or "none owns it"
    evidence = f"commit {sha[:9] or 'none named'}; behaviour {ids}; test {test or 'none named'}; train {train or 'none'}"
    if visible and not at_release:
        return Decision("label-landed", f"Landed ({evidence}). The person sees it: it closes with the release that carries it.")
    return Decision("close", f"Closed: {evidence}.")


def milestone_done(open_issues: int, unfinished: int, unfiled: int) -> bool:
    """A milestone rolls up closed at zero open issues, zero unfinished behaviours and zero unfiled steps."""
    return open_issues == 0 and unfinished == 0 and unfiled == 0
