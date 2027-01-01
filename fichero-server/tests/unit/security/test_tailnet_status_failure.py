"""`sharing.share.link-not-held-by-tailnet-probe` (#9434): a failed `tailscale` probe is logged and answered "unknown";
it never raises into `/api/health`."""
from __future__ import annotations

import logging
import subprocess

from fichero_server.security import remote_backend, tailscale_serve


def _tailnet(monkeypatch):
    monkeypatch.setattr(tailscale_serve, "tailnet_url", lambda env: "https://m.tail.ts.net")
    monkeypatch.setattr(tailscale_serve, "tailscale_cli", lambda: "tailscale")


def test_a_probe_that_times_out_is_unknown_and_logged_once(monkeypatch, caplog):
    _tailnet(monkeypatch)

    def run(*a, **k):
        raise subprocess.TimeoutExpired(cmd="tailscale", timeout=5)

    monkeypatch.setattr(remote_backend.subprocess, "run", run)
    with caplog.at_level(logging.WARNING, logger=remote_backend.logger.name):
        status = remote_backend.build_remote_backend_status({"FICHERO_TAILNET_URL": "https://m.tail.ts.net"})
    assert status.tailnet_status == "unknown"
    assert len([r for r in caplog.records if "Tailnet" in r.getMessage()]) == 1


def test_a_probe_that_cannot_start_is_unknown(monkeypatch):
    _tailnet(monkeypatch)

    def run(*a, **k):
        raise PermissionError("sandbox")

    monkeypatch.setattr(remote_backend.subprocess, "run", run)
    assert remote_backend._tailnet_status({})[0] == "unknown"
