"""
macOS Keychain for API key storage using the security command-line tool.

This approach is reliable and works in both sandboxed and non-sandboxed apps.

Usage:
    from fichero_server.security.keychain import get_api_key, set_api_key, delete_api_key

    # Store key
    set_api_key("openai", "sk-...")

    # Retrieve key
    key = get_api_key("openai")

    # Delete key
    delete_api_key("openai")

    # List all stored providers
    providers = list_providers()
"""

from __future__ import annotations

import logging
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)

# Service name for all Fichero keychain items
SERVICE = "com.fichero.fichero"

# `security` exit codes we interpret. 44 is errSecItemNotFound: the item is
# genuinely not there. Everything else non-zero means the lookup FAILED, which
# is a different fact and must stay one (#4534).
_RC_ITEM_NOT_FOUND = 44


class ProviderKeyState(str, Enum):
    """Every answer the engine can give about a provider key.

    Named for the QUESTION ("what is the state of this provider's key?"), not
    for one mechanism that answers it. It began as ProviderKeyState with three
    members, and the app-owned-keys move (#4534) added a fourth reality that has
    nothing to do with a keychain -- at which point a keychain-shaped name would
    have been a lie of exactly the kind this whole program is removing. Renamed
    outright rather than aliased: no shim, no second name (rule zero).

    There have only ever been three, but the code modelled two — and collapsing
    the third into "absent" is what told the whole app that Daniel's OpenRouter
    key did not exist when it was sitting in his login keychain, written
    2026-07-27, merely unreadable by this process.
    """

    FOUND = "found"
    ABSENT = "absent"
    #: No app has supplied this key to the engine, and nothing else provided
    #: it. NOT `absent`: a user with a perfectly good key in the app must
    #: never be told there is no key -- that is the same collapse this enum
    #: exists to prevent, one layer up (#4534).
    NOT_SUPPLIED = "not_supplied"
    #: The item EXISTS and we were refused. `security` exits 36 when the item's
    #: ACL does not trust the calling binary and it cannot prompt (no UI
    #: session) — the state Daniel hit after a reboot. Also covers a locked
    #: keychain and every other non-zero, non-44 outcome: the honest common
    #: factor is "we could not read it", never "it is not there".
    UNREADABLE = "unreadable"


@dataclass(frozen=True)
class KeychainLookup:
    """A read result that cannot be mistaken for the wrong state.

    `key` is only ever populated for FOUND, so a caller that ignores `state`
    still cannot silently use an empty key as though it were a real one.
    """

    state: ProviderKeyState
    key: str | None = None
    #: Why, for UNREADABLE: the exit code and whatever the tool said. This is
    #: what reaches the user, so it must never be invented.
    detail: str | None = None

    @property
    def is_found(self) -> bool:
        return self.state is ProviderKeyState.FOUND


class KeychainUnreadableError(RuntimeError):
    """Raised when a key EXISTS but this process cannot read it.

    Deliberately not a subclass of anything a caller catches by accident. The
    rule it enforces: a failed read must never be returned as an absent value
    (#4534).
    """

    def __init__(self, provider: str, detail: str | None) -> None:
        self.provider = provider
        self.detail = detail
        super().__init__(
            f"Keychain holds an API key for {provider!r} but it could not be read"
            f"{f': {detail}' if detail else ''}"
        )


def _is_macos() -> bool:
    """Check if running on macOS."""
    return sys.platform == "darwin"


def _run_security(*args: str, input_data: str | None = None) -> tuple[int, str, str]:
    """Run a security command.

    Returns:
        Tuple of (return_code, stdout, stderr)
    """
    cmd = ["/usr/bin/security"] + list(args)  # by absolute path: never a `security` found on PATH (#4818)
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            input=input_data,
            timeout=10,
        )
        return result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired:
        return -1, "", "Command timed out"
    except Exception as e:
        return -1, "", str(e)


# =============================================================================
# Public API
# =============================================================================


#: A found or absent answer is kept this long: every read spawns a `security` subprocess (2.5 s on the loop in the owner's
#: Dev Embedded run). A refusal (UNREADABLE) is kept only briefly (`_UNREADABLE_SECONDS`) and replaces the answer before it. A
#: save or delete drops the entry. A key deleted OUTSIDE the engine (Keychain Access) reads as found for at most this
#: long (a stale answer is served once, then re-read on a thread), so it is short (#4534).
_LOOKUP_SECONDS = 30.0
#: A refusal (UNREADABLE) is kept this long, and then re-read on a thread like any stale answer: while the keychain is
#: locked a lookup must not run `security` on the caller's thread each time (435; the loop was held 2.5 s a call).
_UNREADABLE_SECONDS = 5.0
_LOOKUPS: dict[str, tuple[float, "KeychainLookup"]] = {}
_LOOKUPS_LOCK = threading.Lock()


def forget_cached_lookups(provider: str | None = None) -> None:
    """Drop the cached answer for a provider (a key was saved or deleted), or for all."""
    with _LOOKUPS_LOCK:
        for name in ([provider] if provider is not None else list(_LOOKUPS) + list(_GENERATION)):
            _GENERATION[name] = _GENERATION.get(name, 0) + 1  # a read begun before this must not store its old answer
            _LOOKUPS.pop(name, None)


_REFRESHING: set[str] = set()
#: Bumped by every save or delete, so a read begun before one never stores its (now old) answer after it.
_GENERATION: dict[str, int] = {}


def _store(provider: str, found: "KeychainLookup", generation: int) -> None:
    with _LOOKUPS_LOCK:  # an UNREADABLE answer replaces the old FOUND (never served on, #4534), for a short while
        if _GENERATION.get(provider, 0) == generation:
            _LOOKUPS[provider] = (time.monotonic(), found)


def _generation(provider: str) -> int:
    with _LOOKUPS_LOCK:
        return _GENERATION.get(provider, 0)


def _refresh(provider: str) -> None:
    try:
        generation = _generation(provider)
        _store(provider, _read_api_key(provider), generation)
    finally:
        with _LOOKUPS_LOCK:
            _REFRESHING.discard(provider)


def lookup_api_key(provider: str) -> KeychainLookup:
    """The cached answer, or the keychain's (`_read_api_key`). A stale answer is returned at once and re-read on a thread
    of its own, so a route on the event loop never waits on `security` after the first read of a provider
    (`warm_api_keys` makes that first read at startup, off the loop)."""
    with _LOOKUPS_LOCK:
        kept = _LOOKUPS.get(provider)
        limit = _UNREADABLE_SECONDS if kept is not None and kept[1].state is ProviderKeyState.UNREADABLE \
            else _LOOKUP_SECONDS
        stale = kept is not None and time.monotonic() - kept[0] >= limit
        refresh = stale and provider not in _REFRESHING
        if refresh:
            _REFRESHING.add(provider)
    if kept is not None:
        if refresh:
            threading.Thread(target=_refresh, args=(provider,), name=f"keychain-refresh-{provider}", daemon=True).start()
        return kept[1]
    generation = _generation(provider)
    found = _read_api_key(provider)
    _store(provider, found, generation)
    return found


def warm_api_keys(providers: list[str]) -> None:
    """Read each provider's key once, for a thread at startup: later lookups from the event loop are cache hits."""
    for provider in providers:
        lookup_api_key(provider)


def _read_api_key(provider: str) -> KeychainLookup:
    """Read a provider's API key and say which of the three things happened.

    This is the truthful primitive; `get_api_key` and `has_api_key` are views
    onto it. Nothing here converts a failure into an absence (#4534).
    """
    if not _is_macos():
        # Not a failure and not a lie: off macOS there is no Keychain, so there
        # is genuinely no key IN ONE. `is_available()` reports that separately.
        return KeychainLookup(
            state=ProviderKeyState.ABSENT, detail="keychain is macOS-only"
        )

    # Use security find-generic-password to get the key
    # -s: service name
    # -a: account name
    # -w: print password only
    returncode, stdout, stderr = _run_security(
        "find-generic-password",
        "-s",
        SERVICE,
        "-a",
        provider,
        "-w",  # Output password only
    )

    if returncode == 0 and stdout:
        return KeychainLookup(state=ProviderKeyState.FOUND, key=stdout.strip())

    if returncode == _RC_ITEM_NOT_FOUND:
        return KeychainLookup(state=ProviderKeyState.ABSENT)

    # Everything else: the item may well be there and we were refused. Say so,
    # loudly. This was `logger.debug`, which at the default level is the same
    # as not logging at all -- which is how a vanishing credential went
    # unnoticed until a user reported it.
    detail = stderr.strip() or f"security exited {returncode}"
    if returncode == 0:
        # rc 0 with empty stdout: the tool succeeded and gave us nothing. That
        # is not an absence we can vouch for, so it is not reported as one.
        detail = "security returned success with an empty password"
    logger.warning(
        "Keychain read FAILED for %s (rc=%s): %s -- reporting as unreadable, NOT as absent",
        provider,
        returncode,
        detail,
    )
    return KeychainLookup(state=ProviderKeyState.UNREADABLE, detail=detail)


def get_api_key(provider: str) -> str | None:
    """Get API key from Keychain.

    Args:
        provider: Provider name (e.g., "openai", "anthropic")

    Returns:
        The API key, or None when the item is genuinely ABSENT.

    Raises:
        KeychainUnreadableError: the item could not be read (ACL refusal,
            locked keychain, ...). Deliberately NOT `None`: returning the
            absent answer for a failed read is the defect this fixes (#4534).
            Callers with a legitimate fallback should catch it and log the
            reason they fell back, at the point they fall back.
    """
    result = lookup_api_key(provider)
    if result.state is ProviderKeyState.UNREADABLE:
        raise KeychainUnreadableError(provider, result.detail)
    return result.key


def _invalidate_llm_api_key_cache(provider: str) -> None:
    """Bust llm.py's resolved-api-key cache after a Keychain write so a rotated
    or deleted key takes effect immediately, without a process restart (#2545,
    M1 follow-up). Local import avoids the keychain <- llm import cycle.
    """
    forget_cached_lookups(provider)
    try:
        from fichero_server.llm import clear_api_key_cache

        clear_api_key_cache(provider)
    except Exception as exc:  # don't fail the write; but never swallow silently
        logger.warning(
            "Could not invalidate API key cache for %s: %s", provider, exc
        )


def set_api_key(provider: str, key: str) -> bool:
    """Store API key in Keychain.

    Args:
        provider: Provider name (e.g., "openai", "anthropic")
        key: API key string

    Returns:
        True if stored successfully
    """
    if not _is_macos():
        logger.debug("Not on macOS - keychain disabled")
        return False

    if not key:
        return False

    if "\n" in key or "\r" in key or "\0" in key:
        logger.warning("Refusing to store an API key with a control character")  # it would end the `security -i` line
        return False

    # First try to delete existing item (ignore errors)
    delete_api_key(provider)

    # `security -i` reads its command from stdin, so the key is never in argv (visible to `ps`, #4818).
    # -s service, -a account, -l label, -w password, -U update if exists.
    def quote(text: str) -> str:
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'

    line = (f"add-generic-password -s {quote(SERVICE)} -a {quote(provider)} "
            f"-l {quote(f'Fichero API key for {provider}')} -w {quote(key)} -U\n")
    returncode, stdout, stderr = _run_security("-i", input_data=line)

    if returncode == 0:
        logger.debug("Stored API key for %s", provider)
        _invalidate_llm_api_key_cache(provider)
        return True
    else:
        # `security -i` may quote the command line back, key included: redact it in both forms before logging.
        shown = stderr.strip().replace(quote(key)[1:-1], "***").replace(key, "***")
        logger.warning("Failed to store API key: %s", shown)
        return False


def delete_api_key(provider: str) -> bool:
    """Remove API key from Keychain.

    Args:
        provider: Provider name

    Returns:
        True if deleted (or didn't exist)
    """
    if not _is_macos():
        return False

    # Use security delete-generic-password
    returncode, stdout, stderr = _run_security(
        "delete-generic-password",
        "-s",
        SERVICE,
        "-a",
        provider,
    )

    # Success or item not found both count as successful delete
    success = returncode in (0, 44)
    if success:
        _invalidate_llm_api_key_cache(provider)
    return success


def has_api_key(provider: str) -> bool:
    """Whether a READABLE key exists.

    Still a bool, because most callers legitimately want one -- but it is now
    False for ABSENT *and* for UNREADABLE, and those must not be reported to a
    user as the same thing. Anything that renders this to a human must call
    `api_key_state` instead: `has_api_key: false` was a true value and a false
    statement, and that is what told Daniel his key was gone (#4534).
    """
    return lookup_api_key(provider).is_found


def api_key_state(provider: str) -> KeychainLookup:
    """The full three-state answer, for callers that must not flatten it.

    Returns the lookup WITHOUT its secret -- a status caller has no business
    holding the key, and this way the result can be logged or serialized
    without leaking it.
    """
    result = lookup_api_key(provider)
    return KeychainLookup(state=result.state, key=None, detail=result.detail)


def list_providers() -> list[str]:
    """List all providers with stored API keys.

    Returns:
        List of provider names
    """
    if not _is_macos():
        return []

    # Use security dump-keychain and parse for our service
    # This is a bit hacky but security doesn't have a nice list command
    returncode, stdout, stderr = _run_security(
        "dump-keychain",
    )

    if returncode != 0:
        # #4534, same defect class as the read path: an empty list here means
        # "no providers have keys", and a failed dump is not that. A locked
        # keychain would have reported every provider as unconfigured.
        logger.warning(
            "Keychain dump FAILED (rc=%s): %s -- provider list is UNKNOWN, not empty",
            returncode,
            stderr.strip() or "no stderr",
        )
        return []

    providers = []
    in_our_service = False

    for line in stdout.split("\n"):
        line = line.strip()

        # Look for our service
        if f'"svce"<blob>="{SERVICE}"' in line:
            in_our_service = True
        elif '"svce"<blob>=' in line and SERVICE not in line:
            in_our_service = False

        # If we're in our service block, look for account
        if in_our_service and '"acct"<blob>="' in line:
            # Extract account name
            start = line.find('"acct"<blob>="') + len('"acct"<blob>="')
            end = line.find('"', start)
            if end > start:
                account = line[start:end]
                if account and account not in providers:
                    providers.append(account)
            in_our_service = False

    return providers


def is_available() -> bool:
    """Check if keychain functionality is available.

    Returns:
        True if running on macOS
    """
    return _is_macos()


__all__ = [
    "KeychainLookup",
    "ProviderKeyState",
    "KeychainUnreadableError",
    "api_key_state",
    "lookup_api_key",
    "get_api_key",
    "set_api_key",
    "delete_api_key",
    "has_api_key",
    "list_providers",
    "is_available",
    "SERVICE",
]
