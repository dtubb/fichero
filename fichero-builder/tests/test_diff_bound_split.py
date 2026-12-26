"""local.diff-bound-splits-the-step (#6589): a hand-in over the diff bound is cut to its longest prefix that fits, on a commit boundary
that never splits a test commit from the fix that cites its issue; one commit alone over the bound is refused, never cut."""
from __future__ import annotations

import subprocess

from fichero_builder import pieces


def g(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def repo(tmp_path):
    wt = tmp_path / "wt"
    wt.mkdir()
    g(wt, "init", "-q", "-b", "base")
    (wt / "a").write_text("base")
    g(wt, "add", "."), g(wt, "commit", "-qm", "base"), g(wt, "tag", "base")
    return wt


def commit(wt, files, subject):
    for f in files:
        (wt / f).parent.mkdir(parents=True, exist_ok=True)
        (wt / f).write_text(f"{subject} {f}\n")
    g(wt, "add", "-A"), g(wt, "commit", "-qm", subject)
    return g(wt, "rev-parse", "HEAD")


def files_fit(wt, limit):
    """A stand-in for the bound: at most `limit` files between prev and sha (check_tool.diff_bound counts the same way)."""
    return lambda prev, sha: len(g(wt, "diff", "--name-only", prev, sha).split()) <= limit


def test_a_60_file_range_of_six_issue_pairs_is_cut_to_the_first_four_pairs_under_40_files(tmp_path):
    """The brief's fixture: each pair is a test commit (5 files) and the fix citing its issue (5 files). Four pairs are 40 files,
    the fifth pair would be 50: the first piece ends on the fourth pair's fix, and the rest is left to the caller."""
    wt = repo(tmp_path)
    heads = []
    for i in range(1, 7):
        heads.append(commit(wt, [f"tests/test_p{i}_{j}.py" for j in range(5)], f"test(x): case {i} (#{100 + i})"))
        heads.append(commit(wt, [f"src/p{i}_{j}.py" for j in range(5)], f"fix(x): case {i} (#{100 + i})"))
    head = heads[-1]
    assert len(g(wt, "diff", "--name-only", "base", head).split()) == 60
    sha, why = pieces.first_piece(str(wt), "base", head, files_fit(wt, 40))
    assert why == "" and sha == heads[7], "the first piece is pairs 1-4, ending on pair 4's fix"


def test_a_test_commit_is_never_split_from_the_fix_that_cites_its_issue(tmp_path):
    """A test commit of 20 files and its fix of 10 files, limit 25: the test commit alone would fit, but the fix cites its issue,
    so the pair is one piece, and it is over the bound: refused, not split."""
    wt = repo(tmp_path)
    commit(wt, [f"tests/t{j}.py" for j in range(20)], "test(x): pair (#7)")
    fix = commit(wt, [f"src/f{j}.py" for j in range(10)], "fix(x): pair (#7)")
    sha, why = pieces.first_piece(str(wt), "base", fix, files_fit(wt, 25))
    assert sha == "" and "never split" in why, why


def test_a_test_commit_is_a_boundary_when_the_fix_cites_another_issue(tmp_path):
    """The same sizes, but the next commit cites another issue: the test commit is a piece of its own."""
    wt = repo(tmp_path)
    test = commit(wt, [f"tests/t{j}.py" for j in range(20)], "test(x): pair (#7)")
    fix = commit(wt, [f"src/f{j}.py" for j in range(10)], "fix(x): other (#8)")
    assert pieces.first_piece(str(wt), "base", fix, files_fit(wt, 25)) == (test, "")


def test_a_test_commit_touching_only_test_files_is_a_test_whatever_its_subject(tmp_path):
    """A commit whose files are all under tests/ is a test commit, so it stays with the fix that cites its issue."""
    wt = repo(tmp_path)
    commit(wt, [f"tests/t{j}.py" for j in range(20)], "feat(x): cases (#7)")
    commit(wt, [f"src/f{j}.py" for j in range(10)], "fix(x): cases (#7)")
    sha, why = pieces.first_piece(str(wt), "base", g(wt, "rev-parse", "HEAD"), files_fit(wt, 25))
    assert sha == "" and "never split" in why, why


def test_a_single_commit_over_the_bound_is_refused_and_never_cut(tmp_path):
    """One commit of 50 files cannot be split by the loop: the writer's split, the reviewer must see all of it."""
    wt = repo(tmp_path)
    head = commit(wt, [f"src/f{j}.py" for j in range(50)], "feat(x): big (#9)")
    sha, why = pieces.first_piece(str(wt), "base", head, files_fit(wt, 40))
    assert sha == "" and "alone is over the bound" in why and head[:9] in why, why
