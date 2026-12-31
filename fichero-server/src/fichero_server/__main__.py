"""
Fichero Backend Entry Point

Starts the FastAPI backend server for Briefcase.
Defaults to dev hot-reload when running from a Briefcase dev bundle, and
defaults to production behavior otherwise.
"""

from __future__ import annotations

import argparse
import errno
import logging
import os
import pathlib
import signal
import socket
import sys
import threading
import time
import faulthandler
import tracemalloc
import warnings

from fichero_server.security.bind_host import listen_port, port_in_use_message, resolve_bind_host
from fichero_server.security.bind_host import private_interface_ips as _private_interface_ips
from fichero_server.security.bind_host import tailscale_interface_ips as _tailscale_interface_ips
from fichero_server.security.bind_host import resolve_lan_bind_host
from fichero_server.security.bind_host import primary_lan_ip as _primary_lan_ip
from fichero_server.security.security_scoped_access import activate_library_bookmarks
from fichero_server.security.remote_access_tls import (
    material_manifest_json,
    prepare_remote_access_tls,
    uvicorn_ssl_kwargs_from_env,
)

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
# A request URL (and anything in its query) is logged by these at INFO: keep them at WARNING (#6696).
for _noisy in ("httpx", "httpcore"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Engine launch timeline (Daniel, 2026-09-01: "launch is still slower than I
# would like"). The app's own LaunchProfile can only see the engine as one
# opaque gap between "engine process launched" and "engine bound" — which on a
# cold start is the single biggest interval in the whole launch. These stamps
# split that gap open, and land in the engine log the app already captures, so
# a slow launch can be attributed without attaching a profiler.
#
# The epoch is this module's import, i.e. as close to interpreter start as our
# own code can observe; the interpreter+site run-up before it is the difference
# between the app's "engine process launched" stamp and our first line.
# ---------------------------------------------------------------------------
_LAUNCH_EPOCH = time.monotonic()


#: How long uvicorn keeps an idle connection open: four of the app's five-second health probes, so a pooled connection is not
#: closed between two probes (`engine.health.probe-survives-a-closed-keep-alive`, #6372). uvicorn's own default is 5 s.
KEEP_ALIVE_SECONDS = 20


def _stamp(label: str) -> None:
    """One line on the engine's launch timeline, in ms since module import."""
    logger.info("engine-launch: %s @ %.0fms", label, (time.monotonic() - _LAUNCH_EPOCH) * 1000)


def _app_db_for_listener():
    from fichero_server.db.app import get_app_db  # lazy: app-import budget (#3950)

    return get_app_db()


def _listener_hosts(bind_host: str, app_db=None) -> list[str]:  # noqa: ARG001 -- the app db no longer gates the listener
    """Sharing on listens on this network: the loopback port, the LAN address the app named (`FICHERO_LAN_HOST`), and
    every private interface address of this Mac, so another Mac reaches it over the Thunderbolt bridge (#6383, owner
    ruling 2026-11-07, extends #5897), and this Mac's Tailscale address (100.64/10, #6746) so a tailnet device reaches it
    directly. There is no separate "This network" switch. Never 0.0.0.0, never a public address beyond the one named."""
    lan_host = resolve_lan_bind_host()
    if lan_host is None:
        return [bind_host]
    return list(dict.fromkeys([bind_host, lan_host, *_private_interface_ips(), *_tailscale_interface_ips()]))


def _new_tailscale_hosts(bound: set[str]) -> list[str]:
    """Tailscale addresses this Mac has now that no listener holds (#6746): Tailscale can connect after the server started."""
    return [a for a in _tailscale_interface_ips() if a not in bound]


def _tailscale_watch_wanted() -> bool:
    """The watcher runs only when the launch set was more than loopback (a named LAN host, i.e. Sharing on): a loopback-only
    server never binds a tailnet address, now or later."""
    return resolve_lan_bind_host() is not None


def _watch_tailscale_address(bound: set[str], port: int, make_server, interval: float = 15.0) -> None:
    """Bind and serve a Tailscale address that appears after launch; one thread, one extra server per new address."""
    failed: set[str] = set()
    while True:
        time.sleep(interval)
        for host in _new_tailscale_hosts(bound | failed):
            try:
                sock = _bind_listener_socket(host, port)
            except OSError as exc:
                failed.add(host)  # logged once, not every interval
                logger.error("Sharing listener could NOT bind the Tailscale address %s:%d (%s).", host, port, exc)
                continue
            bound.add(host)
            threading.Thread(target=make_server().run, kwargs={"sockets": [sock]},
                             name=f"fichero-tcp-tls-{host}", daemon=True).start()
            logger.info("Sharing listener: bound the Tailscale address %s:%d", host, port)


def _slot_address(host: str, bind_host: str, port: int) -> str | None:
    """The address to bind for one listener slot. Inside the sandbox the machine's own Bonjour name resolves to
    LOOPBACK, so a bind-by-name collided with our own first socket (EADDRINUSE, 2026-08-27): a LAN slot that resolves to
    nothing or to loopback gets the real interface IP instead."""
    try:
        addr = socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_STREAM)[0][4][0]
    except socket.gaierror:
        addr = None
    if host != bind_host and (addr is None or addr.startswith("127.")):
        try:
            return _primary_lan_ip()
        except OSError as exc:
            logger.error("Sharing LAN listener skipped: %s unusable and the LAN IP could not be determined (%s).", host, exc)
            return None
    if addr is None:
        logger.error("Sharing listener skipped: %s does not resolve.", host)
    return addr


def _bind_sharing_listeners(hosts: list[str], bind_host: str, port: int, *, bind=None, retries: int = 4,
                            wait: float = 0.5) -> list[socket.socket]:
    """Bind each Sharing listener slot ON ITS OWN (t52, live 2026-11-06): one slot that fails never drops the others, so
    a LAN address the Mac no longer has leaves the loopback port up for Tailscale, the CLI and MCP. A port still held
    by the engine this one replaces (a Sharing toggle restarts it) is tried again for ~2 s; a LAN address the Mac no
    longer has is replaced by the address it has now, so the listener follows the network."""
    bind = bind or _bind_listener_socket
    sockets: list[socket.socket] = []
    for host in hosts:
        addr = _slot_address(host, bind_host, port)
        for attempt in range(retries + 1):
            if addr is None or addr in {s.getsockname()[0] for s in sockets}:
                break
            try:
                sockets.append(bind(addr, port))
                logger.info("Sharing listener: bound %s (%s):%d", addr, host, port)
                break
            except OSError as exc:
                if exc.errno == errno.EADDRNOTAVAIL and host != bind_host:
                    try:
                        current = _primary_lan_ip()
                    except OSError:
                        current = None
                    if current and current != addr:
                        logger.info("Sharing listener: %s is no longer this Mac's address; binding %s", addr, current)
                        addr = current
                        continue
                if exc.errno == errno.EADDRINUSE and attempt < retries:
                    time.sleep(wait)
                    continue
                logger.error("Sharing listener could NOT bind %s (%s):%d (%s); the other listeners stay up.",
                             addr, host, port, exc)
                break
    return sockets


def _port_held_line(bind_host: str, port: int) -> str | None:
    """The log line when something already answers on the port (`sharing.stale-server-holding-the-port`), else None.
    The first words are the line the harness reads; the rest is the sentence the app shows."""
    family = socket.AF_INET6 if ":" in bind_host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        if sock.connect_ex((bind_host, port)) == 0:
            return f"Port {port} is already in use on {bind_host}. {port_in_use_message(port)}"
    return None


def _bind_listener_socket(host: str, port: int) -> socket.socket:
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    sock = socket.socket(family, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind((host, port))
    sock.listen(socket.SOMAXCONN)
    sock.setblocking(False)
    return sock


def _bind_uds_socket(uds_path: str) -> socket.socket:
    """Bind a Unix-domain stream socket, reclaiming a stale path first -- never a live one.

    A stale socket file left behind by a crashed engine makes ``bind()`` fail
    with ``EADDRINUSE`` and blocks respawn, so it is reclaimed. But an engine that
    is still LIVE on the path is never unlinked: that was two engines on one
    socket (2026-09-28). `claim_uds_path` refuses, naming it, and this exits.
    """
    from fichero_server.api.uds_claim import EngineAlreadyServing, claim_uds_path, note_bound_by_this_process

    try:
        claim_uds_path(uds_path)
    except EngineAlreadyServing as refusal:
        raise SystemExit(str(refusal)) from refusal
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    sock.bind(uds_path)
    os.chmod(uds_path, 0o600)  # the owner only, whatever the umask (#6704)
    note_bound_by_this_process(uds_path)
    sock.listen(socket.SOMAXCONN)
    sock.setblocking(False)
    return sock


def _release_uds_path(uds_path: str, bound_inode: int) -> None:
    """Unlink the socket file on exit only if it is still the one this engine bound: another
    engine may have taken the path since, and its live socket is not ours to remove."""
    try:
        if os.stat(uds_path).st_ino == bound_inode:
            pathlib.Path(uds_path).unlink(missing_ok=True)
    except FileNotFoundError:
        pass


def _ignore_sigpipe() -> None:
    """Ignore SIGPIPE so a write to a hung-up client raises, not signals-kill.

    When the host app closes the Unix-domain (or TCP) socket after a request —
    e.g. it cancels a readiness probe, or tears down a connection right after a
    401 — uvicorn may still be mid-write to that peer. With SIGPIPE at its
    default disposition (SIG_DFL, which terminates the process), that write
    delivers SIGPIPE and the engine dies. The Swift terminationHandler then
    reads ``terminationStatus == 13`` and reports it as "code 13", and the
    crash-restart path trips the "start already in flight" guard (#3108) —
    the whole stuck-on-launch cascade starts from one dropped write.

    Setting SIG_IGN makes the kernel return ``EPIPE`` from the write instead,
    which Python surfaces as ``BrokenPipeError`` — caught and logged by uvicorn
    as a normal client-disconnect, leaving the engine alive. CPython usually
    installs this at interpreter start, but we set it explicitly and defensively
    here: the disposition can be inherited/reset across the Briefcase launch
    wrapper, and this path is the one that actually serves sockets. We force the
    stdlib asyncio loop (never uvloop) below, so nothing re-installs SIG_DFL
    after this.
    """
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_IGN)


def _seed_mimetypes_from_builtins() -> None:
    """Load the mimetypes registry WITHOUT touching the filesystem.

    The sandbox denies /etc/apache2/mime.types; emptying ``knownfiles``
    before ``init()`` is the only public way to skip every file read —
    ``init(files=[])`` appends to the list and still reads them.
    """
    import mimetypes

    mimetypes.knownfiles = []
    mimetypes.init()


def _env_flag(name: str, default: bool = False) -> bool:
    """Parse a boolean env var with common truthy values."""
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _say_why_on_exit(server) -> None:
    """The signal that stops `server` is kept for the "Engine exiting" line the teardown writes (#6532). uvicorn raises a
    caught SIGTERM again once it has stopped, so nothing after `run()` can write it."""
    uvicorns_handler = server.handle_exit

    def noting(sig, frame) -> None:
        from fichero_server.core import engine_log

        engine_log.note_exit_reason(signal.Signals(sig).name)
        uvicorns_handler(sig, frame)

    server.handle_exit = noting


def _serve(run) -> None:
    """Run the server; one that raises is one "Engine exiting: crash" line (#6532), and the error still rises."""
    try:
        run()
    except KeyboardInterrupt:
        logger.info("Backend shutting down...")
    except Exception as e:
        logger.error("Engine exiting: crash: %r", e)
        raise


def _reload_enabled() -> bool:
    """#4381: reload is OPT-IN (FICHERO_BACKEND_RELOAD=1), never inferred.

    It used to default ON for any Briefcase dev bundle — and the dev engine's
    source dir was the very tree the manager merges lane branches into, so
    every merge tripped uvicorn's watcher and restarted the engine mid-session.
    That surfaced to the user as sign-in failures and dropped SSE streams, and
    masked #4379's real defect for an evening. Reload exists for
    editing-the-engine-while-it-runs; a live-testing session is not that, so
    the launch profile must ASK for it rather than inherit a developer default.
    FICHERO_BACKEND_STABLE_MODE=1 still forces it off, overriding everything.
    """
    if _env_flag("FICHERO_BACKEND_STABLE_MODE", default=False):
        return False
    return _env_flag("FICHERO_BACKEND_RELOAD", default=False)



class _QuietSteadyStateAccessLog(logging.Filter):
    NOISY_PREFIXES = (
        "/api/health",
        "/api/registry",
        "/api/activity/stream",
        "/api/activity/jobs",  # the app's activity display polls it on a timer (#5237)
        "/api/ingest/status/",
        "/api/storage/thumbnail/",
        "/api/storage/display/",
    )

    def filter(self, record: logging.LogRecord) -> bool:
        # uvicorn access records: args = (client, method, path, http, status)
        try:
            path, status = record.args[2], record.args[4]
        except (TypeError, IndexError):
            return True
        if not isinstance(status, int) or not 200 <= status < 300:
            return True
        return not any(str(path).startswith(p) for p in self.NOISY_PREFIXES)


_RUN_MODULE_WHITELIST = {"fichero_cli", "fichero_mcp.server"}


def main(argv: list[str] | None = None):
    """Start the Fichero API backend server; with torch loaded it leaves by `fast_exit.leave` (#5929), so torch's exit-time
    destructor cannot abort a finished engine. An uncaught error takes the ordinary exit (its traceback prints, status 1)."""
    status, said = 0, None
    try:
        return _main(argv)
    except SystemExit as exit_:
        status = exit_.code if isinstance(exit_.code, int) else (0 if exit_.code is None else 1)
        said = exit_.code if isinstance(exit_.code, str) else None  # what Python's own exit prints; leave prints it
        raise
    except BaseException:
        status = None  # an uncaught error: no fast exit, the interpreter prints it
        raise
    finally:
        if status is not None and "pytest" not in sys.modules:  # a test calls main() in-process: never exit the runner
            from fichero_server.core.fast_exit import leave

            leave(status, said)


def _main(argv: list[str] | None = None):
    _stamp("main() entry")
    # The interpreter's own start-up, before any line of ours (#5228): the app stamps the wall
    # clock it spawned us at, so the run-up is a number rather than a guess.
    spawned_at = os.environ.get("FICHERO_SPAWNED_AT")
    if spawned_at:
        try:
            logger.info("engine-launch: interpreter start-up took %.0fms (spawn -> main)", (time.time() - float(spawned_at)) * 1000)
        except ValueError:
            pass

    # The installed command-line tools (Fichero ▸ Install Command-Line
    # Tools…, 2026-08-27) exec THIS binary with FICHERO_RUN_MODULE set:
    # one signed, sandbox-inherited launcher serves the engine (default),
    # the fichero CLI, and the MCP server. Whitelisted — fail loud on
    # anything else rather than becoming an arbitrary-module runner.
    run_module = (os.environ.get("FICHERO_RUN_MODULE") or "").strip()
    if run_module:
        if run_module not in _RUN_MODULE_WHITELIST:
            raise SystemExit(
                f"FICHERO_RUN_MODULE={run_module!r} is not a Fichero surface "
                f"(allowed: {sorted(_RUN_MODULE_WHITELIST)})."
            )
        import runpy

        sys.argv[0] = run_module
        runpy.run_module(run_module, run_name="__main__")
        return

    # The search embedder's worker is forked from a seed made NOW, before any thread of ours exists (#6237).
    from fichero_server.db import embed_process

    engine_log_path = (os.environ.get("FICHERO_ENGINE_LOG_PATH") or "").strip()
    if engine_log_path:
        # The app captures our stdout/stderr into this file: bound it ourselves (engine.log-rotates-by-size). Rotate
        # before the seed so it inherits the fresh descriptors; the watcher thread only after it (#6237).
        from fichero_server.core import engine_log

        engine_log.rotate_and_prune(pathlib.Path(engine_log_path))
    embed_process.start_seed()
    if engine_log_path:
        engine_log.start_watch(pathlib.Path(engine_log_path))

    # Survive a client that hangs up mid-write (readiness probe cancel, a
    # connection closed right after a 401) instead of dying with SIGPIPE. Set
    # before anything binds a socket. See _ignore_sigpipe for the full cascade.
    _ignore_sigpipe()

    parser = argparse.ArgumentParser(add_help=True)
    parser.add_argument("--prepare-local-access", action="store_true")
    parser.add_argument("--launch-secret-stdin", action="store_true", help="read the per-launch secret from one line of stdin")
    parser.add_argument("--prepare-remote-access", action="store_true")
    parser.add_argument("--public-base-url")
    parser.add_argument("--remote-access-dir")
    args, _remaining = parser.parse_known_args(argv)
    if args.launch_secret_stdin:
        from fichero_server.security import launch_secret

        launch_secret.read_from_stream(sys.stdin)

    if args.prepare_local_access:
        subject_alt_hosts = []
        lan_host = (os.environ.get("FICHERO_LAN_HOST") or "").strip()
        if lan_host:
            subject_alt_hosts.append(lan_host)
        material = prepare_remote_access_tls(
            "https://127.0.0.1:8765",
            storage_root=args.remote_access_dir,
            allow_loopback=True,
            subject_alt_hosts=subject_alt_hosts,
        )
        sys.stdout.write(material_manifest_json(material))
        sys.stdout.write("\n")
        return

    if args.prepare_remote_access:
        if not args.public_base_url:
            raise SystemExit("--public-base-url is required for --prepare-remote-access")
        material = prepare_remote_access_tls(
            args.public_base_url,
            storage_root=args.remote_access_dir,
            # The same identity is served on loopback (the spawn persists a
            # loopback pin for it, #2611), so the cert must NAME loopback or
            # every standard-verifying local client — the CLI, the MCP
            # server — fails hostname verification (found live 2026-08-27).
            subject_alt_hosts=["127.0.0.1", "localhost"],
        )
        sys.stdout.write(material_manifest_json(material))
        sys.stdout.write("\n")
        return

    # Disable tokenizers parallelism (avoids fork warnings)
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ["FICHERO_GATE_MULTIUSER_ENV"] = "1"  # assigned, never defaulted: an inherited value cannot turn the engine's own gate off (#5908)

    # Seed the mimetypes registry from built-ins only. Its lazy init() reads
    # /etc/apache2/mime.types, which the app sandbox DENIES — so the first
    # FileResponse (a rendition download) 500'd with PermissionError instead
    # of serving the file (found live 2026-08-27). NOTE: init(files=[]) does
    # NOT do this — CPython APPENDS the argument to knownfiles, so that form
    # still read /etc and CRASHED the engine at boot (also found live,
    # 2026-08-27, the hard way). The list itself must be emptied.
    _seed_mimetypes_from_builtins()

    # Faulthandler ON by default (2026-08-09): a native fault in fitz /
    # pdfium / ONNX / the ObjC bridge previously left NOTHING in engine.log —
    # a whole day of 'the backend crashed' with no traceback. A C-level stack
    # on SIGSEGV is worth infinitely more than clean logs; opt OUT with
    # FICHERO_BACKEND_FAULTHANDLER=0 when clean logs truly matter.
    fault_enabled = _env_flag("FICHERO_BACKEND_FAULTHANDLER", default=True)
    if fault_enabled:
        if not faulthandler.is_enabled():
            faulthandler.enable(all_threads=True)
        logger.info("Faulthandler: ENABLED")
    else:
        # If the parent process enabled it globally (e.g., PYTHONFAULTHANDLER=1), disable for clean logs.
        if faulthandler.is_enabled():
            faulthandler.disable()
            logger.info("Faulthandler: DISABLED")
    # Keep asyncio debug noise off by default; opt in with FICHERO_ASYNCIO_DEBUG=1.
    if _env_flag("FICHERO_ASYNCIO_DEBUG", default=False):
        os.environ["PYTHONASYNCIODEBUG"] = "1"
        logger.info("Asyncio debug: ENABLED")
    else:
        # Important: remove the var entirely; setting "0" still enables debug in some runtimes.
        os.environ.pop("PYTHONASYNCIODEBUG", None)
        # Suppress asyncio "Executing <Task ... took ...>" warning spam in normal runs.
        logging.getLogger("asyncio").setLevel(logging.ERROR)

    # Import uvicorn
    import uvicorn

    # ------------------------------------------------------------------
    # Access-log hygiene (Daniel, 2026-08-10: "it pollutes our log every
    # 2 seconds"). The heartbeat traffic — health probes, registry polls,
    # SSE (re)subscribes, ingest-status polls, thumbnail/display fetches —
    # is content-free at 2xx: the interesting event is a FAILURE or an
    # endpoint outside this steady-state set. Filter those lines out of
    # uvicorn's access logger; every non-2xx and every other route still
    # logs. This is display hygiene only — app-level loggers are untouched.
    # ------------------------------------------------------------------
    logging.getLogger("uvicorn.access").addFilter(_QuietSteadyStateAccessLog())


    reload_enabled = _reload_enabled()
    src_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

    # Enable traceback allocation context for ResourceWarning in dev mode.
    trace_enabled = _env_flag(
        "FICHERO_BACKEND_TRACEMALLOC",
        default=False,
    )
    if trace_enabled and not tracemalloc.is_tracing():
        tracemalloc.start(25)
        warnings.simplefilter("default", ResourceWarning)
        logger.info("Tracemalloc: ENABLED (ResourceWarning traces active)")

    # Sandboxed (Mac App Store) engine: the app hands us security-scoped bookmarks
    # for the user's libraries, because a dynamic Powerbox grant does NOT inherit
    # into a child process (#3747). Resolve them BEFORE anything opens a DuckDB
    # file — a plain open() on ~/Documents would be denied. A no-op when the env
    # var is unset, i.e. every non-sandboxed (DMG) run.
    #
    # On a thread, beside the app import rather than before it (#5228): resolving each bookmark
    # is a round trip to the system (0.33 s for six, measured) while the import is CPU work, and
    # importing the app opens no library. Joined before anything serves -- the lifespan is what
    # opens DuckDB files.
    _stamp("uvicorn imported, faulthandler set")
    bookmarks = threading.Thread(target=activate_library_bookmarks, name="library-bookmarks", daemon=True)
    bookmarks.start()

    def _bookmarks_activated() -> None:
        bookmarks.join()
        _stamp("library bookmarks activated")

    # UDS transport (additive, env-driven): when FICHERO_UDS_PATH is set, bind a
    # plaintext Unix-domain socket instead of TCP — no port, no TLS, no network
    # listener. TLS stays MANDATORY on the TCP path (below); the TCP-port
    # preflight is skipped here because there is no port. Auth trusts UDS via the
    # transport marker stamped by the wrapped app (fichero_server.api.uds_transport).
    uds_path = (os.environ.get("FICHERO_UDS_PATH") or "").strip()
    if uds_path:
        _stamp("importing FastAPI app (UDS)")
        from fichero_server.api.uds_peer import peer_aware_http_protocol
        from fichero_server.api.uds_transport import app as uds_app

        _stamp("FastAPI app imported")
        _bookmarks_activated()

        uds_kwargs = dict(
            app=uds_app,
            workers=1,
            timeout_keep_alive=KEEP_ALIVE_SECONDS,
            log_level="info",
            loop="asyncio",
            ws="websockets-sansio",
            # Reads the peer's credentials per connection for the local-client routes (multiuser, slice 6b).
            http=peer_aware_http_protocol(),
            # The app's SSE clients (activity/change streams) hold their
            # connections open across shutdown, and uvicorn's default is to
            # wait for them INDEFINITELY — so every quit blew through the
            # supervising app's 2s SIGTERM window and ended in SIGKILL
            # (#4291, live all day 2026-08-08). One second is enough for any
            # genuine in-flight response; lingering streams are force-closed.
            timeout_graceful_shutdown=1,
        )
        logger.info("Starting Fichero Backend (UDS transport)")
        logger.info("Server will listen on unix:%s (no TCP port, no TLS)", uds_path)
        from fichero_server.api.transport_diagnostics import note_tcp_listeners

        note_tcp_listeners([])  # socket only until the sharing listener below binds and records its addresses (#9434)

        # Sharing / CLI / MCP (Daniel, 2026-08-27): when the app's Sharing
        # toggle is ON it sets FICHERO_TCP_TLS_ALSO=1, and the engine binds
        # the TCP+TLS listener IN ADDITION to the UDS socket — the same
        # tcp_transport app, host, and TLS material a start_fichero_server.sh engine
        # serves. UDS stays the app's private path; HTTPS serves the CLI, the
        # MCP server, and paired devices. Toggle OFF (no flag) = UDS-only,
        # app-private, exactly as before.
        if os.environ.get("FICHERO_TCP_TLS_ALSO") == "1":
            ssl_kwargs = uvicorn_ssl_kwargs_from_env()
            if "ssl_certfile" not in ssl_kwargs:
                # Fail loud: the flag is an explicit request for a network
                # listener; serving it plaintext or silently skipping it are
                # both worse than refusing to start.
                raise SystemExit(
                    "FICHERO_TCP_TLS_ALSO=1 requires FICHERO_TLS_CERTFILE/"
                    "FICHERO_TLS_KEYFILE — refusing a plaintext TCP listener."
                )
            tcp_bind_host = resolve_bind_host()
            tcp_hosts = _listener_hosts(tcp_bind_host, _app_db_for_listener())
            # 8765 is the product port; a dev or test engine may choose another (#5895).
            tcp_port = listen_port()
            tcp_sockets = _bind_sharing_listeners(tcp_hosts, tcp_bind_host, tcp_port)
            from fichero_server.api.transport_diagnostics import note_tcp_listeners

            note_tcp_listeners([s.getsockname()[0] for s in tcp_sockets])  # what a pairing link may name (#5736)
            if tcp_sockets:
                tcp_kwargs = dict(
                    app="fichero_server.api.tcp_transport:app",
                    workers=1,
                    timeout_keep_alive=KEEP_ALIVE_SECONDS,
                    log_level="info",
                    loop="asyncio",
                    ws="websockets-sansio",
                    timeout_graceful_shutdown=1,
                    # The UDS server owns the app lifespan; running it twice on
                    # the SAME app instance would double-start schedulers and
                    # background tasks.
                    lifespan="off",
                    **ssl_kwargs,
                )
                tcp_server = uvicorn.Server(uvicorn.Config(**tcp_kwargs))
                # uvicorn skips signal-handler install off the main thread; the
                # daemon thread dies with the process (the 1s UDS drain is the
                # graceful path). ponytail: no cross-server shutdown choreography
                # until something needs it.
                threading.Thread(
                    target=tcp_server.run,
                    kwargs={"sockets": tcp_sockets},
                    name="fichero-tcp-tls",
                    daemon=True,
                ).start()
                if _tailscale_watch_wanted():
                    threading.Thread(
                        target=_watch_tailscale_address,
                        args=({s.getsockname()[0] for s in tcp_sockets}, tcp_port,
                              lambda: uvicorn.Server(uvicorn.Config(**tcp_kwargs))),
                        name="fichero-tailscale-watch",
                        daemon=True,
                    ).start()
                logger.info(
                    "Sharing listener up: https on %s:%d (alongside unix:%s)",
                    ", ".join(tcp_hosts),
                    tcp_port,
                    uds_path,
                )

        uds_sock = _bind_uds_socket(uds_path)
        bound_inode = os.stat(uds_path).st_ino
        server = uvicorn.Server(uvicorn.Config(**uds_kwargs))
        _say_why_on_exit(server)
        try:
            # Last stamp before uvicorn takes the thread: everything after this
            # is lifespan startup, and the app's first successful /api/health
            # poll closes the interval from the other side.
            _stamp("serving on UDS — health can now answer")
            _serve(lambda: server.run(sockets=[uds_sock]))
        finally:
            uds_sock.close()
            _release_uds_path(uds_path, bound_inode)
        return

    _bookmarks_activated()
    bind_host = resolve_bind_host()
    listener_hosts = _listener_hosts(bind_host, _app_db_for_listener())

    port = listen_port()
    uvicorn_kwargs = dict(
        app="fichero_server.api.tcp_transport:app",
        host=bind_host,
        port=port,
        workers=1,
        timeout_keep_alive=KEEP_ALIVE_SECONDS,
        log_level="info",
        # Python 3.14 + uvloop can crash in asyncgen finalization paths.
        # Keep runtime stable by using the stdlib asyncio loop.
        # Force stdlib asyncio loop for stability with streaming + C extensions.
        loop="asyncio",
        ws="websockets-sansio",
        reload=reload_enabled,
        # Same 1s drain bound as the UDS transport above (#4291).
        timeout_graceful_shutdown=1,
    )
    if reload_enabled:
        # Limit reload scope to backend source to avoid whole-home scan noise.
        uvicorn_kwargs["reload_dirs"] = [src_dir]
    uvicorn_kwargs.update(uvicorn_ssl_kwargs_from_env())
    if len(listener_hosts) > 1 and "ssl_certfile" not in uvicorn_kwargs:
        raise SystemExit(
            "FICHERO_LAN_HOST requires TLS; set FICHERO_TLS_CERTFILE/FICHERO_TLS_KEYFILE."
        )
    if len(listener_hosts) > 1 and reload_enabled:
        raise SystemExit("FICHERO_LAN_HOST is not supported with reload enabled.")

    scheme = "https" if "ssl_certfile" in uvicorn_kwargs else "http"
    logger.info("Starting Fichero Backend (Briefcase bundle)")
    logger.info("Server will listen on %s://%s:%d", scheme, bind_host, port)
    if len(listener_hosts) > 1:
        logger.info("LAN TLS listener enabled on %s://%s:%d", scheme, listener_hosts[1], port)
    logger.info(
        "Hot-reload: %s",
        "ENABLED (dev mode)" if reload_enabled else "DISABLED (production mode)",
    )

    # Preflight port check avoids noisy socket ResourceWarning when bind fails.
    if held := _port_held_line(bind_host, port):
        logger.error("%s", held)
        return

    if len(listener_hosts) == 1:
        _serve(lambda: uvicorn.run(**uvicorn_kwargs))
        return

    sockets = [_bind_listener_socket(host, port) for host in listener_hosts]
    server = uvicorn.Server(uvicorn.Config(**uvicorn_kwargs))
    _say_why_on_exit(server)
    try:
        _serve(lambda: server.run(sockets=sockets))
    finally:
        for sock in sockets:
            sock.close()


if __name__ == "__main__":
    main()
