"""What a provider answered on its last call, when it was a refusal for money: the app badges "needs credit" and "over limit"
(`models.window.needs-you-badge`, #6588). Kept in this process: a restart forgets it, and the next call says again.

A call that answered clears it; so does a key landing (a new key may be a funded one).
"""

from __future__ import annotations

import threading

_LOCK = threading.Lock()
_STATE: dict[str, str] = {}  # provider -> "needs_credit" | "over_limit"

NEEDS_CREDIT = "needs_credit"
OVER_LIMIT = "over_limit"


def _key(provider: str | None) -> str:
    return (provider or "").strip().lower()


def note_refused(provider: str | None, status_code: int | None, detail: str | None) -> None:
    """The provider refused its last call for want of money (402 or credit words: `needs_credit`) or for a limit
    (429 and other quota words: `over_limit`)."""
    from fichero_server.workflows.circuit_breaker import NO_CREDIT_WORDS

    key = _key(provider)
    if not key:
        return
    low = (detail or "").lower()
    state = NEEDS_CREDIT if status_code == 402 or any(w in low for w in NO_CREDIT_WORDS) else OVER_LIMIT
    with _LOCK:
        _STATE[key] = state


def note_answered(provider: str | None) -> None:
    """The provider answered a call (or has a new key): it is no longer badged."""
    with _LOCK:
        _STATE.pop(_key(provider), None)


def state_of(provider: str | None) -> str | None:
    """`needs_credit`, `over_limit`, or None when its last call was not such a refusal."""
    with _LOCK:
        return _STATE.get(_key(provider))
