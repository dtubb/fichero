"""stale-git-locks (#8308): a lock older than ten minutes with no git process is removed and journaled; a fresh one or one under a live
git is left; an empty in-progress cherry-pick is quit with HEAD kept. A fake shell records the commands; no git, no clock."""
import os
import pathlib
import signal
import subprocess

import pytest

from fichero_builder import git_locks, journal

NOW = 10_000.0
WT = "/w/wt-x"
GITDIR, COMMON = "/c/.git/worktrees/wt-x", "/c/.git"


class Sh:
    def __init__(self, locks=(), picking=False, dirty=False):
        self.locks, self.picking, self.dirty, self.cmds = dict(locks), picking, dirty, []

    def __call__(self, script):
        self.cmds.append(script)
        out, rc = "", 0
        if "rev-parse" in script:
            out = f"{GITDIR}\n{COMMON}\n"
        elif script.startswith("find "):
            d = script.split()[1]
            pruned = "-name worktrees" in script  # find does not descend into a `worktrees` dir below its start
            out = "".join(f"{m} {p}\n" for p, m in self.locks.items() if p.startswith(d) and not (pruned and "/worktrees/" in p[len(d):]))
        elif script.startswith("test -f"):
            rc = 0 if self.picking and "CHERRY_PICK_HEAD" in script else 1
        elif "status --porcelain" in script:
            out = " M f\n" if self.dirty else ""
        elif script.startswith("date -r "):  # #8672: the build tree's lock: its mtime, or gone
            p = script.split()[2]
            rc, out = (0, f"{self.locks[p]}") if p in self.locks else (1, "")
        elif script.startswith("rm -f "):
            self.locks.pop(script.split()[-1], None)
        return subprocess.CompletedProcess(script, rc, out, "")

    def ran(self, word):
        return [c for c in self.cmds if word in c]


@pytest.fixture(autouse=True)
def _journal(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path)
    return tmp_path


def _rows():
    return [r for r in journal.read() if r["event"] == "git-lock"]


def test_a_stale_lock_with_no_git_process_is_removed_and_logged_with_its_age():
    sh = Sh({f"{GITDIR}/index.lock": NOW - 700, f"{COMMON}/packed-refs.lock": NOW - 3600})
    done = git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "/usr/bin/python3 foo\n")
    assert sorted(done) == [f"{COMMON}/packed-refs.lock", f"{GITDIR}/index.lock"]
    assert len(sh.ran("rm -f")) == 2
    assert {(r["file"], r["age_s"]) for r in _rows()} == {(f"{GITDIR}/index.lock", 700), (f"{COMMON}/packed-refs.lock", 3600)}


def test_a_fresh_lock_is_left_alone():
    sh = Sh({f"{GITDIR}/index.lock": NOW - 599})
    assert git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "") == [] and not sh.ran("rm -f") and not _rows()


@pytest.mark.parametrize("line", [f"/usr/bin/git -C {WT} rebase -q origin/main", f"git -C {COMMON.rsplit('/', 1)[0]} fetch origin", "git status"])
def test_a_live_git_process_holding_the_repository_keeps_every_lock(line):
    sh = Sh({f"{GITDIR}/index.lock": NOW - 7000}, picking=True)
    assert git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: line + "\n") == []
    assert not sh.ran("rm -f") and not sh.ran("--quit") and not _rows()


def test_a_git_process_on_another_repository_does_not_hold_this_one():
    sh = Sh({f"{GITDIR}/index.lock": NOW - 7000})
    assert git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "git -C /other/repo fetch\ngit fsmonitor--daemon run\n")


def test_an_empty_in_progress_cherry_pick_is_quit_and_head_is_not_moved():
    sh = Sh(picking=True)
    assert git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "") == ["CHERRY_PICK_HEAD"]
    assert any("cherry-pick --quit" in c for c in sh.cmds)
    assert not any(w in c for c in sh.cmds for w in ("reset", "checkout", "--abort", "commit"))
    assert _rows()[0]["state"] == "quit"


def test_a_cherry_pick_with_changes_left_is_not_quit():
    sh = Sh(picking=True, dirty=True)
    assert git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "") == [] and not sh.ran("--quit")


def test_a_process_line_with_an_unmatched_quote_does_not_raise():
    sh = Sh({f"{GITDIR}/index.lock": NOW - 7000})
    assert git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "claude -p it's a prompt\ngit -C /other/repo fetch\n")


# #8672: a train stopped at its time limit left the build tree's index.lock; the next train found it and died as infra.

def _build_tree(tmp_path):
    """A real engine repo with one stable build tree (a worktree of it), so the lock lives where git keeps it."""
    repo, tree = tmp_path / "engine", tmp_path / "build-tree"
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "--detach", str(tree), "HEAD"], check=True)
    gitdir = subprocess.run(["git", "-C", str(tree), "rev-parse", "--path-format=absolute", "--git-dir"], capture_output=True, text=True, check=True).stdout.strip()
    return repo, tree, gitdir


def test_a_stale_build_tree_index_lock_is_cleared_and_the_checkout_proceeds(tmp_path):
    from fichero_builder import check_tool
    repo, tree, gitdir = _build_tree(tmp_path)
    lock = pathlib.Path(gitdir) / "index.lock"
    lock.write_text("")
    os.utime(lock, (NOW - 3600, NOW - 3600))  # left by a train that started after this, and was stopped
    old_since = git_locks.TRAIN_SINCE[0]
    git_locks.TRAIN_SINCE[0] = NOW
    try:
        sha = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        (repo / "f.txt").write_text("next\n")
        subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
        subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "next"], check=True)
        sha2 = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        assert sha != sha2
        cfg = check_tool.Config(build_tree=str(tree))
        assert check_tool._stable_build_tree(repo, cfg) == str(tree)
    finally:
        git_locks.TRAIN_SINCE[0] = old_since
    assert not lock.exists(), "the stale lock is removed, the checkout of the next head then runs"
    assert subprocess.run(["git", "-C", str(tree), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip() == sha2
    assert [r["file"] for r in _rows() if r["state"] == "removed"] == [str(lock)]


def test_a_build_tree_lock_a_live_git_holds_is_waited_for_not_removed():
    lock = f"{GITDIR}/index.lock"
    tick = [NOW]
    holders = iter([f"git -C {WT} checkout -q --detach -f abc\n"] * 2)  # two polls held, then the git exits
    sh = Sh({lock: NOW - 3600})
    done = git_locks.clear_build_tree(sh, WT, "train", since=NOW, procs=lambda: next(holders, ""),
                                       sleep=lambda s: tick.__setitem__(0, tick[0] + s), clock=lambda: tick[0], git="git")
    assert done == [lock] and len(sh.ran("rm -f")) == 1
    assert tick[0] - NOW == 2 * git_locks.WAIT_TICK_S, "it polled twice while the live git held the lock"


def test_a_fresh_build_tree_lock_nothing_holds_is_not_cleared_until_it_waits_out_the_limit():
    lock = f"{GITDIR}/index.lock"
    tick = [NOW]
    sh = Sh({lock: NOW - 5})  # newer than the train: not a leftover
    with pytest.raises(RuntimeError, match="index.lock"):
        git_locks.clear_build_tree(sh, WT, "train", since=NOW - 60, procs=lambda: "", sleep=lambda s: tick.__setitem__(0, tick[0] + s),
                                   clock=lambda: tick[0], wait_s=20, git="git")
    assert not sh.ran("rm -f")


def test_a_stopped_trains_git_child_on_a_build_tree_is_ended_and_only_its_own():
    table = f"5 {os.getpid()} git -C {WT} checkout -q --detach -f abc\n6 1 git -C {WT} log\n7 {os.getpid()} git -C /other/repo fetch\n"
    killed = []
    assert git_locks.end_children(WT, table=lambda: table, kill=lambda pid, sig: killed.append((pid, sig)), me=os.getpid()) == [5]
    assert killed == [(5, signal.SIGTERM)]


def test_a_stop_ends_the_git_children_then_clears_the_leftover_lock(tmp_path, monkeypatch):
    lock = f"{GITDIR}/index.lock"
    monkeypatch.setattr(git_locks, "BUILD_TREES", {WT})
    monkeypatch.setattr(git_locks, "process_table", lambda: "")
    monkeypatch.setattr(git_locks, "process_list", lambda: "")
    sh = Sh({lock: NOW - 3600})
    monkeypatch.setattr(git_locks, "local", sh)
    git_locks.end_stopped(since=NOW, lane="train", clock=lambda: NOW, sleep=lambda s: None)
    assert sh.ran("rm -f") and any(r["state"] == "removed" for r in _rows())


def test_a_train_stopped_at_its_time_limit_ends_its_git_children_with_its_own_start(monkeypatch):
    """#8672: the stop of a train past its deadline calls end_stopped with the train's start, which the next train's build-tree check compares
    the leftover lock's mtime with."""
    import time as _t
    from fichero_builder import train
    seen = []
    monkeypatch.setattr(git_locks, "end_stopped", lambda since, lane="train", **kw: seen.append(since))
    monkeypatch.setattr(git_locks, "TRAIN_SINCE", [None])
    res = train.run_train([{"key": "l/a", "head": "a"}], merge=lambda hs: ("c", {}), tid="t", rungs_for=lambda hs: ["build"],
                          rung=lambda n, c, only=(): (True, "ok"), deadline=_t.time() - 1)
    assert res.result == "timeout"
    assert len(seen) == 1 and seen[0] == git_locks.TRAIN_SINCE[0] and seen[0] <= _t.time()


def test_a_sibling_worktrees_aged_lock_is_never_removed_8745():
    """#8745: two linked worktrees; B has an aged lock and its own git process; cleanup for A walks the common dir and must not touch B's."""
    sibling = f"{COMMON}/worktrees/wt-y/index.lock"
    sh = Sh({f"{GITDIR}/index.lock": NOW - 700, sibling: NOW - 7000})
    done = git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "git -C /w/wt-y rebase -q origin/main\n")
    assert done == [] or sibling not in done
    done = git_locks.clear(sh, WT, "x", now=NOW, procs=lambda: "")
    assert done == [f"{GITDIR}/index.lock"] and sibling in sh.locks and not [r for r in _rows() if r["file"] == sibling]
