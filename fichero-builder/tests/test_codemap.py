"""The code map for jail workers (dev-workflows.run.code-map): the owner's jcodemunch install copied where the worker can read
it, registered in the worker's mcp.json, the worktree indexed as the worker before the session starts. A fake install."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import types

import pytest

from _fake_index import write_rules
from fichero_builder import codemap, start_tool, work

SERVER = """#!/usr/bin/env python3
import os, sys
print("ran", sys.argv[1:], os.environ.get("JCODEMUNCH_MAX_FOLDER_FILES"))
"""


@pytest.fixture
def world(tmp_path):
    venv = tmp_path / "home" / "pipx" / "venv"
    (venv / "bin").mkdir(parents=True)
    os.symlink(sys.executable, venv / "bin" / "python")
    (venv / "bin" / "jcodemunch-mcp").write_text(SERVER.replace("/usr/bin/env python3", str(tmp_path / "owner-only" / "python")))  # a shebang the worker cannot run
    link = tmp_path / "home" / "bin-jc"
    os.symlink(venv / "bin" / "jcodemunch-mcp", link)
    wr = tmp_path / "wr"
    (wr / "bin").mkdir(parents=True)
    (tmp_path / "harness.toml").write_text(f'[jail]\nuser = "wu"\nworkroot = "{wr}"\ncode_map = "{link}"\n[check]\nengine_repo = "/e"\n')
    return types.SimpleNamespace(root=tmp_path, wr=wr, venv=venv, link=link)


def test_provide_copies_the_install_and_the_wrapper_runs_it_past_the_owner_only_shebang(world):
    w = codemap.provide(world.root)
    assert w == str(world.wr / "bin" / "jcodemunch-mcp")
    out = subprocess.run([w, "index", "/x"], capture_output=True, text=True).stdout
    assert "ran ['index', '/x']" in out and str(codemap.MAX_FILES) in out, "the whole repo, not the default 2000 files"
    assert os.stat(w).st_mode & 0o555 == 0o555 and os.stat(world.wr / "jcodemunch" / "venv" / "bin" / "jcodemunch-mcp").st_mode & 0o444 == 0o444


def test_provide_copies_once_and_again_after_an_upgrade(world):
    codemap.provide(world.root)
    marker = world.wr / "jcodemunch" / "venv" / "marker"
    marker.write_text("kept")
    codemap.provide(world.root)
    assert marker.exists(), "same install: not copied again"
    script = world.venv / "bin" / "jcodemunch-mcp"
    os.utime(script, (1, 1))
    codemap.provide(world.root)
    assert not marker.exists(), "an upgraded install is copied again"


def test_no_setting_or_a_missing_install_is_no_code_map_never_a_failure(world, tmp_path):
    (world.root / "harness.toml").write_text(f'[jail]\nuser = "wu"\nworkroot = "{world.wr}"\n')
    assert codemap.provide(world.root) == ""
    (world.root / "harness.toml").write_text(f'[jail]\nuser = "wu"\nworkroot = "{world.wr}"\ncode_map = "{tmp_path / "nowhere"}"\n')
    assert codemap.provide(world.root) == ""


def test_a_failed_copy_says_why_and_the_worker_still_runs(world, monkeypatch, capsys):
    monkeypatch.setattr(codemap.shutil, "copytree", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    assert codemap.provide(world.root) == ""
    assert "disk full" in capsys.readouterr().out


def test_prepare_registers_only_the_two_copied_servers_and_keeps_the_strict_config(tmp_path, monkeypatch):
    wt = tmp_path / "wt"
    wt.mkdir()
    subprocess.run(["git", "-C", str(wt), "init", "-q"], check=True)
    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gc"))
    wr = write_rules(tmp_path)
    argv = start_tool.prepare(tmp_path, wt, "do it", tmp_path / "scratch")
    assert json.loads((tmp_path / "scratch" / "mcp.json").read_text()) == {"mcpServers": {n: {"type": "stdio", "command": str(wr / "bin" / f"{n}-mcp"), "args": [], "env": {}}
                                                                                         for n in ("jcodemunch", "jdocmunch")}}
    assert "--strict-mcp-config" in argv


def test_prepare_makes_the_workers_git_commit_as_claude(tmp_path, monkeypatch):
    wt = tmp_path / "wt"
    wt.mkdir()
    subprocess.run(["git", "-C", str(wt), "init", "-q"], check=True)
    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gc"))
    for k in start_tool.AUTHOR:
        monkeypatch.delenv(k, raising=False)
    write_rules(tmp_path)
    start_tool.prepare(tmp_path, wt, "do it", tmp_path / "scratch")
    (wt / "f").write_text("x")
    subprocess.run(["git", "-C", str(wt), "add", "f"], check=True)
    subprocess.run(["git", "-C", str(wt), "-c", "core.hooksPath=/dev/null", "commit", "-qm", "m"], check=True)
    who = subprocess.run(["git", "-C", str(wt), "log", "-1", "--format=%an <%ae> / %cn <%ce>"], capture_output=True, text=True).stdout.strip()
    assert who == "Claude <noreply@anthropic.com> / Claude <noreply@anthropic.com>"


def test_the_worker_side_command_indexes_the_worktree_with_both_servers_first_and_a_failed_index_stops_it(tmp_path):
    write_rules(tmp_path)
    a = types.SimpleNamespace(pinned=str(tmp_path), worktree="/wr/wt", brief="/b", root=str(tmp_path), name="n", kind="claude", session="s", tick=30.0)
    cmd = work.run_cmd(a, "sonnet")
    code, doc, run = (cmd.index(x) for x in ("jcodemunch-mcp index /wr/wt --no-ai-summaries >/dev/null 2>&1 && echo", "jdocmunch-mcp index-local /wr/wt >/dev/null 2>&1 && echo",
                                             "-m fichero_builder run"))
    assert code < doc < run and cmd.count(f"exit {codemap.INDEX_FAILED}") == 2


def test_the_standing_rules_tell_the_worker_to_find_code_with_the_map():
    import tomllib
    from pathlib import Path

    rules = tomllib.loads((Path(codemap.__file__).resolve().parents[2] / "harness.toml").read_text())
    assert "search_symbols" in rules["brief"]["rules"] and "Read only a file you edit" in rules["brief"]["rules"]
    assert rules["jail"]["code_map"].startswith("~/"), "no owner path in the public rules file beyond what ~ means"


def test_a_planted_install_folder_refuses_the_copy_and_touches_nothing_behind_it(world, tmp_path, capsys):
    """The workroot is world-writable: a worker's symlink at `jcodemunch` would have the owner copy and chmod through it."""
    private = tmp_path / "private"
    private.mkdir()
    (world.wr / "jcodemunch").symlink_to(private)
    assert codemap.provide(world.root) == ""
    assert list(private.iterdir()) == [] and "not provided" in capsys.readouterr().out


def test_a_folder_planted_between_the_check_and_the_mkdir_is_refused(world, tmp_path, monkeypatch, capsys):
    """Review of range 3: check-then-mkdir(exist_ok) let a worker plant a link in between. The folder is made first, then checked."""
    private = tmp_path / "private"
    private.mkdir()
    real_mkdir = codemap.os.mkdir

    def racing_mkdir(path, *a, **k):
        if str(path) == str(world.wr / "jcodemunch") and not (world.wr / "jcodemunch").exists():
            (world.wr / "jcodemunch").symlink_to(private)  # the worker wins the race
        return real_mkdir(path, *a, **k)
    monkeypatch.setattr(codemap.os, "mkdir", racing_mkdir)
    assert codemap.provide(world.root) == ""
    assert list(private.iterdir()) == [] and "not provided" in capsys.readouterr().out


def test_two_starts_at_once_set_each_worktrees_identity_and_leave_the_global_config_alone(tmp_path, monkeypatch):
    import threading

    monkeypatch.setenv("HOME", str(tmp_path / "h"))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gc"))
    write_rules(tmp_path)
    wts = []
    for n in ("a", "b"):
        wt = tmp_path / n
        wt.mkdir()
        subprocess.run(["git", "-C", str(wt), "init", "-q"], check=True)
        wts.append(wt)
    errors = []

    def go(wt):
        try:
            start_tool.prepare(tmp_path, wt, "do it", tmp_path / f"scratch-{wt.name}")
        except Exception as e:  # noqa: BLE001 - the test reports whatever went wrong in a thread
            errors.append(e)
    threads = [threading.Thread(target=go, args=(w,)) for w in wts]
    [t.start() for t in threads], [t.join() for t in threads]
    assert not errors
    assert not (tmp_path / "gc").exists(), "prepare wrote the global git config"
    for wt in wts:
        got = subprocess.run(["git", "-C", str(wt), "config", "user.name"], capture_output=True, text=True).stdout.strip()
        assert got == "Claude"
    assert 'GIT_CONFIG_KEY_0=safe.directory' in start_tool._READ_PROMPT


MCP_SERVER = """#!/usr/bin/env python3
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if m.get("method") == "initialize":
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": {}}), flush=True)
    elif m.get("method") == "tools/list":
        print(json.dumps({"jsonrpc": "2.0", "id": m["id"], "result": {"tools": [{"name": "TOOL"}]}}), flush=True)
"""


def _wrapper(world, body):
    codemap.provide(world.root)
    w = world.wr / "bin" / "jcodemunch-mcp"
    w.write_text(body)
    w.chmod(0o755)


def test_the_index_answers_when_its_server_lists_search_symbols(world):
    _wrapper(world, MCP_SERVER.replace("TOOL", "search_symbols"))
    assert codemap.answers(world.root, timeout_s=10) is True


def test_the_index_does_not_answer_when_the_server_is_silent_exits_or_lacks_the_tool(world):
    _wrapper(world, "#!/bin/sh\nsleep 30\n")
    assert codemap.answers(world.root, timeout_s=1) is False
    _wrapper(world, "#!/bin/sh\nexit 1\n")
    assert codemap.answers(world.root, timeout_s=10) is False
    _wrapper(world, MCP_SERVER.replace("TOOL", "other"))
    assert codemap.answers(world.root, timeout_s=10) is False


def _alive(pid: int) -> bool:
    out = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(out) and not out.startswith("Z")


def test_a_hung_index_child_is_killed_with_its_group_within_three_seconds(world, tmp_path):  # local.reliable.index-timeout-kills-the-group
    pidfile = tmp_path / "child.pid"
    _wrapper(world, f"#!/bin/sh\nsleep 300 &\necho $! > {pidfile}\nwait\n")
    start = time.monotonic()
    assert codemap.answers(world.root, timeout_s=1) is False
    assert time.monotonic() - start < 3, "the call returns at its limit, not when the child exits"
    child = int(pidfile.read_text())
    for _ in range(20):
        if not _alive(child):
            break
        time.sleep(0.1)
    assert not _alive(child), "the child of the hung server is killed with its group"


def test_no_provided_index_is_not_an_answer(tmp_path):
    (tmp_path / "harness.toml").write_text("[check]\nengine_repo = '/e'\n")
    assert codemap.answers(tmp_path) is False


HEALTHY = {"started": True, "idle": False, "context": 1, "tokens": 10, "cost_usd": 0.0, "turns": 1, "rate_limited": False, "error": "", "transient": False}


def _run(tmp_path, monkeypatch, ready, states, heads=("a1", "b2")):
    from pathlib import Path

    from fichero_builder import journal, run
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    monkeypatch.setenv("FICHERO_HARNESS_REG", str(tmp_path / "reg"))
    (tmp_path / "harness.toml").write_text('[spend]\nsession_usd = 1\nday_usd = 5\nwindow = 1000\nprices = { sonnet = [3, 15] }\n')
    brief = tmp_path / "b.txt"
    brief.write_text("step\n- Find code with the jcodemunch tools (search_symbols); Read only a file you edit.\nend\n")
    wt = tmp_path / "wt"
    wt.mkdir()
    sent, hs, ss = [], list(heads), list(states)
    t = [0.0]

    def read():
        t[0] += 30
        if not ss:
            return None
        s = ss.pop(0)
        if s.get("moved") and len(hs) > 1:
            hs.pop(0)
        return s
    procs = run.Procs(start=lambda root, w, b, *a, **k: sent.append(Path(b).read_text()) or "%1", alive=lambda p: bool(ss), stop=lambda p: None, read=read,
                      head=lambda: hs[0], sleep=lambda s: None, now=lambda: t[0], index_ready=lambda root: ready)
    run.run(tmp_path, wt, brief, name="w", procs=procs, out=lambda s: None)
    return sent, journal.read()


def test_the_brief_goes_out_as_written_when_the_index_answers(tmp_path, monkeypatch):
    sent, _ = _run(tmp_path, monkeypatch, True, [HEALTHY])
    assert "- Find code with the jcodemunch tools" in sent[0] and "git grep" not in sent[0]


def test_the_brief_says_to_grep_when_the_index_does_not_answer(tmp_path, monkeypatch):
    sent, rows = _run(tmp_path, monkeypatch, False, [HEALTHY])
    assert "jcodemunch" not in sent[0] and "find code with git grep -n" in sent[0] and "step" in sent[0] and "end" in sent[0]
    assert any(r["event"] == "watch" and "code index did not answer" in r["what"] for r in rows)


def test_the_reading_row_counts_index_calls_before_the_first_commit(tmp_path, monkeypatch):
    from collections import Counter
    calls = Counter({"mcp__jcodemunch__search_symbols": 2, "mcp__jcodemunch__get_file_outline": 1, "Bash": 7})
    _, rows = _run(tmp_path, monkeypatch, True, [{**HEALTHY, "turns": 4, "tokens": 90, "tool_calls": calls, "moved": True}, HEALTHY])
    reading = [r for r in rows if r["event"] == "reading"]
    assert [(r["tokens_before_first_commit"], r["index_calls_before_first_commit"]) for r in reading] == [(90, 3)]



def test_an_index_server_that_answers_after_70_s_is_waited_for(tmp_path, monkeypatch):  # #8491
    import contextlib
    seen = []

    @contextlib.contextmanager
    def slow(binary, timeout_s, env=None):
        seen.append(timeout_s)
        if timeout_s < 70:
            raise OSError("killed before it answered")
        yield lambda method, params: {"tools": [{"name": "search_symbols"}]}
    monkeypatch.setattr(codemap, "wrapper", lambda root, server="jcodemunch": "w")
    monkeypatch.setattr(codemap, "_mcp", slow)
    assert codemap.answers(tmp_path) is True and seen == [codemap.INDEX_WAIT_S]


def test_a_dead_index_server_raises_one_alert_and_the_session_still_starts(tmp_path, monkeypatch):  # #8491
    sent, rows = _run(tmp_path, monkeypatch, False, [HEALTHY])
    alerts = [r for r in rows if r["event"] == "watch" and r["what"].startswith("alert: the code index did not answer")]
    assert len(alerts) == 1 and len(sent) == 1


def _cluster_brief(tmp_path):
    from fichero_builder import brief_tool

    rules = "Python is the venv. Every commit cites #N.\n- Find code with the jcodemunch tools (search_symbols, get_file_outline, get_symbol_source, find_references, search_text); Read only a file you edit.\n- Run one pytest at a time."
    text = brief_tool.cluster([{"number": 7, "title": "t", "body": "Fix src/m.py.", "comments": []}], repo="o/r", branch="b", base="main", rules=rules)
    p = tmp_path / "brief.txt"
    p.write_text(text)
    return p


def test_the_index_rule_line_in_every_brief_is_replaced_by_the_grep_line(tmp_path):
    """local.pace.index-rule-is-replaced-in-every-brief: a brief written by brief_tool joins [brief].rules into one line, and the grep line still replaces the index rule."""
    from fichero_builder import run

    b = _cluster_brief(tmp_path)
    assert run.INDEX_RULE in b.read_text() and not any(ln.startswith(run.INDEX_RULE) for ln in b.read_text().split("\n"))  # mid-line, as in a cluster brief
    out = run.without_index_rule(b, tmp_path, "w").read_text()
    assert run.GREP_RULE in out and run.INDEX_RULE not in out
    for tool in ("search_symbols", "get_file_outline", "get_symbol_source", "find_references", "search_text", "jcodemunch"):
        assert tool not in out
    assert "Run one pytest at a time." in out and "Every commit cites #7." in out  # the other rules stay
    lone = tmp_path / "lone.txt"
    lone.write_text(f"head\n{run.NAV_INSTRUCTION}\nDONE <sha>\n")
    assert run.GREP_RULE in run.without_index_rule(lone, tmp_path, "l").read_text() and "resolve_repo" not in run.without_index_rule(lone, tmp_path, "l").read_text()
