"""#9266: a manager batch (an escalation, an owner topic) is one fresh headless session. Its prompt opens with the handoff the script
wrote from the journal, queue and rulings (handoff.gather), so no session carries a long context from an earlier batch."""
from __future__ import annotations

TURN_LIMIT = 1  # a tool-free batch answers in its first turn; the call is given --max-turns this (bulk_triage.ask_model)


def with_handoff(handoff_text: str, batch: str) -> str:
    """The batch's prompt: the handoff, then the batch whole."""
    return f"{handoff_text}\n{batch}" if handoff_text else batch
