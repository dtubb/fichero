"""#2603, #5320: the engine publishes its loopback listener on the tailnet through Tailscale's
HTTPS, and only ever touches the forward it made.

The status shapes are the CLI's own, read on the MBP 2026-10-01 (tailscale 1.102): that Mac
already had an older HTTPS-on-443 proxy of the person's own, which must survive."""

from __future__ import annotations

import json
import subprocess

import pytest

from fichero_server.security import tailscale_serve as ts

PERSON_OWN_443 = {
    "TCP": {"443": {"HTTPS": True}},
    "Web": {"m.tail.ts.net:443": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:8765"}}}},
}


class FakeCli:
    """`tailscale serve` as far as the engine uses it: status, --bg --https=N, --https=N off,
    --tcp=N off. Shapes as `tailscale serve status --json` printed them on the Air 2026-10-01."""

    def __init__(self, status: dict) -> None:
        self.status = json.loads(json.dumps(status))
        self.calls: list[list[str]] = []

    def __call__(self, args: list[str]) -> subprocess.CompletedProcess[str]:
        self.calls.append(args[1:])
        tcp = self.status.setdefault("TCP", {})
        if args[1:] == ["serve", "status", "--json"]:
            return subprocess.CompletedProcess(args, 0, json.dumps(self.status), "")
        if args[1:3] == ["serve", "--bg"]:
            port = args[3].removeprefix("--https=")
            tcp[port] = {"HTTPS": True}
            self.status.setdefault("Web", {})[f"m.tail.ts.net:{port}"] = {
                "Handlers": {"/": {"Proxy": args[4]}}
            }
        elif args[2].startswith("--https=") and args[3] == "off":
            port = args[2].removeprefix("--https=")
            tcp.pop(port, None)
            self.status.get("Web", {}).pop(f"m.tail.ts.net:{port}", None)
        elif args[2].startswith("--tcp=") and args[3] == "off":
            tcp.pop(args[2].removeprefix("--tcp="), None)
        return subprocess.CompletedProcess(args, 0, "", "")


@pytest.fixture
def cli(monkeypatch):
    fake = FakeCli(PERSON_OWN_443)
    monkeypatch.setattr(ts, "_run", fake)
    monkeypatch.setattr(ts, "tailscale_cli", lambda: "tailscale")
    return fake


WANT = "https+insecure://127.0.0.1:8765"


def test_creates_the_forward_and_removes_only_it(cli) -> None:
    assert ts.ensure_forward(8765, "tailscale") is True
    assert cli.status["TCP"]["8765"] == {"HTTPS": True}
    assert ts.forward_target(cli.status, 8765) == WANT
    ts.remove_forward(8765, "tailscale")
    assert cli.status == PERSON_OWN_443  # the person's own 443 proxy is untouched


def test_the_forward_is_https_terminated_by_tailscale_not_raw_tcp(cli) -> None:
    """#5320: a raw TCP forward handed devices the engine's self-signed certificate (the app
    holds no pin for a .ts.net host, so it could not pair) and made every tailnet peer look
    like loopback. Tailscale must terminate TLS; the engine is proxied on loopback."""
    ts.ensure_forward(8765, "tailscale")
    made = [c for c in cli.calls if c[:2] == ["serve", "--bg"]]
    assert made == [["serve", "--bg", "--https=8765", WANT]]


def test_the_raw_forward_an_earlier_engine_made_is_replaced(cli) -> None:
    cli.status["TCP"]["8765"] = {"TCPForward": "127.0.0.1:8765"}
    assert ts.ensure_forward(8765, "tailscale") is True
    assert ["serve", "--tcp=8765", "off"] in cli.calls
    assert ts.forward_target(cli.status, 8765) == WANT


def test_an_existing_forward_to_us_is_reused_and_not_ours_to_remove(cli) -> None:
    ts.ensure_forward(8765, "tailscale")
    cli.calls.clear()
    assert ts.ensure_forward(8765, "tailscale") is False
    assert not any(c[:2] == ["serve", "--bg"] for c in cli.calls)


def test_a_port_serving_something_else_is_refused_not_replaced(cli) -> None:
    cli.status["TCP"]["8765"] = {"TCPForward": "127.0.0.1:9999"}
    with pytest.raises(RuntimeError, match="not replacing"):
        ts.ensure_forward(8765, "tailscale")
    assert cli.status["TCP"]["8765"] == {"TCPForward": "127.0.0.1:9999"}


def test_the_tailnet_url_comes_from_a_ts_net_sharing_address() -> None:
    """The app sets only FICHERO_PUBLIC_BASE_URL; pairing codes never carried the tailnet URL."""
    assert ts.tailnet_url({"FICHERO_PUBLIC_BASE_URL": "https://m.tail.ts.net:8765"}) == (
        "https://m.tail.ts.net:8765"
    )
    assert ts.tailnet_url({"FICHERO_PUBLIC_BASE_URL": "https://m.local:8765"}) == ""
    assert ts.tailnet_url({"FICHERO_TAILNET_URL": "https://x.ts.net"}) == "https://x.ts.net"


def test_the_cli_is_found_in_the_app_bundle_without_the_path_shim(monkeypatch) -> None:
    """The MBP has Tailscale.app but no /usr/local/bin/tailscale: status said not installed."""
    monkeypatch.setattr(ts.shutil, "which", lambda _name: None)
    monkeypatch.setattr(ts.os.path, "exists", lambda p: p == ts.APP_BUNDLE_CLI)
    assert ts.tailscale_cli() == ts.APP_BUNDLE_CLI


def test_any_engine_with_a_tls_listener_forwards_and_a_socket_only_one_does_not(cli) -> None:
    """#5320: the gate was the app-only FICHERO_TCP_TLS_ALSO flag, so an engine started by
    start_fichero_server.sh with a .ts.net address never forwarded. A TLS listener is the need."""
    import logging

    log = logging.getLogger("test")
    sharing = {"FICHERO_PUBLIC_BASE_URL": "https://m.tail.ts.net:8765"}
    assert ts.start_for_engine(sharing, log=log) is None  # socket only: nothing to publish
    assert ts.start_for_engine({**sharing, "FICHERO_TLS_CERTFILE": "/c.pem"}, log=log) == ("tailscale", 8765)


def _status_cli(payload: dict):
    return lambda args: subprocess.CompletedProcess(args, 0, json.dumps(payload), "")


def test_detected_tailnet_url_is_the_hosts_ts_net_name_when_tailscale_is_running():
    """#5318: the share sheet offers this address; stopped, logged out or missing offers nothing."""
    running = {"BackendState": "Running", "Self": {"DNSName": "Studio.tail1234.ts.net."}}
    assert ts.detected_tailnet_url("tailscale", run=_status_cli(running)) == "https://studio.tail1234.ts.net"
    stopped = {"BackendState": "Stopped", "Self": {"DNSName": "studio.tail1234.ts.net."}}
    assert ts.detected_tailnet_url("tailscale", run=_status_cli(stopped)) == ""
    assert ts.detected_tailnet_url("tailscale", run=_status_cli({"BackendState": "Running", "Self": {}})) == ""

    def broken(args):
        raise subprocess.CalledProcessError(1, args)

    assert ts.detected_tailnet_url("tailscale", run=broken) == ""


def test_a_uds_only_engine_never_forwards_to_a_port_it_does_not_bind(cli) -> None:
    """#5752: an engine on a socket without FICHERO_TCP_TLS_ALSO=1 binds no TCP port, so a forward
    to it gives every guest a 502. With the flag the TCP listener exists and the forward is made."""
    import logging

    log = logging.getLogger("test")
    sharing = {
        "FICHERO_PUBLIC_BASE_URL": "https://m.tail.ts.net:8765",
        "FICHERO_TLS_CERTFILE": "/c.pem",
        "FICHERO_UDS_PATH": "/tmp/f.sock",
    }
    assert ts.start_for_engine(sharing, log=log) is None
    assert ts.start_for_engine({**sharing, "FICHERO_TCP_TLS_ALSO": "1"}, log=log) == ("tailscale", 8765)


def test_the_engine_never_runs_tailscale_funnel_9441(cli) -> None:
    """`sharing.tailscale-never-funnel`: every call the module makes is `serve`, never `funnel`."""
    ts.ensure_forward(8765, "tailscale")
    ts.remove_forward(8765, "tailscale")
    assert cli.calls and all(c[0] == "serve" for c in cli.calls)
    source = open(ts.__file__, encoding="utf-8").read()
    assert '"funnel"' not in source and "'funnel'" not in source
