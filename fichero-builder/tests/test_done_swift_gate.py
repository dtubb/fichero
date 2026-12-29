"""#8956 `builder done` runs `builder swift build` for a Swift diff: a compile error comes back to the worker before DONE is recorded."""
from __future__ import annotations

import argparse
import subprocess

from fichero_builder import __main__ as cli
from fichero_builder import queue


def _done_stubs(monkeypatch, diff_names: str, swift_rc: int, swift_text: str, calls: list):
    monkeypatch.setattr(cli.client, "land_branch", lambda root: "integration")
    monkeypatch.setattr(subprocess, "run", lambda *a, **kw: subprocess.CompletedProcess(a, 0, stdout=diff_names, stderr=""))
    monkeypatch.setattr(queue, "presubmit", lambda lane, sha, pinned=None: (True, ""))
    monkeypatch.setattr(queue, "done", lambda lane, sha: calls.append(("done", lane, sha)) or "")
    monkeypatch.setattr(queue, "load", lambda: [])

    def fake_swift(a: argparse.Namespace) -> int:
        calls.append(("swift", a.what))
        print(swift_text)
        return swift_rc
    monkeypatch.setattr(cli, "_swift", fake_swift)


def test_a_swift_compile_error_refuses_done_and_comes_back_as_text(tmp_path, monkeypatch, capsys):
    calls: list = []
    _done_stubs(monkeypatch, "fichero/App/Foo.swift\n", 1, "Foo.swift:3:1: error: cannot find 'bar' in scope", calls)
    rc = cli.main(["done", "lane-x", "abc123", "--state", str(tmp_path / "s")])
    out = capsys.readouterr().out
    assert rc == 1
    assert ("swift", "build") in calls and ("done", "lane-x", "abc123") not in calls
    assert "cannot find 'bar' in scope" in out and "REFUSED" in out


def test_a_swift_diff_that_builds_lets_done_record_the_lane(tmp_path, monkeypatch, capsys):
    calls: list = []
    _done_stubs(monkeypatch, "fichero/App/Foo.swift\n", 0, "", calls)
    assert cli.main(["done", "lane-x", "abc123", "--state", str(tmp_path / "s")]) == 0
    assert ("done", "lane-x", "abc123") in calls


def test_a_diff_with_no_swift_file_never_runs_the_swift_build(tmp_path, monkeypatch, capsys):
    calls: list = []
    _done_stubs(monkeypatch, "fichero-builder/fichero_builder/queue.py\n", 1, "should not print", calls)
    assert cli.main(["done", "lane-x", "abc123", "--state", str(tmp_path / "s")]) == 0
    assert not any(c[0] == "swift" for c in calls)


def test_the_gate_diffs_against_the_fetched_land_branch_when_no_local_one_exists(tmp_path, monkeypatch):
    """A worker's worktree has `origin/integration` but no local `integration` branch: the gate still reads the diff (no refusal)."""
    monkeypatch.setattr(cli.client, "land_branch", lambda root: "integration")

    def git(*a: str) -> str:
        return subprocess.run(["git", "-C", str(tmp_path), *a], check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q", "-b", "lane-x")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "base")
    git("update-ref", "refs/remotes/origin/integration", "HEAD")
    (tmp_path / "queue.py").write_text("x = 1\n")
    git("add", ".")
    git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "change")
    assert cli._done_swift_gate(tmp_path / "root", git("rev-parse", "HEAD"), tmp_path) is None
