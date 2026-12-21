"""stale-git-locks (#8308): a lock older than ten minutes with no git process is removed and journaled; a fresh one or one under a live
git is left; an empty in-progress cherry-pick is quit with HEAD kept. A fake shell records the commands; no git, no clock."""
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
            out = "".join(f"{m} {p}\n" for p, m in self.locks.items() if p.startswith(d))
        elif script.startswith("test -f"):
            rc = 0 if self.picking and "CHERRY_PICK_HEAD" in script else 1
        elif "status --porcelain" in script:
            out = " M f\n" if self.dirty else ""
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
