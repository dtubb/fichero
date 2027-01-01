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
    text = [f for f in ("action", "ref", "topic", "why") if not isinstance(proposal[f], str)]
    if text:  # checked before any comparison: a list or dict here would raise, and a refusal must never crash
        return _escalate(proposal, f"schema: {', '.join(text)} must be text")
    if proposal["action"] not in ACTIONS:
        return _escalate(proposal, f"action {proposal['action']!r} is not one the small model may propose (approve is never its)")
    if proposal["ref"] not in refs:
        return _escalate(proposal, f"reference {proposal['ref']!r} is not in the records")
    conf = proposal["confidence"]
    # a bool is an int in Python, refused first; NaN fails every comparison, so the floor is stated as "within [floor, 1]", which NaN is not
    if isinstance(conf, bool) or not isinstance(conf, (int, float)) or not MIN_CONFIDENCE <= conf <= 1.0:
        return _escalate(proposal, f"confidence {proposal['confidence']} is under {MIN_CONFIDENCE}")
    if proposal["topic"] in FRONTIER_ONLY:
        return _escalate(proposal, f"topic {proposal['topic']!r} is decided by the frontier manager or the owner")
    return dict(proposal)


def _escalate(proposal: dict, reason: str) -> dict:
    return {**proposal, "action": "escalate", "why": f"{reason}; the proposal was: {proposal.get('why', '')}"}


ROLE = "triage"  # [models].triage in harness.toml: the pinned file names no small model yet, so every proposal escalates
MIN_RULINGS = 20  # the measure: the model gets authority only once this many past rulings are compared
MIN_AGREEMENT = 0.9


def agreement(pairs: list[tuple[str, str]]) -> tuple[int, int]:
    """(proposals whose action matches the ruled one, all proposals compared): the measure against past rulings."""
    return sum(1 for proposed, ruled in pairs if proposed == ruled), len(pairs)


def granted(agreed: int, total: int) -> bool:
    """The model may act only once it agrees with the rulings often enough; below that, every proposal escalates."""
    return total >= MIN_RULINGS and agreed >= MIN_AGREEMENT * total


def parse(reply: str) -> dict | None:
    """The reply as a JSON object, or None when it is anything else."""
    import json
    try:
        v = json.loads(reply)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def triage(root, prompt: str, refs: set[str], measured: tuple[int, int], ask) -> dict:
    """One alert's proposal from the configured triage role, checked by `decide`; escalate when the model is unmeasured, unconfigured
    or its reply is not a JSON object."""
    from fichero_builder import answer_session, models
    if not granted(*measured):
        return _escalate({}, f"the small model has not been measured against past rulings ({measured[0]} of {measured[1]} agree)")
    try:
        m = models.for_role(models.load(root), ROLE)
    except models.Question as e:
        return _escalate({}, str(e))
    proposal = parse(ask(root, prompt, m if ask is answer_session._ask else m.model))
    if proposal is None:
        return _escalate({}, "the reply is not a JSON object")
    return decide(proposal, refs)
