"""plan.close.journal-row (#8622, docs/contributor_manual/specs/harness/spec-to-close.md): every close, hold, comment and label of a
landing is one `issue-close` journal row: issue, action, bullets, sha, train."""
from __future__ import annotations

from fichero_builder import journal, landed
from test_landed_verb import _ghv


def test_each_issue_a_landing_acts_on_is_one_issue_close_row(tmp_path, monkeypatch):
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    spec = tmp_path / "docs" / "contributor_manual" / "specs" / "h" / "x.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# X\n- `x.one` [GAP] (#7) — a\n- `x.two` [OK] (#8) — b\n")
    gh, _ = _ghv(tmp_path, {5: "needs-your-test"})
    c = {"sha": "abcdef1234", "subject": "fix: x", "tests": ["t.py"], "files": ["a.py"], "message": "fix: x\n"}
    cited = [{"kind": "fixes", "number": n, "rest": "", "commit": c} for n in (5, 7, 8)]
    landed.update_issues(gh, cited, "integration", "abcdef1234", {5, 7, 8}, set(), "t-1", root=tmp_path)
    rows = {r["issue"]: r for r in journal.read() if r["event"] == "issue-close"}
    assert {n: r["action"] for n, r in rows.items()} == {5: "hold", 7: "comment", 8: "close"}
    assert rows[7]["bullets"] == ["x.one [GAP]"] and rows[8]["bullets"] == ["x.two [OK]"] and rows[5]["bullets"] == []
    assert all(r["sha"] == "abcdef1234" and r["train"] == "t-1" for r in rows.values())


def test_the_nightly_sample_reopens_a_close_whose_commit_or_test_is_not_on_the_land_branch(tmp_path, monkeypatch):
    """plan.close.sample-check (#8622): up to 5 closes of the last day are re-checked by script; a close whose sha is not on the land
    branch, or whose named test file is not there, is reopened with one comment and one row."""
    import shlex
    import subprocess
    import time

    from fichero_builder import issue_reconcile
    monkeypatch.setattr(journal, "STATE", tmp_path / "s")
    repo = tmp_path / "r"
    repo.mkdir()

    def git(*a):
        return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@x", *a], capture_output=True, text=True, check=True).stdout.strip()
    git("init", "-q", "-b", "integration")
    (repo / "test_a.py").write_text("def test_a():\n    assert True\n")
    git("add", "."), git("commit", "-qm", "a")
    landed_sha = git("rev-parse", "HEAD")
    git("checkout", "-q", "-b", "lane"), git("commit", "-q", "--allow-empty", "-m", "never pushed")
    lost = git("rev-parse", "HEAD")
    git("checkout", "-q", "integration")
    log = tmp_path / "gh.log"
    fake = tmp_path / "gh"
    fake.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$*\" >> {shlex.quote(str(log))}\n")
    fake.chmod(0o755)
    monkeypatch.setattr(issue_reconcile, "GH", str(fake))
    for n, sha, tests in ((1, landed_sha, ["test_a.py"]), (2, lost, ["test_a.py"]), (3, landed_sha, ["test_gone.py"])):
        journal.append("issue-close", issue=n, action="close", bullets=[], sha=sha, train="t", tests=tests)
    journal.append("issue-close", issue=4, action="comment", bullets=[], sha=lost, train="t", tests=[])
    out = issue_reconcile.sample_closes("integration", cwd=repo, now=time.time())
    assert sorted(r["issue"] for r in out if not r["ok"]) == [2, 3] and len(out) == 3, out
    calls = log.read_text().splitlines()
    assert sorted(c.split()[2] for c in calls if c.startswith("issue reopen")) == ["2", "3"]
    assert {r["issue"] for r in journal.read() if r["event"] == "issue-close" and r["action"] == "reopen"} == {2, 3}
