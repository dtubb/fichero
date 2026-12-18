"""local.speed.runner-prepares-its-own-tree (owner 2026-12-01: the test machines do the work, not the Pro): a remote rung's tree is made
on the runner from its own clone; the Pro sends commit objects and makes no check tree, no tar, no copy."""
from __future__ import annotations

from pathlib import Path
import subprocess

import pytest

from fichero_builder import check_tool, journal

CFG = dict(check_paths=("ci/",), remote_min_free_gb=0)


def g(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "state")
    root, gate = tmp_path / "root", tmp_path / "gate"
    gate.mkdir()
    (root / "ci").mkdir(parents=True)
    (root / "src").mkdir()
    (root / "ci" / "check_a.py").write_text("print('pinned')\n")
    (root / "src" / "m.py").write_text("x = 1\n")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    g(root, "add", "."), g(root, "commit", "-qm", "base")
    base = g(root, "rev-parse", "HEAD")
    pinned = tmp_path / "pinned"
    subprocess.run(["git", "clone", "-q", str(root), str(pinned)], check=True)
    public = tmp_path / "public.git"  # the repo's public remote: an empty runner clone is seeded from its land branch
    subprocess.run(["git", "clone", "-q", "--bare", str(root), str(public)], check=True)
    subprocess.run(["git", "-C", str(public), "update-ref", "refs/heads/integration", base], check=True)
    g(root, "remote", "add", "origin", str(public))
    (root / "ci" / "check_a.py").write_text("print('the worker rewrote the guard')\n")  # a tampered pinned file
    (root / "src" / "m.py").write_text("x = 2\n")
    (root / "tests").mkdir()
    (root / "tests" / "test_m.py").write_text("def test_m():\n    pass\n")
    g(root, "add", "."), g(root, "commit", "-qm", "step")
    head = g(root, "rev-parse", "HEAD")
    sent: list = []

    def ssh(host, script, timeout_s, stdin=None):
        if script.startswith("df "):
            return subprocess.CompletedProcess([], 0, b"100\n", b"")
        sent.append((script, len(stdin or b"")))
        return subprocess.run(["/bin/sh", "-c", script], input=stdin, capture_output=True, timeout=timeout_s)

    monkeypatch.setattr(check_tool, "_ssh", ssh)
    for d in (check_tool._SHIPPED, check_tool._PREP, check_tool._TREES):
        d.clear()
    cfg = check_tool.Config(remote=f"h:{gate}", remotes=(f"h:{gate}",), **CFG)
    return root, pinned, gate, base, head, cfg, sent


def test_a_lazy_tree_is_made_on_the_runner_at_the_exact_sha_with_the_pinned_files_over_it_and_the_pro_makes_none(world):
    root, pinned, gate, base, head, cfg, sent = world
    tree = check_tool._scratch_tree(root, head, pinned, cfg, lazy=True, since=base)
    assert list(Path(tree).iterdir()) == [], "no check tree on the Pro"
    rdir = Path(check_tool._ship(tree, cfg))
    assert g(rdir, "rev-parse", "HEAD") == head
    assert (rdir / "src" / "m.py").read_text() == "x = 2\n", "the worker's code is the code under test"
    assert (rdir / "ci" / "check_a.py").read_text() == "print('pinned')\n", "the rung reads the pinned copy, never the worker's"
    assert (rdir / "tests" / "test_m.py").is_file()
    assert not check_tool._TREES[tree].made and list(Path(tree).iterdir()) == []
    assert check_tool._PREP[(tree, cfg.remote)]["prep_where"] == "h"
    check_tool._drop_remote(cfg)
    assert not rdir.exists() and g(gate / "repo", "worktree", "list").count("\n") == 0, "the copy and its worktree registration are gone"


def test_the_second_tree_sends_only_the_new_commits(world):
    root, pinned, gate, base, head, cfg, sent = world
    t1 = check_tool._scratch_tree(root, head, pinned, cfg, lazy=True, since=base)
    check_tool._ship(t1, cfg)
    first = max(n for _s, n in sent)
    (root / "src" / "m.py").write_text("x = 3\n")
    g(root, "commit", "-qam", "next")
    t2 = check_tool._scratch_tree(root, g(root, "rev-parse", "HEAD"), pinned, cfg, lazy=True, since=head)
    sent.clear()
    check_tool._ship(t2, cfg)
    assert 0 < max(n for _s, n in sent) < first, "a bundle of the one new commit, not the history"
    assert not any("tar -x -C" in s and "git archive" not in s for s, _n in sent), "no tarred copy of a tree"
    check_tool._drop_remote(cfg)


def test_a_base_tree_is_the_base_commit_with_the_heads_test_files_over_it(world):
    root, pinned, gate, base, head, cfg, sent = world
    tree = check_tool._new_tree(root, base, True, checkout_sha=head, checkout_files=("tests/test_m.py",), since=base)
    rdir = Path(check_tool._ship(tree, cfg))
    assert (rdir / "src" / "m.py").read_text() == "x = 1\n" and (rdir / "tests" / "test_m.py").is_file()
    check_tool._drop_remote(cfg)
    check_tool.drop_tree(root, tree)


def test_a_remote_rung_makes_no_check_tree_on_the_pro_and_journals_where_its_prep_ran(world, monkeypatch):
    root, pinned, gate, base, head, cfg, sent = world
    tree = check_tool._scratch_tree(root, head, pinned, cfg, overlay=False, lazy=True, since=base)
    monkeypatch.setattr(check_tool, "run_command", lambda name, argv, *a, **k: {"name": name, "ok": True, "exit_code": 0, "stdout_tail": "", "stderr_tail": ""})
    r = check_tool._run("pytest", ["python", "-c", "pass"], tree, 60, cfg, remote=True)
    assert r["prep_where"] == "h" and r["prep_s"] >= 0 and "pro_s" in r, "the rung row says where the tree was made and what it cost"
    assert not check_tool._TREES[tree].made and list(Path(tree).iterdir()) == [], "the Pro made no check tree"
    check_tool._drop_remote(cfg)
    check_tool.drop_tree(root, tree)
    assert tree not in check_tool._TREES


def test_a_local_rung_makes_the_lazy_tree_when_it_needs_it(world):
    root, pinned, gate, base, head, cfg, sent = world
    tree = check_tool._scratch_tree(root, head, pinned, cfg, overlay=False, lazy=True)
    assert check_tool._has(tree, "src/m.py") and not check_tool._has(tree, "src/none.py"), "asked of git while it is not made"
    assert check_tool._materialize(tree) >= 0 and check_tool._materialize(tree) == 0.0, "made once, here, for the local rung that needs it"
    assert (Path(tree) / "src" / "m.py").read_text() == "x = 2\n" and check_tool._TREES[tree].made
    check_tool.drop_tree(root, tree)


def test_a_pinned_copy_that_differs_from_its_commit_is_refused_never_judged_by_another_file(world):
    root, pinned, gate, base, head, cfg, sent = world
    (pinned / "ci" / "check_a.py").write_text("print('edited by hand')\n")
    tree = check_tool._scratch_tree(root, head, pinned, cfg, lazy=True, since=base)
    with pytest.raises(OSError, match="differs from its commit"):
        check_tool._ship(tree, cfg)
    assert not check_tool._SHIPPED


def test_a_dirty_unregistered_root_is_refused_as_a_down_runner_not_a_crash(world):
    root, pinned, gate, base, head, cfg, sent = world
    (root / "untracked.txt").write_text("x")
    with pytest.raises(OSError):
        check_tool._ship(root, cfg)


def test_a_wrong_sha_stops_before_the_pinned_files_are_laid(world, monkeypatch):
    root, pinned, gate, base, head, cfg, sent = world
    tree = check_tool._scratch_tree(root, head, pinned, cfg, lazy=True, since=base)
    real = check_tool._ssh

    def dirty(host, script, timeout_s, stdin=None):  # the runner's tree is not clean when it is verified
        if "git worktree add" in script:
            script = script.replace("&& [ -z", "&& touch stray.txt && [ -z")
        return real(host, script, timeout_s, stdin)
    monkeypatch.setattr(check_tool, "_ssh", dirty)
    with pytest.raises(OSError):
        check_tool._ship(tree, cfg)
    assert not list(gate.glob("run-*/ci/check_a.py")), "the pinned files are laid only after the verify"
    assert not list((gate / "repo" / ".git").glob("refs/builder/check/*")), "no ref left in the runner's clone"
    monkeypatch.undo()
    wrong = check_tool.runner_prep.TreeSpec(repo=str(root), sha="0" * 40)
    with pytest.raises(OSError):
        check_tool.runner_prep.prepare(real, "h", str(gate / "run-x"), wrong)


def test_a_sha_the_pro_lacks_is_named_before_any_bundling(world):
    root, pinned, gate, base, head, cfg, sent = world
    spec = check_tool.runner_prep.TreeSpec(repo=str(root), sha="1" * 40)
    with pytest.raises(OSError, match="not a commit"):
        check_tool.runner_prep.prepare(check_tool._ssh, "h", str(gate / "run-y"), spec)
    assert not sent, "nothing reached the runner"


def test_an_empty_runner_clone_is_seeded_from_the_public_remote_then_gets_a_small_bundle(world):
    root, pinned, gate, base, head, cfg, sent = world
    full = len(subprocess.run(["git", "-C", str(root), "bundle", "create", "-", "HEAD"], capture_output=True).stdout)
    tree = check_tool._scratch_tree(root, head, pinned, cfg, lazy=True, since=base)
    rdir = Path(check_tool._ship(tree, cfg))
    assert g(gate / "repo", "cat-file", "-t", base) == "commit", "the clone was seeded with the land branch first"
    assert g(rdir, "rev-parse", "HEAD") == head
    assert 0 < max(n for _s, n in sent) < full, "only the missing commits were bundled"
    check_tool._drop_remote(cfg)


def test_a_failed_seed_names_the_real_stderr_not_the_command(world):
    root, pinned, gate, base, head, cfg, sent = world
    g(root, "remote", "set-url", "origin", str(gate / "no-such-remote"))
    tree = check_tool._scratch_tree(root, head, pinned, cfg, lazy=True, since=base)
    with pytest.raises(OSError, match="seeding the clone failed: .*no-such-remote") as e:
        check_tool._ship(tree, cfg)
    assert len(str(e.value).split("failed: ", 1)[1]) <= 300


def test_a_seeded_clone_is_not_seeded_again_even_when_origin_is_unreachable(world):
    root, pinned, gate, base, head, cfg, sent = world
    t1 = check_tool._scratch_tree(root, head, pinned, cfg, lazy=True, since=base)
    check_tool._ship(t1, cfg)
    check_tool._drop_remote(cfg)
    g(root, "remote", "set-url", "origin", str(gate / "no-such-remote"))
    (root / "src" / "m.py").write_text("x = 3\n")
    g(root, "commit", "-qam", "next")
    t2 = check_tool._scratch_tree(root, g(root, "rev-parse", "HEAD"), pinned, cfg, lazy=True, since=head)
    check_tool._ship(t2, cfg)
    assert not any("no-such-remote" in s for s, _n in sent), "no fetch from origin on the second ship"
    check_tool._drop_remote(cfg)


def test_a_test_run_drops_pyc_prefixes_left_over_2_h_by_killed_runs_and_keeps_fresh_ones(tmp_path):
    """2026-12-01: a killed run never reached its rmtree; 149 check-pyc dirs filled the M4's internal disk."""
    import os
    import subprocess
    import sys
    import time

    from fichero_builder import check_tool
    old, fresh = tmp_path / "check-pyc-old", tmp_path / "check-pyc-fresh"
    old.mkdir()
    fresh.mkdir()
    os.utime(old, (time.time() - 3 * 3600,) * 2)
    argv = check_tool.pytest_argv(str(tmp_path), [], check_tool.Config())
    code = argv[argv.index("-c") + 1].replace("import pytest; rc = pytest.main(a)", "rc = 0")
    assert "rc = 0" in code, "the run is cut before pytest"
    subprocess.run([sys.executable, "-I", "-c", code], cwd=tmp_path, env={"TMPDIR": str(tmp_path), "PATH": "/usr/bin:/bin"}, check=True)
    assert not old.exists() and fresh.exists()


def test_a_prepare_that_raises_leaves_no_run_dir_on_the_runner(world, monkeypatch):
    root, pinned, gate, base, head, cfg, sent = world
    tree = check_tool._scratch_tree(root, head, pinned, cfg, overlay=False, lazy=True, since=base)

    def boom(*a, **k):
        raise KeyboardInterrupt("killed mid-prepare")
    monkeypatch.setattr(check_tool.runner_prep, "prepare", boom)
    with pytest.raises(KeyboardInterrupt):
        check_tool._ship(tree, cfg)
    assert not list(gate.glob("run-*")), "the run dir made before the prepare is removed"
    check_tool._drop_remote(cfg)


def test_the_start_sweep_removes_an_old_orphan_run_dir_and_keeps_a_fresh_one(world):
    import os
    import time
    root, pinned, gate, base, head, cfg, sent = world
    old, fresh = gate / "run-OLD111", gate / "run-NEW222"
    old.mkdir(), fresh.mkdir()
    (old / "f").write_text("x")
    t = time.time() - 3 * 3600
    os.utime(old, (t, t))
    check_tool.sweep_orphan_runs(cfg)
    assert not old.exists() and fresh.is_dir()
