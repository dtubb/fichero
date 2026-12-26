"""plan.land.flip-in-the-train (#8622, docs/contributor_manual/specs/harness/spec-to-close.md): the train writes the flips itself. Each step's
merge onto the candidate carries its `Behaviour:` bullets' [OK] tags, so the merge a landing pushes lands code and tags in one push, and
no write touches the loop's root. A throwaway git repo; invented ids."""
from __future__ import annotations

import subprocess

from fichero_builder import landed, train

SPEC = "docs/contributor_manual/specs/area/thing.md"


def git(cwd, *a):
    return subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@x", *a], capture_output=True, text=True, check=True).stdout.strip()


def _repo(tmp_path):
    repo = tmp_path / "r"
    (repo / "docs/contributor_manual/specs/area").mkdir(parents=True)
    git(repo, "init", "-q", "-b", "integration")
    (repo / SPEC).write_text("# Thing\n\n- `thing.one` [GAP] (#1) one.\n- `thing.two` [GAP] (#2) two.\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", "base")
    return repo, git(repo, "rev-parse", "HEAD")


def _step(repo, base, name, bid):
    git(repo, "checkout", "-q", "-b", name, base)
    (repo / f"test_{name}.py").write_text("def test_x():\n    assert True\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", f"feat: {name}\n\nBehaviour: {bid}")
    git(repo, "checkout", "-q", "integration")
    return git(repo, "rev-parse", name)


def test_each_steps_merge_carries_its_own_flips_and_the_landing_check_accepts_it(tmp_path):
    repo, base = _repo(tmp_path)
    a, b = _step(repo, base, "a", "thing.one"), _step(repo, base, "b", "thing.two")
    cand, bad = train.git_merge(repo, base, [a, b], "refs/train/t-1")
    assert bad == {}
    merges = git(repo, "rev-list", "--first-parent", f"{base}..{cand}").split()[::-1]
    first = git(repo, "show", f"{merges[0]}:{SPEC}")
    assert "`thing.one` [OK]" in first and "`thing.two` [GAP]" in first, "the first step's merge flips only its own bullet"
    assert "`thing.two` [OK]" in git(repo, "show", f"{cand}:{SPEC}")
    assert git(repo, "rev-parse", f"{merges[0]}^2") == a, "still the step's own merge, which the landing pushes"
    assert landed.untrailed_spec_flips(repo, landed.commits_of(repo, base, cand)) == [], "the merge names the ids it flips"
    assert "`thing.one` [GAP]" in (repo / SPEC).read_text(), "the repo's own checkout is never written"


def test_a_step_with_no_behaviour_trailer_merges_with_no_flip(tmp_path):
    repo, base = _repo(tmp_path)
    git(repo, "checkout", "-q", "-b", "c", base)
    (repo / "x.txt").write_text("x\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", "chore: x")
    git(repo, "checkout", "-q", "integration")
    cand, _ = train.git_merge(repo, base, [git(repo, "rev-parse", "c")], "refs/train/t-2")
    assert git(repo, "show", f"{cand}:{SPEC}") == (repo / SPEC).read_text().strip()
    assert git(repo, "log", "-n1", "--format=%B", cand).strip() == f"train: merge {git(repo, 'rev-parse', 'c')[:9]}"


def test_a_hand_flip_is_refused_before_the_review(tmp_path, monkeypatch):
    """plan.land.flip-is-the-only-flip (#8622): a script refusal before any reviewer call."""
    from test_review_spec_first import _repo as rrepo, _review
    r, ran = rrepo(tmp_path / "hand", monkeypatch, edit_spec=True, trailer=False)
    ok, text = _review(r)
    assert not ok and "a.b-c" in text and "Behaviour:" in text and ran == [], "a tag flipped to [OK] with no trailer naming it"


def test_a_behaviour_trailer_naming_no_spec_id_is_refused_before_the_review(tmp_path, monkeypatch):
    """plan.land.unknown-id-refused (#8622): a script refusal before any reviewer call, naming the id."""
    from test_review_spec_first import _git as rgit, _repo as rrepo, _review
    r, ran = rrepo(tmp_path, monkeypatch, edit_spec=True, trailer=True)
    (r / "more.py").write_text("y = 2\n")
    rgit(r, "add", "-A"), rgit(r, "commit", "-qm", "feat: more (#1)\n\nBehaviour: no.such-id")
    ok, text = _review(r)
    assert not ok and "no.such-id" in text and ran == []


def test_a_step_head_with_no_part_of_line_for_one_of_its_issues_is_one_warning_and_still_reviewed(tmp_path, monkeypatch):
    """plan.land.commit-cites-step (#8622): a warning while plan.file.step-issue-is-the-owner is not [OK], never a refusal."""
    from types import SimpleNamespace

    from fichero_builder import work
    from test_review_spec_first import _git as rgit, _repo as rrepo
    r, ran = rrepo(tmp_path, monkeypatch, edit_spec=True, trailer=True)
    rgit(r, "commit", "-q", "--allow-empty", "-m", "more\n\nPart of #2")
    rows = []
    monkeypatch.setattr(work.journal, "append", lambda event, **f: rows.append((event, f)))
    try:
        work.do_review(SimpleNamespace(name="l", pinned=str(r), issues=[2, 3]), str(r), rgit(r, "rev-parse", "HEAD"), "ladder", "verdicts", "m")
    except RuntimeError as e:
        assert "reviewer was called" in str(e)
    assert len(ran) == 1, "a warning, not a refusal"
    warn = [f for e, f in rows if e == "cites-step"]
    assert len(warn) == 1 and warn[0]["missing"] == [3] and warn[0]["lane"] == "l"
