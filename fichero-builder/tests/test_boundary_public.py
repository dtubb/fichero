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


def test_land_by_hand_refuses_a_boundary_hit_and_a_head_that_does_not_fast_forward_then_pushes_a_clear_one(tmp_path, monkeypatch, capsys):
    """local.land.by-hand: every hand landing runs the boundary and the fast-forward check first (2026-11-28: one did not)."""
    from fichero_builder import __main__ as cli
    from fichero_builder import journal
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "s").mkdir()
    (tmp_path / "harness.toml").write_text('[land]\nbranch = "integration"\n')
    origin, w = tmp_path / "o.git", tmp_path / "w"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(tmp_path, "clone", "-q", str(origin), str(w))
    base = commit(w, "a", "base")
    git(w, "push", "-q", "origin", "HEAD:integration")
    bad = commit(w, "b", f"fix: see {OWNER}/z")
    ok, said, _ = land_tool.hand_gate(w, "HEAD", tmp_path)
    assert not ok and f"{bad[:10]} message: pattern 0" in said
    git(w, "reset", "-q", "--hard", base)
    good = commit(w, "c", "feat: fine")
    git(w, "checkout", "-q", "-b", "side", base)
    side = commit(w, "d", "feat: elsewhere")
    git(w, "push", "-q", "origin", "side:integration", "--force")  # origin moved past `good`'s base
    ok, said, _ = land_tool.hand_gate(w, good, tmp_path)
    assert not ok and "does not fast-forward" in said
    git(w, "checkout", "-q", "-B", "next", side)
    nxt = commit(w, "e", "feat: on top")
    monkeypatch.setattr("sys.argv", ["builder", "land-by-hand", nxt, "--repo", str(w), "--root", str(tmp_path), "--push", "--state", str(tmp_path / "s")])
    assert cli.main() == 0 and git(origin, "rev-parse", "integration") == nxt
    assert [(r["ok"], r.get("refused")) for r in journal.read() if r.get("event") == "hand-land"] == [(False, "boundary"), (False, "not-fast-forward"), (True, None)]


def test_an_empty_boundary_refuses_and_a_merge_resolution_is_scanned(tmp_path):
    """#8752: an empty pattern list is a refusal hit, never "clear"; a path that only a merge resolution introduces is judged."""
    w = tmp_path / "w"
    w.mkdir()
    git(w, "init", "-q", "-b", "main")
    base = commit(w, "a", "base", text="one\n")
    git(w, "checkout", "-q", "-b", "side")
    commit(w, "a", "side", text="two\n")
    git(w, "checkout", "-q", "main")
    commit(w, "a", "main", text="three\n")
    subprocess.run(["git", "-C", str(w), "-c", "user.name=t", "-c", "user.email=t@t", "merge", "-q", "side", "-m", "merge"], capture_output=True)
    (w / "a").write_text(f"{OWNER}/z\n")  # the resolution, the only place the path appears
    git(w, "add", "a")
    git(w, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "resolve")
    assert land_tool.boundary(w, base, "HEAD", []) and "empty" in land_tool.boundary(w, base, "HEAD", [])[0]
    assert any("pattern 0" in h for h in land_tool.boundary(w, base, "HEAD", PAT)), "the resolution's added line is scanned"


def test_a_no_ff_merge_over_a_public_commit_with_an_owner_path_is_clear(tmp_path):
    """#8752: a train candidate is a --no-ff merge; the merge's diff against its other parent holds the public commits' lines, which are not judged again."""
    origin, w = tmp_path / "o.git", tmp_path / "w"
    git(tmp_path, "init", "-q", "--bare", str(origin))
    git(tmp_path, "clone", "-q", str(origin), str(w))
    base = commit(w, "a", "base")
    git(w, "checkout", "-q", "-b", "step")
    commit(w, "s", "feat: the step")
    git(w, "checkout", "-q", "-B", "integration", base)
    pub = commit(w, "b", "fix: public", text=f"{OWNER}/y\n")
    git(w, "push", "-q", "origin", "integration")
    git(w, "-c", "user.name=t", "-c", "user.email=t@t", "merge", "-q", "--no-ff", "step", "-m", "train")
    assert land_tool.boundary(w, pub, "HEAD", PAT) == []
