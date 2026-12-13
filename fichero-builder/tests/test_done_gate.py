"""A worker's DONE is predicted red while its branch holds a merge commit over origin/<land branch>; the fix is named."""
from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from fichero_builder import run


def git(wt, *args):
    return subprocess.run(["git", "-C", str(wt), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, text=True).stdout.strip()


def commit(wt, name):
    (Path(wt) / name).write_text("x\n")
    git(wt, "add", "-A")
    git(wt, "commit", "-qm", name)


@pytest.fixture
def wt(tmp_path):
    pinned = tmp_path / "pinned"
    pinned.mkdir()
    (pinned / "harness.toml").write_text('[land]\nbranch = "integration"\n')
    w = tmp_path / "wt"
    w.mkdir()
    git(w, "init", "-q", "-b", "lane")
    commit(w, "a.txt")
    git(w, "update-ref", "refs/remotes/origin/integration", "HEAD")
    return w, pinned


def test_a_linear_step_has_no_merge_refusal(wt):
    w, pinned = wt
    commit(w, "b.txt")
    assert run.merge_refusal(w, pinned) == ""


def test_a_merge_commit_is_refused_with_the_fix(wt):
    w, pinned = wt
    git(w, "checkout", "-q", "-b", "side")
    commit(w, "b.txt")
    git(w, "checkout", "-q", "lane")
    commit(w, "c.txt")
    git(w, "merge", "-q", "--no-ff", "-m", "merge", "side")
    first = git(w, "rev-parse", "HEAD^1")
    why = run.merge_refusal(w, pinned)
    assert "merge commit" in why and f"git reset --hard {first}" in why and "git rebase origin/integration" in why


def test_predict_red_reports_a_merge_commit_before_any_guard(wt):
    w, pinned = wt
    git(w, "checkout", "-q", "-b", "side")
    commit(w, "b.txt")
    git(w, "checkout", "-q", "lane")
    commit(w, "c.txt")
    git(w, "merge", "-q", "--no-ff", "-m", "merge", "side")
    assert "merge commit" in run.predict_red(pinned, w, git(w, "rev-parse", "HEAD"), pinned)


def test_a_red_touched_guard_is_predicted_red_and_a_clean_step_is_not(wt, monkeypatch):
    from fichero_builder import queue
    w, pinned = wt
    commit(w, "b.txt")
    head = git(w, "rev-parse", "HEAD")
    monkeypatch.setattr(queue, "precheck", lambda *a: (1, "FAIL: scripts/check_x.py\nboom"))
    monkeypatch.setattr(queue, "changed_files", lambda *a: (head, "", []))
    monkeypatch.setattr("fichero_builder.check_tool.load", lambda p: None)
    assert "check_x.py" in run.predict_red(pinned, w, head, pinned)
    monkeypatch.setattr(queue, "precheck", lambda *a: (0, "all green"))
    assert run.predict_red(pinned, w, head, pinned) == ""


BAD_TRAILERS = "feat: x (#1)\n\nbody\n\nWritten-By: M using H using Fichero Builder\nSpec-change: why, ruled by the manager\n"


def test_predict_red_rewrites_out_of_order_trailers_at_the_worktrees_head_given_as_a_sha(wt, monkeypatch):
    """#7313: the watch loop passes a sha, not "HEAD"; the rewrite still runs and the worktree's head moves."""
    from fichero_builder import autofix, queue
    w, pinned = wt
    (w / "b.txt").write_text("x\n")
    git(w, "add", "-A")
    git(w, "commit", "-qm", BAD_TRAILERS)
    old = git(w, "rev-parse", "HEAD")
    monkeypatch.setattr(queue, "precheck", lambda *a: (0, "ok"))
    monkeypatch.setattr("fichero_builder.check_tool.load", lambda p: __import__("fichero_builder.check_tool", fromlist=["x"]).Config())
    assert run.predict_red(pinned, w, old, pinned) == ""
    new = git(w, "rev-parse", "HEAD")
    assert new != old and autofix.trailers_in_order(git(w, "log", "-1", "--format=%B") + "\n")

