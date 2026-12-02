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
