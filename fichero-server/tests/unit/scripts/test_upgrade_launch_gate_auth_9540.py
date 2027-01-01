"""#9540: the gate's engine is started with a shared-secret token and every backlog request carries it as a Bearer."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import upgrade_launch_gate as gate  # noqa: E402


def test_the_gate_starts_its_engine_with_a_bootstrap_token_it_keeps(tmp_path, monkeypatch):
    seen = {}

    class Popen:
        def __init__(self, cmd, env, **_):
            seen["env"] = env

    monkeypatch.setattr(gate.subprocess, "Popen", Popen)
    monkeypatch.setattr(gate, "_install_hooks", lambda: None)
    ep = gate._start("src", tmp_path / "home", str(tmp_path / "s.sock"), tmp_path / "log")
    assert ep.token and seen["env"]["FICHERO_BOOTSTRAP_TOKEN"] == ep.token


def test_the_backlog_headers_carry_the_engines_token_as_a_bearer():
    assert gate._auth_headers("tok", Path("/x/Backlog.fichero")) == {
        "X-Fichero-Library-Path": "/x/Backlog.fichero",
        "Authorization": "Bearer tok",
    }
