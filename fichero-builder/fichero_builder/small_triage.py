"""#9267: a small or local model does manager triage with proposal-only authority. `decide` checks one proposal from the model and
returns the action the builder acts on. The model proposes retry, send_back, park, dismiss or escalate; it never approves.
Anything the checks below refuse becomes `escalate` with the reason, so the frontier manager or the owner decides it."""
from __future__ import annotations

ACTIONS = ("retry", "send_back", "park", "dismiss", "escalate")
FIELDS = ("action", "ref", "confidence", "why", "topic")
MIN_CONFIDENCE = 0.7
FRONTIER_ONLY = ("check", "guard", "pinned", "harness", "release", "data-risk")  # these stay with the frontier manager or the owner


def decide(proposal: dict, refs: set[str]) -> dict:
    """The builder's action for one proposal: the proposed action when every check holds, else `escalate` with the reason."""
    missing = [f for f in FIELDS if f not in proposal]
    if missing:
        return _escalate(proposal, f"schema: missing {', '.join(missing)}")
    if proposal["action"] not in ACTIONS:
        return _escalate(proposal, f"action {proposal['action']!r} is not one the small model may propose (approve is never its)")
    if proposal["ref"] not in refs:
        return _escalate(proposal, f"reference {proposal['ref']!r} is not in the records")
    if not isinstance(proposal["confidence"], (int, float)) or proposal["confidence"] < MIN_CONFIDENCE:
        return _escalate(proposal, f"confidence {proposal['confidence']} is under {MIN_CONFIDENCE}")
    if proposal["topic"] in FRONTIER_ONLY:
        return _escalate(proposal, f"topic {proposal['topic']!r} is decided by the frontier manager or the owner")
    return dict(proposal)


def _escalate(proposal: dict, reason: str) -> dict:
    return {**proposal, "action": "escalate", "why": f"{reason}; the proposal was: {proposal.get('why', '')}"}
