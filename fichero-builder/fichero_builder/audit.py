"""The audit's two tiers (plan.audit.two-tiers, #8622, finding 5).

The script tier proposes a close only when every bullet that owns an issue reads [OK]/[BUILT] and a landed commit cites the
issue. The model tier only proposes (an `Already built: #N <test>` line, a `Duplicate: #N of #M` line) and never closes.
Every decision goes through `closure.decide`, so a close carries its evidence and a partly done issue gets one comment."""
from __future__ import annotations

import re
from dataclasses import dataclass

from fichero_builder import closure

CITES = re.compile(r"^(?:Part of|Fixes) #(\d+)\b", re.M)
MODEL_LINE = re.compile(r"^(?:(Already built): #(\d+)|(Duplicate): #(\d+) of #\d+)\b", re.M)


@dataclass(frozen=True)
class Issue:
    number: int
    labels: tuple = ()
    behaviours: tuple = ()  # the owning bullets: ((id, "[TAG]"), ...)
    landed_sha: str = ""  # a commit on integration citing the issue ("" when none)


@dataclass(frozen=True)
class Proposal:
    number: int
    tier: str  # "script" or "model"
    why: str  # "done", "already-built" or "duplicate"
    sha: str = ""


def cited_by_landed(log: str) -> dict[int, str]:
    """{issue: sha} of the first commit (newest first) whose body cites it with `Part of #N` or `Fixes #N`.
    `log` is `git log --format=%H%x1f%B%x1e`."""
    out: dict[int, str] = {}
    for rec in log.split("\x1e"):
        sha, _, body = rec.strip("\n").partition("\x1f")
        if not sha.strip():
            continue
        for n in CITES.findall(body):
            out.setdefault(int(n), sha.strip())
    return out


def script_tier(issues) -> list[Proposal]:
    """A close proposal for each issue that owns at least one bullet and has a landed commit citing it. An issue no bullet owns
    is not proposed: the script does not close on a commit alone."""
    return [Proposal(i.number, "script", "done", i.landed_sha) for i in issues if i.behaviours and i.landed_sha]


def model_tier(text: str) -> list[Proposal]:
    """The model's proposals, one per recognised line. They carry no close: `act` never returns a close for them."""
    out = []
    for m in MODEL_LINE.finditer(text):
        if m.group(1):
            out.append(Proposal(int(m.group(2)), "model", "already-built"))
        else:
            out.append(Proposal(int(m.group(4)), "model", "duplicate"))
    return out


def act(issue: Issue, p: Proposal, *, said: str = "") -> closure.Decision:
    """The one decision for a proposal. Script proposals close through `closure.decide` with the commit as evidence; model
    proposals are decided with `closing=False`, so they can only hold or comment."""
    if p.tier == "script":
        return closure.decide(labels=issue.labels, why="done", behaviours=issue.behaviours, sha=p.sha, said=said)
    d = closure.decide(labels=issue.labels, why=p.why, closing=False, behaviours=issue.behaviours)  # needs-your-test and an open bullet hold
    if d.action == "hold":
        return d
    text = f"Audit proposal ({p.why}, model tier; not closed by the audit): see the spec's owning bullets."
    return closure.Decision("hold") if text in said else closure.Decision("comment", text)
