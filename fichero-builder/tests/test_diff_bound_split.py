"""local.diff-bound-splits-the-step (#6589): a hand-in over the diff bound is cut to its longest prefix that fits, on a commit boundary
that never splits a test commit from the fix that cites its issue; one commit alone over the bound is refused, never cut."""
from __future__ import annotations

import subprocess

import pytest

from fichero_builder import check_tool, journal, pieces, queue
from test_queue_verb import Fake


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


def is_test_file(wt):
    """The project's own test-file rule (check_tool.inert, the one `tests_only` uses), from the worktree's harness.toml."""
    cfg = check_tool.load(str(wt))
    return lambda f: check_tool.inert(f, cfg)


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
    sha, why = pieces.first_piece(str(wt), "base", head, files_fit(wt, 40), is_test_file(wt))
    assert why == "" and sha == heads[7], "the first piece is pairs 1-4, ending on pair 4's fix"


def test_a_test_commit_is_never_split_from_the_fix_that_cites_its_issue(tmp_path):
    """A test commit of 20 files and its fix of 10 files, limit 25: the test commit alone would fit, but the fix cites its issue,
    so the pair is one piece, and it is over the bound: refused, not split."""
    wt = repo(tmp_path)
    commit(wt, [f"tests/t{j}.py" for j in range(20)], "test(x): pair (#7)")
    fix = commit(wt, [f"src/f{j}.py" for j in range(10)], "fix(x): pair (#7)")
    sha, why = pieces.first_piece(str(wt), "base", fix, files_fit(wt, 25), is_test_file(wt))
    assert sha == "" and "never split" in why, why


def test_a_test_commit_is_a_boundary_when_the_fix_cites_another_issue(tmp_path):
    """The same sizes, but the next commit cites another issue: the test commit is a piece of its own."""
    wt = repo(tmp_path)
    test = commit(wt, [f"tests/t{j}.py" for j in range(20)], "test(x): pair (#7)")
    fix = commit(wt, [f"src/f{j}.py" for j in range(10)], "fix(x): other (#8)")
    assert pieces.first_piece(str(wt), "base", fix, files_fit(wt, 25), is_test_file(wt)) == (test, "")


def test_a_test_commit_touching_only_test_files_is_a_test_whatever_its_subject(tmp_path):
    """A commit whose files are all under tests/ is a test commit, so it stays with the fix that cites its issue."""
    wt = repo(tmp_path)
    commit(wt, [f"tests/t{j}.py" for j in range(20)], "feat(x): cases (#7)")
    commit(wt, [f"src/f{j}.py" for j in range(10)], "fix(x): cases (#7)")
    sha, why = pieces.first_piece(str(wt), "base", g(wt, "rev-parse", "HEAD"), files_fit(wt, 25), is_test_file(wt))
    assert sha == "" and "never split" in why, why


def test_a_single_commit_over_the_bound_is_refused_and_never_cut(tmp_path):
    """One commit of 50 files cannot be split by the loop: the writer's split, the reviewer must see all of it."""
    wt = repo(tmp_path)
    head = commit(wt, [f"src/f{j}.py" for j in range(50)], "feat(x): big (#9)")
    sha, why = pieces.first_piece(str(wt), "base", head, files_fit(wt, 40), is_test_file(wt))
    assert sha == "" and "alone is over the bound" in why and head[:9] in why, why


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    (tmp_path / "b1.1").write_text("brief 1.1")
    (tmp_path / "harness.toml").write_text('[check]\nengine_repo = "/e"\n[land]\nbranch = "integration"\n[loop]\nlanes = 1\nrounds = 1\n')
    return tmp_path


def lane_repo(tmp_path):
    """An external lane's clone of an origin whose integration branch holds the base; the bound is 40 files (harness.toml on origin,
    so no commit of a test carries it)."""
    seed = tmp_path / "seed"
    seed.mkdir()
    g(seed, "init", "-q", "-b", "integration")
    (seed / "harness.toml").write_text("[check]\nmax_files = 40\nmax_lines = 2500\n")
    (seed / "a").write_text("base")
    g(seed, "add", "."), g(seed, "commit", "-qm", "base")
    g(tmp_path, "clone", "-q", "--bare", str(seed), "origin.git")
    wt = tmp_path / "lane-x"
    g(tmp_path, "clone", "-q", str(tmp_path / "origin.git"), str(wt))
    return wt


def steps_of(lane_id):
    return next(x for x in queue.load() if x["id"] == lane_id)["steps"]


def test_done_over_the_bound_hands_in_the_first_pairs_and_records_the_rest(state, tmp_path):
    """Six pairs of 5+5 files (60 in all): done hands in the first four pairs (40 files) and records the original head as the rest."""
    wt = lane_repo(tmp_path)
    heads = []
    for i in range(1, 7):
        heads.append(commit(wt, [f"tests/test_p{i}_{j}.py" for j in range(5)], f"test(x): case {i} (#{100 + i})"))
        heads.append(commit(wt, [f"src/p{i}_{j}.py" for j in range(5)], f"fix(x): case {i} (#{100 + i})"))
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    assert queue.done("lane-x") == ""
    s = steps_of("lane-x")[0]
    assert s["state"] == "done" and s["head"] == heads[7] and s["rest"] == heads[-1], s


def test_done_refuses_a_lone_commit_over_the_bound_and_raises_an_alert(state, tmp_path):
    """One commit of 50 files cannot be cut: done returns why, and the alert names the commit for the manager."""
    wt = lane_repo(tmp_path)
    head = commit(wt, [f"src/f{j}.py" for j in range(50)], "feat(x): big (#9)")
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    why = queue.done("lane-x")
    assert "alone is over the bound" in why and head[:9] in why, why
    assert any(r.get("event") == "alert" and r.get("lane") == "lane-x" and "alone is over the bound" in r.get("what", "")
               for r in journal.alert_rows())
    assert "rest" not in steps_of("lane-x")[0]


def test_a_pair_over_the_bound_together_is_refused_and_never_split(state, tmp_path):
    """A test commit of 25 files and its fix of 20 (#7): each fits alone, the pair does not, and a pair is never split."""
    wt = lane_repo(tmp_path)
    commit(wt, [f"tests/t{j}.py" for j in range(25)], "test(x): pair (#7)")
    commit(wt, [f"src/f{j}.py" for j in range(20)], "fix(x): pair (#7)")
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    why = queue.done("lane-x")
    assert "never split" in why, why
    assert "rest" not in steps_of("lane-x")[0]


def test_after_the_first_piece_lands_the_rest_is_handed_in_again_at_the_original_head(state, tmp_path):
    """The first piece lands (queue.run with the fake processes): the rest is queued as the lane's next batch at the original head."""
    wt = lane_repo(tmp_path)
    heads = []
    for i in range(1, 7):
        heads.append(commit(wt, [f"tests/test_p{i}_{j}.py" for j in range(5)], f"test(x): case {i} (#{100 + i})"))
        heads.append(commit(wt, [f"src/p{i}_{j}.py" for j in range(5)], f"fix(x): case {i} (#{100 + i})"))
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    assert queue.done("lane-x") == ""
    fake = Fake(moves_integration=True)
    queue.run(fake.procs, workers_n=1, push=True, out=lambda s: None, once=True)
    assert len(fake.landed_calls) == 1, fake.landed_calls
    rest = next(x for x in steps_of("lane-x") if x["step"] == "batch-2")
    assert rest["why"] == f"DONE {heads[-1]} (external)", rest
    assert any(r.get("event") == "queue" and r.get("state") == "done" and r.get("detail") == heads[-1] for r in journal.read())


def test_a_maintainer_lane_is_never_cut_or_refused_at_done(state, tmp_path):
    """The bound skips a maintainer lane's batch (check_tool.diff_bound): a 50-file commit is handed in whole."""
    wt = lane_repo(tmp_path)
    head = commit(wt, [f"src/f{j}.py" for j in range(50)], "feat(x): big (#9)")
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7", maintainer=True)
    assert queue.done("lane-x") == ""
    s = steps_of("lane-x")[0]
    assert s["head"] == head and "rest" not in s, s


def test_a_lane_whose_base_does_not_resolve_is_handed_in_whole(state, tmp_path, monkeypatch):
    """With no origin/integration to measure from, done does not refuse for the missing base: the ladder judges the hand-in."""
    wt = lane_repo(tmp_path)
    head = commit(wt, [f"src/f{j}.py" for j in range(50)], "feat(x): big (#9)")
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    monkeypatch.setattr(queue, "BASE_REF", "origin/no-such-branch")
    assert queue.done("lane-x") == ""
    assert steps_of("lane-x")[0]["head"] == head


def test_a_retake_of_a_cut_piece_at_a_head_that_fits_drops_the_old_rest(state, tmp_path):
    """A cut piece is re-taken at a new head that fits the bound: the old rest (the first hand-in's original head, with the unfixed
    commits) is dropped, so landing the piece queues no second batch."""
    wt = lane_repo(tmp_path)
    heads = []
    for i in range(1, 7):
        heads.append(commit(wt, [f"tests/test_p{i}_{j}.py" for j in range(5)], f"test(x): case {i} (#{100 + i})"))
        heads.append(commit(wt, [f"src/p{i}_{j}.py" for j in range(5)], f"fix(x): case {i} (#{100 + i})"))
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    assert queue.done("lane-x") == ""
    assert steps_of("lane-x")[0]["rest"] == heads[-1]
    g(wt, "reset", "-q", "--hard", heads[5])
    new = commit(wt, ["src/fixup.py"], "fix(x): rewrite (#103)")
    assert queue.done("lane-x") == ""
    s = steps_of("lane-x")[0]
    assert s["head"] == new and "rest" not in s, s
    queue.run(Fake(moves_integration=True).procs, workers_n=1, push=True, out=lambda s: None, once=True)
    assert [x["step"] for x in steps_of("lane-x")] == ["batch-1"], steps_of("lane-x")


def test_a_rest_already_inside_a_later_hand_in_is_not_handed_in_again(state, tmp_path):
    """A cut hand-in, then one more commit and done again at that head (a descendant of the rest that fits from the piece): batch-2 holds
    that head, and landing the piece queues no extra batch for the old rest."""
    wt = lane_repo(tmp_path)
    for i in range(1, 7):
        commit(wt, [f"tests/test_p{i}_{j}.py" for j in range(5)], f"test(x): case {i} (#{100 + i})")
        commit(wt, [f"src/p{i}_{j}.py" for j in range(5)], f"fix(x): case {i} (#{100 + i})")
    queue.add("lane-x", str(wt), "batch-1", str(state / "b1.1"), [], kind="external", pane="%7")
    assert queue.done("lane-x") == ""
    h2 = commit(wt, ["src/more.py"], "fix(x): more (#107)")
    assert queue.done("lane-x") == ""
    before = [(x["step"], x["why"]) for x in steps_of("lane-x")]
    queue.run(Fake(moves_integration=True).procs, workers_n=1, push=True, out=lambda s: None, once=True)
    after = steps_of("lane-x")
    assert [x["step"] for x in after] == [b[0] for b in before], (before, after)
    assert [x["step"] for x in after].count("batch-2") == 1, after
    assert next(x for x in after if x["step"] == "batch-2")["why"] == f"DONE {h2} (external)", after
