"""local.land.boundary-new-commits-only: the boundary judges only commits not yet on origin. A public commit cannot be fixed by
refusing a later landing (2026-11-28: a hand-landed commit's message quoted an owner path, and every train over it was refused)."""
from __future__ import annotations

import subprocess

from fichero_builder import land_tool

PAT = list(land_tool.DEFAULT_BOUNDARY)
OWNER = "/Users/" + "someone"  # built at run time: this file must never cross the boundary it tests


def git(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True, check=True).stdout.strip()


def commit(cwd, name, msg, text="x"):
    (cwd / name).write_text(text)
    git(cwd, "add", name)
    git(cwd, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", msg)
    return git(cwd, "rev-parse", "HEAD")


def test_a_public_commits_message_and_diff_are_never_judged_again_and_a_new_ones_are(tmp_path):
    origin, w = tmp_path / "o.git", tmp_path / "w"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(tmp_path, "clone", "-q", str(origin), str(w))
    base = commit(w, "a", "base")
    commit(w, "b", f"fix: the gate at {OWNER}/fichero-gate/x", text=f"{OWNER}/y\n")
    git(w, "push", "-q", "origin", "HEAD:integration")
    git(w, "fetch", "-q", "origin")
    assert land_tool.boundary(w, base, "HEAD", PAT) == [], "already on origin: judged when it landed"
    commit(w, "c", "feat: more")
    assert land_tool.boundary(w, base, "HEAD", PAT) == []
    bad = commit(w, "d", f"fix: see {OWNER}/z")
    assert land_tool.boundary(w, base, "HEAD", PAT) == [f"{bad[:10]} message: pattern 0"]
