"""agent-profiles.mcp.required (#6624): two index servers for every worker, role x stack x project tool sets, a failed index refuses."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from fichero_builder import adapters, journal, mcp_servers, start_tool


def _root(tmp_path, wrappers=("jcodemunch-mcp", "jdocmunch-mcp")):
    (tmp_path / "harness.toml").write_text(f'[jail]\ncode_map = "x"\nworkroot = "{tmp_path}"\n')
    (tmp_path / "bin").mkdir(exist_ok=True)
    for n in wrappers:
        (tmp_path / "bin" / n).write_text("#!/bin/sh\n")
        (tmp_path / "bin" / n).chmod(0o755)
    return tmp_path


def _agents(tmp_path, project_tools):
    a = tmp_path / "agents"
    files = {"roles/testing.md": "tools:\n- measure:xctrace\n- measure:pyinstrument\n- docs:apple-docs\n",
             "stacks/swift.md": "tools: measure:xctrace, engine:none-for-swift\n",
             "stacks/python.md": "tools: measure:pyinstrument, engine:fichero-dev\n",
             "projects/demo/project.md": "tools:\n" + "".join(f"- {t}\n" for t in project_tools)}
    for rel, body in files.items():
        (a / rel).parent.mkdir(parents=True, exist_ok=True)
        (a / rel).write_text(body)
    return a


PROVIDED = ("xctrace=/x/xctrace-mcp", "apple-docs=/x/docs", "fichero-dev=/x/dev --stdio", "pyinstrument=/x/pyi", "none-for-swift=/x/n")


def test_two_required_servers_with_runnable_commands(tmp_path):
    t = mcp_servers.servers(_root(tmp_path))
    assert sorted(t) == ["jcodemunch", "jdocmunch"]
    assert all(Path(v["command"]).is_file() for v in t.values())


def test_no_command_for_a_required_server_refuses(tmp_path):
    with pytest.raises(adapters.AdapterRefused, match="jdocmunch has no command"):
        mcp_servers.servers(_root(tmp_path, wrappers=("jcodemunch-mcp",)))


def test_unsupported_mcp_refuses():
    class NoMcp(adapters.Adapter):
        name = "fake"

        def answer(self, q):
            return adapters.Unsupported("cannot load servers") if q == "mcp" else "v"

    with pytest.raises(adapters.AdapterRefused, match="cannot load servers"):
        adapters.require_lane_capable(NoMcp())


def test_failed_index_build_refuses(tmp_path):
    t = mcp_servers.servers(_root(tmp_path))
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        return type("R", (), {"returncode": 2 if "jdocmunch" in argv[0] else 0, "stdout": "", "stderr": "boom"})()

    with pytest.raises(mcp_servers.McpRefused, match="jdocmunch index .* failed .*boom"):
        mcp_servers.build_index(t, tmp_path / "wt", run=run)
    assert len(calls) == 2 and str(tmp_path / "wt") in calls[0]


def test_swift_and_python_testing_sets_are_opposite(tmp_path):
    root, agents = _root(tmp_path), _agents(tmp_path, PROVIDED)
    swift = mcp_servers.servers(root, role="testing", stack="swift", project="demo", agents_dir=agents)
    py = mcp_servers.servers(root, role="testing", stack="python", project="demo", agents_dir=agents)
    assert {"xctrace", "apple-docs"} <= set(swift) and "fichero-dev" not in swift and "pyinstrument" not in swift
    assert {"pyinstrument", "fichero-dev"} <= set(py) and "xctrace" not in py
    assert py["fichero-dev"]["command"] == "/x/dev" and py["fichero-dev"]["args"] == ["--stdio"]


def test_a_server_the_project_lacks_is_a_row_not_a_drop(tmp_path):
    rows = []
    t = mcp_servers.servers(_root(tmp_path), role="testing", stack="swift", project="demo",
                            agents_dir=_agents(tmp_path, ("xctrace=/x/xc",)), row=lambda **f: rows.append(f))
    assert "xctrace" in t and "apple-docs" not in t
    assert [r["missing"] for r in rows] == ["apple-docs", "none-for-swift"]


def _wt(tmp_path, monkeypatch):
    wt = tmp_path / "wt"
    wt.mkdir()
    subprocess.run(["git", "-C", str(wt), "init", "-q"], check=True)
    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gc"))
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    return wt


def test_a_failed_index_at_start_refuses_with_a_journal_row(tmp_path, monkeypatch):
    root = _root(tmp_path)
    (root / "bin" / "jdocmunch-mcp").write_text("#!/bin/sh\necho nope >&2\nexit 3\n")
    wt = _wt(tmp_path, monkeypatch)
    with pytest.raises(mcp_servers.McpRefused, match="jdocmunch index .* failed"):
        start_tool.prepare(root, wt, "x", tmp_path / "s")
    rows = [r for r in journal.read() if r["event"] == "mcp"]
    assert len(rows) == 1 and "jdocmunch index" in rows[0]["refused"]
    assert not (tmp_path / "s" / "prompt.md").exists()


def test_prompt_and_config_name_exactly_the_delivered_servers(tmp_path, monkeypatch):
    root = _root(tmp_path)
    wt = _wt(tmp_path, monkeypatch)
    scratch = tmp_path / "s"
    start_tool.prepare(root, wt, "x", scratch)
    cfg = sorted(json.loads((scratch / "mcp.json").read_text())["mcpServers"])
    assert cfg == ["jcodemunch", "jdocmunch"]
    assert "MCP servers you have: jcodemunch, jdocmunch." in (scratch / "prompt.md").read_text()


def test_a_harness_that_cannot_load_the_servers_refuses_the_start_with_a_journal_row(tmp_path, monkeypatch):
    class NoMcp(adapters.ClaudeCode):
        def answer(self, q):
            return adapters.Unsupported("cannot load servers") if q == "mcp" else super().answer(q)

    root = _root(tmp_path)
    wt = _wt(tmp_path, monkeypatch)
    with pytest.raises(adapters.AdapterRefused, match="cannot load servers"):
        start_tool.prepare(root, wt, "x", tmp_path / "s", adapter=NoMcp())
    rows = [r for r in journal.read() if r["event"] == "mcp"]
    assert len(rows) == 1 and "cannot load servers" in rows[0]["refused"]
    assert not (tmp_path / "s" / "mcp.json").exists() and not (tmp_path / "s" / "prompt.md").exists()
