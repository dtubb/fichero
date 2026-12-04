"""builder.selftest (owner 2026-12-03: tests on the builder so we know it is working correctly): the landing machinery's rules,
each a bug seen on 2026-12-03. `builder selftest` runs this file."""
from __future__ import annotations

import subprocess
from dataclasses import replace

import pytest

from fichero_builder import check_tool, journal

CFG = check_tool.Config(swift_tests=("xb", "test"), build_remote="imac:~/g", build_remotes=("local", "localhost:~/g", "imac:~/g"),
                        local_fallback=True, build_tree="/nonexistent/tree")


def _row(out: str, ok: bool = True, **kw) -> dict:
    return {"ok": ok, "skipped": False, "results": [{"name": "test", "ok": ok, "exit_code": 0 if ok else 65, "stdout_tail": out, "stderr_tail": "", **kw}]}


GREEN = _row("Executed 3 tests, with 0 failures")
ONE = replace(CFG, build_remotes=("imac:~/g",))


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    return tmp_path


def _remote(monkeypatch, up, tried: list):
    def rb(root, cfg, cmd=(), name="build", reuse=True, timeout_s=None):
        tried.append(cfg.build_remote)
        return up(cfg.build_remote, cmd[-1]) if callable(up) else up.get(cfg.build_remote)
    monkeypatch.setattr(check_tool, "_remote_build", rb)


def test_a_swift_test_rung_runs_on_a_runner_never_on_this_mac_and_with_no_runner_is_not_run(state, monkeypatch):
    tried = []
    _remote(monkeypatch, {"imac:~/g": GREEN, "localhost:~/g": GREEN}, tried)
    r = check_tool.swift_tests(state, CFG)
    assert r["ok"] and tried == ["imac:~/g", "imac:~/g"], "neither `local` nor the localhost runner (the Pro) takes the Swift tests"
    tried.clear()
    r = check_tool.swift_tests(state, replace(CFG, build_remote="", build_remotes=("local",), local_fallback=False))
    assert r["not_run"] and not r["ok"] and tried == [], "no runner (and no [check].local_fallback): NOT RUN, never run here"


def test_the_probe_counts_a_fast_switched_background_session_of_the_ssh_user_as_usable(monkeypatch):
    out = {"text": b""}
    monkeypatch.setattr(check_tool, "_ssh", lambda host, script, t, stdin=None, probe=False: subprocess.CompletedProcess([], 0, out["text"], b""))
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 1\n"
    row = check_tool.probe_runner("m4:~/g")
    assert row["gui"] is True and "background session" in row["gui_why"], "another user owns the console; the ssh user's own session is switched out"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nother owner 1 0\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is False, "no GUI session of the ssh user at all"
    out["text"] = b"8\n2.5\n10.0\n50\n2\n1.0\nowner owner 1 1\n"
    assert check_tool.probe_runner("m4:~/g")["gui"] is False, "the ssh user's own console session, locked"
    assert "launchctl print gui/" in check_tool.PROBE, "the probe reads the ssh user's GUI session"
