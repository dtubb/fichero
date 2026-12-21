"""The `sharing` block of `GET /api/health` (`sharing.health-reports-sharing`, sharing-two-macs.md Step 1.4).

Health is polled constantly, so the two answers that start a Tailscale process (the tailnet name and who holds the
forward) are kept for `_TTL` seconds. Everything else is an environment or settings read.
"""
from __future__ import annotations

import os
import logging
import ssl
import threading
import time
from urllib.parse import urlparse

_TTL = 30.0  # ponytail: a fixed 30 s; a changed tailnet shows within it. Event-driven if a pane needs it sooner.
_cache: dict[str, tuple[float, object]] = {}
logger = logging.getLogger(__name__)


def _kept(key: str, ask):
    now = time.monotonic()
    hit = _cache.get(key)
    if hit and now - hit[0] < _TTL:
        return hit[1]
    value = ask()
    _cache[key] = (now, value)
    return value


def _certificate_names() -> list[str]:
    """The names the serving certificate carries, or [] when there is none or it cannot be read."""
    path = (os.environ.get("FICHERO_TLS_CERTFILE") or "").strip()
    if not path:
        return []
    try:
        from cryptography import x509

        with open(path, "rb") as handle:
            cert = x509.load_pem_x509_certificate(handle.read())
        san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        return [str(name.value) for name in san]
    except Exception:  # noqa: BLE001 -- health must answer; an unreadable certificate is "no names"
        return []


def _facts():
    """What the rows and the health block both read: sharing on, the listeners, the forward, the tailnet name."""
    from fichero_server.security import bind_host, tailscale_serve

    port = bind_host.listen_port()
    lan_host = (os.environ.get("FICHERO_LAN_HOST") or "").strip()
    on = tailscale_serve.sharing_on()
    forward = _kept("forward", lambda: tailscale_serve.forward_state(port))
    tailnet = _kept("tailnet", lambda: tailscale_serve.detected_tailnet_url() or "") if on else ""
    listeners = [f"127.0.0.1:{port}"] + ([f"{lan_host}:{port}"] if lan_host else [])
    return port, lan_host, on, forward, tailnet, listeners


def _tailnet_reason(forward: str, port: int) -> str | None:
    from fichero_server.security import tailscale_serve

    if forward == "ours":
        return None
    if forward == "foreign":
        conflict = tailscale_serve.forward_conflict(port)
        if conflict:
            return (f"Port {port} on your tailnet already goes to {conflict['holds']}, not to Fichero. "
                    f"Run `{conflict['free_with']}`, then turn Sharing off and on.")
        return f"Port {port} on your tailnet goes to another service, not to Fichero."
    if forward == "unknown":
        return "This engine could not ask Tailscale whether it forwards to Fichero (a sandboxed build cannot run its command)."
    return "The Tailscale forward is not made yet: turn Sharing off and on."


def address_rows(facts=None) -> list:
    """Every address this Mac can be reached at, in the order to try (`sharing.address-choice`): the tailnet name when its
    forward is Fichero's own, then the `.local` name, then the LAN IP; a tailnet row that cannot work goes last with why.
    Never loopback. The host cannot see client isolation, so a `.local` or IP row says "listening", never "works"."""
    from fichero_server.api.transport_diagnostics import tcp_listeners
    from fichero_server.models import SharingAddress
    from fichero_server.security import bind_host

    port, lan_host, on, forward, tailnet, _ = facts or _facts()
    if not on:
        return []
    try:
        lan_ip = bind_host.primary_lan_ip() or ""
    except OSError:
        lan_ip = ""
    public = (os.environ.get("FICHERO_PUBLIC_BASE_URL") or "").strip()
    public_host = urlparse(public).hostname or ""

    first: list[SharingAddress] = []
    last: list[SharingAddress] = []
    if tailnet:
        host = urlparse(tailnet).hostname or tailnet
        reason = _tailnet_reason(forward, port)
        row = SharingAddress(kind="tailnet", url=tailnet, listening=forward == "ours", reason=reason,
                             label=f"Tailscale, {host}: works from anywhere your Tailscale is on")
        (first if reason is None else last).append(row)
    if public and not public_host.endswith(".ts.net"):
        local = public_host.endswith(".local")
        first.append(SharingAddress(
            kind="local-name" if local else "lan", url=public, listening=bool(lan_host),
            label=f"This network, {public_host}: works only on the same network, when it lets Macs find each other"))
    if lan_ip:
        bound = tcp_listeners() or []  # the addresses really bound, not the name asked for (t73)
        first.append(SharingAddress(kind="lan", url=f"https://{lan_ip}:{port}", listening=lan_host == lan_ip or lan_ip in bound,
                                    label=f"This network, {lan_ip}: works only on the same network"))
    rows, seen = [], set()
    for row in first + last:
        if row.url not in seen:
            seen.add(row.url)
            rows.append(row)
    return rows


ADDRESS_CHANGED = "This Mac's network address changed. Turn Sharing off and on."


def address_changed(lan_host: str) -> str | None:
    """The listener is bound to one LAN address, not a wildcard (`sharing.listener-is-lan-only-not-wildcard`), so a DHCP
    renewal or a Wi-Fi/Ethernet switch leaves it on a dead one. The sentence when the Mac's address is no longer the one
    bound, else None. Not asked when the Mac has no network now: that is offline, not a change.
    ponytail: reports the change and does not rebind the live socket; the person turns Sharing off and on. Rebind in place
    if that proves too much to ask."""
    import ipaddress

    from fichero_server.api.transport_diagnostics import tcp_listeners
    from fichero_server.security import bind_host

    if not lan_host:
        return None
    # Compare with the ADDRESS bound, never the name asked for (t73): the app names the LAN slot by its `.local` name, and
    # a name never equals an IP, so every health check said "changed" and the app restarted its engine every minute.
    bound = [a for a in (tcp_listeners() or []) if not (a.startswith("127.") or a in ("::1", "localhost"))]
    if not bound:
        try:
            ipaddress.ip_address(lan_host)
        except ValueError:
            return None  # a name, and nothing recorded as bound: nothing to compare
        bound = [lan_host]
    try:
        now = bind_host.primary_lan_ip()
    except OSError:
        return None
    return ADDRESS_CHANGED if now and now not in bound else None


def engine_key_exchange() -> tuple[str, bool]:
    """(the engine's OpenSSL version, whether it has ML-KEM). ML-KEM and so X25519MLKEM768 arrive in OpenSSL 3.5."""
    info = ssl.OPENSSL_VERSION_INFO
    return f"{info[0]}.{info[1]}.{info[2]}", info[:2] >= (3, 5)


def sharing_report(app_db):
    from fichero_server.models import SharingHealth
    from fichero_server.security.multiuser import multiuser_enabled

    facts = _facts()
    _, lan_host, on, forward, _, listeners = facts
    engine_openssl, hybrid = engine_key_exchange()
    return SharingHealth(
        on=on,
        listeners=listeners,
        addresses=address_rows(facts),
        certificate_names=_certificate_names(),
        address_changed=address_changed(lan_host) if on else None,
        tailnet_forward=forward,
        multiuser=multiuser_enabled(),
        paired_devices=sum(1 for d in app_db.list_devices() if not d.revoked),
        engine_openssl=engine_openssl,
        engine_hybrid_key_exchange_available=hybrid,
    )


# --- the block `GET /api/health` serves (#8258) ------------------------------------------------------------------
# Health answers on the event loop and the app polls it from the first second. Building the block opens the app
# database and may run two `tailscale` processes (20 s each), so health serves the last reading and a background
# thread takes the next one. The very first answer, before any reading, says what the environment says (sharing on or
# off, the loopback listener) and nothing it would have to ask a database or Tailscale for.

_BLOCK_TTL = 5.0  # ponytail: a fixed 5 s between readings; a settings change shows within it plus one poll.
_block: tuple[float, object] | None = None
_reading = threading.Lock()
_scheduled = threading.Event()  # a reading is queued or running: one at a time, however fast health is polled


def _starting_block():
    from fichero_server.models import SharingHealth
    from fichero_server.security import bind_host, tailscale_serve

    lan_host = (os.environ.get("FICHERO_LAN_HOST") or "").strip()
    port = bind_host.listen_port()
    engine_openssl, hybrid = engine_key_exchange()
    return SharingHealth(
        on=tailscale_serve.sharing_on(),
        listeners=[f"127.0.0.1:{port}"] + ([f"{lan_host}:{port}"] if lan_host else []),
        addresses=[],
        certificate_names=[],
        tailnet_forward="unknown",  # not asked yet
        multiuser=False,  # the setting lives in the app database, which health does not open; the first reading says
        paired_devices=0,
        engine_openssl=engine_openssl,
        engine_hybrid_key_exchange_available=hybrid,
    )


def read_now() -> None:
    """Take a reading and keep it: opens the app database and may run Tailscale, so never on the event loop."""
    global _block
    from fichero_server.db.app import get_app_db  # lazy: app-import budget (#3950)

    with _reading:
        _block = (time.monotonic(), sharing_report(get_app_db()))


def _read_quietly() -> None:
    try:
        read_now()
    except Exception:  # noqa: BLE001 -- a failed reading keeps the last one; the next poll tries again
        logger.warning("sharing health reading failed", exc_info=True)
    finally:
        _scheduled.clear()


def health_block():
    """The `sharing` block health serves: the last reading, or the environment's own answer before the first.
    A reading older than `_BLOCK_TTL` starts the next one in the background and is served meanwhile."""
    held = _block
    if (held is None or time.monotonic() - held[0] >= _BLOCK_TTL) and not _scheduled.is_set():
        _scheduled.set()
        threading.Thread(target=_read_quietly, name="sharing-health", daemon=True).start()
    return held[1] if held else _starting_block()
